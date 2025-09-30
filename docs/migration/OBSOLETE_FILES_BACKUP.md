# Obsolete Files - Pre-Cleanup Backup

**Data**: 2025-09-30
**Backup Branch**: `backup/pre-cleanup-2025-09-30`
**Commit**: `85b8cd6`

---

## 🔒 Rollback Procedure

Se necessario ripristinare lo stato precedente:

```bash
cd C:\eu\ragprojectovv
git checkout backup/pre-cleanup-2025-09-30
```

---

## 📝 Complete List of Files to be Removed

### Python Scripts (10 files)
```
chat_rag.py                       # 8,922 bytes
chat_rag_enhanced.py              # 13,619 bytes
chat_rag_fast.py                  # 6,994 bytes
run_rag_optimized.py              # Sostituito da pipeline/query_pipeline.py
extract_paths.py                  # 261 bytes - utility temporanea
patch_configs.py                  # Utility temporanea
test_risposte.py                  # Test legacy
```

### Batch Files (15 files)
```
avvia_demo_mode.bat               # 1,270 bytes
avvia_indicizzazione.bat          # 3,073 bytes
avvia_rag_mode.bat                # 3,100 bytes
avvia_rag_qa.bat                  # 1,613 bytes
avvia_vectorize_gemma.bat         # 1,910 bytes
esegui_domande_tutte_config.bat   # 4,572 bytes
example_parallel_usage.bat        # 1,948 bytes
ottimizza_rag.bat                 # 1,182 bytes
ottimizza_rag_avanzato.bat        # 7,654 bytes
ottimizza_rag_completo.bat        # Legacy
ottimizza_rag_llama.bat           # Legacy
run_tests.bat                     # Sostituito da pytest
vettorializza_tutte_config.bat    # Legacy
```

### Markdown Documentation (10 files)
```
archivio_backup.md                # 5,271 bytes
implementation_plan.md            # 11,966 bytes
ISTRUZIONI_OTTIMIZZAZIONE.md      # 4,055 bytes
OTTIMIZZAZIONI_PERFORMANCE.md     # Documentazione obsoleta
README_CONFIGURAZIONI_OTTIMIZZATE.md
README_EMBEDDERGEMMA.md
README_RAG.md
QUICK_REFERENCE_PERFORMANCE.txt
```

### Directories - Legacy RAG Implementations
```
rag_local/                        # Vecchia implementazione completa
├── rag/
├── configs/
├── models/
└── tests/

nuovorag/                         # Tentativo intermedio mai completato

rag/                              # Vecchia implementazione root
                                  # (sarà sostituito da rag_clean/ rinominato)
```

### Directories - Apps/UI (non più usati)
```
apps/
├── server/                       # FastAPI server
└── ui/                           # Next.js UI

packages/                         # TypeScript shared
```

### Directories - Test Obsoleti
```
bench/                            # Vecchio benchmark
bench_opt/                        # Vecchio benchmark ottimizzato
ingest_test/                      # Test temporaneo
retrieval_test/                   # Test temporaneo
schema_test/                      # Test temporaneo
smoke_test/                       # Test temporaneo
run_query/                        # Test temporaneo
```

### Directories - Results Temporanei
```
chat_results/                     # Risultati legacy
reports/                          # Report vecchi
results_llama/                    # Risultati temporanei
results_optimized/                # Risultati temporanei
```

### Directories - Tools e Scripts Legacy
```
tools/                            # Vecchi tool Python
scripts/                          # Vecchi script root (sostituiti da rag/scripts/)
templates/                        # Template non più usati
```

### Directories - IDE/Cache
```
.cursor/                          # Cursor IDE cache
Cursor/                           # Cursor IDE files
.pytest_cache/                    # Cache pytest (regenerabile)
```

### Directories - Virtual Environments
```
venv/                             # Old venv
temp_venv/                        # Temp venv
node_modules/                     # Node packages (no UI)
```

### Generated Files
```
*.log                             # File log vari
document_graph.json               # Output temporaneo (41,442 bytes)
test_generated_config.yaml        # Config temporaneo
enhanced_retrieval.log            # Log temporaneo
optimized_prompt.log              # Log temporaneo
```

---

## 📊 Space Analysis

### Estimated Space Recovery
- **Python files**: ~50 KB
- **Batch files**: ~30 KB
- **Documentation**: ~50 KB
- **Legacy directories**: ~200+ MB
- **Virtual environments**: ~500+ MB
- **Node modules**: ~200+ MB
- **Cache/logs**: ~10 MB

**Total estimated recovery**: ~1 GB

---

## 🔄 Migration Mapping

### Old → New
```
chat_rag*.py                  → rag/scripts/query_rag.py
run_rag_optimized.py          → rag/pipeline/query_pipeline.py
*.bat files                   → python -m rag.scripts.*
rag_local/rag/                → rag/ (from rag_clean/)
tools/                        → rag/scripts/
bench/, bench_opt/            → benchmark/ (consolidato)
tests/ (root)                 → tests/ (consolidato con rag_clean/tests/)
```

---

## ✅ Verification Checklist

Prima di eliminare, verificare:
- [x] Backup branch creato
- [x] Commit backup effettuato
- [x] FILE_INVENTORY.md completo
- [x] OBSOLETE_FILES_BACKUP.md documentato
- [ ] Nessun file critico in lista eliminazione
- [ ] rag_clean/ è completo e testato
- [ ] Nuovo CLAUDE.md pronto

---

## 🚨 Warning

**DO NOT DELETE** these critical files/folders:
- ✅ rag_clean/ (sarà rinominato in rag/)
- ✅ data/ (corpus e indici)
- ✅ docs/ (documentazione)
- ✅ configs/ (configurazioni attuali)
- ✅ benchmark/ (sistema unificato)
- ✅ .git/ (repository)
- ✅ .venv/ (environment attivo)
- ✅ .env (se esiste)
- ✅ CLAUDE.md, README.md (saranno aggiornati)

---

**Nota**: Questo documento serve come safety net. Il backup branch contiene TUTTO lo stato pre-cleanup e può essere ripristinato in qualsiasi momento.
