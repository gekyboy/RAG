from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Pattern, Dict, Any, Tuple
import math
import os
import re
from pathlib import Path

# Attempt to use local HF tokenizer if available, else fall back to heuristic
try:
    from tokenizers import Tokenizer as HFTokenizer  # type: ignore
except Exception:
    HFTokenizer = None  # type: ignore


DEFAULT_BOUNDARY_PATTERN = r"\b(articolo|capo|sezione|allegato|comma)\b"
REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class SplitChunk:
    text: str
    start_char: int
    end_char: int
    token_count: int
    boundary_label: Optional[str] = None


class TokenizerAdapter:
    """
    Tokenizer adapter with offline-friendly behavior:
      - Prefers local HuggingFace tokenizers (tokenizer.json) if available
      - Falls back to heuristic (≈4 chars per token) when unavailable

    Methods:
      - count(text) -> int
      - split(text, target_tokens, overlap_tokens=0, boundary_regex=None) -> List[SplitChunk]
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        heuristic_chars_per_token: float = 4.0,
        debug: bool = False,
    ):
        self.debug = debug
        self.heuristic_cpt = max(1.0, float(heuristic_chars_per_token))
        self._hf_tok = None

        # Resolve model path if provided (relative to repo root)
        if model_path:
            p = Path(model_path)
            if not p.is_absolute():
                p = (REPO_ROOT / p).resolve()
        else:
            # Try common local locations
            candidates = [
                REPO_ROOT / "rag_local" / "models" / "tokenizer.json",
                REPO_ROOT / "tokenizer.json",
            ]
            p = next((c for c in candidates if c.exists()), None)

        if HFTokenizer is not None and p and isinstance(p, Path) and p.exists():
            try:
                self._hf_tok = HFTokenizer.from_file(str(p))
                if self.debug:
                    rp = str(p.resolve().relative_to(REPO_ROOT)) if REPO_ROOT in p.resolve().parents else str(p)
                    print(f"[Tokenizer] Loaded HF tokenizer from {rp}")
            except Exception as e:
                if self.debug:
                    print(f"[Tokenizer] Failed to load HF tokenizer at {p}: {e}")
                self._hf_tok = None
        else:
            if self.debug:
                if HFTokenizer is None:
                    print("[Tokenizer] 'tokenizers' not installed; using heuristic fallback.")
                else:
                    print("[Tokenizer] No local tokenizer.json found; using heuristic fallback.")

    def available(self) -> bool:
        return self._hf_tok is not None

    def count(self, text: str) -> int:
        if not text:
            return 0
        if self._hf_tok is not None:
            try:
                enc = self._hf_tok.encode(text)
                return int(len(enc.ids))
            except Exception:
                pass
        # Heuristic
        return int(math.ceil(len(text) / self.heuristic_cpt))

    def _encode_with_offsets(self, text: str):
        """
        Returns (token_count, offsets_list) where offsets_list[i] = (start_char, end_char).
        If HF tokenizer unavailable, synthesizes rough offsets using heuristic.
        """
        if self._hf_tok is not None:
            try:
                enc = self._hf_tok.encode(text)
                offs = enc.offsets  # list of (start, end)
                return len(offs), offs
            except Exception:
                pass

        # Heuristic offsets: split text into chunks of ~heuristic_cpt chars to simulate tokens.
        approx_tok = max(1, int(math.ceil(len(text) / self.heuristic_cpt)))
        offs = []
        step = max(1, int(self.heuristic_cpt))
        curr = 0
        for _ in range(approx_tok):
            start = curr
            end = min(len(text), start + step)
            offs.append((start, end))
            curr = end
            if curr >= len(text):
                break
        # Ensure full coverage
        if offs and offs[-1][1] < len(text):
            offs[-1] = (offs[-1][0], len(text))
        if not offs:
            offs = [(0, len(text))]
        return len(offs), offs

    def split(
        self,
        text: str,
        target_tokens: int,
        overlap_tokens: int = 0,
        boundary_regex: Optional[Pattern[str]] = None,
        min_chunk_tokens: int = 20,
    ) -> List[SplitChunk]:
        """
        Split text by token windows with optional overlap and boundary awareness.

        - boundary_regex: if provided, we will attempt to align chunk starts to the
          last boundary match within ~200 chars before the token window start.
          We only annotate boundary_label when the chunk begins with a boundary token.
        """
        if not text:
            return []

        target_tokens = max(1, int(target_tokens))
        overlap_tokens = max(0, int(overlap_tokens))
        step = max(1, target_tokens - overlap_tokens)

        n_tok, offs = self._encode_with_offsets(text)
        chunks: List[SplitChunk] = []
        if n_tok <= 0:
            return chunks

        # Precompute all boundary matches
        b_re = boundary_regex
        b_matches: List[Tuple[int, int, str]] = []
        if b_re is not None:
            try:
                for m in b_re.finditer(text):
                    b_matches.append((m.start(), m.end(), m.group(1).lower() if m.groups() else m.group(0).lower()))
            except Exception:
                b_matches = []

        def _find_prev_boundary(char_pos: int, lookback: int = 200) -> Optional[Tuple[int, int, str]]:
            if not b_matches:
                return None
            lb = max(0, char_pos - lookback)
            prev = None
            for s, e, lbl in b_matches:
                if s < char_pos and s >= lb:
                    if (prev is None) or (s > prev[0]):
                        prev = (s, e, lbl)
            return prev

        i = 0
        while i < n_tok:
            start_tok = i
            end_tok = min(n_tok, i + target_tokens)

            # Map token window to char offsets
            start_char = offs[start_tok][0]
            end_char = offs[end_tok - 1][1] if end_tok - 1 < len(offs) else len(text)

            # Optional: shift start to just after previous boundary to avoid cutting headings
            boundary_label = None
            if b_re is not None:
                prev_b = _find_prev_boundary(start_char, lookback=200)
                if prev_b is not None:
                    b_start, b_end, lbl = prev_b
                    # shift start if boundary is within first 80 chars of the window
                    if start_char - b_start <= 80:
                        start_char = b_start
                        boundary_label = lbl

            # Safety clamps
            start_char = max(0, min(start_char, len(text)))
            end_char = max(start_char + 1, min(end_char, len(text)))

            seg = text[start_char:end_char]
            seg_tok = self.count(seg)

            if seg_tok >= min_chunk_tokens or (end_tok == n_tok and seg.strip()):
                chunks.append(SplitChunk(text=seg, start_char=start_char, end_char=end_char, token_count=seg_tok, boundary_label=boundary_label))

            if end_tok >= n_tok:
                break
            i += step

        return chunks


def build_boundary_regex(custom_pattern: Optional[str] = None, flags: int = re.IGNORECASE | re.UNICODE) -> Pattern[str]:
    pat = custom_pattern if (custom_pattern and custom_pattern.strip()) else DEFAULT_BOUNDARY_PATTERN
    return re.compile(pat, flags)


# Convenience, minimal public API
def get_tokenizer(model_path: Optional[str] = None, heuristic_chars_per_token: float = 4.0, debug: bool = False) -> TokenizerAdapter:
    return TokenizerAdapter(model_path=model_path, heuristic_chars_per_token=heuristic_chars_per_token, debug=debug)
