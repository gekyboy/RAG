from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from .config import get_settings

router = APIRouter()
settings = get_settings()
API_BASE = settings.api_base

# Constraints
MAX_FILES = settings.max_pdf_files
MAX_SIZE = settings.max_pdf_size_bytes
ALLOWED = set(settings.allowed_mime_types)

STAGING_DIR = Path(settings.staging_dir)


def _sanitize_filename(name: str) -> str:
    name = name.strip().replace("\\", "/").split("/")[-1]
    # Keep alnum, dash, underscore, dot; replace others with underscore
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    # Avoid empty
    return name or "file.pdf"


def _ensure_dirs():
    STAGING_DIR.mkdir(parents=True, exist_ok=True)


def _save_pdf(file: UploadFile) -> Dict[str, Any]:
    if file.content_type not in ALLOWED:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Only PDF allowed. Got {file.content_type!r}",
        )

    # Stream read with size enforcement and hash
    sha = hashlib.sha256()
    size = 0
    CHUNK = 1024 * 1024  # 1MB
    _ensure_dirs()

    # Derive safe output filename
    safe_name = _sanitize_filename(file.filename or "file.pdf")
    # We'll save as <hash>__<safe_name>
    tmp_path = STAGING_DIR / ("tmp_" + safe_name)

    with tmp_path.open("wb") as out:
        while True:
            chunk = file.file.read(CHUNK)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_SIZE:
                out.close()
                try:
                    tmp_path.unlink(missing_ok=True)  # type: ignore[arg-type]
                except Exception:
                    pass
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File {safe_name} exceeds limit {MAX_SIZE} bytes",
                )
            sha.update(chunk)
            out.write(chunk)

    file_hash = sha.hexdigest()
    final_basename = f"{file_hash}__{safe_name}"
    final_path = STAGING_DIR / final_basename
    tmp_path.rename(final_path)

    meta = {
        "id": file_hash,
        "name": safe_name,
        "size": size,
        "content_type": file.content_type,
        "received_at": datetime.now(timezone.utc).isoformat(),
        "path": str(final_path.resolve()),
    }

    # Write metadata next to file
    meta_path = STAGING_DIR / f"{file_hash}.json"
    try:
        with meta_path.open("w", encoding="utf-8") as mf:
            json.dump(meta, mf, ensure_ascii=False, indent=2)
    except Exception:
        # Non-fatal
        pass

    return meta


@router.post(f"{API_BASE}/uploads/stage")
async def stage_pdfs(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
    """
    Stages PDFs locally in ./staging with metadata.
    Constraints:
      - Only application/pdf
      - Max {MAX_FILES} files per request
      - Max {MAX_SIZE} bytes per file (default 25MB)
    """
    if not settings.enable_uploads_placeholder:
        # Placeholder endpoint disabled by flag
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uploads disabled")

    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided")

    if len(files) > MAX_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many files. Max allowed is {MAX_FILES}",
        )

    results: List[Dict[str, Any]] = []
    for f in files:
        try:
            results.append(_save_pdf(f))
        finally:
            try:
                await f.close()
            except Exception:
                pass

    return {"ok": True, "staged": results}
