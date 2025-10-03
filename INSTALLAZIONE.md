# 📦 Guida Completa all'Installazione

Sistema RAG (Retrieval-Augmented Generation) per documentazione tecnica OVV.

## 📋 Prerequisiti

### Requisiti Software

| Software | Versione | Download | Necessario |
|----------|----------|----------|------------|
| **Python** | 3.11+ | [python.org](https://www.python.org/downloads/) | ✅ Obbligatorio |
| **Ollama** | Latest | [ollama.com](https://ollama.com/download) | ✅ Obbligatorio |
| **Node.js** | 18+ | [nodejs.org](https://nodejs.org/) | ⚠️ Solo per UI |
| **Git** | Latest | [git-scm.com](https://git-scm.com/) | ⚠️ Per clonare repo |

### Requisiti Hardware

| Componente | Minimo | Consigliato |
|------------|--------|-------------|
| **RAM** | 8 GB | 16 GB+ |
| **Disco** | 10 GB liberi | 20 GB+ |
| **CPU** | 4 core | 8 core+ |
| **GPU** | Nessuna (CPU-only) | NVIDIA con CUDA (10x più veloce) |

---

## 🚀 Installazione Rapida (5 minuti)

### Step 1: Clone Repository

```bash
git clone https://github.com/gekyboy/RAG.git
cd RAG
```

### Step 2: Setup Automatico

```bash
python setup.py
```

Lo script di setup esegue automaticamente:

1. ✅ **Verifica Python 3.11+**
2. ✅ **Rileva GPU/CUDA** (installa faiss-gpu se disponibile)
3. ✅ **Crea directory** (data/, logs/, indices/)
4. ✅ **Installa dipendenze Python** (vedi requirements.txt)
5. ✅ **Verifica Ollama** installato e running
6. ✅ **Scarica modelli AI**:
   - `bge-m3:latest` (1.2 GB) - Modello embedding
   - `llama3.2:3b-instruct-q4_K_M` (2 GB) - Modello generazione

**Tempo totale:** ~5-10 minuti (dipende dalla connessione)

### Step 3: Avvia Sistema

```bash
# Prima volta - genera cache embeddings
python start.py --rebuild

# ⏱️ Tempo prima volta: ~90-120 secondi
# 💾 Cache salvata in: data/indices/corpus.quality.index/
```

### Step 4: Accedi alle Interfacce

Apri il browser su:

- **💬 Chat UI**: http://localhost:3000
- **📊 Dashboard Analytics**: http://localhost:3000/dashboard/analytics
- **🔌 API Swagger**: http://localhost:8000/docs
- **❤️ Health Check**: http://localhost:8000/health

### Step 5: Avvii Successivi

```bash
# Usa cache - avvio velocissimo!
python start.py

# ⚡ Tempo con cache: ~3-5 secondi (20x più veloce!)
```

---

## 🛠️ Installazione Manuale (Dettagliata)

### 1. Installazione Python

#### Windows
```powershell
# Scarica da python.org/downloads/
# Assicurati di selezionare "Add Python to PATH"
python --version  # Verifica >= 3.11
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install python3.11 python3.11-venv python3-pip
python3.11 --version
```

#### macOS
```bash
# Con Homebrew
brew install python@3.11
python3.11 --version
```

### 2. Installazione Ollama

#### Windows
1. Scarica installer da: https://ollama.com/download/windows
2. Esegui `OllamaSetup.exe`
3. Ollama si avvia automaticamente in background
4. Verifica: `ollama --version`

#### Linux
```bash
# Installazione con script ufficiale
curl -fsSL https://ollama.com/install.sh | sh

# Avvia servizio
sudo systemctl start ollama
sudo systemctl enable ollama  # Avvio automatico

# Verifica
ollama --version
```

#### macOS
1. Scarica da: https://ollama.com/download/mac
2. Apri il file `.dmg`
3. Trascina Ollama in Applicazioni
4. Apri Ollama dalle Applicazioni
5. Verifica: `ollama --version`

### 3. Clone Repository

```bash
git clone https://github.com/gekyboy/RAG.git
cd RAG
```

### 4. Creazione Virtual Environment

```bash
# Crea venv
python -m venv .venv

# Attiva venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Verifica
which python  # Dovrebbe puntare a .venv/
```

### 5. Installazione Dipendenze Python

#### Con GPU (NVIDIA CUDA)

```bash
# Verifica CUDA disponibile
nvidia-smi

# Installa con supporto GPU
cd rag
pip install -e .[gpu]
```

#### Senza GPU (CPU-only)

```bash
# Installa versione CPU
cd rag
pip install -e .
```

**Dipendenze principali installate:**
- FastAPI + Uvicorn (Backend API)
- Next.js dependencies (Frontend)
- ChromaDB, FAISS, Qdrant (Vector stores)
- PyMuPDF (PDF processing)
- NetworkX (Knowledge graphs)
- Scikit-learn, NumPy, SciPy (ML utilities)

### 6. Scarica Modelli Ollama

```bash
# Modello embedding (1.2 GB)
ollama pull bge-m3:latest

# Modello generazione (2 GB)
ollama pull llama3.2:3b-instruct-q4_K_M

# Verifica modelli installati
ollama list
```

### 7. (Opzionale) Installa Frontend

```bash
cd rag/ui
npm install
cd ../..
```

### 8. Verifica Installazione

```bash
# Test import Python
python -c "import rag; print('✅ RAG package OK')"

# Test Ollama connection
curl http://localhost:11434/api/tags

# Test FAISS GPU (se installato)
python -c "import faiss; print(f'GPU: {faiss.get_num_gpus() > 0}')"
```

---

## 🎮 Comandi di Avvio

### Avvio Completo (Backend + Frontend)

```bash
# Con cache (veloce)
python start.py

# Force rebuild index
python start.py --rebuild

# Pulisci cache prima di avviare
python start.py --clear-cache
```

### Avvio Parziale

```bash
# Solo backend (porta 8000)
python start.py --backend-only

# Solo frontend (porta 3000)
python start.py --frontend-only
```

### Gestione Cache

```bash
# Mostra statistiche cache
python clear_cache.py --stats

# Lista cache disponibili
python clear_cache.py --list

# Elimina cache specifica
python clear_cache.py --cache corpus.quality

# Elimina tutte le cache
python clear_cache.py --force
```

---

## ⚙️ Configurazione

### File di Configurazione

Il sistema utilizza file YAML in `rag/configs/`:

```
rag/configs/
├── default.yaml      # Configurazione bilanciata (consigliata)
├── fast.yaml         # Ottimizzata per velocità
└── quality.yaml      # Ottimizzata per qualità
```

### Modifica Configurazione

Esempio `configs/default.yaml`:

```yaml
ollama:
  host: http://localhost:11434
  embedding_model: bge-m3:latest
  generation_model: llama3.2:3b-instruct-q4_K_M
  timeout: 120

retrieval:
  top_k: 5
  strategy: hybrid  # hybrid, tfidf, bm25, embedding
  weights:
    tfidf: 0.3
    bm25: 0.3
    embedding: 0.4

generation:
  temperature: 0.1
  max_tokens: 500
  stream: true

analytics:
  enabled: true
  db_path: logs/analytics.db
  ragas_evaluation: true
```

### Variabili Ambiente

Crea file `.env` nella root:

```bash
# Ollama
OLLAMA_HOST=http://localhost:11434

# Backend
PORT=8000
CORS_ORIGINS=http://localhost:3000

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/rag.log

# Force rebuild
FORCE_REBUILD_INDEX=0
```

---

## 🧪 Test del Sistema

### 1. Test Backend

```bash
# Health check
curl http://localhost:8000/health

# Query API
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Cosa sono le 5S?", "top_k": 5}'
```

### 2. Test Frontend

Apri browser su http://localhost:3000 e prova a fare una domanda:
- "Spiegami il processo di SpaghettiChart"
- "Quali sono i requisiti per la saldatura?"
- "Come si compila il modulo MR-07?"

### 3. Test Analytics

```bash
# Visualizza conversazioni
python rag/scripts/query_conversations.py

# Genera report
python rag/scripts/generate_report.py
```

---

## 🐛 Risoluzione Problemi

### Problema: "Port already in use"

**Soluzione Windows:**
```powershell
# Trova processo sulla porta 8000
netstat -ano | findstr :8000

# Kill processo per PID
taskkill /F /PID <PID>
```

**Soluzione Linux/macOS:**
```bash
# Trova e kill processo
lsof -ti:8000 | xargs kill -9
```

### Problema: "Ollama not running"

**Soluzione:**
```bash
# Windows: Cerca "Ollama" e avvia
# Linux:
sudo systemctl start ollama
# macOS: Apri Ollama da Applicazioni

# Verifica
curl http://localhost:11434/api/tags
```

### Problema: "ModuleNotFoundError: No module named 'rag'"

**Soluzione:**
```bash
# Assicurati di essere in venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Reinstalla
cd rag
pip install -e .
```

### Problema: "Out of memory"

**Soluzione:**
- Riduci `top_k` in configurazione (es. da 10 a 3)
- Usa modello più piccolo (es. `phi3:mini`)
- Aumenta RAM swap
- Chiudi altre applicazioni

### Problema: Cache corrotta

**Soluzione:**
```bash
# Pulisci e rebuild
python clear_cache.py --force
python start.py --rebuild
```

---

## 📊 Performance

### Tempi di Avvio

| Modalità | Tempo | Note |
|----------|-------|------|
| **Prima volta** | 90-120s | Genera embeddings per 712 documenti |
| **Con cache** | 3-5s | 20x più veloce! |
| **Con rebuild** | 90-120s | Forza ricalcolo embeddings |

### Utilizzo Risorse

| Componente | RAM | CPU | GPU |
|------------|-----|-----|-----|
| **Backend (idle)** | ~500 MB | <5% | 0% |
| **Backend (query)** | ~1 GB | 30-80% | 0-50% |
| **Frontend** | ~200 MB | <5% | 0% |
| **Ollama (idle)** | ~200 MB | <5% | 0% |
| **Ollama (inference)** | ~2 GB | 50-100% | 50-100% |

---

## 🔄 Aggiornamento Sistema

```bash
# Aggiorna repository
git pull origin state-of-the-art-rag

# Aggiorna dipendenze
pip install -e rag --upgrade

# Aggiorna modelli Ollama
ollama pull bge-m3:latest
ollama pull llama3.2:3b-instruct-q4_K_M

# Rebuild cache
python start.py --clear-cache --rebuild
```

---

## 📚 Documentazione Aggiuntiva

- **README.md** - Panoramica progetto
- **QUICKSTART.md** - Guida rapida
- **docs/architecture.md** - Architettura sistema
- **docs/usage.md** - Guida utilizzo avanzato
- **rag/README.md** - Documentazione package Python

---

## 🆘 Supporto

Per problemi o domande:

1. Controlla questa guida
2. Verifica [QUICKSTART.md](QUICKSTART.md)
3. Consulta [docs/](docs/)
4. Apri issue su GitHub: https://github.com/gekyboy/RAG/issues

---

## ✅ Checklist Post-Installazione

- [ ] Python 3.11+ installato
- [ ] Ollama installato e running
- [ ] Modelli scaricati (bge-m3, llama3.2)
- [ ] Virtual environment attivato
- [ ] Dipendenze installate
- [ ] `python start.py --rebuild` completato con successo
- [ ] http://localhost:3000 accessibile
- [ ] http://localhost:8000/health restituisce `{"status": "healthy"}`
- [ ] Query di test funzionante
- [ ] Cache salvata in `data/indices/`

**Se tutti i punti sono ✅, il sistema è pronto! 🎉**

---

**Versione:** 1.0.0  
**Ultimo aggiornamento:** Ottobre 2025  
**Autore:** Sistema RAG OVV

