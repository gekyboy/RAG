---
title: Changelog
format: markdown
order: desc  # newest first
---

# Changelog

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
