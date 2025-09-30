# Guida di Migrazione al Nuovo Sistema di Configurazione

Questa guida descrive i passaggi necessari per migrare il codice esistente al nuovo sistema di configurazione globale.

## Panoramica delle Modifiche

Il nuovo sistema di configurazione introduce:

1. **Configurazione globale centralizzata** (`global_config.py`)
2. **Mapping esplicito dei template** tra nomi logici e percorsi fisici
3. **Riferimenti standardizzati alle configurazioni**
4. **Validazione automatica** dei riferimenti
5. **Percorsi relativi** per maggiore portabilità

## Passaggi di Migrazione

### 1. Aggiornare le Importazioni

**Prima:**
```python
from rag.core.config import load_config

config = load_config("configs/high_chroma.yaml")
```

**Dopo:**
```python
from rag.global_config import get_global_config
from rag.core.config import load_config

global_config = get_global_config()
config_path = global_config.get_config_path("high")
config = load_config(config_path)
```

### 2. Aggiornare i Riferimenti ai Template

**Prima:**
```python
template_path = os.path.join("templates", "prompt_quality.txt")
with open(template_path, "r") as f:
    template = f.read()
```

**Dopo:**
```python
from rag.global_config import get_global_config

global_config = get_global_config()
template_path = global_config.get_template_path("prompt_quality")
with open(template_path, "r") as f:
    template = f.read()
```

### 3. Aggiornare i Percorsi dei File

**Prima:**
```python
pdf_dir = "data/pdfs"
output_dir = "results"
```

**Dopo:**
```python
from rag.global_config import get_global_config

global_config = get_global_config()
pdf_dir = global_config.pdf_dir
output_dir = global_config.output_dir
```

### 4. Aggiornare le Configurazioni YAML

**Prima:**
```yaml
paths:
  pdf_dir: "data/pdfs"
  templates_dir: "templates"
  prompt_template: "prompt_quality.txt"
```

**Dopo:**
```yaml
paths:
  pdf_dir: "data/pdfs"
  templates_dir: "templates"
  prompt_template: "prompt_quality"  # Nome logico invece del percorso completo
```

### 5. Verificare la Compatibilità

Utilizzare lo script di test per verificare che tutti i riferimenti siano corretti:

```bash
python rag/test_config.py
```

oppure utilizzare lo script batch:

```bash
rag/test_ingest.bat
```

## Esempi di Codice Migrato

### Esempio 1: Caricamento di una Configurazione

```python
from rag.global_config import get_global_config
from rag.core.config import load_config

def init_pipeline(profile="high"):
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    # Carica la configurazione specifica
    config_path = global_config.get_config_path(profile)
    config = load_config(config_path)
    
    return config
```

### Esempio 2: Caricamento di un Template

```python
from rag.global_config import get_global_config

def load_prompt_template(template_name="prompt_quality"):
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    # Ottieni il percorso del template
    template_path = global_config.get_template_path(template_name)
    
    # Carica il template
    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()
    
    return template
```

### Esempio 3: Ingestione di Documenti

```python
from rag.global_config import get_global_config
from rag.ingest.pdf_processor import process_pdf_directory

def ingest_documents():
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    # Processa i documenti
    result = process_pdf_directory(
        pdf_dir=global_config.pdf_dir,
        ocr_enabled=False
    )
    
    return result
```

## Vantaggi della Migrazione

1. **Manutenibilità**: Tutti i percorsi sono definiti in un unico punto
2. **Robustezza**: Validazione automatica dei riferimenti
3. **Flessibilità**: Facile da aggiornare e adattare a nuove esigenze
4. **Portabilità**: Funziona su diverse piattaforme grazie all'uso di percorsi relativi
5. **Diagnostica**: Errori più chiari e facili da risolvere

## Risoluzione dei Problemi Comuni

### Errore: "Template non trovato"

Verifica che:
1. Il template sia presente nella directory `templates`
2. Il nome del template sia mappato in `global_config.py`
3. Il riferimento nel file di configurazione YAML sia corretto

### Errore: "Configurazione non trovata"

Verifica che:
1. Il file di configurazione sia presente nella directory `configs`
2. Il nome della configurazione sia mappato in `global_config.py`
3. Il riferimento nel codice sia corretto

### Errore: "Directory non trovata"

Verifica che:
1. Le directory necessarie esistano
2. I percorsi in `global_config.py` siano corretti
3. Lo script sia eseguito dalla directory corretta



