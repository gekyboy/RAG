from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    return dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def ensure_paths(repo_root: Path) -> tuple[Path, Path]:
    ndjson_dir = repo_root / "changes"
    ndjson_dir.mkdir(parents=True, exist_ok=True)
    ndjson_path = ndjson_dir / "CHANGELOG.ndjson"
    md_path = repo_root / "CHANGELOG.md"
    if not md_path.exists():
        # Initialize CHANGELOG.md with YAML front matter and title
        md_path.write_text(
            "---\n"
            "title: Changelog\n"
            "format: markdown\n"
            "order: desc  # newest first\n"
            "---\n\n"
            "# Changelog\n\n",
            encoding="utf-8",
        )
    if not ndjson_path.exists():
        ndjson_path.write_text("", encoding="utf-8")
    return md_path, ndjson_path


def prepend_markdown_section(md_path: Path, section_md: str) -> None:
    """
    Prepend a section to CHANGELOG.md after any front matter and the main title.
    """
    existing = md_path.read_text(encoding="utf-8")
    # Find end of YAML front matter if present
    idx = 0
    if existing.startswith("---"):
        end = existing.find("\n---", 3)
        if end != -1:
            idx = end + len("\n---")
            # Also skip trailing newline(s)
            while idx < len(existing) and existing[idx] in ("\n", "\r"):
                idx += 1
    # Ensure there is a main title; if not, add one
    remainder = existing[idx:]
    if "# Changelog" not in remainder:
        header = existing[:idx] + "\n# Changelog\n\n"
        remainder = remainder.lstrip("\n")
    else:
        header_end = remainder.find("# Changelog")
        header = existing[:idx] + remainder[: header_end + len("# Changelog")] + "\n\n"
        remainder = remainder[header_end + len("# Changelog") :].lstrip("\n")
    new_content = header + section_md + "\n" + remainder
    md_path.write_text(new_content, encoding="utf-8")


def build_md_section(ts: str, summary: str, files: List[str], tags: List[str], components: List[str]) -> str:
    lines = []
    lines.append(f"## {ts}\n")
    lines.append(f"- Summary: {summary}")
    if files:
        lines.append(f"- Files: {', '.join(files)}")
    if components:
        lines.append(f"- Components: {', '.join(components)}")
    if tags:
        lines.append(f"- Tags: {', '.join(tags)}")
    return "\n".join(lines) + "\n"


def append_ndjson(ndjson_path: Path, entry: Dict[str, Any]) -> None:
    with ndjson_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Append an entry to CHANGELOG.md and changes/CHANGELOG.ndjson")
    parser.add_argument("--summary", required=True, help="Short description of the change")
    parser.add_argument("--files", default="", help="Comma-separated list of impacted files/paths")
    parser.add_argument("--tags", default="", help="Comma-separated tags, e.g. tests,benchmarks,docs")
    parser.add_argument("--components", default="", help="Comma-separated components, e.g. server,ui,rag,bench")
    parser.add_argument("--timestamp", default="", help="Override timestamp (ISO 8601), default: now (UTC)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    md_path, ndjson_path = ensure_paths(repo_root)

    ts = args.timestamp.strip() or utc_now_iso()
    files = [s.strip() for s in args.files.split(",") if s.strip()]
    tags = [s.strip() for s in args.tags.split(",") if s.strip()]
    components = [s.strip() for s in args.components.split(",") if s.strip()]

    # JSONL entry (machine-readable)
    entry = {
        "ts": ts,
        "summary": args.summary.strip(),
        "files": files,
        "tags": tags,
        "components": components,
        "repo": str(repo_root.name),
        "version": None,  # optional, set in future release automation
    }
    append_ndjson(ndjson_path, entry)

    # Markdown section (human-readable, newest first)
    section_md = build_md_section(ts, args.summary.strip(), files, tags, components)
    prepend_markdown_section(md_path, section_md)

    print(f"Appended changelog entry at {ts}")
    print(f"- Markdown: {md_path}")
    print(f"- NDJSON  : {ndjson_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
