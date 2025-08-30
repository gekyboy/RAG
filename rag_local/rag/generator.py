# rag/generator.py
import requests, json
from typing import List, Dict, Generator

def format_context(chunks: List[Dict]) -> str:
    lines = []
    for i, c in enumerate(chunks, 1):
        m = c.get("metadata", {})
        src = m.get("title", "sorgente")
        pg = m.get("page", "?")
        lines.append(f"[{i}] ({src}, p.{pg})\n{c.get('text','')}\n")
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

        self.ollama_url = f"{cfg_ollama['host']}:{cfg_ollama['port']}/api/generate"
        self.timeout = int(cfg_ollama.get("timeout_s", 600))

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
        ctx = format_context(context_chunks)
        hist = format_history(history or [])
        return f"""<s>[system]
{self.system_prompt}
[/system]
{hist}
[utente]
Domanda: {question}

Contesto (cita con indice e (Titolo, p.X) dove utile):
{ctx}
[/utente]
[assistente]
"""

    # -------- Modalità non-stream (compat) --------
    def generate(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> str:
        prompt = self._build_prompt(question, context_chunks, chat_history)
        payload = self._payload(prompt, stream=False)
        r = requests.post(self.ollama_url, json=payload, timeout=self.timeout)
        r.raise_for_status()
        return r.json().get("response", "").strip()

    # -------- Modalità stream (chat) --------
    def generate_stream(self, question: str, context_chunks: List[Dict], chat_history: List[Dict] | None = None) -> Generator[str, None, None]:
        prompt = self._build_prompt(question, context_chunks, chat_history)
        payload = self._payload(prompt, stream=True)
        with requests.post(self.ollama_url, json=payload, timeout=self.timeout, stream=True) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    chunk = obj.get("response", "")
                    if chunk:
                        yield chunk
                    if obj.get("done", False):
                        break
                except json.JSONDecodeError:
                    # Alcune build inviano keep-alive non JSON: ignora
                    continue
