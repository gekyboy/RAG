# Istruzioni per l'Ottimizzazione del Retrieval di Valori Numerici

Questo documento fornisce istruzioni passo-passo per implementare e testare le ottimizzazioni per il retrieval di valori numerici e riferimenti normativi nel sistema RAG.

## PROCEDURA RAPIDA (5 minuti)

Per verificare immediatamente i miglioramenti:

1. **Avvia Ollama**:
   ```
   ollama serve
   ```

2. **Esegui lo script ottimizzato**:
   ```
   python scripts/smart_index_optimized.py
   ```

3. **Testa il retrieval ottimizzato**:
   ```
   set RAG_COLLECTION_NAME=docs_pc_smart_quality
   python rag_local\main.py --mode query --config quality --question "Qual è il limite di luminosità ambiente per il controllo visivo?"
   ```

4. **Confronta con il sistema standard**:
   ```
   set RAG_COLLECTION_NAME=
   python rag_local\main.py --mode query --config quality --question "Qual è il limite di luminosità ambiente per il controllo visivo?"
   ```

## INSTALLAZIONE COMPLETA

### Prerequisiti

1. **Verifica dipendenze Python**:
   ```
   pip install hjson python-dotenv
   ```

2. **Verifica disponibilità modelli Ollama**:
   ```
   ollama list
   ```
   Assicurati che siano presenti:
   - embeddinggemma:latest (o alternativa)
   - qwen2.5:7b-instruct (per l'estrazione metadata)

### Installazione e Configurazione

1. **Verifica configurazione**:
   ```
   python scripts/verify_setup.py
   ```

2. **Genera e indicizza corpus ottimizzati**:
   ```
   python scripts/smart_index_optimized.py
   ```
   - Usa `--skip-original` per saltare la generazione del corpus standard
   - Usa `--skip-metadata` se non vuoi utilizzare l'estrazione metadata
   - Usa `--skip-test` per saltare il test finale

3. **Esegui test dedicati**:
   ```
   python scripts/test_retrieval.py
   ```

## CASI DI TEST SPECIFICI

Per testare specificamente il miglioramento nel retrieval di valori numerici e riferimenti normativi, utilizza queste query:

1. **Valori di luminosità**:
   ```
   set RAG_COLLECTION_NAME=docs_pc_smart_quality
   python rag_local\main.py --mode query --config quality --question "Qual è il limite di luminosità ambiente per il controllo visivo delle saldature?"
   ```
   *Risultato atteso*: La risposta dovrebbe contenere "500 lx" e menzionare l'uso del "luxometro".

2. **Intervalli di temperatura**:
   ```
   set RAG_COLLECTION_NAME=docs_pc_smart_quality
   python rag_local\main.py --mode query --config quality --question "Nei controlli con liquidi penetranti, quale intervallo di temperatura è ammesso?"
   ```
   *Risultato atteso*: La risposta dovrebbe contenere "10°" e "50°".

3. **Riferimenti normativi**:
   ```
   set RAG_COLLECTION_NAME=docs_pc_smart_quality
   python rag_local\main.py --mode query --config quality --question "Quali norme ISO sono citate per il controllo visivo delle saldature?"
   ```
   *Risultato atteso*: La risposta dovrebbe menzionare "UNI EN ISO 9712", "UNI EN ISO 17637" e "UNI EN ISO 5817".

## RISOLUZIONE PROBLEMI

### Problemi comuni:

1. **Errore "tools.metadata_enricher non trovato"**:
   ```
   python -c "import os; open('tools/__init__.py', 'w').close()" 
   ```

2. **Errore 500 da Ollama**:
   ```
   ollama serve
   ```

3. **Problemi di codifica Unicode**:
   Verificare che il terminale utilizzi UTF-8:
   ```
   chcp 65001
   ```

4. **Timeout durante le query**:
   Aumentare il timeout nel file config.yaml o riavviare Ollama.

## ULTERIORE DOCUMENTAZIONE

Per informazioni più dettagliate, consultare:

- `reports/report_configurazione_ottimizzata.md` - Report completo sulle ottimizzazioni
- `reports/retrieval_results.json` - Risultati dettagliati dei test

## CONTATTI E SUPPORTO

Per ulteriori informazioni o supporto, contattare il team di sviluppo.

---

*Nota: Questi miglioramenti sono complementari al sistema esistente e non lo sostituiscono. Si consiglia di testare entrambe le modalità per verificare quale funzioni meglio per il proprio caso d'uso.*
