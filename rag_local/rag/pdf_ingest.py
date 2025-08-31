from typing import List, Dict
import os, json, hashlib
from pathlib import Path
import fitz  # PyMuPDF
from tqdm import tqdm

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
    h.update(json.dumps(meta, sort_keys=True).encode("utf-8"))
    return h.hexdigest()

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

def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    if not text: return []
    step = max(1, chunk_size - chunk_overlap)
    out = [text[i:i+chunk_size] for i in range(0, len(text), step)]
    # filtra frammenti super-corti (rumore)
    return [c for c in out if c and c.strip()]

def build_corpus(pdf_dir: str, corpus_jsonl: str, chunk_size: int, chunk_overlap: int, use_ocr: bool=False) -> List[Dict]:
    os.makedirs(os.path.dirname(corpus_jsonl), exist_ok=True)
    corpus = []
    total_pages, nonempty_pages = 0, 0

    if not os.path.isdir(pdf_dir):
        raise FileNotFoundError(f"Cartella PDF non trovata: { _disp_path(pdf_dir) }")

    pdfs = []
    for root, _, files in os.walk(pdf_dir):
        pdfs.extend([os.path.join(root, f) for f in files if f.lower().endswith(".pdf")])

    if not pdfs:
        print(f"[INGEST] Nessun PDF trovato in { _disp_path(pdf_dir) }")
        return []

    for path in tqdm(pdfs, desc="Parsing PDF"):
        pages = extract_text_from_pdf(path, use_ocr=use_ocr)
        title = os.path.splitext(os.path.basename(path))[0]
        total_pages += sum(1 for _ in pages)  # già non vuote
        for p in pages:
            nonempty_pages += 1
            for chunk in chunk_text(p["text"], chunk_size, chunk_overlap):
                meta = {"source": _disp_path(path), "title": title, "page": p["page"]}
                cid = _stable_id(chunk, meta)
                corpus.append({"id": cid, "text": chunk, "metadata": meta})

    # Persist JSONL per debug
    with open(corpus_jsonl, "w", encoding="utf-8") as f:
        for r in corpus:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"[INGEST] PDF: {len(pdfs)} | pagine utili: {nonempty_pages} | chunk: {len(corpus)}")
    return corpus
