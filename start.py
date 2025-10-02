#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified RAG Service Manager

Avvia backend + frontend con:
- Gestione automatica dei processi
- Graceful shutdown (Ctrl+C kills all)
- Output multiplexato con colori
- Cache management integrato
"""

import argparse
import subprocess
import sys
import signal
import time
import threading
import queue
from pathlib import Path
from typing import Optional
import shutil
import io

# Fix Windows console encoding for emoji support
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Color codes
class Colors:
    RESET = '\033[0m'
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    GRAY = '\033[90m'
    WHITE = '\033[97m'


def print_colored(message: str, color: str = Colors.RESET):
    """Print con colore."""
    print(f"{color}{message}{Colors.RESET}", flush=True)


def print_header(message: str):
    """Print header con decorazioni."""
    print()
    print_colored("=" * 70, Colors.CYAN)
    print_colored(f" {message}", Colors.CYAN)
    print_colored("=" * 70, Colors.CYAN)
    print()


class ProcessManager:
    """Gestisce subprocess con output multiplexato."""

    def __init__(self):
        self.processes = []
        self.output_threads = []
        self.running = True

    def start_process(
        self,
        name: str,
        command: list,
        cwd: Optional[str] = None,
        color: str = Colors.RESET,
        env: Optional[dict] = None
    ):
        """Avvia un processo e gestisce il suo output."""
        print_colored(f"🚀 Starting {name}...", Colors.GREEN)
        print_colored(f"   Command: {' '.join(command)}", Colors.GRAY)
        if cwd:
            print_colored(f"   Working directory: {cwd}", Colors.GRAY)

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=cwd,
                env=env,
                text=True,
                bufsize=1,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == 'win32' else 0
            )

            self.processes.append((name, process))

            # Thread per leggere output
            def read_output():
                try:
                    for line in process.stdout:
                        if not self.running:
                            break
                        line = line.rstrip()
                        if line:
                            print_colored(f"[{name}] {line}", color)
                except Exception as e:
                    if self.running:
                        print_colored(f"[{name}] Error reading output: {e}", Colors.RED)

            thread = threading.Thread(target=read_output, daemon=True)
            thread.start()
            self.output_threads.append(thread)

            print_colored(f"✅ {name} started (PID: {process.pid})", Colors.GREEN)
            return process

        except Exception as e:
            print_colored(f"❌ Failed to start {name}: {e}", Colors.RED)
            return None

    def wait_for_health(self, url: str, timeout: int = 120, check_interval: int = 2):
        """Attende che un servizio sia healthy."""
        import urllib.request
        import urllib.error

        print_colored(f"⏳ Waiting for {url} (timeout: {timeout}s)...", Colors.YELLOW)

        start_time = time.time()
        while time.time() - start_time < timeout and self.running:
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    if response.status == 200:
                        elapsed = int(time.time() - start_time)
                        print_colored(f"✅ Service ready! ({elapsed}s)", Colors.GREEN)
                        return True
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
                time.sleep(check_interval)

        if self.running:
            print_colored(f"⚠️  Service did not become ready within {timeout}s", Colors.YELLOW)
        return False

    def stop_all(self):
        """Ferma tutti i processi gracefully."""
        self.running = False
        print()
        print_colored("🛑 Stopping all services...", Colors.YELLOW)

        for name, process in self.processes:
            if process.poll() is None:  # Ancora in esecuzione
                print_colored(f"   Terminating {name} (PID: {process.pid})...", Colors.GRAY)
                try:
                    if sys.platform == 'win32':
                        # Su Windows, uccidi il process group
                        subprocess.run(['taskkill', '/F', '/T', '/PID', str(process.pid)],
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                    else:
                        process.terminate()
                        process.wait(timeout=5)
                except Exception as e:
                    print_colored(f"   ⚠️  Error stopping {name}: {e}", Colors.YELLOW)

        # Attendi thread di output
        time.sleep(0.5)

        print_colored("✅ All services stopped", Colors.GREEN)


def clear_cache_if_requested(cache_dir: Path, force: bool = False):
    """Pulisce cache se richiesto."""
    if not cache_dir.exists():
        print_colored(f"✅ No cache to clear", Colors.GREEN)
        return

    caches = list(cache_dir.glob("*.index"))
    if not caches:
        print_colored(f"✅ No caches found", Colors.GREEN)
        return

    total_size = 0
    for cache in caches:
        for file in cache.rglob("*"):
            if file.is_file():
                total_size += file.stat().st_size

    def format_size(size_bytes):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"

    print_colored(f"🗑️  Found {len(caches)} cache(s) ({format_size(total_size)})", Colors.YELLOW)

    if not force:
        response = input(f"   Delete all caches? [y/N] ")
        if response.lower() != 'y':
            print_colored("   Cache clearing cancelled", Colors.GRAY)
            return

    for cache in caches:
        shutil.rmtree(cache)
        print_colored(f"   ✅ Deleted {cache.name}", Colors.GREEN)

    print_colored(f"✅ Cleared {len(caches)} cache(s), freed {format_size(total_size)}", Colors.GREEN)


def main():
    parser = argparse.ArgumentParser(
        description="Unified RAG Service Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal start (uses cache)
  python start.py

  # Force rebuild index
  python start.py --rebuild

  # Clear cache and rebuild
  python start.py --clear-cache

  # Skip frontend (backend only)
  python start.py --backend-only

Usage:
  - Press Ctrl+C to stop all services gracefully
  - All child processes will be killed automatically
"""
    )

    parser.add_argument(
        '--rebuild',
        action='store_true',
        help='Force rebuild index (ignore cache)'
    )

    parser.add_argument(
        '--clear-cache',
        action='store_true',
        help='Clear cache before starting'
    )

    parser.add_argument(
        '--backend-only',
        action='store_true',
        help='Start only backend (skip frontend)'
    )

    parser.add_argument(
        '--frontend-only',
        action='store_true',
        help='Start only frontend (skip backend)'
    )

    parser.add_argument(
        '--no-wait',
        action='store_true',
        help='Don\'t wait for services to be ready'
    )

    args = parser.parse_args()

    # Percorsi
    project_root = Path(__file__).parent
    venv_python = project_root / ".venv" / "Scripts" / "python.exe"
    ui_dir = project_root / "rag" / "ui"
    cache_dir = project_root / "data" / "indices"

    # Verifica prerequisiti
    if not venv_python.exists():
        print_colored(f"❌ Virtual environment not found at {venv_python}", Colors.RED)
        print_colored("   Run: python -m venv .venv && .venv\\Scripts\\activate && pip install -e .", Colors.YELLOW)
        sys.exit(1)

    if not args.backend_only and not (ui_dir / "package.json").exists():
        print_colored(f"❌ Frontend not found at {ui_dir}", Colors.RED)
        sys.exit(1)

    # Manager
    manager = ProcessManager()

    # Signal handler per Ctrl+C
    def signal_handler(sig, frame):
        print()
        print_colored("Received interrupt signal", Colors.YELLOW)
        manager.stop_all()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    if hasattr(signal, 'SIGBREAK'):  # Windows
        signal.signal(signal.SIGBREAK, signal_handler)

    try:
        print_header("RAG Service Manager")

        # Step 1: Clear cache se richiesto
        if args.clear_cache:
            print_header("Clearing Cache")
            clear_cache_if_requested(cache_dir, force=False)

        # Step 2: Avvia backend
        if not args.frontend_only:
            print_header("Starting Backend")

            # Prepara comando uvicorn
            uvicorn_args = [
                str(venv_python),
                "-m", "uvicorn",
                "rag.server.app:app",
                "--port", "8000",
                "--host", "127.0.0.1"
            ]

            # Imposta variabile ambiente per force rebuild
            backend_env = None
            if args.rebuild:
                backend_env = {**subprocess.os.environ, "FORCE_REBUILD_INDEX": "1"}
                print_colored("⚙️  Force rebuild enabled", Colors.YELLOW)

            backend = manager.start_process(
                "Backend",
                uvicorn_args,
                cwd=str(project_root),
                color=Colors.BLUE,
                env=backend_env
            )

            if backend and not args.no_wait:
                print()
                print_colored("⏳ Waiting for backend to initialize...", Colors.YELLOW)
                if args.rebuild:
                    print_colored("   (This may take 1-2 minutes for embedding computation)", Colors.GRAY)
                else:
                    print_colored("   (Should be quick if using cache)", Colors.GRAY)

                manager.wait_for_health("http://localhost:8000/health", timeout=180)

        # Step 3: Avvia frontend
        if not args.backend_only:
            print_header("Starting Frontend")

            npm_cmd = "npm.cmd" if sys.platform == 'win32' else "npm"

            frontend = manager.start_process(
                "Frontend",
                [npm_cmd, "run", "dev"],
                cwd=str(ui_dir),
                color=Colors.MAGENTA
            )

            if frontend and not args.no_wait:
                print()
                manager.wait_for_health("http://localhost:3000", timeout=30)

        # Step 4: Show URLs
        print_header("Services Running")
        if not args.frontend_only:
            print_colored("🌐 Backend:", Colors.CYAN)
            print_colored("   API:          http://localhost:8000", Colors.WHITE)
            print_colored("   Docs:         http://localhost:8000/docs", Colors.WHITE)
            print_colored("   Health:       http://localhost:8000/health", Colors.WHITE)
            print()

        if not args.backend_only:
            print_colored("🌐 Frontend:", Colors.CYAN)
            print_colored("   UI:           http://localhost:3000", Colors.WHITE)
            print_colored("   Dashboard:    http://localhost:3000/dashboard/analytics", Colors.WHITE)
            print()

        print_colored("💡 Press Ctrl+C to stop all services", Colors.YELLOW)
        print_colored("=" * 70, Colors.CYAN)
        print()

        # Step 5: Monitor processes
        while manager.running:
            time.sleep(1)

            # Controlla se qualche processo è morto
            for name, process in manager.processes:
                if process.poll() is not None:
                    print_colored(f"⚠️  {name} has stopped unexpectedly (exit code: {process.returncode})", Colors.RED)
                    manager.stop_all()
                    sys.exit(1)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print_colored(f"\n❌ Error: {e}", Colors.RED)
        manager.stop_all()
        sys.exit(1)
    finally:
        manager.stop_all()


if __name__ == '__main__':
    main()
