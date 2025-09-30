# Configurazione Globale del Sistema RAG

Questo documento descrive il nuovo sistema di configurazione globale implementato per il framework RAG, che permette una gestione centralizzata dei percorsi e dei riferimenti ai template.

## Struttura della Configurazione Globale

Il file `global_config.py` definisce una classe `GlobalConfig` che contiene:

1. **Percorsi base**:
   - `base_dir`: Directory principale del progetto
   - `data_dir`: Directory per i dati
   - `pdf_dir`: Directory per i documenti PDF
   - `templates_dir`: Directory per i template
   - `configs_dir`: Directory per le configurazioni
   - `output_dir`: Directory per i risultati
   - `logs_dir`: Directory per i log

2. **Percorsi specifici**:
   - `corpus_jsonl`: Percorso del file corpus
   - `embeddings_cache`: Directory per la cache degli embedding
   - `indices_dir`: Directory per gli indici dei vector store

3. **Mapping dei template**:
   - Associa nomi logici dei template ai percorsi effettivi dei file
   - Esempio: `"chunk_semantic": "templates/chunk_semantic.txt"`

4. **Mapping delle configurazioni**:
   - Associa nomi logici delle configurazioni ai percorsi effettivi dei file
   - Esempio: `"high": "configs/high_chroma_optimized.yaml"`

## Come Utilizzare la Configurazione Globale

### Importare la Configurazione Globale

```python
from rag.global_config import get_global_config

# Ottieni l'istanza globale della configurazione
config = get_global_config()
```

### Accedere ai Percorsi

```python
# Accedi ai percorsi base
base_dir = config.base_dir
data_dir = config.data_dir
pdf_dir = config.pdf_dir

# Accedi ai percorsi specifici
corpus_path = config.corpus_jsonl
embeddings_cache = config.embeddings_cache
```

### Ottenere i Percorsi dei Template

```python
# Ottieni il percorso di un template specifico
try:
    template_path = config.get_template_path("chunk_semantic")
    print(f"Template path: {template_path}")
except ValueError as e:
    print(f"Errore: {e}")
```

### Ottenere i Percorsi delle Configurazioni

```python
# Ottieni il percorso di una configurazione specifica
try:
    config_path = config.get_config_path("high")
    print(f"Config path: {config_path}")
except ValueError as e:
    print(f"Errore: {e}")
```

### Validare la Configurazione

```python
# Verifica che la configurazione sia valida
if config.validate():
    print("Configurazione valida")
else:
    print("Configurazione non valida")
```

### Aggiornare la Configurazione

```python
from rag.global_config import update_global_config

# Aggiorna la configurazione
update_global_config({
    "pdf_dir": "nuova/directory/pdf",
    "template_mapping": {
        "nuovo_template": "percorso/al/nuovo_template.txt"
    }
})
```

## Integrazione con il Sistema di Configurazione Esistente

Il sistema di configurazione globale è progettato per integrarsi con il sistema di configurazione esistente (`rag.core.config`):

1. Usa `global_config.py` per definire i percorsi base e i mapping
2. Usa `core/config.py` per gestire le configurazioni specifiche delle componenti

Esempio di integrazione:

```python
from rag.global_config import get_global_config
from rag.core.config import load_config

# Ottieni la configurazione globale
global_config = get_global_config()

# Carica una configurazione specifica
config_path = global_config.get_config_path("high")
app_config = load_config(config_path)

# Usa entrambe le configurazioni
pdf_dir = global_config.pdf_dir
embedding_model = app_config.embedding.model
```

## Test della Configurazione

È disponibile uno script di test (`test_config.py`) che verifica:

1. La validità della configurazione globale
2. L'esistenza di tutti i template referenziati
3. L'esistenza di tutte le configurazioni referenziate
4. La coerenza tra i riferimenti nelle configurazioni e i template effettivi
5. Il funzionamento del sistema di ingestione con un sottoinsieme di dati

Per eseguire il test:

```bash
python rag/test_config.py
```

Oppure utilizzare lo script batch:

```bash
rag/test_ingest.bat
```

## Vantaggi del Nuovo Sistema

1. **Centralizzazione**: Tutti i percorsi sono definiti in un unico punto
2. **Coerenza**: I riferimenti ai template sono espliciti e verificabili
3. **Flessibilità**: Facile da aggiornare e adattare a nuove esigenze
4. **Robustezza**: Validazione automatica dei riferimenti
5. **Portabilità**: Funziona su diverse piattaforme grazie all'uso di percorsi relativi



