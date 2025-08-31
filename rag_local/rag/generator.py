# rag/generator.py
import requests, json, hashlib, time
from typing import List, Dict, Generator, Optional
import threading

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

    # -------- Modalità non-stream (compat) --------
    def generate(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> str:
        prompt = self._build_prompt(question, context_chunks, chat_history)

        # Controlla cache
        cached = self._get_cached_response(prompt)
        if cached:
            return cached

        payload = self._payload(prompt, stream=False)

        # Usa sessione persistente per connection pooling
        r = self._session.post(self.ollama_url, json=payload, timeout=self.timeout)
        r.raise_for_status()
        response = r.json().get("response", "").strip()

        # Salva in cache
        self._cache_response(prompt, response)
        return response

    # -------- Modalità stream (chat) --------
    def generate_stream(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> Generator[str, None, None]:
        prompt = self._build_prompt(question, context_chunks, chat_history)

        # Controlla cache per streaming (se disponibile, restituisci come singolo chunk)
        cached = self._get_cached_response(prompt)
        if cached:
            yield cached
            return

        payload = self._payload(prompt, stream=True)

        # Buffer per accumulare risposta completa per caching
        full_response = []

        with self._session.post(self.ollama_url, json=payload, timeout=self.timeout, stream=True) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    chunk = obj.get("response", "")
                    if chunk:
                        full_response.append(chunk)
                        yield chunk
                    if obj.get("done", False):
                        # Salva risposta completa in cache
                        complete_response = "".join(full_response)
                        self._cache_response(prompt, complete_response)
                        break
                except json.JSONDecodeError:
                    # Alcune build inviano keep-alive non JSON: ignora
                    continue
