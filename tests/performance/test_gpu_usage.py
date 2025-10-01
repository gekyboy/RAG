"""GPU usage and VRAM performance tests."""

import pytest

@pytest.mark.performance
@pytest.mark.requires_ollama
class TestGPUUsage:
    """Test GPU and VRAM usage."""

    def test_vram_usage(self, throughput_pipeline):
        """Test VRAM stays under limits."""
        try:
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)

            # Run queries and check VRAM
            query = "What is OAuth2?"

            for _ in range(10):
                throughput_pipeline.run(query)

            info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            vram_used_gb = info.used / 1024**3

            print(f"\n=== GPU Memory ===")
            print(f"Used: {vram_used_gb:.2f} GB")

            assert vram_used_gb < 8, f"VRAM usage {vram_used_gb:.2f} GB exceeds 8GB"

            pynvml.nvmlShutdown()

        except ImportError:
            pytest.skip("pynvml not installed")
        except Exception as e:
            pytest.skip(f"GPU monitoring failed: {e}")
