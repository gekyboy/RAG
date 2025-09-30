# Report di Esecuzione QA PDF Direct

## Riepilogo Esecuzione

- **Data esecuzione:** 27/09/2025
- **Script utilizzato:** `qa_pdf_direct.py`
- **Configurazione:** `rag_local/config.smart.fast.yaml`
- **Modalità:** Test con embeddings pre-calcolati (Ollama non disponibile)
- **Backend testati:** Chroma, FAISS HNSW (Qdrant saltato)
- **Domande testate:** 10

## Prestazioni dei Backend

| Backend    | Tempo Medio | Documenti/sec | Note |
|------------|-------------|---------------|------|
| Chroma     | 4.2 ms      | 792.7 doc/s   | Più lento ma più stabile |
| FAISS HNSW | 0.1 ms      | 16996.7 doc/s | Molto più veloce, 42x rispetto a Chroma |

## Statistiche di Importazione

- **PDF processati:** 56
- **Pagine utili:** 353/353
- **Chunk generati:** 354
- **Modalità chunking:** Smart chunking (size=1000, overlap=200-300)
  - Overlap aumentato automaticamente a 300 quando rilevati valori numerici

## Limitazioni del Test

1. **Ollama non disponibile:**
   - Non è stato possibile generare embeddings in tempo reale
   - Utilizzati embeddings pre-calcolati da `bench_opt/embeddings_bge_m3.npy`
   - Differenza tra numero di embeddings (956) e documenti (354)
   - Utilizzati solo i primi 354 embeddings

2. **Modalità di test limitata:**
   - Ricerche eseguite con vettori casuali normalizzati
   - Non è stato possibile generare risposte con citazioni
   - Non è stato possibile verificare i termini "must_include"

## Utilizzo Memoria

- **Memoria iniziale:** 642.64 MB
- **Memoria finale:** 1105.82 MB
- **Incremento:** 463.18 MB

## Conclusioni

1. **Funzionalità verificate:**
   - Importazione PDF con smart chunking ✅
   - Creazione indici vettoriali Chroma e FAISS ✅
   - Ricerca vettoriale di base ✅
   - Salvataggio risultati strutturati ✅

2. **Funzionalità non verificate:**
   - Generazione embeddings con Ollama ❌
   - Reranking con CrossEncoder ❌
   - Generazione risposte con citazioni ❌
   - Validazione termini must_include ❌

3. **Prossimi passi:**
   - Avviare server Ollama
   - Eseguire test completo con generazione embeddings in tempo reale
   - Verificare la qualità delle risposte e delle citazioni
   - Confrontare i risultati tra i diversi backend

## Risultati Dettagliati

I risultati dettagliati sono disponibili nelle seguenti directory:
- Chroma: `bench_opt/qa_direct/chroma/`
- FAISS: `bench_opt/qa_direct/faiss_hnsw/`
- Sommario: `bench_opt/qa_direct/summary.json`
