# RAG System Quickstart

## 🚀 Avvio Rapido

### 1. Avvia Tutto

```bash
python start.py
```

Questo avvia backend + frontend con:
- ✅ Cache degli embeddings (2-5s invece di 90s)
- ✅ Graceful shutdown con Ctrl+C
- ✅ Output multiplexato con colori
- ✅ Kill automatico di tutti i processi

### 2. Accedi alle Applicazioni

Dopo l'avvio, apri il browser:

| Servizio | URL | Descrizione |
|----------|-----|-------------|
| **Chat UI** | http://localhost:3000 | Interfaccia chat principale |
| **Dashboard** | http://localhost:3000/dashboard/analytics | Analytics e metriche |
| **API Docs** | http://localhost:8000/docs | Documentazione Swagger |
| **Health** | http://localhost:8000/health | Status del backend |

### 3. Ferma Tutto

Premi `Ctrl+C` nella finestra dove hai eseguito `python start.py`.

✅ **Tutti i processi vengono killati automaticamente** (no zombie!)

---

## 🔧 Opzioni Avanzate

### Forza Rebuild Embeddings

```bash
# Ignora cache e ricalcola tutto
python start.py --rebuild
```

**Quando usarlo:**
- Dopo aver modificato il corpus
- Dopo aver cambiato modello di embedding
- Se sospetti la cache sia corrotta

### Pulisci Cache

```bash
# Mostra statistiche cache
python clear_cache.py --stats

# Lista cache disponibili
python clear_cache.py --list

# Elimina tutta la cache
python clear_cache.py

# Elimina cache specifica
python clear_cache.py --cache corpus.quality
```

### Avvio Pulito (Clear + Rebuild)

```bash
python start.py --clear-cache --rebuild
```

### Solo Backend o Frontend

```bash
# Solo backend (per debugging)
python start.py --backend-only

# Solo frontend (se backend già in esecuzione)
python start.py --frontend-only
```

---

## 📁 Struttura Cache

Gli embeddings sono salvati in:

```
data/indices/
└── corpus.quality.index/
    ├── metadata.json         # Info cache (checksum, #docs)
    ├── documents.pkl         # Documenti originali
    ├── embeddings.pkl        # Embeddings (più pesante ~100MB)
    ├── tfidf.pkl            # Indice TF-IDF
    └── bm25.pkl             # Indice BM25
```

**Dimensione tipica:** ~145 MB per 712 documenti

---

## ⚡ Performance

| Operazione | Senza Cache | Con Cache | Miglioramento |
|------------|-------------|-----------|---------------|
| Startup backend | 90-120s | 2-5s | **~20x** |
| Embedding 712 docs | 90s | 0s | ∞ |

---

## 🐛 Troubleshooting

### Problema: "Port already in use"

**Causa:** Processi fantasma da precedenti esecuzioni.

**Soluzione:**
```bash
# Termina processi manualmente
taskkill /F /IM python.exe /T
taskkill /F /IM node.exe /T

# Poi riavvia
python start.py
```

### Problema: Backend lento anche con cache

**Verifica:**
```bash
# Controlla se cache esiste
python clear_cache.py --stats
```

**Se mostra "No caches found":**
```bash
# Rigenera cache
python start.py --rebuild
```

### Problema: Errore "Cache validation failed"

**Causa:** Corpus modificato ma cache ancora presente.

**Soluzione:**
```bash
# Pulisci e rebuild
python start.py --clear-cache --rebuild
```

### Problema: Out of memory durante rebuild

**Causa:** Troppi documenti per la RAM disponibile.

**Soluzione:**
1. Riduci dimensione corpus
2. Aumenta RAM
3. Processa in batch (modifica codice)

---

## 📝 Workflow Consigliato

### Sviluppo Quotidiano

```bash
# Mattina - primo avvio
python start.py
# 2-5s → backend ready con cache!

# Durante il giorno
# Lascia i servizi attivi, hot-reload automatico

# Sera - chiusura
Ctrl+C
# Tutti i processi killati automaticamente
```

### Dopo Modifiche al Corpus

```bash
# 1. Pulisci cache vecchia
python clear_cache.py --force

# 2. Avvia con rebuild
python start.py --rebuild
# 90s → nuova cache generata

# 3. Prossimi avvii: veloce!
python start.py
# 2-5s → carica dalla nuova cache
```

### Debug Backend Isolato

```bash
# Terminal 1: solo backend
python start.py --backend-only

# Terminal 2: testa API direttamente
curl http://localhost:8000/health
```

---

## 🔍 Log e Debugging

I log sono visibili direttamente nel terminal dove esegui `python start.py`:

```
[Backend] INFO:     Started server process [12345]
[Backend] INFO:     ✅ Loaded from cache in < 5s (712 documents)
[Frontend] ▲ Next.js 14.2.33
[Frontend] ✓ Ready in 2.1s
```

**Prefissi:**
- `[Backend]` (blu): Log di uvicorn/FastAPI
- `[Frontend]` (magenta): Log di Next.js

---

## 🆘 Comandi di Emergenza

### Kill Tutto Manualmente (Windows)

```powershell
# Trova PID
netstat -ano | findstr ":8000 :3000"

# Kill per PID
taskkill /F /PID <PID>

# Kill per nome processo (nucleare)
taskkill /F /IM python.exe /T
taskkill /F /IM node.exe /T
```

### Verifica Stato Servizi

```bash
# Backend
curl http://localhost:8000/health

# Frontend
curl http://localhost:3000
```

### Reset Completo

```bash
# 1. Kill tutto
taskkill /F /IM python.exe /T
taskkill /F /IM node.exe /T

# 2. Pulisci cache
python clear_cache.py --force

# 3. Riavvia pulito
python start.py --rebuild
```

---

## 📚 File di Riferimento

| Script | Descrizione | Uso |
|--------|-------------|-----|
| `start.py` | Service manager unificato | Avvio/gestione servizi |
| `clear_cache.py` | Cache management | Pulizia embeddings |
| `QUICKSTART.md` | Questa guida | Quick reference |

---

**Versione:** 2.0
**Ultimo aggiornamento:** 2025-10-02
**Miglioramenti:** Cache persistence, unified service manager, auto-cleanup
