---
title: Changelog
format: markdown
order: desc  # newest first
---

# Changelog

## 2025-09-27T17:45:00Z

- Summary: Implementazione RAG diretto con EmbeddingGemma e Llama per domande di test
- Files: tools/rag_qa_direct.py, tools/full_vectorization_gemma.py, avvia_rag_qa.bat, tests/qa_il_suite.json
- Components: rag, qa, archiving
- Tags: embeddings, llama, gemma, qa, direct-rag

## 2025-09-27T15:30:00Z

- Summary: Implementazione completa dello script unificato per vettorializzazione multi-backend con parametri HNSW ottimizzati
- Files: tools/full_vectorization_new.py
- Components: rag, vectorization, benchmark
- Tags: vectorization, optimization, hnsw, chroma, faiss, qdrant

## 2025-09-03T19:43:57Z

- Summary: Removed obsolete temp helper/summary files from repo root; verified zero references; ran full test suite with consolidated report
- Files: temp_gen_mistral.py, temp_gen_qwen.py, temp_patch.py, temp_script.py, summary.json, summary_debug.json, CHANGELOG.md, changes/CHANGELOG.ndjson
- Components: housekeeping
- Tags: housekeeping, cleanup, tests

## 2025-09-03T18:31:30Z

- Summary: Repository compliance with test/benchmark/run_query rules; single consolidated reports; moved run_query scripts; README and requirements updates
- Files: scripts/run_all_tests.py, benchmark/suite/gen_reports.py, benchmark/run_all.py, benchmark/run_all.bat, run_query/__init__.py, run_query/run_queries.py, run_query/run_queries_V2.py, run_query/run_queries_light.py, run_queries.py, run_queries_V2.py, run_queries_light.py, README.md, requirements.txt
- Components: bench, server, rag, ui
- Tags: compliance, tests, benchmarks, docs, housekeeping

## 2025-09-03T17:48:20Z

- Summary: Merge 'eulog' into 'prima-del-main'; fix Windows benchmark runner; verified tests and benchmarks, generated consolidated reports
- Files: benchmark/run_all.bat, changes/CHANGELOG.ndjson, CHANGELOG.md
- Components: bench, server, rag, ui
- Tags: merge, tests, benchmarks, docs

## 2025-09-03T17:28:35Z

- Summary: Merge 'riproviamo' into 'prima-del-main'; fix pytest async_client fixture; stabilize E2E smoke spec
- Files: tests/python/conftest.py, apps/ui/e2e/smoke.spec.ts
- Components: server, ui
- Tags: merge, tests, e2e

## 2025-09-03T15:15:00Z

- Summary: Instradati gli output di test/E2E/benchmark nelle cartelle designate; fallback robusto Playwright (prefer node_modules/.bin, poi pnpm/npx); aggiornato benchmark runner (skip indicizzazione se persist esiste) e report (gen_reports); rimossi file benchmark obsoleti; README aggiornato
- Files: scripts/run_all_tests.py, apps/ui/e2e/playwright.config.ts, benchmark/run_all.bat, benchmark/suite/gen_reports.py, benchmark/suite/runner.py, README.md
- Components: ui, rag, bench
- Tags: tests, benchmarks, metrics, docs, housekeeping

## 2025-09-03T13:07:04Z

- Summary: Add unified test runner, Playwright E2E smoke, extended RAG metrics (TTFT, tokens/sec), new benchmark suite + A/B report updates, legacy migration, unified README
- Files: scripts/run_all_tests.py, run_tests.bat, apps/ui/e2e/*, tests/**/*, rag_local/rag/generator.py, rag_local/rag/pipeline.py, benchmark/suite/*, benchmark/scripts/ab_report.py, benchmark/scripts/compare_and_decide.py, benchmark/run_all.bat, README.md
- Components: server, ui, rag, bench
- Tags: tests, benchmarks, metrics, docs, legacy-migration
