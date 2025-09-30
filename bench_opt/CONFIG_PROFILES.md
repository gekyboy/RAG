# Profili di Configurazione RAG Ottimizzati

Questo documento descrive i tre profili di configurazione ottimizzati per diversi backend vettoriali, ciascuno con caratteristiche specifiche per diversi casi d'uso.

## 1. Profilo SMALL (FAISS HNSW)

**File:** `config.small_faiss_hnsw.yaml`

**Caratteristiche:**
- Ottimizzato per **massima velocità** e basso utilizzo di risorse
- Ideale per **deployment in produzione** con requisiti di bassa latenza
- Utilizza FAISS HNSW con parametri ottimizzati: M=32, efConstruction=200, efSearch=64
- Disabilita BM25 e reranking per massimizzare le prestazioni
- Chunk più grandi (1000 token) per ridurre il numero di vettori

**Vantaggi:**
- Latenza di ricerca estremamente bassa (~0.1-0.2ms)
- Minima occupazione di memoria e spazio su disco
- Ideale per applicazioni ad alto throughput

**Limitazioni:**
- Nessun supporto nativo per filtri complessi
- Qualità potenzialmente inferiore senza reranking

## 2. Profilo MEDIUM (Qdrant)

**File:** `config.medium_qdrant.yaml`

**Caratteristiche:**
- Configurazione **bilanciata** tra velocità e qualità
- Utilizza Qdrant con parametri HNSW ottimizzati: m=32, ef_construct=200, ef_search=64
- Abilita indici sui payload per filtri veloci
- Supporta parent-child chunking per migliore qualità
- Reranking abilitato con mix retrieval (alpha=0.3)

**Vantaggi:**
- Supporto nativo per filtri e query complesse
- Buon bilanciamento tra velocità e qualità
- Architettura client-server con possibilità di replica

**Limitazioni:**
- Richiede un server Qdrant in esecuzione
- Performance inferiori a FAISS HNSW

## 3. Profilo HIGH (Chroma)

**File:** `config.high_chroma.yaml`

**Caratteristiche:**
- Ottimizzato per **massima qualità** e funzionalità avanzate
- Utilizza Chroma con parametri HNSW ottimizzati
- Supporta OCR per documenti scansionati
- Reranking avanzato con debug e normalizzazione dei punteggi
- Fusion completa tra dense e BM25 con MMR

**Vantaggi:**
- Facile da usare e configurare
- Integrazione nativa con Python
- Supporto per filtri e ricerca ibrida
- Ideale per sviluppo e prototipazione

**Limitazioni:**
- Performance inferiori
- Maggiore occupazione di spazio su disco

## Confronto Prestazioni

| Metrica            | SMALL (FAISS HNSW) | MEDIUM (Qdrant) | HIGH (Chroma) |
|:-------------------|:------------------:|:---------------:|:-------------:|
| Latenza Dense (ms) | ~0.1-0.2           | ~9-10           | ~14-15        |
| Spazio su Disco    | ~2 MB              | ~2-3 MB         | ~88 MB        |
| Velocità Upsert    | ~42,000 doc/s      | ~700 doc/s      | ~600 doc/s    |
| Qualità Risposte   | Buona              | Molto Buona     | Eccellente    |

## Raccomandazioni d'Uso

- **Produzione ad Alta Velocità:** Utilizzare il profilo SMALL con FAISS HNSW
- **Produzione con Filtri Avanzati:** Utilizzare il profilo MEDIUM con Qdrant
- **Sviluppo e Prototipazione:** Utilizzare il profilo HIGH con Chroma
- **Bilanciamento Ottimale:** Utilizzare il profilo MEDIUM con Qdrant

## Comandi di Esecuzione

Per eseguire il sistema RAG con un profilo specifico:

```bash
# Profilo SMALL (FAISS HNSW)
python rag_local/main.py --config small_faiss_hnsw

# Profilo MEDIUM (Qdrant)
python rag_local/main.py --config medium_qdrant

# Profilo HIGH (Chroma)
python rag_local/main.py --config high_chroma
```

Per indicizzare i PDF con un profilo specifico:

```bash
python tools/full_vectorization.py --config small_faiss_hnsw --backends faiss_hnsw
python tools/full_vectorization.py --config medium_qdrant --backends qdrant
python tools/full_vectorization.py --config high_chroma --backends chroma
```
