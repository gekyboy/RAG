# Precheck Aggiornato

## Riepilogo
Il pre-check è stato aggiornato con la configurazione richiesta.

## Stato componenti

| Componente | Stato | Note |
|------------|-------|------|
| Sistema Operativo | ✅ OK | Windows 11 Pro (10.0.26100) |
| GPU | ✅ OK | NVIDIA GeForce RTX 3060 Laptop GPU (Driver: 32.0.15.7602) |
| Ollama | ✅ OK | Disponibile e in esecuzione su http://localhost:11434 |
| Modello bge-m3 | ✅ OK | Presente in Ollama (bge-m3:latest, 1.2 GB) |
| Modello llama3.1 | ✅ OK | Presente in Ollama (llama3.1:8b-instruct-q4_K_M, 4.9 GB) |
| Qdrant | ✅ OK | In esecuzione su http://localhost:6333 |
| Configurazione | ✅ OK | Utilizzando config.smart.quality.yaml |

## Configurazione selezionata: `config.smart.quality.yaml`

### Paths
- PDF dir: data/pdfs
- Corpus JSONL: data/corpus.jsonl
- Persist dir: data/chroma_new

### Embedding
- Backend: ollama
- Modello: embeddinggemma:latest (Sostituiremo con bge-m3:latest come richiesto)
- Concorrenza: 4

### Ingest
- Chunk size: 600
- Chunk overlap: 150
- Parent-child: abilitato

### Smart Chunking
- Mode: smart
- Chunk size base: 600
- Overlap default: 150
- Overlap per tabelle/numeri: 200
- Overlap per testo semplice: 100

### Reranker
- Backend: cross-encoder
- Modello: BAAI/bge-reranker-base
- Top K: 10

### Generator
- Backend: ollama
- Modello: llama3.1:8b-instruct-q4_K_M
- Citation style: title_page

## Azioni

1. Procedere con l'ottimizzazione dei backend vettoriali
2. Utilizzare bge-m3:latest per gli embedding come richiesto
3. Configurare i backend con i parametri HNSW ottimizzati
4. Eseguire la vettorializzazione completa dei PDF
5. Implementare il QA con citazioni file/pagina
