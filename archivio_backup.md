## Modifiche Recenti

### [2025-09-25] - Aggiunta script per indicizzazione automatica di entrambe le configurazioni

**File modificati/creati:**
- `scripts/smart_index_both.py` - Nuovo script per automatizzare la creazione di vettorializzazioni parallele (fast e quality)

**Motivazione:**
Semplificare il processo di creazione e confronto di vettorializzazioni separate con configurazioni diverse. Facilitare i test comparativi tra le configurazioni fast e quality con smart chunking.

**Risultati:**
- Automatizzazione completa del processo di indicizzazione per entrambe le configurazioni
- Gestione di collection_name diverse per evitare sovrapposizioni
- Opzioni di configurabilità (skip-fast, skip-quality, skip-original, no-metadata)
- Documentazione chiara del processo e delle collection generate

**Miglioramenti futuri:**
- Aggiungere supporto per benchmark comparativi tra le diverse collection
- Integrare con sistema di reporting per visualizzare le differenze di performance
- Migliorare la gestione degli errori con retry automatici

### [2025-09-25] - Aggiunta script per Smart Process in sequenza al sistema esistente

**File modificati/creati:**
- `scripts/smart_process.py` - Nuovo script per smart chunking e metadata extraction in modalità non invasiva

**Motivazione:**
Implementare le funzionalità di smart chunking e estrazione metadati senza modificare il codice esistente, creando uno script che lavora in sequenza al sistema standard. Questo permette di sperimentare le nuove funzionalità senza rischiare di compromettere il sistema attuale.

**Risultati:**
- Script che legge un corpus JSONL esistente e applica smart chunking secondo le configurazioni
- Supporto per diversi tipi di contenuto (tabelle, numeri, intestazioni) con overlap dinamico
- Integrazione con metadata_enricher per l'estrazione di metadati strutturati
- Generazione di un nuovo corpus arricchito in formato JSONL

**Miglioramenti futuri:**
- Integrare lo script nel sistema principale quando le funzionalità saranno validate
- Aggiungere supporto per l'indicizzazione diretta del corpus smart
- Implementare test comparativi per misurare il miglioramento della qualità del retrieval

### [2025-09-25] - Implementazione Smart Chunking e Metadata Extraction

**File modificati/creati:**
- `rag_local/config.smart.quality.yaml` - Nuova configurazione estesa basata su quality con smart chunking e metadata abilitati
- `rag_local/config.smart.fast.yaml` - Nuova configurazione estesa basata su fast con solo smart chunking abilitato
- `tools/metadata_enricher.py` - Nuovo tool per l'estrazione di metadati via qwen2.5:7b-instruct
- `scripts/enrich_metadata.py` - Nuovo script per l'arricchimento dei metadati
- `reports/report_configurazione.md` - Documentazione delle modifiche e configurazioni

**Motivazione:**
Migliorare la qualità del retrieval per valori numerici e riferimenti normativi presenti nei PDF PS*/IL* attraverso un chunking più intelligente e l'estrazione di metadati strutturati. L'approccio adottato è non invasivo, attivabile tramite flag e senza modificare il comportamento esistente quando disattivato.

**Risultati:**
- Implementato sistema di smart chunking con pattern specifici per riconoscere tabelle, valori numerici e intestazioni
- Creato sistema di estrazione metadata tramite qwen2.5:7b-instruct per estrarre informazioni strutturate
- Mantenuta completa retrocompatibilità con il sistema esistente
- Documentata configurazione e modalità di utilizzo

**Miglioramenti futuri:**
- Integrare i metadati estratti direttamente nella fase di retrieval per migliorare il ranking
- Aggiungere ulteriori pattern per riconoscere strutture specifiche nei documenti tecnici
- Implementare cache condivisa per i metadati estratti per ridurre le chiamate LLM

### [2025-09-25] - Impostazione profilo QUALITY come predefinito

**File modificati:**
- `apps\ui\app\page.tsx` - Modificato il profilo predefinito da "FAST" a "QUALITY" per migliorare la qualità delle risposte

**Motivazione:**
Necessità di privilegiare la qualità delle risposte rispetto alla velocità nelle sessioni di default.

**Risultati:**
L'interfaccia utente ora si avvia con il profilo QUALITY selezionato, garantendo risposte di maggiore qualità senza necessità di selezione manuale.

**Miglioramenti futuri:**
- Implementare un sistema di salvataggio delle preferenze utente per il profilo
- Aggiungere ulteriori opzioni di configurazione nel pannello impostazioni

### [2025-09-25] - Avvio automatico di Ollama nello script RAG mode

**File modificati:**
- `avvia_rag_mode.bat` - Aggiunto comando per avviare Ollama automaticamente prima di eseguire i controlli

**Motivazione:**
Semplificare il processo di avvio eliminando la necessità di avviare Ollama manualmente prima di eseguire lo script.

**Risultati:**
Lo script ora avvia automaticamente Ollama in una nuova finestra e attende 5 secondi per permettere l'inizializzazione prima di procedere con le verifiche.

**Miglioramenti futuri:**
- Aggiungere controllo più sofisticato per verificare quando Ollama è effettivamente pronto
- Aggiungere supporto per avvio automatico dei modelli se non sono già caricati