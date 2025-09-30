# EVAL_CHECKLIST

Questa checklist serve per la valutazione manuale della qualità delle risposte generate dai diversi backend vettoriali.

## Criteri di valutazione

Per ogni risposta, valutare i seguenti aspetti:

### 1. Accuratezza
- [ ] La risposta contiene informazioni corrette
- [ ] Non ci sono affermazioni false o fuorvianti
- [ ] La risposta è pertinente alla domanda

### 2. Completezza
- [ ] La risposta copre tutti gli aspetti richiesti dalla domanda
- [ ] Non mancano informazioni essenziali
- [ ] Il livello di dettaglio è appropriato

### 3. Citazioni
- [ ] Le citazioni sono presenti dove necessario
- [ ] Le citazioni sono nel formato corretto (Titolo, p.X)
- [ ] Le fonti citate sono pertinenti
- [ ] Le citazioni corrispondono effettivamente al contenuto citato

### 4. Copertura documenti
- [ ] La risposta utilizza informazioni da diversi documenti rilevanti
- [ ] Non si basa eccessivamente su un singolo documento
- [ ] I documenti più rilevanti sono stati utilizzati

### 5. Termini richiesti
- [ ] Tutti i termini richiesti sono presenti nella risposta
- [ ] I termini sono utilizzati nel contesto corretto

## Domande testate

### IL-08_21_scope
*"Qual è lo scopo del controllo visivo delle saldature e a quali norme si riferisce la procedura?"*

Termini da includere: UNI EN ISO 9712, UNI EN ISO 17637, UNI EN ISO 5817

#### Chroma
File: `bench/qa_simple/IL-08_21_scope.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

#### FAISS HNSW
File: `bench/qa_faiss/IL-08_21_scope.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

#### Qdrant
File: `bench/qa_qdrant/IL-08_21_scope.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

### IL-08_21_lux
*"Qual è il limite di luminosità ambiente per il controllo visivo e come si misura?"*

Termini da includere: 500 lx, luxometro

#### Chroma
File: `bench/qa_simple/IL-08_21_lux.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

#### FAISS HNSW
File: `bench/qa_faiss/IL-08_21_lux.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

#### Qdrant
File: `bench/qa_qdrant/IL-08_21_lux.md`
- [ ] Accuratezza
- [ ] Completezza
- [ ] Citazioni
- [ ] Copertura documenti
- [ ] Termini richiesti

## Note aggiuntive

Utilizzare questa sezione per annotare osservazioni specifiche sulle risposte generate, come:
- Differenze significative tra i backend
- Problemi ricorrenti
- Suggerimenti per migliorare la qualità delle risposte
