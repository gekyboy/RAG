#!/bin/bash
# Script bash per eseguire i test di domande e risposte

echo "===== Test di Domande e Risposte sul Sistema RAG ====="

# Imposta le variabili
CONFIG_DIR="configs"
TESTS_DIR="tests"
RESULTS_DIR="results/qa_tests"

# Crea la directory dei risultati se non esiste
mkdir -p "$RESULTS_DIR"

echo
echo "Seleziona la configurazione da testare:"
echo "1. HIGH ChromaDB (bge-m3)"
echo "2. HIGH ChromaDB (EmbeddingGemma)"
echo "3. MEDIUM Qdrant (bge-m3)"
echo "4. MEDIUM Qdrant (EmbeddingGemma)"
echo "5. SMALL FAISS-HNSW (bge-m3)"
echo "6. SMALL FAISS-HNSW (EmbeddingGemma)"
echo

read -p "Inserisci il numero della configurazione (1-6): " CONFIG_CHOICE

case $CONFIG_CHOICE in
    1)
        CONFIG_FILE="$CONFIG_DIR/high_chroma.yaml"
        CONFIG_NAME="high_chroma"
        ;;
    2)
        CONFIG_FILE="$CONFIG_DIR/high_chroma_gemma.yaml"
        CONFIG_NAME="high_chroma_gemma"
        ;;
    3)
        CONFIG_FILE="$CONFIG_DIR/medium_qdrant.yaml"
        CONFIG_NAME="medium_qdrant"
        ;;
    4)
        CONFIG_FILE="$CONFIG_DIR/medium_qdrant_gemma.yaml"
        CONFIG_NAME="medium_qdrant_gemma"
        ;;
    5)
        CONFIG_FILE="$CONFIG_DIR/small_faiss_hnsw.yaml"
        CONFIG_NAME="small_faiss_hnsw"
        ;;
    6)
        CONFIG_FILE="$CONFIG_DIR/small_faiss_hnsw_gemma.yaml"
        CONFIG_NAME="small_faiss_hnsw_gemma"
        ;;
    *)
        echo "Scelta non valida. Uscita."
        exit 1
        ;;
esac

echo
echo "Seleziona il set di domande:"
echo "1. Suite di test standard (qa_test_suite.json)"
echo "2. Suite di test IL (qa_il_suite.json)"
echo "3. Altro file di test personalizzato"
echo

read -p "Inserisci il numero del set di domande (1-3): " QUESTIONS_CHOICE

case $QUESTIONS_CHOICE in
    1)
        QUESTIONS_FILE="$TESTS_DIR/qa_test_suite.json"
        ;;
    2)
        QUESTIONS_FILE="$TESTS_DIR/qa_il_suite.json"
        ;;
    3)
        read -p "Inserisci il percorso del file di domande: " QUESTIONS_FILE
        ;;
    *)
        echo "Scelta non valida. Uscita."
        exit 1
        ;;
esac

echo
echo "Seleziona la modalità di output:"
echo "1. Standard (solo risultati principali)"
echo "2. Verbose (risultati dettagliati)"
echo

read -p "Inserisci il numero della modalità di output (1-2): " VERBOSE_CHOICE

case $VERBOSE_CHOICE in
    1)
        VERBOSE=""
        ;;
    2)
        VERBOSE="--verbose"
        ;;
    *)
        echo "Scelta non valida. Uscita."
        exit 1
        ;;
esac

echo
echo "Esecuzione dei test con:"
echo "- Configurazione: $CONFIG_FILE"
echo "- Domande: $QUESTIONS_FILE"
echo "- Output: $RESULTS_DIR/$CONFIG_NAME"
echo

# Esegui lo script Python
python scripts/test_qa.py --config "$CONFIG_FILE" --questions "$QUESTIONS_FILE" --output-dir "$RESULTS_DIR/$CONFIG_NAME" $VERBOSE

echo
echo "Test completati. I risultati sono disponibili in $RESULTS_DIR/$CONFIG_NAME"
echo

read -p "Premi Invio per continuare..."
