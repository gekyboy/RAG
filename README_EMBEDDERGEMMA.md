# Configurazioni EmbeddingGemma per RAG Multi-Backend

Questo documento descrive le configurazioni ottimizzate per l'utilizzo di EmbeddingGemma come modello di embedding per il sistema RAG, con supporto per tre diversi backend di database vettoriali.

## Modelli Disponibili

Il sistema è stato configurato per utilizzare il modello EmbeddingGemma di Ollama. I modelli disponibili sono:

- `embeddinggemma:latest` - Versione completa (768 dimensioni)
- `embeddinggemma:300m` - Versione completa (alias)
- `embeddinggemma-q8:latest` - Versione quantizzata a 8-bit
- `embeddinggemma-q4:latest` - Versione quantizzata a 4-bit

## Specifiche Tecniche del Modello

```
Model: embeddinggemma:latest
- Architettura: gemma3
- Parametri: 307.58M
- Contesto: 2048 token
- Dimensione embedding: 768
- Quantizzazione: BF16
```

## File di Configurazione

Sono state create tre configurazioni ottimizzate per diversi backend:

1. **ChromaDB (Alta Qualità)**
   - File: `rag_local/config.high_chroma_gemma.yaml`
   - Caratteristiche: Qualità elevata, funzionalità avanzate, BM25+vettoriale
   - Caso d'uso: Quando è richiesta la massima qualità del retrieval

2. **Qdrant (Bilanciato)**
   - File: `rag_local/config.medium_qdrant_gemma.yaml`
   - Caratteristiche: Buone prestazioni, filtri avanzati, ottimo per metadati
   - Caso d'uso: Bilanciamento tra performance e qualità

3. **FAISS-HNSW (Alta Performance)**
   - File: `rag_local/config.small_faiss_hnsw_gemma.yaml`
   - Caratteristiche: Velocità massima, risorse minime, solo ricerca vettoriale
   - Caso d'uso: Quando la velocità è prioritaria o le risorse sono limitate

## Parametri HNSW Ottimizzati

I parametri HNSW sono stati adattati per EmbeddingGemma:

- **M/m**: 16 (ridotto rispetto al default di 32 per bilanciare con la dimensionalità di EmbeddingGemma)
- **efConstruction**: 100 (costruzione indice più rapida)
- **efSearch**: 40-50 (bilanciamento tra velocità e precisione)

## Script di Vettorializzazione

Lo script `tools/full_vectorization_gemma.py` permette di vettorializzare i documenti su tutti i backend supportati:

```bash
python tools/full_vectorization_gemma.py --corpus data/corpus.jsonl --output-dir bench_opt/chroma_gemma --backend chroma --collection nome_collezione
```

Parametri principali:
- `--backend`: chroma, faiss, qdrant
- `--model`: modello di embedding (default: embeddinggemma:latest)
- `--cache`: percorso per cache embedding
- `--hnsw-m`, `--hnsw-ef-construction`, `--hnsw-ef-search`: parametri HNSW

## File Batch per Vettorializzazione

È stato creato il file `avvia_vectorize_gemma.bat` per semplificare la vettorializzazione:

1. Eseguire `avvia_vectorize_gemma.bat`
2. Selezionare il backend desiderato (1-3)
3. Attendere il completamento della vettorializzazione

## Esecuzione RAG con EmbeddingGemma

Per utilizzare le configurazioni EmbeddingGemma:

```bash
python rag_local/main.py --mode query --config rag_local/config.high_chroma_gemma.yaml --question "La tua domanda qui"
```

## Ottimizzazioni Specifiche per Backend

### ChromaDB
- Spazio di distanza coseno
- Deduplica avanzata
- Reranking attivo

### Qdrant
- Indici sui campi di metadati
- Ricerca ibrida
- Filtri avanzati

### FAISS-HNSW
- Solo ricerca vettoriale (BM25 disattivato)
- Reranking disattivato
- Modalità veloce attivata

## Differenze con bge-m3

EmbeddingGemma differisce da bge-m3 principalmente in:
- Dimensione vettore: 768 vs 1024 di bge-m3
- Prefissi semplificati: "query: " e "passage: " anziché quelli più complessi di bge-m3
- Parametri HNSW adattati per la dimensionalità ridotta

## Confronto Prestazioni (Benchmark)

Per confrontare le prestazioni con bge-m3, è possibile eseguire:

```bash
python benchmark/run_all.py --config gemma --vs-type chroma
python benchmark/run_all.py --config bge --vs-type chroma
```

Per visualizzare i risultati:

```bash
python tools/bench_vectorstores.py --compare bge-m3 embeddinggemma
```