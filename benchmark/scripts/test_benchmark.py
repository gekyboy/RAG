#!/usr/bin/env python3
"""
Script di test per verificare il funzionamento del sistema di benchmark
"""

import os
import sys
from pathlib import Path

def test_imports():
    """Test degli import necessari"""
    print("🔍 Test import delle dipendenze...")

    try:
        # Test import benchmark_runner
        sys.path.append(str(Path(__file__).parent.parent.parent / "rag_local"))
        from rag.config import load_config
        from rag.pipeline import RAGPipeline
        print("✅ Import RAG pipeline: OK")
    except Exception as e:
        print(f"❌ Import RAG pipeline: {e}")
        return False

    try:
        import json
        import yaml
        print("✅ Import standard library: OK")
    except Exception as e:
        print(f"❌ Import standard library: {e}")
        return False

    return True

def test_file_structure():
    """Test della struttura dei file"""
    print("\n🔍 Test struttura file...")

    benchmark_dir = Path(__file__).parent.parent

    required_files = [
        "configs/benchmark_configs.yaml",
        "test_data/test_questions.json",
        "scripts/benchmark_runner.py",
        "scripts/analyze_results.py",
        "README.md"
    ]

    for file_path in required_files:
        full_path = benchmark_dir / file_path
        if full_path.exists():
            print(f"✅ {file_path}: OK")
        else:
            print(f"❌ {file_path}: MANCANTE")
            return False

    return True

def test_config_loading():
    """Test caricamento configurazioni"""
    print("\n🔍 Test caricamento configurazioni...")

    try:
        import yaml
        config_path = Path(__file__).parent.parent / "configs" / "benchmark_configs.yaml"
        with open(config_path) as f:
            configs = yaml.safe_load(f)

        print(f"✅ Configurazioni caricate: {len(configs['benchmark_configs'])} configs")
        for config_name in configs['benchmark_configs'].keys():
            print(f"  - {config_name}")
        return True
    except Exception as e:
        print(f"❌ Errore caricamento configurazioni: {e}")
        return False

def test_questions_loading():
    """Test caricamento domande di test"""
    print("\n🔍 Test caricamento domande...")

    try:
        import json
        questions_path = Path(__file__).parent.parent / "test_data" / "test_questions.json"
        with open(questions_path) as f:
            data = json.load(f)

        questions = data['questions']
        print(f"✅ Domande caricate: {len(questions)}")

        difficulties = {}
        for q in questions:
            diff = q.get('difficulty', 'unknown')
            difficulties[diff] = difficulties.get(diff, 0) + 1

        print("  Distribuzione difficoltà:")
        for diff, count in difficulties.items():
            print(f"  - {diff}: {count} domande")

        return True
    except Exception as e:
        print(f"❌ Errore caricamento domande: {e}")
        return False

def test_rag_config_access():
    """Test accesso alle configurazioni RAG"""
    print("\n🔍 Test accesso configurazioni RAG...")

    rag_dir = Path(__file__).parent.parent.parent / "rag_local"
    config_files = ["config.fast.yaml", "config.quality.yaml"]

    for config_file in config_files:
        config_path = rag_dir / config_file
        if config_path.exists():
            print(f"✅ {config_file}: OK")
            try:
                sys.path.append(str(rag_dir))
                from rag.config import load_config
                cfg = load_config(str(config_path))
                print(f"  - Modello embedding: {cfg.embedding.get('model_name', 'N/A')}")
                print(f"  - Modello LLM: {cfg.generator.get('model', 'N/A')}")
                print(f"  - Backend reranker: {cfg.reranker.get('backend', 'N/A')}")
            except Exception as e:
                print(f"  ❌ Errore caricamento: {e}")
        else:
            print(f"❌ {config_file}: MANCANTE")

    return True

def main():
    """Esegue tutti i test"""
    print("🧪 TEST DEL SISTEMA DI BENCHMARK RAG")
    print("="*50)

    tests = [
        test_imports,
        test_file_structure,
        test_config_loading,
        test_questions_loading,
        test_rag_config_access
    ]

    passed = 0
    total = len(tests)

    for test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"❌ Errore esecuzione test {test_func.__name__}: {e}")

    print("\n" + "="*50)
    print(f"📊 RISULTATI TEST: {passed}/{total} passati")

    if passed == total:
        print("✅ TUTTI I TEST SUPERATI!")
        print("\n🚀 Il sistema di benchmark è pronto per l'uso!")
        print("   Esegui: python scripts/benchmark_runner.py")
    else:
        print("❌ Alcuni test sono falliti.")
        print("   Verifica i requisiti e riprova.")

    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
