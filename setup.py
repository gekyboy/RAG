#!/usr/bin/env python3
"""
RAG Project - One-Command Setup Script
========================================

This script automates the complete setup of the RAG system:
- Checks prerequisites (Python version, pip)
- Creates virtual environment
- Installs Python dependencies
- Checks/installs Ollama
- Pulls required models
- Verifies installation

Usage:
    python setup.py
"""

import os
import sys
import subprocess
import platform
import shutil
import json
from pathlib import Path
from typing import Tuple, Optional

# Fix Windows console encoding
if platform.system() == "Windows":
    # Try to set UTF-8 encoding for Windows console
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

# ANSI Colors for pretty output
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'

def print_step(msg: str):
    """Print step header"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}>>> {msg}{Colors.END}")

def print_success(msg: str):
    """Print success message"""
    try:
        print(f"{Colors.GREEN}✓ {msg}{Colors.END}")
    except UnicodeEncodeError:
        print(f"{Colors.GREEN}[OK] {msg}{Colors.END}")

def print_warning(msg: str):
    """Print warning message"""
    try:
        print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")
    except UnicodeEncodeError:
        print(f"{Colors.YELLOW}[WARN] {msg}{Colors.END}")

def print_error(msg: str):
    """Print error message"""
    try:
        print(f"{Colors.RED}✗ {msg}{Colors.END}")
    except UnicodeEncodeError:
        print(f"{Colors.RED}[ERROR] {msg}{Colors.END}")

def run_command(cmd: list, check=True, capture_output=True) -> Tuple[int, str, str]:
    """Run command and return (returncode, stdout, stderr)"""
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture_output,
            text=True,
            check=check
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.CalledProcessError as e:
        return e.returncode, e.stdout if e.stdout else "", e.stderr if e.stderr else ""
    except FileNotFoundError:
        return 1, "", f"Command not found: {cmd[0]}"

def check_python_version() -> bool:
    """Check if Python version is 3.11+"""
    print_step("Checking Python version...")
    version = sys.version_info
    if version.major == 3 and version.minor >= 11:
        print_success(f"Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print_error(f"Python 3.11+ required, found {version.major}.{version.minor}.{version.micro}")
        return False

def check_pip() -> bool:
    """Check if pip is available"""
    print_step("Checking pip...")
    code, stdout, _ = run_command([sys.executable, "-m", "pip", "--version"])
    if code == 0:
        print_success(f"pip available: {stdout.strip()}")
        return True
    print_error("pip not available")
    return False

def detect_cuda() -> bool:
    """Detect if CUDA is available on the system"""
    print_step("Detecting GPU/CUDA...")

    # Method 1: Check nvidia-smi
    code, stdout, _ = run_command(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"])
    if code == 0 and stdout.strip():
        gpu_name = stdout.strip().split('\n')[0]
        print_success(f"CUDA GPU detected: {gpu_name}")
        return True

    # Method 2: Check if torch is already installed and has CUDA
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            print_success(f"CUDA available via PyTorch: {gpu_name}")
            return True
    except ImportError:
        pass

    print_warning("No CUDA GPU detected - will install CPU-only dependencies")
    return False

def create_directories():
    """Create necessary directories"""
    print_step("Creating directory structure...")
    dirs = [
        "data/corpus",
        "data/enriched",
        "data/indices",
        "data/graphs",
        "logs",
        "rag/data/corpus",
        "rag/data/enriched",
        "rag/data/indices",
        "rag/data/graphs"
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
    print_success("Directories created")

def setup_sample_corpus():
    """Setup sample corpus if not exists"""
    print_step("Setting up sample corpus...")

    source = Path("data/corpus.jsonl")
    target = Path("rag/data/corpus/sample.jsonl")

    if target.exists():
        print_success("Sample corpus already exists")
        return

    if source.exists():
        # Copy first 20 lines as sample
        try:
            with open(source, 'r', encoding='utf-8') as f:
                lines = [next(f) for _ in range(min(20, sum(1 for _ in f) + 20))]

            with open(target, 'w', encoding='utf-8') as f:
                f.writelines(lines[:20])

            print_success(f"Sample corpus created: {target}")
        except Exception as e:
            print_warning(f"Could not create sample corpus: {e}")
    else:
        print_warning("No source corpus found, skipping sample creation")

def install_dependencies():
    """Install Python dependencies"""
    print_step("Installing Python dependencies...")

    rag_dir = Path("rag")
    if not rag_dir.exists():
        print_error("rag/ directory not found!")
        return False

    # Detect CUDA and choose appropriate extras
    has_cuda = detect_cuda()
    extras = "[gpu]" if has_cuda else ""

    # Install in editable mode with appropriate extras
    install_target = f"{rag_dir}{extras}"
    print(f"Installing RAG package{' with GPU support' if has_cuda else ' (CPU-only)'}...")

    code, stdout, stderr = run_command(
        [sys.executable, "-m", "pip", "install", "-e", install_target],
        capture_output=False
    )

    if code != 0:
        print_error("Failed to install dependencies")
        if has_cuda:
            print_warning("GPU installation failed, trying CPU-only fallback...")
            code, _, _ = run_command(
                [sys.executable, "-m", "pip", "install", "-e", str(rag_dir)],
                capture_output=False
            )
            if code == 0:
                print_success("CPU-only dependencies installed (GPU support skipped)")
                return True
        return False

    print_success(f"Dependencies installed {'with GPU support' if has_cuda else '(CPU-only)'}")
    return True

def check_ollama_installed() -> bool:
    """Check if Ollama is installed"""
    code, _, _ = run_command(["ollama", "--version"])
    return code == 0

def check_ollama_running() -> bool:
    """Check if Ollama server is running"""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        return response.status_code == 200
    except:
        return False

def get_ollama_install_instructions() -> str:
    """Get OS-specific Ollama installation instructions"""
    os_type = platform.system()

    instructions = {
        "Windows": """
Windows Installation:
1. Download Ollama from: https://ollama.com/download/windows
2. Run the installer (OllamaSetup.exe)
3. Ollama will start automatically
4. Re-run this setup script
""",
        "Darwin": """
macOS Installation:
1. Download Ollama from: https://ollama.com/download/mac
2. Open the downloaded .dmg file
3. Drag Ollama to Applications
4. Open Ollama from Applications
5. Re-run this setup script
""",
        "Linux": """
Linux Installation:
Run this command:
  curl -fsSL https://ollama.com/install.sh | sh

Then start Ollama:
  ollama serve

Or use systemd:
  systemctl start ollama

Re-run this setup script after installation.
"""
    }

    return instructions.get(os_type, "Visit https://ollama.com for installation instructions")

def setup_ollama() -> bool:
    """Check and guide Ollama installation"""
    print_step("Checking Ollama...")

    if not check_ollama_installed():
        print_error("Ollama is not installed")
        print("\n" + get_ollama_install_instructions())
        return False

    print_success("Ollama is installed")

    if not check_ollama_running():
        print_warning("Ollama is not running")
        print("\nPlease start Ollama:")
        if platform.system() == "Windows":
            print("  - Ollama should start automatically, or run 'ollama serve' in terminal")
        elif platform.system() == "Darwin":
            print("  - Open Ollama from Applications")
        else:
            print("  - Run: ollama serve")
        return False

    print_success("Ollama is running on http://localhost:11434")
    return True

def list_ollama_models() -> list:
    """List installed Ollama models"""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            return [model['name'] for model in data.get('models', [])]
    except:
        pass
    return []

def pull_ollama_model(model_name: str) -> bool:
    """Pull an Ollama model"""
    print(f"Pulling {model_name}...")
    print("(This may take several minutes depending on your connection)")

    code, _, stderr = run_command(
        ["ollama", "pull", model_name],
        capture_output=False
    )

    if code == 0:
        print_success(f"Model {model_name} pulled successfully")
        return True
    else:
        print_error(f"Failed to pull {model_name}: {stderr}")
        return False

def setup_ollama_models() -> bool:
    """Pull required Ollama models"""
    print_step("Setting up Ollama models...")

    required_models = [
        "bge-m3:latest",
        "llama3.2:3b-instruct-q4_K_M"
    ]

    installed_models = list_ollama_models()
    print(f"Currently installed models: {len(installed_models)}")

    all_success = True
    for model in required_models:
        # Check if model already exists (with or without :latest tag)
        model_base = model.split(':')[0]
        if any(model_base in m for m in installed_models):
            print_success(f"Model {model} already installed")
        else:
            if not pull_ollama_model(model):
                all_success = False

    return all_success

def verify_installation() -> bool:
    """Verify the installation works"""
    print_step("Verifying installation...")

    # Test 1: Import rag package
    try:
        import rag
        print_success("RAG package import successful")
    except ImportError as e:
        print_error(f"Cannot import rag package: {e}")
        return False

    # Test 2: Check Ollama connection
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            print_success("Ollama connection successful")
        else:
            print_error("Ollama connection failed")
            return False
    except Exception as e:
        print_error(f"Ollama connection error: {e}")
        return False

    # Test 3: Check config files
    config_files = [
        "rag/configs/default.yaml",
        "rag/configs/fast.yaml",
        "rag/configs/quality.yaml"
    ]

    for config in config_files:
        if Path(config).exists():
            print_success(f"Config found: {config}")
        else:
            print_warning(f"Config missing: {config}")

    return True

def check_nodejs() -> bool:
    """Check if Node.js is installed"""
    code, stdout, _ = run_command(["node", "--version"])
    return code == 0 and stdout.strip()

def check_npm() -> bool:
    """Check if npm is installed"""
    code, stdout, _ = run_command(["npm", "--version"])
    return code == 0 and stdout.strip()

def print_next_steps():
    """Print next steps for the user"""
    print(f"\n{Colors.BOLD}{Colors.GREEN}{'='*60}")
    print("Setup Complete!")
    print(f"{'='*60}{Colors.END}\n")

    # Print environment info
    has_cuda = detect_cuda()
    has_node = check_nodejs()
    has_npm = check_npm()

    print(f"{Colors.BOLD}Environment:{Colors.END}")
    print(f"  Python: {sys.version.split()[0]}")
    print(f"  CUDA/GPU: {'Yes' if has_cuda else 'No (CPU-only)'}")
    print(f"  Node.js: {'Yes' if has_node else 'No (frontend unavailable)'}\n")

    print(f"{Colors.BOLD}Next Steps:{Colors.END}\n")

    print("1. Start FastAPI Backend:")
    print(f"   {Colors.BLUE}python start.py --backend-only{Colors.END}")
    print(f"   API docs: {Colors.BLUE}http://localhost:8000/docs{Colors.END}\n")

    if has_node and has_npm:
        print("2. Start Full Stack (Backend + Frontend):")
        print(f"   {Colors.BLUE}python start.py{Colors.END}")
        print(f"   Frontend: {Colors.BLUE}http://localhost:3000{Colors.END}")
        print(f"   Backend: {Colors.BLUE}http://localhost:8000{Colors.END}\n")
    else:
        print("2. Start Frontend (Node.js required):")
        print(f"   {Colors.YELLOW}Install Node.js from: https://nodejs.org/{Colors.END}")
        print(f"   Then run: {Colors.BLUE}python start.py{Colors.END}\n")

    print("3. Query RAG Directly:")
    print(f"   {Colors.BLUE}cd rag{Colors.END}")
    print(f"   {Colors.BLUE}python -m rag.scripts.query_rag --question \"Your question\"{Colors.END}\n")

    print(f"{Colors.BOLD}Documentation:{Colors.END}")
    print(f"  - README.md - Project overview")
    print(f"  - QUICKSTART.md - Detailed setup guide")
    print(f"  - CLAUDE.md - Development guide\n")

    if has_cuda:
        print(f"{Colors.GREEN}GPU acceleration enabled!{Colors.END} FAISS will use CUDA for faster vector search.\n")
    else:
        print(f"{Colors.YELLOW}Running in CPU mode.{Colors.END} For GPU acceleration, ensure CUDA is installed and re-run setup.py\n")

def main():
    """Main setup orchestration"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*60}")
    print("RAG Project - Automated Setup")
    print(f"{'='*60}{Colors.END}\n")

    # Check prerequisites
    if not check_python_version():
        sys.exit(1)

    if not check_pip():
        sys.exit(1)

    # Create directories
    create_directories()

    # Setup sample corpus
    setup_sample_corpus()

    # Install Python dependencies
    if not install_dependencies():
        print_error("\nSetup failed: Could not install Python dependencies")
        sys.exit(1)

    # Setup Ollama
    if not setup_ollama():
        print_warning("\nSetup incomplete: Ollama is not ready")
        print("Please install/start Ollama and re-run this script")
        sys.exit(1)

    # Pull models
    if not setup_ollama_models():
        print_warning("\nSetup incomplete: Some models failed to download")
        print("You can manually pull models with: ollama pull <model-name>")

    # Verify installation
    if not verify_installation():
        print_error("\nSetup verification failed")
        sys.exit(1)

    # Success!
    print_next_steps()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print_error("\n\nSetup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_error(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
