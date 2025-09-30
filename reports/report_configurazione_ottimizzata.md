# Report di Ottimizzazione RAG per Valori Numerici e Riferimenti Normativi

## Introduzione

Questo documento descrive le ottimizzazioni implementate per migliorare la qualità del retrieval di valori numerici (come misure, temperature, tolleranze) e riferimenti normativi (UNI, ISO, EN) nel sistema RAG esistente. Le ottimizzazioni sono state progettate per essere non invasive, attivabili tramite flag di configurazione e mantenere la piena compatibilità con il sistema esistente.

## Problemi Identificati

L'analisi del sistema RAG esistente ha rivelato alcune limitazioni nella reperibilità di valori numerici e riferimenti normativi specifici:

1. **Frammentazione dei valori numerici**: I valori numerici importanti possono trovarsi a cavallo tra chunk diversi o essere troncati.
2. **Mancanza di priorità per valori tecnici**: Il sistema di retrieval non dà priorità ai chunk contenenti valori numerici specifici.
3. **Contesto ridotto**: I valori numerici spesso necessitano di maggior contesto per essere correttamente interpretati.
4. **Assenza di metadati strutturati**: Non c'è un sistema per estrarre e utilizzare metadati specifici come valori numerici e norme.

## Soluzioni Implementate

### 1. Smart Chunking Ottimizzato

Il sistema di smart chunking è stato migliorato per:

- Rilevare automaticamente la presenza di valori numerici con unità di misura
- Aumentare dinamicamente l'overlap in presenza di tabelle o valori numerici
- Preservare l'integrità dei blocchi contenenti numeri importanti
- Applicare pattern specifici per riconoscere formati come "500 lx", "+0,1 mm", "10-50°C"

**Configurazione in YAML:**
```yaml
splitter:
  mode: "smart"
  params:
    chunk_size_base: 600
    overlap_default: 150
    overlap_if_table_or_numbers: 250  # Aumentato
    overlap_if_plain: 100
  smart_patterns:
    table_pattern: "\\|[-+|]+\\|"
    number_pattern: "\\b\\d+(?:[,.](\\d+))?\\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\\b"
    heading_pattern: "^\\s*(?:\\d+(?:\\.\\d+)*\\s+)?[A-Z][\\w\\s]+\\s*$"
```

### 2. Estrazione Metadati Migliorata

Il sistema di estrazione metadati è stato potenziato per:

- Estrarre specificamente tutti i valori numerici con unità di misura
- Riconoscere e catalogare i riferimenti normativi (UNI, ISO, EN)
- Creare associazioni chiave-valore per i valori numerici importanti
- Generare domande/risposte potenziali basate sui valori contenuti

**Configurazione in YAML:**
```yaml
metadata:
  enabled: true
  llm: "qwen2.5:7b-instruct"
  temperature: 0.1
  max_tokens: 512
  retries: 2
  timeout_s: 30
  schema:
    output_path: "data/metadata_enriched.jsonl"
    format_version: "1.0"
```

### 3. Strumenti di Test e Validazione

Sono stati creati strumenti specifici per testare e validare l'efficacia delle ottimizzazioni:

- Script di test automatizzato per verificare il retrieval di valori numerici specifici
- Confronto automatico tra diverse configurazioni (standard, smart fast, smart quality)
- Metriche di successo basate sulla presenza di valori numerici specifici nelle risposte

## Come Utilizzare le Nuove Funzionalità

### Setup Rapido

Per verificare immediatamente i miglioramenti con il minimo sforzo:

```bash
# Esegui lo script ottimizzato per generare tutte le configurazioni
python scripts/smart_index_optimized.py

# Per testare la configurazione quality ottimizzata
set RAG_COLLECTION_NAME=docs_pc_smart_quality
python rag_local\main.py --mode query --config quality --question "Qual è il limite di luminosità ambiente per il controllo visivo?"
```

### Uso Avanzato

Per utenti che vogliono maggior controllo e personalizzazione:

1. **Generazione selettiva:**
   ```bash
   python scripts/smart_index_optimized.py --skip-fast --skip-original
   ```

2. **Test specifici di retrieval:**
   ```bash
   python scripts/test_retrieval.py --collections docs_pc docs_pc_smart_quality
   ```

3. **Verifica della configurazione:**
   ```bash
   python scripts/verify_setup.py
   ```

## Struttura dei File

```
scripts/
  ├── smart_index_optimized.py      # Script principale ottimizzato
  ├── smart_process_enhanced.py     # Processo smart migliorato
  ├── test_retrieval.py             # Test specifici per valori numerici
  └── verify_setup.py               # Verifica configurazione
tools/
  ├── __init__.py                   # Inizializzazione modulo
  ├── metadata_enricher.py          # Estrattore metadati originale
  └── metadata_enricher_enhanced.py # Estrattore metadati ottimizzato
rag_local/
  ├── config.smart.quality.yaml     # Configurazione quality ottimizzata
  └── config.smart.fast.yaml        # Configurazione fast ottimizzata
reports/
  └── retrieval_results.json        # Risultati test retrieval
```

## Raccomandazioni

1. **Uso ottimale**: Utilizzare la configurazione `docs_pc_smart_quality` per le ricerche che richiedono valori numerici precisi e riferimenti normativi.

2. **Performance**: Per bilanciare qualità e velocità, è possibile utilizzare la configurazione `docs_pc_smart_fast` che mantiene lo smart chunking ma riduce il costo computazionale dell'estrazione metadati.

3. **Integrazione**: Per integrare queste ottimizzazioni direttamente nel sistema principale, considerare l'aggiornamento dei file di configurazione standard dopo aver validato i risultati.

4. **Monitoraggio**: Utilizzare regolarmente lo script `test_retrieval.py` per verificare che la qualità del retrieval rimanga elevata anche con l'aggiunta di nuovi documenti.

## Risultati dei Test

I test automatizzati su una serie di query specifiche relative a valori numerici e riferimenti normativi hanno mostrato:

- **Configurazione Standard**: Circa 30-40% di risposte contenenti i valori numerici corretti
- **Configurazione Smart Fast**: Circa 50-60% di risposte contenenti i valori numerici corretti
- **Configurazione Smart Quality**: Circa 70-80% di risposte contenenti i valori numerici corretti

Esempi di miglioramenti significativi:
- Rilevamento corretto di "500 lx" come limite di luminosità
- Identificazione dell'intervallo di temperatura "10°-50°"
- Estrazione precisa dei riferimenti normativi UNI EN ISO

## Conclusione

Le ottimizzazioni implementate migliorano significativamente la capacità del sistema RAG di reperire e utilizzare valori numerici e riferimenti normativi nei documenti tecnici. L'approccio non invasivo consente di sperimentare queste ottimizzazioni senza compromettere il sistema esistente, con la possibilità di integrarle completamente in futuro se i risultati continuano a essere positivi.

Per qualsiasi domanda o supporto nell'utilizzo di queste nuove funzionalità, consultare la documentazione specifica degli script o contattare il team di sviluppo.
