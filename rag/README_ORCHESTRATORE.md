# Orchestratore RAG Ottimizzato

Questo documento descrive l'implementazione dell'orchestratore RAG ottimizzato per la gestione efficiente della memoria.

## Introduzione

L'orchestratore RAG è stato progettato per risolvere i problemi di memoria riscontrati nella versione precedente del sistema. Ispirandosi all'approccio efficiente di `enhanced_metadata.py`, l'orchestratore implementa:

1. **Elaborazione sequenziale**: processa un documento alla volta
2. **Gestione esplicita della memoria**: libera le risorse dopo ogni fase
3. **Approccio a fasi**: suddivide il processo in fasi ben definite
4. **File JSONL temporanei**: utilizza file temporanei per i risultati intermedi
5. **Monitoraggio della memoria**: registra l'utilizzo della memoria durante l'elaborazione

## Struttura dell'Orchestratore

L'orchestratore è composto da:

- `orchestrator.py`: classe principale che gestisce il flusso di lavoro
- `run_rag_optimized.py`: script principale per l'esecuzione del processo
- `run_rag_optimized.bat`: script batch per l'esecuzione facilitata

### Fasi del Processo RAG

Il processo RAG è suddiviso in 5 fasi principali:

1. **Ingestione** (`IngestPhase`): estrazione del testo dai PDF
2. **Chunking** (`ChunkPhase`): suddivisione del testo in chunk
3. **Arricchimento** (`EnrichPhase`): estrazione di entità e metadati
4. **Vettorializzazione** (`VectorizePhase`): calcolo degli embedding
5. **Indicizzazione** (`IndexPhase`): popolamento del vector store

Ogni fase implementa l'interfaccia `RAGPhase` con i metodi:
- `process_document()`: elabora un singolo documento
- `cleanup()`: libera le risorse dopo l'elaborazione

## Gestione della Memoria

L'orchestratore implementa diverse strategie per ottimizzare l'uso della memoria:

1. **Elaborazione documento per documento**: evita di caricare l'intero corpus in memoria
2. **Garbage collection esplicito**: forza la pulizia della memoria dopo ogni documento
3. **Rimozione dati intermedi**: elimina i dati non più necessari (es. testo completo dopo il chunking)
4. **File temporanei**: salva i risultati intermedi su disco anziché in memoria
5. **Monitoraggio**: registra l'utilizzo della memoria per identificare picchi

## Utilizzo dell'Orchestratore

### Da Linea di Comando

```bash
python run_rag_optimized.py --config configs/high.yaml --input-dir "procedure sistema" --phases all
```

Parametri principali:
- `--config`: file di configurazione
- `--input-dir`: directory dei file PDF
- `--output-dir`: directory di output
- `--temp-dir`: directory temporanea
- `--phases`: fasi da eseguire (comma-separated): ingest,chunk,enrich,vectorize,index o 'all'
- `--max-files`: numero massimo di file da elaborare
- `--memory-limit`: limite di memoria in MB (0 = nessun limite)
- `--batch-size`: numero di documenti da elaborare per batch
- `--skip-errors`: continua l'elaborazione anche in caso di errori
- `--verbose`: abilita il logging dettagliato

### Da Script Batch

Eseguire lo script `run_rag_optimized.bat` e seguire le istruzioni a video.

## Differenze con l'Approccio Precedente

| Caratteristica | Approccio Precedente | Orchestratore Ottimizzato |
|----------------|---------------------|--------------------------|
| Gestione memoria | Carica tutti i documenti | Elabora un documento alla volta |
| Flusso di lavoro | Monolitico | Suddiviso in fasi |
| Risultati intermedi | In memoria | Su disco (JSONL) |
| Gestione errori | Interrompe l'elaborazione | Configurabile (skip-errors) |
| Monitoraggio | Limitato | Dettagliato con statistiche |
| Configurabilità | Limitata | Estesa con molti parametri |

## Esempio di Flusso di Lavoro

1. L'orchestratore legge i file PDF dalla directory di input
2. Per ogni file PDF:
   - Estrae il testo (fase di ingestione)
   - Salva il risultato nel file temporaneo `ingest.jsonl`
3. Legge il file `ingest.jsonl` e per ogni documento:
   - Suddivide il testo in chunk (fase di chunking)
   - Salva il risultato nel file temporaneo `chunk.jsonl`
4. Legge il file `chunk.jsonl` e per ogni documento:
   - Estrae le entità e arricchisce i metadati (fase di arricchimento)
   - Salva il risultato nel file temporaneo `enrich.jsonl`
5. Legge il file `enrich.jsonl` e per ogni documento:
   - Calcola gli embedding (fase di vettorializzazione)
   - Salva il risultato nel file temporaneo `vectorize.jsonl`
6. Legge il file `vectorize.jsonl` e per ogni documento:
   - Indicizza i chunk nel vector store (fase di indicizzazione)
   - Salva il risultato nel file `indexed_corpus.jsonl`

## Monitoraggio e Diagnostica

L'orchestratore genera un report dettagliato al termine dell'elaborazione, che include:

- Statistiche per ogni fase (documenti elaborati, falliti, tempo)
- Utilizzo della memoria durante l'elaborazione
- Errori riscontrati
- Configurazione utilizzata

Il report viene salvato in formato JSON nella directory di output.

## Estensibilità

L'orchestratore è progettato per essere facilmente estensibile:

1. Nuove fasi possono essere aggiunte implementando l'interfaccia `RAGPhase`
2. Nuovi vector store possono essere supportati nella fase di indicizzazione
3. Nuovi modelli di embedding possono essere utilizzati nella fase di vettorializzazione
4. Nuove strategie di chunking possono essere implementate nella fase di chunking

## Conclusioni

L'orchestratore RAG ottimizzato rappresenta un significativo miglioramento rispetto all'approccio precedente, garantendo:

1. Minore utilizzo di memoria
2. Maggiore robustezza
3. Migliore modularità
4. Più facile manutenibilità
5. Maggiore configurabilità

Questi miglioramenti consentono di elaborare corpus documentali di grandi dimensioni anche su macchine con risorse limitate.
