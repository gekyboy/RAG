# Rapporto di Configurazione: Smart Chunking e Metadata Extraction

## Panoramica

Questo documento descrive le estensioni implementate per abilitare lo smart chunking e l'estrazione di metadati tramite LLM nella pipeline RAG. Le modifiche sono state progettate per essere:

1. Non invasive: attivabili/disattivabili tramite flag di configurazione
2. Reversibili: senza alterare il comportamento esistente quando disattivate
3. Compatibili: nessuna modifica alle API o all'UX esistente

## Nuovi File

- **rag_local/config.smart.quality.yaml**: Configurazione estesa basata su quality con smart chunking e metadata abilitati
- **rag_local/config.smart.fast.yaml**: Configurazione estesa basata su fast con solo smart chunking abilitato
- **tools/metadata_enricher.py**: Tool per l'estrazione di metadati via qwen2.5:7b-instruct
- **scripts/enrich_metadata.py**: Script di esecuzione per l'arricchimento dei metadati

## Estensioni di Configurazione

Le configurazioni esistenti sono state estese con nuove sezioni:

### 1. Sezione Smart Splitter

```yaml
splitter:
  mode: "smart"  # legacy|smart
  params:
    chunk_size_base: 600  # Dimensione base dei chunk in token
    overlap_default: 150  # Overlap standard (token)
    overlap_if_table_or_numbers: 200  # Overlap aumentato per tabelle o valori numerici
    overlap_if_plain: 100  # Overlap ridotto per testo semplice
  smart_patterns:
    table_pattern: "\\|[-+|]+\\|"  # Regex per rilevare tabelle
    number_pattern: "\\b\\d+(?:[,.](\\d+))?\\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\\b"
    heading_pattern: "^\\s*(?:\\d+(?:\\.\\d+)*\\s+)?[A-Z][\\w\\s]+\\s*$"
```

### 2. Sezione Metadata Extraction

```yaml
metadata:
  enabled: true  # true|false
  llm: "qwen2.5:7b-instruct"
  temperature: 0.1
  max_tokens: 512
  retries: 1
  timeout_s: 30
  schema:
    output_path: "data/metadata_enriched.jsonl"
    format_version: "1.0"
```

## Contratto di Integrazione per Metadata

### Schema dei Metadati

I metadati estratti seguono questo schema JSON:

```json
{
  "chunk_id": "sha1_hash",  // Stesso ID del chunk nel corpus JSONL
  "doc_id": "doc_hash",     // Riferimento al documento originale
  "page": 42,               // Numero di pagina
  "metadata": {
    "title": "Titolo estratto del segmento",
    "keywords": ["parola1", "parola2", "concetto"],
    "norms": ["UNI/ISO 123", "EN 456"],
    "values": [
      {"key": "illuminazione", "value": "500 lx"},
      {"key": "tolleranza", "value": "+0,1 mm"}
    ],
    "qa": [
      {"question": "Quale illuminazione è richiesta?", "answer": "500 lx"},
      {"question": "Qual è la tolleranza ammessa?", "answer": "+0,1 mm"}
    ]
  },
  "extraction_ts": 1736450921,  // Timestamp UNIX di estrazione
  "extraction_status": "success" // "success"|"error"|"partial"
}
```

### Archiviazione

- **Formato**: File JSONL per facilità di append e streaming
- **Posizione**: Configurabile tramite `metadata.schema.output_path`
- **Associazione**: Tramite `chunk_id` identico a quello generato nel corpus
- **Caricamento**: A runtime, senza modificare l'indice vettoriale

## Integrazione con Ollama/qwen2.5

### Prompt Template

```
[INST]
Analizza il seguente testo estratto da documentazione tecnica e genera metadati in JSON.
Estrai SOLO i seguenti elementi se presenti:
1. Un titolo conciso che descrive il contenuto
2. Parole chiave rilevanti (max 5)
3. Riferimenti a norme/standard (es. UNI/ISO, EN)
4. Valori numerici con unità di misura (es. "500 lx", "+0,1 mm")
5. Coppie domanda/risposta che potrebbero essere utili per la ricerca

REGOLE:
- Restituisci SOLO JSON valido
- Usa solo campi presenti nello schema, senza modificarlo
- Se un campo non ha informazioni, usa array vuoto [] o null
- Non inventare informazioni non presenti nel testo
- Estrai TUTTI i valori numerici con unità di misura

TESTO:
{chunk_text}

Genera un JSON secondo questo schema esatto:
{
  "title": "string",
  "keywords": ["string"],
  "norms": ["string"],
  "values": [{"key": "string", "value": "string"}],
  "qa": [{"question": "string", "answer": "string"}]
}
[/INST]
```

### Gestione Errori

- **JSON non valido**: Tentativo di parsing con librerie robuste, retry (1), fallback a valori default
- **LLM non disponibile**: Check iniziale, errore se non disponibile, stato parziale se cade durante l'esecuzione
- **Timeout**: 30s per chunk, salvataggio stato parziale

## Attivazione/Disattivazione

### Via Environment Variables

```bash
# Attiva smart splitter
export RAG_SPLITTER_MODE=smart

# Attiva metadata extraction
export RAG_METADATA_ENABLED=1

# Modello metadata
export RAG_METADATA_LLM=qwen2.5:7b-instruct

# Output path
export RAG_METADATA_OUTPUT=path/personalizzato.jsonl
```

### Via Command Line

```bash
# Modalità completa
python -m scripts.enrich_metadata --config config.smart.quality.yaml

# Override opzioni
python -m scripts.enrich_metadata --config quality --metadata-enabled --mode=smart

# Disattivazione esplicita
python -m scripts.enrich_metadata --config quality --no-metadata
```

### Via Config File

Utilizzare uno dei file di configurazione estesi:

- **rag_local/config.smart.quality.yaml**: Smart chunking + metadata abilitati
- **rag_local/config.smart.fast.yaml**: Solo smart chunking abilitato

## Flusso di Esecuzione

1. Lettura configurazione (file, env vars, CLI args)
2. Verifica disponibilità modello LLM
3. Lettura corpus JSONL esistente
4. Per ogni chunk nel corpus:
   - Estrazione metadati tramite LLM
   - Parsing e validazione JSON
   - Salvataggio in file JSONL separato
5. Report finale

## Considerazioni di Sicurezza e Prestazioni

- **Isolamento**: Processo metadata completamente separato dall'indicizzazione
- **Retrocompatibilità**: Zero cambiamenti ai comportamenti esistenti quando disattivato
- **Prestazioni**: Processamento in batch asincrono
- **Ripresa**: Possibilità di riprendere da interruzioni (skip_existing=True)

## Conclusioni

Queste estensioni forniscono un modo non invasivo per arricchire il corpus con metadati strutturati e migliorare la qualità del chunking, mantenendo la retrocompatibilità con il sistema esistente. Le funzionalità possono essere attivate/disattivate in modo flessibile tramite configurazione, environment variables o arguments della command line.
