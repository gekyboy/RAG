from __future__ import annotations

import threading
import time
from typing import Any, Dict, Generator, Optional

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None  # type: ignore

# pynvml is optional; we handle absence gracefully
try:
    import pynvml  # type: ignore
except Exception:  # pragma: no cover
    pynvml = None  # type: ignore

from pydantic import BaseModel


class MetricsRecord(BaseModel):
    # Quality
    avg_quality_score: float | None = None
    ndcg_at_10: float | None = None
    recall_at_50: float | None = None

    # Speed (seconds; p95 optional)
    avg_response_time_s: float | None = None
    median_response_time_s: float | None = None
    std_response_time_s: float | None = None
    min_response_time_s: float | None = None
    max_response_time_s: float | None = None
    p95_response_time_s: float | None = None

    # Generation/streaming metrics
    ttft_ms: float | None = None  # time to first token
    tokens_emitted: int | None = None
    tokens_per_sec: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    rerank_ms_p95: float | None = None

    # System metrics (averages)
    gpu_util_avg: float | None = None  # 0..100
    cpu_util_avg: float | None = None  # 0..100
    mem_used_mb: float | None = None   # >= 0


class SystemMetricsCollector:
    """
    Collects CPU%, RAM used (MB), and GPU% (if pynvml available) in the background,
    computing averages over the collection window.

    Usage:
      with SystemMetricsCollector(interval_s=0.5) as sm:
          # run workload
          ...
      summary = sm.summary()
    """

    def __init__(self, interval_s: float = 0.5):
        self.interval_s = max(0.05, float(interval_s))
        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._cpu: list[float] = []
        self._mem: list[float] = []
        self._gpu: list[float] = []

        self._gpu_handles: list[Any] = []
        self._gpu_inited = False

        self._avg_cpu: Optional[float] = None
        self._avg_mem_mb: Optional[float] = None
        self._avg_gpu: Optional[float] = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop()

    def _init_gpu(self):
        if pynvml is None:
            return
        try:
            pynvml.nvmlInit()
            n = pynvml.nvmlDeviceGetCount()
            self._gpu_handles = [pynvml.nvmlDeviceGetHandleByIndex(i) for i in range(n)]
            self._gpu_inited = True
        except Exception:
            self._gpu_handles = []
            self._gpu_inited = False

    def _shutdown_gpu(self):
        if pynvml is None:
            return
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass
        finally:
            self._gpu_handles = []
            self._gpu_inited = False

    def start(self):
        # Seed psutil cpu_percent for first non-blocking read
        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
            except Exception:
                pass

        self._init_gpu()
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._run, name="sys-metrics", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_evt.set()
        if self._thread:
            try:
                self._thread.join(timeout=2.0)
            except Exception:
                pass
        # compute averages
        self._avg_cpu = (sum(self._cpu) / len(self._cpu)) if self._cpu else None
        self._avg_mem_mb = (sum(self._mem) / len(self._mem)) if self._mem else None
        self._avg_gpu = (sum(self._gpu) / len(self._gpu)) if self._gpu else None
        self._shutdown_gpu()

    def _run(self):
        while not self._stop_evt.is_set():
            # CPU
            if psutil is not None:
                try:
                    cpu = float(psutil.cpu_percent(interval=None))
                    self._cpu.append(cpu)
                except Exception:
                    pass
                # MEM used MB
                try:
                    vm = psutil.virtual_memory()
                    self._mem.append(float(vm.used) / (1024.0 * 1024.0))
                except Exception:
                    pass

            # GPU
            if self._gpu_inited and self._gpu_handles:
                try:
                    utils = []
                    for h in self._gpu_handles:
                        util = pynvml.nvmlDeviceGetUtilizationRates(h)  # type: ignore[attr-defined]
                        utils.append(float(util.gpu))
                    if utils:
                        # average across gpus
                        self._gpu.append(sum(utils) / len(utils))
                except Exception:
                    # if we fail once, keep going
                    pass

            # sleep
            time.sleep(self.interval_s)

    def summary(self) -> Dict[str, Optional[float]]:
        return {
            "cpu_util_avg": self._avg_cpu,
            "mem_used_mb": self._avg_mem_mb,
            "gpu_util_avg": self._avg_gpu,
        }


# Helpers

def calc_ttft(stream_iter: Generator[str, None, None]) -> Optional[float]:
    """
    Consume a streaming generator until first chunk and return TTFT in milliseconds.
    The caller is responsible for draining the rest of the stream afterwards.
    """
    t0 = time.time()
    try:
        first = next(stream_iter)
    except StopIteration:
        return None
    except Exception:
        return None
    if first is None:
        return None
    return (time.time() - t0) * 1000.0


def compute_tokens_per_sec(tokens_emitted: int | float | None, elapsed_s: float | None) -> Optional[float]:
    try:
        if tokens_emitted is None or elapsed_s is None or elapsed_s <= 0:
            return None
        return float(tokens_emitted) / float(elapsed_s)
    except Exception:
        return None
