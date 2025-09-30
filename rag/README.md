# OVV RAG - Sistema di Retrieval-Augmented Generation

Questo package implementa un sistema RAG (Retrieval-Augmented Generation) modulare e ottimizzato per la gestione di documentazione tecnica industriale. Il sistema è progettato per estrarre informazioni da documenti PDF, arricchirle con metadati strutturati, vettorializzarle e fornire risposte accurate a domande specifiche.

## Struttura delle Directory

Il package è organizzato in moduli specializzati, ciascuno responsabile di una fase specifica del flusso di lavoro RAG:

```
rag/
├── core/                  # Componenti fondamentali
├── ingest/                # Ingestione documenti
├── enrichment/            # Arricchimento dati
├── retrieval/             # Recupero documenti
├── generation/            # Generazione risposte
├── vectorstores/          # Implementazioni vector store
└── chat/                  # Interfaccia chat
```

## Moduli Principali

### core/

Componenti fondamentali che supportano l'intero sistema:

- `config.py`: Gestione configurazioni tramite Pydantic con validazione schema
- `embedder.py`: Calcolo embedding con supporto per modelli Ollama (bge-m3, embeddinggemma)
- `logger.py`: Sistema di logging centralizzato
- `plugin.py`: Sistema di plugin per estendere le funzionalità
- `vectorstore.py`: Interfaccia astratta per i database vettoriali

### ingest/

Moduli per l'estrazione e pre-elaborazione dei documenti:

- `pdf_processor.py`: Estrazione testo da PDF con supporto OCR opzionale
- `chunking.py`: Suddivisione del testo in chunk di dimensione fissa
- `semantic_chunking.py`: Chunking intelligente basato su LLM

### enrichment/

Moduli per l'arricchimento dei dati estratti:

- `ner.py`: Named Entity Recognition con approccio ibrido (regex + LLM)
- `metadata.py`: Arricchimento metadati con informazioni strutturali
- `knowledge_graph.py`: Costruzione grafo di conoscenza per relazioni tra documenti con supporto avanzato per diverse strutture di file e tools WO (Workplace Organization)

### retrieval/

Moduli per il recupero dei documenti rilevanti:

- `hybrid_search.py`: Ricerca ibrida che combina embedding e keyword search
- `reranker.py`: Riordinamento dei risultati per rilevanza
- `citation.py`: Generazione citazioni precise ai documenti sorgente

### generation/

Moduli per la generazione e validazione delle risposte:

- `llm.py`: Interfaccia con i modelli LLM tramite Ollama
- `prompt.py`: Gestione template di prompt
- `validator.py`: Validazione delle risposte generate

### vectorstores/

Implementazioni specifiche per diversi database vettoriali:

- `chroma_store.py`: Implementazione per ChromaDB con HNSW ottimizzato
- `faiss_store.py`: Implementazione per FAISS-HNSW con Inner Product
- `qdrant_store.py`: Implementazione per Qdrant con parametri ottimizzati

### chat/

Moduli per l'interfaccia di chat:

- `session.py`: Gestione sessione di chat
- `history.py`: Gestione cronologia conversazione
- `archiver.py`: Archiviazione risposte in formato standardizzato

## Flusso di Lavoro RAG

Il sistema implementa un flusso di lavoro RAG completo:

1. **Ingestione**: Estrazione testo da PDF con chunking intelligente
2. **Arricchimento**: NER, metadati strutturali, grafo conoscenza
3. **Vettorializzazione**: Calcolo embedding con normalizzazione
4. **Indicizzazione**: Popolamento vector store con parametri ottimizzati
5. **Retrieval**: Ricerca ibrida (dense + sparse) con reranking
6. **Generazione**: Prompt ottimizzati con validazione risposte
7. **Archiviazione**: Salvataggio risposte in formato standardizzato

## Configurazioni Supportate

Il sistema supporta diverse configurazioni ottimizzate:

- **HIGH**: ChromaDB con parametri HNSW ottimizzati per alta qualità
- **MEDIUM**: Qdrant con parametri bilanciati tra qualità e performance
- **SMALL**: FAISS-HNSW ottimizzato per velocità

Ogni configurazione può utilizzare diversi modelli di embedding:
- `bge-m3:latest`: Modello di embedding standard (1024 dimensioni)
- `embeddinggemma:latest`: Alternativa con dimensionalità ridotta (768 dimensioni)

## Grafo di Conoscenza

Il sistema utilizza un grafo di conoscenza per rappresentare le relazioni tra i documenti, migliorando la qualità del retrieval:

### Tipi di Documenti
- **PS**: Procedure Sistema - documenti di alto livello
- **IL**: Istruzioni Lavoro - istruzioni operative dettagliate
- **MR**: Moduli Registrazione - documenti per registrare dati
- **WO**: Workplace Organization - strumenti per l'analisi e ottimizzazione dei flussi di lavoro

### Relazioni nel Grafo
- **Gerarchiche**: Struttura PS -> IL -> MR -> WO per documenti dello stesso capitolo
- **Riferimento**: Basate sui riferimenti espliciti tra documenti
- **Semantiche**: Basate sulla similarità del contenuto (opzionale)

### Strumenti WO supportati
Il sistema riconosce e categorizza correttamente i tools WO come:
- SpaghettiChart - Analisi dei percorsi e movimenti
- AnalisiMUDA - Analisi degli sprechi nei processi
- AnalisiMURA - Analisi delle irregolarità nei processi
- Altri strumenti di ottimizzazione del flusso di lavoro

### Estrazione Intelligente di Titoli
Il sistema estrae titoli dai nomi file considerando diversi formati:
- Pattern standard con revisione (es. `IL-08_21_Rev01_Controllo visivo`)
- Pattern con revisione alternativa (es. `WO_SpaghettiChart_R05_ITA`)
- Conversione automatica da CamelCase a forma leggibile

## Estensibilità

Il sistema è progettato per essere estensibile tramite il meccanismo di plugin. È possibile creare plugin personalizzati per:

- Processori PDF
- Strategie di chunking
- Estrattori di entità
- Arricchitori di metadati
- Algoritmi di retrieval
- Reranker
- Generatori di citazioni
- Validatori di risposte

## Utilizzo

Il sistema può essere utilizzato come libreria Python o tramite gli script forniti nella directory `scripts/`:

```python
from rag.core.config import load_config
from rag.core.embedder import Embedder
from rag.vectorstores.chroma_store import ChromaVectorStore
from rag.retrieval.hybrid_search import create_hybrid_searcher
from rag.generation.llm import create_llm_manager
from rag.generation.prompt import create_prompt_manager

# Carica la configurazione
config = load_config("configs/high_chroma.yaml")

# Crea l'embedder
embedder = Embedder(config.embedding, config.ollama)

# Crea il vector store
vector_store = ChromaVectorStore(config.vectorstore)
vector_store.initialize(config.embedding.dimension)

# Crea il searcher
searcher = create_hybrid_searcher(embedder, vector_store)

# Crea il gestore LLM e di prompt
llm_manager = create_llm_manager()
prompt_manager = create_prompt_manager()

# Esegui una query
results = searcher.search("Qual è il limite di luminosità per il controllo visivo?")

# Genera una risposta
prompt = prompt_manager.get_prompt(query="Qual è il limite di luminosità per il controllo visivo?", results=results)
response = llm_manager.generate(prompt)

print(response.text)
```

Per ulteriori dettagli sull'utilizzo del sistema, consultare la documentazione nella directory `docs/`.
