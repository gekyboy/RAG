from typing import List, Dict, Tuple, Optional
import os, json, hashlib
from pathlib import Path
import fitz  # PyMuPDF
from tqdm import tqdm

# Tokenizer-aware splitting
from .tokenizer import get_tokenizer, build_boundary_regex, DEFAULT_BOUNDARY_PATTERN

# Percorso root del repository per stampa percorsi relativa
REPO_ROOT = Path(__file__).resolve().parents[2]


def _disp_path(p: str) -> str:
    try:
        return os.path.relpath(p, str(REPO_ROOT))
    except Exception:
        return p


# OCR opzionale
_ENABLE_OCR = True
try:
    import pytesseract
    from PIL import Image
    _HAS_OCR_DEPS = True
except Exception:
    _HAS_OCR_DEPS = False


def _stable_id(text: str, meta: Dict) -> str:
    h = hashlib.sha1()
    h.update((text or "").encode("utf-8", errors="ignore"))
    try:
        h.update(json.dumps(meta, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    except Exception:
        h.update(repr(meta).encode("utf-8", errors="ignore"))
    return h.hexdigest()


def _doc_id_for_path(source_rel: str) -> str:
    # ID stabile per documento basato sul path relativo
    return hashlib.sha1(source_rel.encode("utf-8", errors="ignore")).hexdigest()[:16]


def _ocr_page(page) -> str:
    # Render pagina ad alta risoluzione e lancia Tesseract (lang italiano se disponibile)
    pix = page.get_pixmap(dpi=300)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    try:
        return pytesseract.image_to_string(img, lang="ita")
    except Exception:
        return pytesseract.image_to_string(img)


def extract_text_from_pdf(pdf_path: str, use_ocr: bool = False) -> List[Dict]:
    """Estrae testo per pagina con metadati; OCR come fallback se abilitato e pagina vuota."""
    doc = fitz.open(pdf_path)
    chunks = []
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        text = (page.get_text("text") or "").strip()
        if not text and use_ocr and _ENABLE_OCR and _HAS_OCR_DEPS:
            text = (_ocr_page(page) or "").strip()
        if text:  # ignora pagine completamente vuote
            chunks.append({"page": page_idx + 1, "text": text})
    doc.close()
    return chunks


def _split_token_based(
    text: str,
    child_target_tokens: int,
    child_overlap_tokens: int,
    boundary_re,
    tk_adapter,
) -> List[Dict]:
    """Restituisce una lista di dict con segmenti + spans e boundary label."""
    out = []
    parts = tk_adapter.split(
        text=text,
        target_tokens=child_target_tokens,
        overlap_tokens=child_overlap_tokens,
        boundary_regex=boundary_re,
        min_chunk_tokens=20,
    )
    for it in parts:
        out.append(
            {
                "text": it.text,
                "span": {"start_char": int(it.start_char), "end_char": int(it.end_char)},
                "token_count": int(it.token_count),
                "boundary_label": it.boundary_label,
            }
        )
    return out


def _iter_pdfs(pdf_dir: str) -> List[str]:
    pdfs = []
    for root, _, files in os.walk(pdf_dir):
        for f in files:
            if f.lower().endswith(".pdf"):
                pdfs.append(os.path.join(root, f))
    return pdfs


def build_corpus(
    pdf_dir: str,
    corpus_jsonl: str,
    ingest_cfg: dict,
    use_ocr: bool = False,
) -> List[Dict]:
    """
    Crea il corpus JSONL con chunk figli indicizzabili, metadati estesi e spans.

    ingest_cfg supporta:
      ingest.tokenizer:
        - model_path: path locale a tokenizer.json (opzionale)
        - heuristic_chars_per_token: float (default 4.0)
        - boundary_pattern: regex per confini semantici (default DEFAULT_BOUNDARY_PATTERN)
        - child_target_tokens: int (default 450)
        - child_overlap_tokens: int (default 15% di child_target_tokens)
        - parent_target_tokens: int (default 1300)
      ingest.chunk_size / ingest.chunk_overlap (fallback legacy in caratteri)
    """
    os.makedirs(os.path.dirname(corpus_jsonl), exist_ok=True)
    corpus = []
    total_pages, nonempty_pages = 0, 0

    if not os.path.isdir(pdf_dir):
        raise FileNotFoundError(f"Cartella PDF non trovata: { _disp_path(pdf_dir) }")

    pdfs = _iter_pdfs(pdf_dir)
    if not pdfs:
        print(f"[INGEST] Nessun PDF trovato in { _disp_path(pdf_dir) }")
        return []

    ingest_cfg = ingest_cfg or {}
    tok_cfg = ingest_cfg.get("tokenizer", {}) or {}
    # Tokenizer params
    model_path = tok_cfg.get("model_path")
    heur_cpt = float(tok_cfg.get("heuristic_chars_per_token", 4.0))
    child_target_tokens = int(tok_cfg.get("child_target_tokens", 450))
    default_overlap = int(round(child_target_tokens * 0.15))
    child_overlap_tokens = int(tok_cfg.get("child_overlap_tokens", default_overlap))
    parent_target_tokens = int(tok_cfg.get("parent_target_tokens", 1300))
    boundary_pattern = tok_cfg.get("boundary_pattern", DEFAULT_BOUNDARY_PATTERN)
    boundary_re = build_boundary_regex(boundary_pattern)

    # Backward-compatible legacy character chunking (if no tokenizer settings present)
    legacy_mode = (
        "tokenizer" not in ingest_cfg
        and "chunk_size" in ingest_cfg
        and "chunk_overlap" in ingest_cfg
    )

    # Prepare tokenizer adapter (even if legacy, we try to have it for counts)
    tk_adapter = get_tokenizer(model_path=model_path, heuristic_chars_per_token=heur_cpt, debug=False)

    for path in tqdm(pdfs, desc="Parsing PDF"):
        pages = extract_text_from_pdf(path, use_ocr=use_ocr)
        title = os.path.splitext(os.path.basename(path))[0]
        source_rel = _disp_path(path)
        doc_id = _doc_id_for_path(source_rel)

        total_pages += len(pages)

        # Parent grouping accumulators (across pages)
        parent_group = 0
        group_tokens = 0
        child_idx = 0

        for p in pages:
            page_no = p["page"]
            text = p["text"]
            if not text or not text.strip():
                continue
            nonempty_pages += 1

            # Legacy char-based splitting as fallback
            if legacy_mode:
                chunk_size = int(ingest_cfg.get("chunk_size", 1000))
                chunk_overlap = int(ingest_cfg.get("chunk_overlap", 200))
                step = max(1, chunk_size - chunk_overlap)
                spans = []
                for i in range(0, len(text), step):
                    seg = text[i : i + chunk_size]
                    if not seg or not seg.strip():
                        continue
                    spans.append(
                        {
                            "text": seg,
                            "span": {"start_char": int(i), "end_char": int(min(i + chunk_size, len(text)))},
                            "token_count": int(tk_adapter.count(seg)),
                            "boundary_label": None,
                        }
                    )
            else:
                # Token-based splitting with semantic boundaries
                spans = _split_token_based(
                    text=text,
                    child_target_tokens=child_target_tokens,
                    child_overlap_tokens=child_overlap_tokens,
                    boundary_re=boundary_re,
                    tk_adapter=tk_adapter,
                )

            # Emit child chunks with metadata
            for seg in spans:
                seg_text = seg["text"]
                seg_tokens = int(seg.get("token_count", 0))

                # Handle parent grouping by token budget
                if seg_tokens > 0 and (group_tokens + seg_tokens) > max(parent_target_tokens, child_target_tokens):
                    parent_group += 1
                    group_tokens = 0
                group_tokens += max(0, seg_tokens)

                meta = {
                    "source": source_rel,
                    "title": title,
                    "page": int(page_no),
                    "span": {
                        "start_char": int(seg["span"]["start_char"]),
                        "end_char": int(seg["span"]["end_char"]),
                    },
                    # Parent-child metadata
                    "doc_id": doc_id,
                    "parent_group": int(parent_group),
                    "child_index": int(child_idx),
                }
                if seg.get("boundary_label"):
                    meta["boundary_label"] = seg["boundary_label"]

                rid = _stable_id(seg_text, meta)
                corpus.append({"id": rid, "text": seg_text, "metadata": meta})
                child_idx += 1

    # Persist JSONL per debug e ripetibilità
    with open(corpus_jsonl, "w", encoding="utf-8") as f:
        for r in corpus:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(
        f"[INGEST] PDF: {len(pdfs)} | pagine utili: {nonempty_pages}/{total_pages} | chunk figli: {len(corpus)}"
    )
    return corpus
