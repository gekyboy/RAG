# rag/generator.py
import requests, json, hashlib, time
from typing import List, Dict, Generator, Optional
import threading
from .tokenizer import get_tokenizer

def _format_citation(meta: Dict, style: str) -> str:
    title = meta.get("title") or meta.get("source") or meta.get("file") or "sorgente"
    page = meta.get("page", "?")
    doc_id = meta.get("id") or meta.get("doc_id") or meta.get("source_id") or ""
    if style == "none":
        return ""
    if style == "short_id":
        short = str(doc_id or title).split("/")[-1]
        return f"({short}:{page})"
    # default: title_page
    return f"({title}, p.{page})"

def format_context(chunks: List[Dict], style: str = "title_page") -> str:
    lines = []
    for i, c in enumerate(chunks, 1):
        m = c.get("metadata", {}) or {}
        cit = _format_citation(m, style)
        prefix = f"[{i}] {cit}\n" if cit else f"[{i}]\n"
        lines.append(f"{prefix}{c.get('text','')}\n")
    return "\n---\n".join(lines)

def format_history(history: List[Dict]) -> str:
    """
    history = [{"role":"user","content":"..."},{"role":"assistant","content":"..."}]
    """
    if not history:
        return ""
    parts = []
    for turn in history[-4:]:  # finestrella ultimi 4 scambi
        if turn["role"] == "user":
            parts.append(f"[utente]\n{turn['content']}\n[/utente]")
        elif turn["role"] == "assistant":
            parts.append(f"[assistente]\n{turn['content']}\n[/assistente]")
    return "\n".join(parts)

class LLMGenerator:
    def __init__(self, cfg_generator: dict, cfg_ollama: dict):
        self.backend = cfg_generator.get("backend", "ollama")
        self.model = cfg_generator["model"]
        self.max_tokens = int(cfg_generator.get("max_tokens", 256))
        self.temperature = float(cfg_generator.get("temperature", 0.2))
        self.system_prompt = (cfg_generator.get("system_prompt", "") or "").strip()
        self.stream = bool(cfg_generator.get("stream", True))
        # Citation style
        self.citation_style = (cfg_generator.get("citation_style", "title_page") or "title_page")
        if self.citation_style not in ("title_page", "short_id", "none"):
            self.citation_style = "title_page"

        self.ollama_url = f"{cfg_ollama['host']}:{cfg_ollama['port']}/api/generate"
        self.timeout = int(cfg_ollama.get("timeout_s", 600))

        # ---- Ottimizzazioni ----
        self._cache_enabled = bool(cfg_generator.get("cache_enabled", True))
        self._cache_size = int(cfg_generator.get("cache_size", 200))
        self._response_cache = {}  # Cache per risposte generate
        self._cache_lock = threading.RLock()

        # Sessione HTTP persistente per connection pooling
        self._session = requests.Session()

        # Parametri ottimizzazione
        self._fast_mode = bool(cfg_generator.get("fast_mode", False))
        if self._fast_mode:
            # In fast mode, riduci max_tokens per risposte più veloci
            self.max_tokens = min(self.max_tokens, 150)

        # Tokenizer and last metrics (for pipeline propagation)
        self._tok = None
        self._last_timings: Dict[str, Optional[float]] = {}
        self._last_counters: Dict[str, Optional[float]] = {}

    def _get_cache_key(self, prompt: str) -> str:
        """Genera chiave cache basata su prompt e parametri (hash su prompt completo per evitare collisioni)."""
        base = f"{self.model}:{self.temperature}:{self.max_tokens}"
        ph = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        return hashlib.sha256(f"{base}:{ph}".encode("utf-8")).hexdigest()[:16]

    def _get_cached_response(self, prompt: str) -> Optional[str]:
        """Recupera risposta dalla cache se disponibile."""
        if not self._cache_enabled:
            return None

        key = self._get_cache_key(prompt)
        with self._cache_lock:
            return self._response_cache.get(key)

    def _cache_response(self, prompt: str, response: str):
        """Salva risposta in cache."""
        if not self._cache_enabled:
            return

        key = self._get_cache_key(prompt)
        with self._cache_lock:
            if len(self._response_cache) >= self._cache_size:
                # Rimuovi elemento più vecchio (LRU semplice)
                oldest_key = next(iter(self._response_cache))
                del self._response_cache[oldest_key]
            self._response_cache[key] = response

    def clear_cache(self):
        """Svuota la cache delle risposte."""
        with self._cache_lock:
            self._response_cache.clear()

    def get_cache_stats(self) -> Dict[str, int]:
        """Restituisce statistiche della cache."""
        with self._cache_lock:
            return {
                "cache_size": len(self._response_cache),
                "max_cache_size": self._cache_size,
                "cache_enabled": self._cache_enabled
            }

    def _payload(self, prompt: str, stream: bool):
        return {
            "model": self.model,
            "prompt": prompt,
            "options": {
                "num_predict": self.max_tokens,
                "temperature": self.temperature
            },
            "stream": stream
        }

    def _build_prompt(self, question: str, context_chunks: List[Dict], history: List[Dict] | None) -> str:
        ctx = format_context(context_chunks, self.citation_style)
        hist = format_history(history or [])
        return f"""<s>[system]
{self.system_prompt}
[/system]
{hist}
[utente]
Domanda: {question}

Contesto (usa citazioni stile: {self.citation_style}; indica l'indice [i] delle fonti pertinenti):
{ctx}
[/utente]
[assistente]
"""

    # -------- Helpers: tokenizer and metrics --------
    def _ensure_tokenizer(self):
        if self._tok is None:
            try:
                self._tok = get_tokenizer()
            except Exception:
                self._tok = None

    def _count_tokens(self, text: str) -> int:
        if not text:
            return 0
        try:
            if self._tok is None:
                self._ensure_tokenizer()
            if self._tok:
                return int(self._tok.count(text))  # type: ignore[attr-defined]
        except Exception:
            pass
        # Heuristic fallback ~4 chars per token
        n = len(text)
        return (n // 4) + (1 if (n % 4) else 0)

    # -------- Modalità non-stream (compat) --------
    def generate(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> str:
        prompt = self._build_prompt(question, context_chunks, chat_history)

        # Controlla cache
        cached = self._get_cached_response(prompt)
        if cached:
            return cached

        t0 = time.time()
        payload = self._payload(prompt, stream=False)

        # Usa sessione persistente per connection pooling
        r = self._session.post(self.ollama_url, json=payload, timeout=self.timeout)
        r.raise_for_status()
        obj = r.json()
        response = (obj.get("response", "") or "").strip()

        # Compute metrics (non-stream): tokens and elapsed time; include Ollama usage if present
        elapsed_s = max(0.0, time.time() - t0)
        completion_tokens = obj.get("eval_count")
        prompt_tokens = obj.get("prompt_eval_count")
        if completion_tokens is None:
            completion_tokens = self._count_tokens(response)
        tokens_per_sec = None
        try:
            if elapsed_s > 0 and completion_tokens is not None:
                tokens_per_sec = float(completion_tokens) / float(elapsed_s)
        except Exception:
            tokens_per_sec = None

        # Convert Ollama durations (ns) to ms if present
        def ns_to_ms(v):
            try:
                return float(v) / 1_000_000.0
            except Exception:
                return None

        self._last_timings = {
            "ttft_ms": None,  # not applicable in non-stream path
            "gen_elapsed_ms": elapsed_s * 1000.0,
            "total_duration_ms": ns_to_ms(obj.get("total_duration")),
            "load_duration_ms": ns_to_ms(obj.get("load_duration")),
            "eval_duration_ms": ns_to_ms(obj.get("eval_duration")),
            "prompt_eval_duration_ms": ns_to_ms(obj.get("prompt_eval_duration")),
        }
        self._last_counters = {
            "tokens_emitted": float(completion_tokens) if completion_tokens is not None else None,
            "tokens_per_sec": tokens_per_sec,
            "prompt_tokens": float(prompt_tokens) if prompt_tokens is not None else None,
            "completion_tokens": float(completion_tokens) if completion_tokens is not None else None,
        }

        # Salva in cache
        self._cache_response(prompt, response)
        return response

    # -------- Modalità stream (chat) --------
    def generate_stream(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> Generator[str, None, None]:
        prompt = self._build_prompt(question, context_chunks, chat_history)

        # Controlla cache per streaming (se disponibile, restituisci come singolo chunk)
        cached = self._get_cached_response(prompt)
        if cached:
            # Metrics for cached path (no network)
            self._last_timings = {"ttft_ms": 0.0, "gen_elapsed_ms": 0.0}
            self._last_counters = {
                "tokens_emitted": float(self._count_tokens(cached)),
                "tokens_per_sec": None,
                "prompt_tokens": None,
                "completion_tokens": float(self._count_tokens(cached)),
            }
            yield cached
            return

        payload = self._payload(prompt, stream=True)

        # Buffer per accumulare risposta completa per caching
        full_response: List[str] = []
        t0 = time.time()
        t_first: Optional[float] = None
        last_obj: Optional[Dict] = None

        with self._session.post(self.ollama_url, json=payload, timeout=self.timeout, stream=True) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    last_obj = obj
                    chunk = obj.get("response", "")
                    if chunk:
                        if t_first is None:
                            t_first = time.time()
                        full_response.append(chunk)
                        yield chunk
                    if obj.get("done", False):
                        break
                except json.JSONDecodeError:
                    # Alcune build inviano keep-alive non JSON: ignora
                    continue

        # After stream completed, compute metrics and cache
        complete_response = "".join(full_response)
        self._cache_response(prompt, complete_response)

        elapsed_s = max(0.0, time.time() - t0)
        ttft_ms = (t_first - t0) * 1000.0 if t_first is not None else None
        completion_tokens = None
        prompt_tokens = None
        # Pull usage if provided by Ollama
        if isinstance(last_obj, dict):
            completion_tokens = last_obj.get("eval_count")
            prompt_tokens = last_obj.get("prompt_eval_count")

        # Fallback to tokenizer counts if usage missing
        if completion_tokens is None:
            completion_tokens = self._count_tokens(complete_response)

        tokens_per_sec = None
        try:
            if elapsed_s > 0 and completion_tokens is not None:
                tokens_per_sec = float(completion_tokens) / float(elapsed_s)
        except Exception:
            tokens_per_sec = None

        def ns_to_ms(v):
            try:
                return float(v) / 1_000_000.0
            except Exception:
                return None

        self._last_timings = {
            "ttft_ms": ttft_ms,
            "gen_elapsed_ms": elapsed_s * 1000.0,
            "total_duration_ms": ns_to_ms(last_obj.get("total_duration")) if isinstance(last_obj, dict) else None,
            "load_duration_ms": ns_to_ms(last_obj.get("load_duration")) if isinstance(last_obj, dict) else None,
            "eval_duration_ms": ns_to_ms(last_obj.get("eval_duration")) if isinstance(last_obj, dict) else None,
            "prompt_eval_duration_ms": ns_to_ms(last_obj.get("prompt_eval_duration")) if isinstance(last_obj, dict) else None,
        }
        self._last_counters = {
            "tokens_emitted": float(completion_tokens) if completion_tokens is not None else None,
            "tokens_per_sec": tokens_per_sec,
            "prompt_tokens": float(prompt_tokens) if prompt_tokens is not None else None,
            "completion_tokens": float(completion_tokens) if completion_tokens is not None else None,
        }
