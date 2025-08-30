# 🏁 Sistema di Benchmark RAG

Sistema completo per testare e confrontare diverse configurazioni del tuo sistema RAG, valutando sia **velocità** che **qualità** delle risposte.

## 📁 Struttura

```
benchmark/
├── configs/           # Configurazioni benchmark
│   └── benchmark_configs.yaml
├── test_data/         # Dataset di test
│   └── test_questions.json
├── results/           # Risultati dei test (generati)
├── scripts/           # Script di esecuzione
│   ├── benchmark_runner.py
│   └── analyze_results.py
└── README.md         # Questa guida
```

## 🚀 Utilizzo Rapido

### 1. Esegui Benchmark Completo

```bash
cd benchmark/scripts
python benchmark_runner.py
```

Questo comando:
- ✅ Testa tutte le configurazioni definite
- ✅ Misura velocità di risposta (3 run per domanda)
- ✅ Valuta qualità delle risposte
- ✅ Genera confronto automatico
- ✅ Salva risultati in `../results/`

### 2. Test Selettivo

```bash
# Testa solo alcune configurazioni
python benchmark_runner.py --configs fast_no_rerank quality_full

# Aumenta il numero di run per test velocità
python benchmark_runner.py --speed-runs 5

# Salta test qualità (solo velocità)
python benchmark_runner.py --skip-quality
```

### 3. Analizza Risultati

```bash
# Genera report dettagliato e grafici
python analyze_results.py ../results/benchmark_results_20241201_143022.json

# Specifica directory di output
python analyze_results.py results/benchmark_results.json --output-dir ./my_reports

# Confronta con risultati precedenti
python analyze_results.py results/new_results.json --compare results/old_results.json
```

## ⚙️ Configurazioni Disponibili

| Configurazione | Velocità | Qualità | Reranker | Descrizione |
|---|---|---|---|---|
| `fast_no_rerank` | ⚡ Alta | 📊 Media | ❌ No | Massima velocità, senza reranker |
| `quality_full` | 🐌 Bassa | 🎯 Alta | ✅ Cross-encoder | Massima qualità con BGE reranker |
| `balanced` | ⚖️ Media | 🎯 Alta | ✅ Jina reranker | Buon compromesso velocità/qualità |
| `fast_alternative_embedding` | ⚡ Alta | 📊 Media | ❌ No | Test con embedding alternativo |
| `quality_alternative_llm` | 🐌 Bassa | 🎯 Alta | ✅ Cross-encoder | Test con LLM alternativo |

## 📊 Metriche Valutate

### Velocità
- ⏱️ **Tempo di risposta medio** per domanda
- 📈 **Deviazione standard** del tempo di risposta
- 🏃‍♂️ **Min/Max response time**
- ❌ **Tasso di fallimento** delle richieste

### Qualità
- 🎯 **Punteggio qualità** basato su keywords matching
- 📝 **Copertura keywords** nelle risposte
- 🔍 **Contesti utilizzati** per risposta
- ✅ **Tasso successo** generazione risposte

## 📈 Risultati e Report

Il sistema genera automaticamente:

1. **📄 Report testuale** (`benchmark_report.txt`)
   - Classifiche dettagliate
   - Statistiche complete
   - Raccomandazioni di configurazione

2. **📊 Grafici comparativi** (`benchmark_comparison.png`)
   - Confronto velocità tra configurazioni
   - Confronto qualità tra configurazioni
   - Punteggio complessivo bilanciato

3. **📊 File JSON risultati** (`benchmark_results_YYYYMMDD_HHMMSS.json`)
   - Dati grezzi completi
   - Risultati dettagliati per domanda
   - Configurazioni testate

## 🛠️ Personalizzazione

### Aggiungere Nuove Configurazioni

Modifica `configs/benchmark_configs.yaml`:

```yaml
nuova_config:
  description: "Mia configurazione personalizzata"
  config_file: "config.quality.yaml"
  embedding_model: "mio-modello-embedding"
  reranker_backend: "cross-encoder"
  reranker_model: "mio-reranker"
  llm_model: "mio-llm"
  expected_speed: "medium"
  expected_quality: "high"
```

### Aggiungere Nuove Domande di Test

Modifica `test_data/test_questions.json`:

```json
{
  "id": "q011",
  "question": "La tua nuova domanda di test",
  "category": "categoria",
  "difficulty": "easy|medium|hard",
  "expected_answer_contains": ["parole", "chiave", "attese"],
  "ground_truth": "Risposta di riferimento completa",
  "requires_context": false
}
```

## 🔧 Requisiti

- ✅ Python 3.8+
- ✅ Sistema RAG funzionante in `../rag_local/`
- ✅ Ollama attivo con modelli necessari
- ✅ (Opzionale) matplotlib per grafici

## 🚨 Troubleshooting

### Modelli non disponibili
```
Errore: model not found
```
**Soluzione:** Assicurati che i modelli siano scaricati in Ollama:
```bash
ollama pull llama3.1:8b-instruct-q4_k_m
ollama pull bge-m3
```

### Configurazione non trovata
```
File di configurazione non trovato
```
**Soluzione:** Verifica che i file `config.fast.yaml` e `config.quality.yaml` esistano in `../rag_local/`

### Memoria insufficiente
```
CUDA out of memory
```
**Soluzione:** Riduci concorrenza in configurazione o usa modelli più piccoli

## 📈 Interpretazione Risultati

### Punteggio Complessivo
Il punteggio bilanciato combina velocità e qualità:
- **0.0-0.3**: Configurazione scadente
- **0.3-0.6**: Configurazione accettabile
- **0.6-0.8**: Buona configurazione
- **0.8-1.0**: Eccellente configurazione

### Trade-off Velocità/Qualità
- ⚡ **Configurazioni veloci**: Ideali per chat real-time
- 🎯 **Configurazioni qualità**: Migliori per analisi approfondite
- ⚖️ **Configurazioni bilanciate**: Buon compromesso generale

## 🎯 Prossimi Passi

- [ ] Aggiungere metriche più sofisticate (BLEU, ROUGE)
- [ ] Implementare valutazione umana
- [ ] Aggiungere test di stress con molti utenti
- [ ] Supportare benchmark distribuiti
- [ ] Integrazione con monitoring continuo

---

**💡 Suggerimento:** Esegui benchmark regolarmente per monitorare l'impatto di aggiornamenti del sistema o nuovi modelli!
