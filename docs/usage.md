# Guida all'Utilizzo del Sistema OVV RAG

Questa guida fornisce istruzioni dettagliate su come utilizzare il sistema OVV RAG per l'estrazione, l'elaborazione e l'interrogazione di documenti tecnici.

## Indice

1. [Prerequisiti](#prerequisiti)
2. [Configurazione](#configurazione)
3. [Vettorializzazione dei Documenti](#vettorializzazione-dei-documenti)
4. [Esecuzione di Test di Domande e Risposte](#esecuzione-di-test-di-domande-e-risposte)
5. [Utilizzo dell'Interfaccia Chat](#utilizzo-dellinterfaccia-chat)
6. [Benchmark delle Prestazioni](#benchmark-delle-prestazioni)
7. [Personalizzazione del Sistema](#personalizzazione-del-sistema)

## Prerequisiti

Prima di utilizzare il sistema OVV RAG, assicurati di aver installato tutti i prerequisiti:

- Python 3.9 o superiore
- Ollama (per l'esecuzione locale di modelli LLM e di embedding)
- Dipendenze Python (installabili con `pip install -r requirements.txt`)
- Modelli Ollama necessari:
  - `llama3:8b` (per generazione e validazione)
  - `bge-m3:latest` (per embedding)
  - `embeddinggemma:latest` (alternativa per embedding)
  - `phi3:mini` (opzionale, per configurazioni leggere)

## Configurazione

Il sistema OVV RAG utilizza file di configurazione YAML per definire i parametri di funzionamento. Questi file si trovano nella directory `configs/`.

### File di Configurazione Disponibili

- `high_chroma.yaml`: Configurazione ottimizzata per ChromaDB con `bge-m3`
- `high_chroma_gemma.yaml`: Configurazione ottimizzata per ChromaDB con `embeddinggemma`
- `medium_qdrant.yaml`: Configurazione bilanciata per Qdrant con `bge-m3`
- `medium_qdrant_gemma.yaml`: Configurazione bilanciata per Qdrant con `embeddinggemma`
- `small_faiss_hnsw.yaml`: Configurazione leggera per FAISS-HNSW con `bge-m3`
- `small_faiss_hnsw_gemma.yaml`: Configurazione leggera per FAISS-HNSW con `embeddinggemma`

### Personalizzazione della Configurazione

Puoi personalizzare i file di configurazione esistenti o crearne di nuovi per adattarli alle tue esigenze. I principali parametri configurabili includono:

- **Embedding**: modello, normalizzazione, dimensione batch
- **Ingestione**: processore PDF, strategie di chunking, arricchimento metadati
- **Vector Store**: backend, parametri HNSW, percorsi di persistenza
- **Retrieval**: parametri di ricerca, reranking, citazioni
- **Generazione**: modello LLM, temperatura, validazione risposte
- **Chat**: lunghezza della cronologia, archiviazione

## Vettorializzazione dei Documenti

Per vettorializzare i documenti PDF e popolare il vector store, utilizza lo script `scripts/vectorize.py`:

```bash
python scripts/vectorize.py --config configs/high_chroma.yaml --pdf-dir data/pdfs --output-corpus data/corpus.jsonl
```

### Parametri

- `--config`: Percorso del file di configurazione YAML
- `--pdf-dir`: Directory contenente i documenti PDF da processare
- `--output-corpus`: (Opzionale) File di output per salvare il corpus elaborato
- `--recreate`: (Opzionale) Se specificato, ricrea la collezione nel vector store
- `--log-level`: (Opzionale) Livello di logging (default: INFO)

### Script Batch/Shell

Per semplificare la vettorializzazione, puoi utilizzare gli script batch/shell forniti:

- Windows: `scripts/run_vectorize.bat`
- Linux/macOS: `scripts/run_vectorize.sh`

Questi script offrono un'interfaccia interattiva per selezionare la configurazione e impostare i parametri di vettorializzazione.

## Esecuzione di Test di Domande e Risposte

Per testare il sistema RAG con un set di domande predefinite, utilizza lo script `scripts/test_qa.py`:

```bash
python scripts/test_qa.py --config configs/high_chroma.yaml --questions tests/qa_test_suite.json --output-dir results/qa_tests
```

### Parametri

- `--config`: Percorso del file di configurazione YAML
- `--questions`: File JSON contenente le domande di test
- `--output-dir`: (Opzionale) Directory di output per i risultati
- `--verbose`: (Opzionale) Se specificato, stampa risultati dettagliati
- `--log-level`: (Opzionale) Livello di logging (default: INFO)

### Script Batch/Shell

Per semplificare l'esecuzione dei test, puoi utilizzare gli script batch/shell forniti:

- Windows: `scripts/run_qa_test.bat`
- Linux/macOS: `scripts/run_qa_test.sh`

Questi script offrono un'interfaccia interattiva per selezionare la configurazione, il set di domande e la modalità di output.

### Formato del File di Domande

Il file JSON delle domande deve avere la seguente struttura:

```json
{
  "tests": [
    {
      "id": "ID_DOMANDA",
      "question": "Testo della domanda",
      "must_include": ["termine1", "termine2"],
      "notes": "Note sulla domanda"
    }
  ]
}
```

## Utilizzo dell'Interfaccia Chat

Per interagire con il sistema RAG in modo interattivo, utilizza lo script `examples/chat_session.py`:

```bash
python examples/chat_session.py --config configs/high_chroma.yaml
```

### Parametri

- `--config`: Percorso del file di configurazione YAML
- `--model`: (Opzionale) Modello LLM da utilizzare (default: quello specificato nella configurazione)
- `--show-contexts`: (Opzionale) Se specificato, mostra i contesti recuperati
- `--log-level`: (Opzionale) Livello di logging (default: INFO)

### Script Batch/Shell

Per semplificare l'avvio della chat, puoi utilizzare gli script batch/shell forniti:

- Windows: `run_chat.bat`
- Linux/macOS: `run_chat.sh`

Questi script offrono un'interfaccia interattiva per selezionare la configurazione e il modello LLM.

## Benchmark delle Prestazioni

Per eseguire benchmark delle prestazioni del sistema RAG, utilizza lo script `scripts/benchmark.py`:

```bash
python scripts/benchmark.py --config configs/high_chroma.yaml --pdf-dir data/pdfs --queries tests/qa_test_suite.json --output results/benchmark.json
```

### Parametri

- `--config`: Percorso del file di configurazione YAML
- `--pdf-dir`: Directory contenente i documenti PDF da processare
- `--queries`: File JSON contenente le query di test
- `--output`: (Opzionale) File di output per i risultati
- `--num-files`: (Opzionale) Numero di file da processare (default: 5)
- `--log-level`: (Opzionale) Livello di logging (default: INFO)

### Script Batch/Shell

Per semplificare l'esecuzione dei benchmark, puoi utilizzare gli script batch/shell forniti:

- Windows: `scripts/run_benchmark.bat`
- Linux/macOS: `scripts/run_benchmark.sh`

Questi script offrono un'interfaccia interattiva per selezionare la configurazione e i parametri di benchmark.

## Personalizzazione del Sistema

Il sistema OVV RAG è progettato per essere altamente personalizzabile e estensibile. Puoi personalizzare i seguenti componenti:

### Plugin

Il sistema supporta l'estensione tramite plugin. Puoi creare i tuoi plugin personalizzati per:

- Processori PDF
- Strategie di chunking
- Estrattori di entità (NER)
- Arricchitori di metadati
- Algoritmi di retrieval
- Reranker
- Generatori di citazioni
- Validatori di risposte

Per creare un plugin, estendi la classe base appropriata e registralo utilizzando il `PluginManager`:

```python
from rag.core.plugin import PluginManager, Plugin

class MyCustomPlugin(Plugin):
    def __init__(self, config):
        self.config = config
        # Inizializzazione personalizzata
    
    def process(self, input_data):
        # Logica personalizzata
        return processed_data

# Registra il plugin
PluginManager.register_plugin("my_custom_plugin", MyCustomPlugin)
```

### Template di Prompt

Puoi personalizzare i template di prompt utilizzati dal sistema per comunicare con i modelli LLM. Questi template si trovano nella directory `templates/`.

Per creare un nuovo template, crea un file di testo nella directory `templates/` e utilizza la sintassi di placeholder `{{nome_variabile}}` per inserire variabili dinamiche.

### Configurazioni

Puoi creare nuove configurazioni o modificare quelle esistenti per adattarle alle tue esigenze. Consulta i file di configurazione esistenti nella directory `configs/` come punto di partenza.

---

Per ulteriori dettagli sull'architettura e l'implementazione del sistema OVV RAG, consulta la [documentazione dell'architettura](architecture.md).
