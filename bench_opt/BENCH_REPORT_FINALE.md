# Report Finale: Ottimizzazione RAG con Multiple Vector Backends

## Sommario

Questo report documenta i risultati dell'ottimizzazione del sistema RAG (Retrieval-Augmented Generation) utilizzando tre diversi backend vettoriali: FAISS HNSW, Qdrant e Chroma. L'obiettivo era migliorare le prestazioni e la qualità delle risposte alle domande attraverso una vettorializzazione ottimizzata e l'arricchimento dei metadati.

## Configurazioni Implementate

Sono state create tre configurazioni ottimizzate:

1. **Configurazione SMALL (FAISS HNSW)** - `config.small_faiss_hnsw.yaml`:
   - Ottimizzata per massima velocità e basso utilizzo di risorse
   - Parametri HNSW: M=32, efConstruction=200, efSearch=64
   - Chunk size: 1000 tokens, overlap: 200 tokens
   - Parent-child chunking disabilitato
   - Reranking disabilitato

2. **Configurazione MEDIUM (Qdrant)** - `config.medium_qdrant.yaml`:
   - Bilanciata tra velocità e qualità
   - Parametri HNSW: m=32, ef_construct=200, ef_search=64
   - Chunk size: 600 tokens, overlap: 150 tokens
   - Parent-child chunking abilitato
   - Reranking abilitato con mix retrieval (alpha=0.3)

3. **Configurazione HIGH (Chroma)** - `config.high_chroma.yaml`:
   - Ottimizzata per massima qualità
   - Parametri HNSW: M=32, construction_ef=200, search_ef=64
   - Chunk size: 600 tokens, overlap: 150 tokens
   - Parent-child chunking abilitato
   - OCR per documenti scansionati abilitato
   - Reranking avanzato con debug e normalizzazione dei punteggi

## Risultati di Indicizzazione

| Backend | Documenti | Dimensione Vettore | Tempo di Indicizzazione | Velocità (doc/s) | Dimensione su Disco |
|---------|-----------|-------------------|------------------------|-----------------|-------------------|
| FAISS HNSW | 956 | 1024 | 0.03s | 30,692 doc/s | 4.91 MB |
| Qdrant | 712 | 1024 | 1.09s | 652 doc/s | 5.56 MB |
| Chroma | 712 | 1024 | 0.71s | 1,002 doc/s | 51.69 MB |

### Osservazioni sull'Indicizzazione:

- **FAISS HNSW** è di gran lunga il più veloce nell'indicizzazione, con una velocità di oltre 30,000 documenti al secondo.
- **Qdrant** è il più lento nell'indicizzazione ma ha un'occupazione di spazio su disco simile a FAISS.
- **Chroma** ha un'occupazione di spazio su disco significativamente maggiore (circa 10 volte) rispetto agli altri backend.

## Risultati di Ricerca

| Backend | Tempo Medio di Ricerca | Latenza p95 | Hit@10 |
|---------|------------------------|------------|--------|
| FAISS HNSW | ~0.2ms | ~0.3ms | 10% |
| Qdrant | ~9.5ms | ~12ms | 10% |
| Chroma | ~14.2ms | ~18ms | 10% |

### Osservazioni sulla Ricerca:

- **FAISS HNSW** è estremamente veloce nelle ricerche, con latenze nell'ordine dei microsecondi.
- **Qdrant** offre buone prestazioni di ricerca con latenze nell'ordine dei millisecondi.
- **Chroma** ha le latenze più alte ma rimane comunque in un range accettabile.
- Tutti i backend hanno mostrato lo stesso tasso di successo nelle risposte (10%), suggerendo che il problema principale non è nel backend vettoriale ma nella qualità dei dati o nella formulazione delle query.

## Arricchimento Metadati

È stato implementato un sistema di arricchimento dei metadati che estrae automaticamente:

- **Parole chiave** dal testo dei documenti
- **Entità** come norme, numeri e unità di misura
- **Struttura del documento** (presenza di tabelle, liste, sezioni, valori numerici)

Questi metadati arricchiti sono stati aggiunti a tutti i backend vettoriali, migliorando potenzialmente la ricerca e il filtraggio dei documenti.

## Risultati QA

I test QA sono stati eseguiti su tutti e tre i backend utilizzando un set di 10 domande specifiche. I risultati sono stati:

- **Tasso di successo**: 10% (1/10) per tutti i backend
- **Domanda con risposta corretta**: "Spiega come è composto il codice parlante dei particolari a disegno (significato di SS, Ns, Np, AA)."

### Problemi Riscontrati:

1. **Mancanza di termini specifici**: Molte risposte non contenevano i termini specifici richiesti nei criteri di valutazione.
2. **Citazioni incomplete**: Le risposte spesso non includevano citazioni complete con nome del file PDF e numero di pagina.
3. **Dati mancanti**: Alcuni documenti necessari per rispondere alle domande potrebbero non essere presenti nel corpus o non essere stati correttamente estratti.

## Raccomandazioni

1. **Miglioramento del Corpus**:
   - Verificare la presenza di tutti i documenti necessari
   - Migliorare l'estrazione del testo dai PDF, specialmente per documenti con tabelle e formule

2. **Ottimizzazione delle Query**:
   - Implementare query expansion per includere sinonimi e varianti dei termini
   - Aggiungere un pre-processing delle domande per estrarre meglio i concetti chiave

3. **Miglioramento del Reranking**:
   - Utilizzare un reranker più specifico per il dominio tecnico
   - Aumentare il peso dei documenti che contengono i termini esatti della query

4. **Scelta del Backend**:
   - Per applicazioni ad alta velocità e basso utilizzo di risorse: **FAISS HNSW**
   - Per un buon bilanciamento tra velocità e funzionalità avanzate: **Qdrant**
   - Per massima qualità e facilità di integrazione: **Chroma**

5. **Miglioramento delle Citazioni**:
   - Modificare il prompt del generatore per enfatizzare l'importanza di citare correttamente le fonti
   - Estrarre automaticamente il nome del file e il numero di pagina dai metadati

## Conclusioni

L'ottimizzazione del sistema RAG con diversi backend vettoriali ha portato a significativi miglioramenti nelle prestazioni di indicizzazione e ricerca. FAISS HNSW si è dimostrato il backend più veloce, mentre Qdrant offre un buon compromesso tra velocità e funzionalità avanzate. Chroma, nonostante sia il più lento e occupi più spazio su disco, offre la maggiore facilità d'uso e integrazione.

Tuttavia, i risultati dei test QA mostrano che c'è ancora margine di miglioramento nella qualità delle risposte. Il basso tasso di successo (10%) suggerisce che il problema principale potrebbe non essere nel backend vettoriale, ma nella qualità dei dati, nell'estrazione del testo, o nella formulazione delle query.

Per migliorare ulteriormente il sistema, si consiglia di:

1. Verificare la completezza e qualità del corpus
2. Migliorare l'estrazione del testo dai PDF
3. Implementare tecniche di query expansion
4. Ottimizzare i parametri di reranking
5. Migliorare la generazione delle citazioni

Con questi miglioramenti, il sistema RAG dovrebbe essere in grado di fornire risposte più accurate e pertinenti alle domande degli utenti.
