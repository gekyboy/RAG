#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per verificare che tutti i moduli necessari siano importabili.
"""

import os
import sys
import logging

# Aggiungi la directory corrente al path
sys.path.insert(0, os.path.abspath('.'))

print("Verifico gli import dei moduli necessari...")

try:
    import core
    print("✓ Modulo core importato con successo")
except ImportError:
    try:
        import rag.core
        print("✓ Modulo rag.core importato con successo")
    except ImportError:
        print("✗ Impossibile importare il modulo core o rag.core")

try:
    import ingest
    print("✓ Modulo ingest importato con successo")
except ImportError:
    try:
        import rag.ingest
        print("✓ Modulo rag.ingest importato con successo")
    except ImportError:
        print("✗ Impossibile importare il modulo ingest o rag.ingest")

try:
    import enrichment
    print("✓ Modulo enrichment importato con successo")
except ImportError:
    try:
        import rag.enrichment
        print("✓ Modulo rag.enrichment importato con successo")
    except ImportError:
        print("✗ Impossibile importare il modulo enrichment o rag.enrichment")

try:
    import vectorstores
    print("✓ Modulo vectorstores importato con successo")
except ImportError:
    try:
        import rag.vectorstores
        print("✓ Modulo rag.vectorstores importato con successo")
    except ImportError:
        print("✗ Impossibile importare il modulo vectorstores o rag.vectorstores")

print("\nVerifica dell'albero delle directory:")
for path in ['.', 'core', 'ingest', 'enrichment', 'vectorstores', 'rag', 'scripts']:
    if os.path.exists(path):
        print(f"✓ {path} esiste")
    else:
        print(f"✗ {path} non esiste")

print("\nVerifica degli __init__.py:")
for path in ['core', 'ingest', 'enrichment', 'vectorstores', 'scripts']:
    init_path = os.path.join(path, '__init__.py')
    if os.path.exists(path) and os.path.isfile(init_path):
        print(f"✓ {init_path} esiste")
    else:
        print(f"✗ {init_path} non esiste")

print("\nStruttura directory completa:")
for root, dirs, files in os.walk('.', topdown=True):
    level = root.replace('.', '').count(os.sep)
    indent = ' ' * 4 * level
    print(f"{indent}{os.path.basename(root)}/")
    sub_indent = ' ' * 4 * (level + 1)
    for f in files:
        if f.endswith('.py'):
            print(f"{sub_indent}{f}")

print("\nVerifica completata.")






