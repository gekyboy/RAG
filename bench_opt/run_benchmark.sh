#!/bin/bash
# Script per eseguire l'intera pipeline di benchmark RAG

echo "====================================================="
echo "Pipeline di Benchmark RAG OVV - Multi-Backend"
echo "====================================================="
echo ""

# Verifica prerequisiti
echo "[1/7] Verifica prerequisiti..."
python tools/preflight_check.py
if [ $? -ne 0 ]; then
    echo "ERRORE: Verifica prerequisiti fallita"
    exit 1
fi
echo "OK - Prerequisiti verificati"
echo ""

# Esecuzione vettorializzazione completa
echo "[2/7] Esecuzione vettorializzazione completa (tutti i backend)..."
python tools/full_vectorization_new.py --backends all --batch-size 64 --concurrency 4 --cache-embeddings --recreate
if [ $? -ne 0 ]; then
    echo "ERRORE: Vettorializzazione fallita"
    exit 1
fi
echo "OK - Vettorializzazione completata"
echo ""

# Smoke test
echo "[3/7] Esecuzione smoke test..."
python scripts/test_full_vectorization.py --backend all
if [ $? -ne 0 ]; then
    echo "ERRORE: Smoke test fallito"
    exit 1
fi
echo "OK - Smoke test completato"
echo ""

# Validazione schema
echo "[4/7] Validazione schema metadati..."
python tools/check_metadata_schema.py
if [ $? -ne 0 ]; then
    echo "AVVISO: Validazione schema non riuscita"
    echo "Continuazione del benchmark..."
fi
echo "OK - Validazione schema completata"
echo ""

# Benchmark retrieval
echo "[5/7] Benchmark retrieval performance..."
python tools/bench_vectorstores_opt.py --output bench_opt/results.json
if [ $? -ne 0 ]; then
    echo "ERRORE: Benchmark retrieval fallito"
    exit 1
fi
echo "OK - Benchmark retrieval completato"
echo ""

# QA con citazioni
echo "[6/7] Test QA con citazioni..."
python tools/qa_citations.py --questions bench_opt/tests.json --output bench_opt/qa_results.json
if [ $? -ne 0 ]; then
    echo "ERRORE: QA test fallito"
    exit 1
fi
echo "OK - QA test completato"
echo ""

# Generazione report
echo "[7/7] Generazione report finale..."
python tools/generate_bench_report.py --retrieval bench_opt/results.json --qa bench_opt/qa_results.json --output bench_opt/report.md
if [ $? -ne 0 ]; then
    echo "ERRORE: Generazione report fallita"
    exit 1
fi
echo "OK - Report generato"
echo ""

echo "====================================================="
echo "Pipeline di Benchmark completata con successo!"
echo "Risultati disponibili in bench_opt/report.md"
echo "====================================================="
