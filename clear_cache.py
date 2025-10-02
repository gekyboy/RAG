#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cache Management Utility

Gestisce la cache degli embeddings/indici RAG.
"""

import argparse
import shutil
from pathlib import Path
import sys
import io

# Fix Windows console encoding for emoji support
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def get_cache_size(cache_dir: Path) -> int:
    """Calcola dimensione totale cache in bytes."""
    total_size = 0
    if cache_dir.exists():
        for file in cache_dir.rglob("*"):
            if file.is_file():
                total_size += file.stat().st_size
    return total_size


def format_size(size_bytes: int) -> str:
    """Formatta dimensione in formato leggibile."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"


def list_caches(cache_dir: Path):
    """Elenca tutte le cache disponibili."""
    if not cache_dir.exists():
        print(f"❌ No cache directory found at {cache_dir}")
        return

    caches = list(cache_dir.glob("*.index"))

    if not caches:
        print(f"📂 Cache directory: {cache_dir}")
        print("   No caches found")
        return

    print(f"📂 Cache directory: {cache_dir}")
    print(f"   Found {len(caches)} cache(s):\n")

    for cache in caches:
        cache_size = get_cache_size(cache)
        print(f"   📦 {cache.name}")
        print(f"      Size: {format_size(cache_size)}")

        # Leggi metadata se esiste
        metadata_file = cache / "metadata.json"
        if metadata_file.exists():
            import json
            try:
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
                print(f"      Documents: {metadata.get('num_documents', 'unknown')}")
                corpus_path = metadata.get('corpus_path', 'unknown')
                if corpus_path != 'unknown':
                    print(f"      Corpus: {Path(corpus_path).name}")
            except Exception as e:
                print(f"      ⚠️  Cannot read metadata: {e}")
        print()


def clear_cache(cache_dir: Path, cache_name: str = None, force: bool = False):
    """Elimina cache specifiche o tutte."""
    if not cache_dir.exists():
        print(f"✅ No cache to clear (directory doesn't exist)")
        return

    if cache_name:
        # Elimina cache specifica
        cache_path = cache_dir / f"{cache_name}.index"
        if not cache_path.exists():
            print(f"❌ Cache '{cache_name}' not found")
            return

        cache_size = get_cache_size(cache_path)

        if not force:
            response = input(f"⚠️  Delete cache '{cache_name}' ({format_size(cache_size)})? [y/N] ")
            if response.lower() != 'y':
                print("Cancelled")
                return

        shutil.rmtree(cache_path)
        print(f"✅ Deleted cache '{cache_name}' ({format_size(cache_size)})")

    else:
        # Elimina tutte le cache
        caches = list(cache_dir.glob("*.index"))

        if not caches:
            print("✅ No caches to clear")
            return

        total_size = sum(get_cache_size(c) for c in caches)

        if not force:
            print(f"⚠️  This will delete {len(caches)} cache(s) ({format_size(total_size)})")
            response = input("Continue? [y/N] ")
            if response.lower() != 'y':
                print("Cancelled")
                return

        for cache in caches:
            cache_size = get_cache_size(cache)
            shutil.rmtree(cache)
            print(f"   Deleted {cache.name} ({format_size(cache_size)})")

        print(f"✅ Cleared {len(caches)} cache(s), freed {format_size(total_size)}")


def show_stats(cache_dir: Path):
    """Mostra statistiche dettagliate cache."""
    if not cache_dir.exists():
        print(f"📊 Cache Stats")
        print(f"   Directory: {cache_dir}")
        print(f"   Status: Not created yet")
        print(f"   Total size: 0 B")
        return

    caches = list(cache_dir.glob("*.index"))
    total_size = sum(get_cache_size(c) for c in caches)

    print(f"📊 Cache Stats")
    print(f"   Directory: {cache_dir}")
    print(f"   Caches: {len(caches)}")
    print(f"   Total size: {format_size(total_size)}")

    if caches:
        print(f"\n   Breakdown:")
        for cache in caches:
            cache_size = get_cache_size(cache)
            percentage = (cache_size / total_size * 100) if total_size > 0 else 0
            print(f"     {cache.name}: {format_size(cache_size)} ({percentage:.1f}%)")


def main():
    parser = argparse.ArgumentParser(
        description="Manage RAG embedding cache",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Show cache stats
  python clear_cache.py --stats

  # List all caches
  python clear_cache.py --list

  # Clear all caches (with confirmation)
  python clear_cache.py

  # Clear specific cache
  python clear_cache.py --cache corpus.quality

  # Force clear without confirmation
  python clear_cache.py --force
"""
    )

    parser.add_argument(
        '--list', '-l',
        action='store_true',
        help='List all cached indices'
    )

    parser.add_argument(
        '--stats', '-s',
        action='store_true',
        help='Show cache statistics'
    )

    parser.add_argument(
        '--cache', '-c',
        type=str,
        help='Clear specific cache by name (e.g., corpus.quality)'
    )

    parser.add_argument(
        '--force', '-f',
        action='store_true',
        help='Skip confirmation prompt'
    )

    parser.add_argument(
        '--cache-dir',
        type=str,
        default='data/indices',
        help='Cache directory path (default: data/indices)'
    )

    args = parser.parse_args()

    # Determina directory cache
    cache_dir = Path(__file__).parent / args.cache_dir

    # Esegui comando
    if args.list:
        list_caches(cache_dir)
    elif args.stats:
        show_stats(cache_dir)
    else:
        # Default: clear cache
        clear_cache(cache_dir, args.cache, args.force)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
