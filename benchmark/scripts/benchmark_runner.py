#!/usr/bin/env python3
"""
Sistema di Benchmark per RAG
Valuta velocità e qualità di diverse configurazioni RAG
"""

import os
import sys
import json
import time
import yaml
import argparse
from pathlib import Path
from typing import Dict, List, Any
import numpy as np
from datetime import datetime
import traceback

# Aggiungi il percorso del progetto (prepend to avoid conflicts with any installed 'rag' packages)
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "rag_local"))

from rag.config import load_config
from rag.pipeline import RAGPipeline


class RAGBenchmark:
    """Classe principale per eseguire benchmark delle configurazioni RAG"""

    def __init__(self, configs_path: str, test_data_path: str, results_dir: str):
        self.configs_path = Path(configs_path)
        self.test_data_path = Path(test_data_path)
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        # Simple file logger
        self._log_path = self.results_dir / "runner_log.txt"
        try:
            with open(self._log_path, 'a', encoding='utf-8') as lf:
                lf.write(f"[START] Init benchmark at {datetime.now().isoformat()}\n")
        except Exception:
            pass

        # Carica configurazioni e dati di test
        with open(self.configs_path) as f:
            self.benchmark_configs = yaml.safe_load(f)['benchmark_configs']

        with open(self.test_data_path) as f:
            self.test_data = json.load(f)

    def _log(self, msg: str):
        try:
            with open(self._log_path, 'a', encoding='utf-8') as lf:
                lf.write(msg.rstrip() + "\n")
        except Exception:
            pass

    def run_speed_test(self, config_name: str, num_runs: int = 3) -> Dict[str, Any]:
        """Esegue test di velocità per una configurazione"""
        print(f"\n🚀 Test velocità per configurazione: {config_name}")

        config_info = self.benchmark_configs[config_name]
        config_file = Path(__file__).parent.parent.parent / "rag_local" / config_info['config_file']

        if not config_file.exists():
            print(f"❌ File di configurazione non trovato: {config_file}")
            return {}

        # Carica configurazione
        cfg = load_config(str(config_file))
        # Se si usa un file legacy per baseline, usa un corpus JSONL separato per non riutilizzare corpus post-ottimizzazioni
        if "legacy" in str(config_file).lower():
            try:
                p = Path(cfg.paths.get('corpus_jsonl', 'data/corpus.jsonl'))
                cfg.paths['corpus_jsonl'] = str(p.with_name('corpus.baseline.jsonl'))
            except Exception:
                pass

        # Modifica configurazione se necessario
        if 'reranker_backend' in config_info:
            cfg.reranker['backend'] = config_info['reranker_backend']
        if 'reranker_model' in config_info:
            cfg.reranker['model_name'] = config_info['reranker_model']
        if 'embedding_model' in config_info:
            cfg.embedding['model_name'] = config_info['embedding_model']
        if 'llm_model' in config_info:
            cfg.generator['model'] = config_info['llm_model']

        # Inizializza pipeline
        pipe = RAGPipeline(cfg)

        # Test domande
        questions = [q['question'] for q in self.test_data['questions']]
        times = []
        all_runs = []

        for i, question in enumerate(questions):
            print(f"  Domanda {i+1}/{len(questions)}: {question[:50]}...")

            run_times = []
            for run in range(num_runs):
                start_time = time.time()
                try:
                    result = pipe.answer(question)
                    elapsed = time.time() - start_time
                    run_times.append(elapsed)
                    all_runs.append(elapsed)
                    print(f"    ✅ Run {run+1}: {elapsed:.3f}s")
                except Exception as e:
                    print(f"    ❌ Errore run {run+1}: {e}")
                    run_times.append(float('inf'))

            avg_time = np.mean([t for t in run_times if t != float('inf')])
            times.append(avg_time)

        return {
            'config_name': config_name,
            'avg_response_time': np.mean(times),
            'median_response_time': np.median(times),
            'std_response_time': np.std(times),
            'min_response_time': np.min(times),
            'max_response_time': np.max(times),
            'p95_response_time': float(np.percentile(all_runs, 95)) if all_runs else None,
            'questions_tested': len(questions),
            'failed_runs': sum(1 for t in times if t == float('inf'))
        }

    def run_quality_test(self, config_name: str) -> Dict[str, Any]:
        """Esegue test di qualità per una configurazione"""
        print(f"\n📊 Test qualità per configurazione: {config_name}")

        config_info = self.benchmark_configs[config_name]
        config_file = Path(__file__).parent.parent.parent / "rag_local" / config_info['config_file']

        if not config_file.exists():
            print(f"❌ File di configurazione non trovato: {config_file}")
            return {}

        # Carica configurazione
        cfg = load_config(str(config_file))
        # Se si usa un file legacy per baseline, usa un corpus JSONL separato per non riutilizzare corpus post-ottimizzazioni
        if "legacy" in str(config_file).lower():
            try:
                p = Path(cfg.paths.get('corpus_jsonl', 'data/corpus.jsonl'))
                cfg.paths['corpus_jsonl'] = str(p.with_name('corpus.baseline.jsonl'))
            except Exception:
                pass

        # Modifica configurazione se necessario
        if 'reranker_backend' in config_info:
            cfg.reranker['backend'] = config_info['reranker_backend']
        if 'reranker_model' in config_info:
            cfg.reranker['model_name'] = config_info['reranker_model']
        if 'embedding_model' in config_info:
            cfg.embedding['model_name'] = config_info['embedding_model']
        if 'llm_model' in config_info:
            cfg.generator['model'] = config_info['llm_model']

        # Inizializza pipeline
        pipe = RAGPipeline(cfg)

        results = []
        total_questions = len(self.test_data['questions'])

        for i, question_data in enumerate(self.test_data['questions']):
            question = question_data['question']
            expected_keywords = question_data.get('expected_answer_contains', [])

            print(f"  Domanda {i+1}/{total_questions}: {question[:50]}...")

            try:
                start_time = time.time()
                result = pipe.answer(question)
                response_time = time.time() - start_time

                answer = result.get('answer', '').lower()

                # Metriche aggiuntive
                source_doc = question_data.get('source_document', '')
                # Recall@50 sul retriever (o @K se meno di 50 candidati disponibili)
                try:
                    candidates = pipe.retriever.search(question) or []
                except Exception:
                    candidates = []
                k_used = min(50, len(candidates))
                recall_hit = 0
                if k_used > 0:
                    titles = [((c.get('metadata') or {}).get('title') or '') for c in candidates[:k_used]]
                    recall_hit = 1 if any(t == source_doc for t in titles) else 0

                # nDCG@10 sui contesti rerankati/finali
                contexts = result.get('contexts', []) or []
                rels = []
                for c in contexts[:10]:
                    t = ((c.get('metadata') or {}).get('title') or '')
                    rels.append(1.0 if t == source_doc else 0.0)

                def _dcg(vals):
                    s = 0.0
                    for idx, v in enumerate(vals, start=1):
                        s += (v / np.log2(idx + 1))
                    return s

                dcg = _dcg(rels)
                R = int(sum(rels))
                ideal = _dcg([1.0] * R + [0.0] * max(0, 10 - R))
                ndcg_at_10 = (dcg / ideal) if ideal > 0 else 0.0

                timings = result.get('timings', {})

                # Calcola punteggio qualità basato su keywords
                keyword_score = 0
                found_keywords = []

                for keyword in expected_keywords:
                    if keyword.lower() in answer:
                        keyword_score += 1
                        found_keywords.append(keyword)

                quality_score = keyword_score / len(expected_keywords) if expected_keywords else 0

                results.append({
                    'question_id': question_data['id'],
                    'question': question,
                    'answer': result.get('answer', ''),
                    'response_time': response_time,
                    'quality_score': keyword_score / len(expected_keywords) if expected_keywords else 0,
                    'keywords_found': found_keywords,
                    'total_keywords': len(expected_keywords),
                    'contexts_used': len(result.get('contexts', [])),
                    'ndcg_at_10': float(ndcg_at_10),
                    'recall_at_50': int(recall_hit),
                    'retrieval_k_used': int(k_used),
                    'timings': timings
                })

                print(f"  ✅ Domanda {i+1}/{total_questions}: {response_time:.3f}s - Score: {quality_score:.2f}")
            except Exception as e:
                print(f"    ❌ Errore: {e}")
                # Log detailed traceback for debugging this failure
                try:
                    err_path = self.results_dir / "last_error.txt"
                    with open(err_path, 'a', encoding='utf-8') as ef:
                        ef.write(f"[QUALITY] {config_name} Q{i+1}\n")
                        ef.write(f"Question: {question}\n")
                        ef.write(traceback.format_exc() + "\n")
                except Exception:
                    pass
                results.append({
                    'question_id': question_data['id'],
                    'question': question,
                    'error': str(e),
                    'quality_score': 0,
                    'response_time': float('inf')
                })

        # Calcola metriche aggregate
        valid_results = [r for r in results if 'error' not in r]
        avg_quality = np.mean([r['quality_score'] for r in valid_results]) if valid_results else 0
        valid_times = [r['response_time'] for r in valid_results if r.get('response_time') not in (None, float('inf'))]
        avg_time = np.mean(valid_times) if valid_times else 0
        recall_rate = float(np.mean([r.get('recall_at_50', 0) for r in valid_results])) if valid_results else 0.0
        ndcg_mean = float(np.mean([r.get('ndcg_at_10', 0.0) for r in valid_results])) if valid_results else 0.0
        p95_total = float(np.percentile(valid_times, 95)) if valid_times else None
        rerank_vals = []
        for r in valid_results:
            tm = (r.get('timings') or {}).get('rerank_ms')
            if isinstance(tm, (int, float)):
                rerank_vals.append(float(tm))
        p95_rerank = float(np.percentile(rerank_vals, 95)) if rerank_vals else None

        return {
            'config_name': config_name,
            'avg_quality_score': avg_quality,
            'avg_response_time': avg_time,
            'ndcg_at_10_mean': ndcg_mean,
            'recall_at_50_rate': recall_rate,
            'p95_response_time': p95_total,
            'p95_rerank_ms': p95_rerank,
            'questions_tested': len(valid_results),
            'failed_questions': len(results) - len(valid_results),
            'detailed_results': results
        }

    def run_full_benchmark(self, configs_to_test: List[str] = None, num_speed_runs: int = 3) -> Dict[str, Any]:
        """Esegue benchmark completo per tutte le configurazioni"""
        if configs_to_test is None:
            configs_to_test = list(self.benchmark_configs.keys())

        self._log(f"[RUN] configs={configs_to_test} questions={len(self.test_data['questions'])} speed_runs={num_speed_runs}")
        print(f"🏁 Avvio benchmark completo con {len(configs_to_test)} configurazioni")
        print(f"📝 Dataset di test: {len(self.test_data['questions'])} domande")

        results = {
            'benchmark_info': {
                'timestamp': datetime.now().isoformat(),
                'configs_tested': configs_to_test,
                'num_questions': len(self.test_data['questions']),
                'speed_runs_per_question': num_speed_runs
            },
            'speed_results': {},
            'quality_results': {},
            'comparison': {}
        }

        # Test velocità
        print("\n" + "="*60)
        print("⚡ FASE 1: TEST VELOCITÀ")
        print("="*60)

        for config_name in configs_to_test:
            try:
                speed_result = self.run_speed_test(config_name, num_speed_runs)
                if speed_result:
                    results['speed_results'][config_name] = speed_result
            except Exception as e:
                print(f"❌ Errore test velocità {config_name}: {e}")
                results['speed_results'][config_name] = {'error': str(e)}

        # Test qualità
        print("\n" + "="*60)
        print("🎯 FASE 2: TEST QUALITÀ")
        print("="*60)

        for config_name in configs_to_test:
            try:
                quality_result = self.run_quality_test(config_name)
                if quality_result:
                    results['quality_results'][config_name] = quality_result
            except Exception as e:
                print(f"❌ Errore test qualità {config_name}: {e}")
                results['quality_results'][config_name] = {'error': str(e)}

        # Genera confronto
        results['comparison'] = self._generate_comparison(results)

        return results

    def _generate_comparison(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Genera confronto tra le configurazioni"""
        comparison = {
            'speed_ranking': [],
            'quality_ranking': [],
            'overall_ranking': []
        }

        # Ranking velocità
        speed_configs = []
        for config_name, speed_data in results['speed_results'].items():
            if 'error' not in speed_data:
                speed_configs.append({
                    'config': config_name,
                    'avg_time': speed_data['avg_response_time']
                })

        speed_configs.sort(key=lambda x: x['avg_time'])
        comparison['speed_ranking'] = speed_configs

        # Ranking qualità
        quality_configs = []
        for config_name, quality_data in results['quality_results'].items():
            if 'error' not in quality_data:
                quality_configs.append({
                    'config': config_name,
                    'quality_score': quality_data['avg_quality_score']
                })

        quality_configs.sort(key=lambda x: x['quality_score'], reverse=True)
        comparison['quality_ranking'] = quality_configs

        # Ranking complessivo (bilanciato)
        overall_configs = []
        for config_name in results['speed_results'].keys():
            if config_name in results['quality_results']:
                speed_data = results['speed_results'][config_name]
                quality_data = results['quality_results'][config_name]

                if 'error' not in speed_data and 'error' not in quality_data:
                    # Normalizza punteggi (0-1)
                    speed_score = 1 - (speed_data['avg_response_time'] / max(c['avg_time'] for c in speed_configs))
                    quality_score = quality_data['avg_quality_score']

                    overall_score = (speed_score + quality_score) / 2

                    overall_configs.append({
                        'config': config_name,
                        'overall_score': overall_score,
                        'speed_score': speed_score,
                        'quality_score': quality_score
                    })

        overall_configs.sort(key=lambda x: x['overall_score'], reverse=True)
        comparison['overall_ranking'] = overall_configs

        return comparison

    def save_results(self, results: Dict[str, Any], output_file: str = None):
        """Salva i risultati del benchmark"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"benchmark_results_{timestamp}.json"

        output_path = self.results_dir / output_file

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        try:
            self._log(f"[SAVE] {output_path}")
        except Exception:
            pass

        print(f"\n💾 Risultati salvati in: {output_path}")
        return output_path

    def print_summary(self, results: Dict[str, Any]):
        """Stampa un riassunto dei risultati"""
        print("\n" + "="*80)
        print("📊 RIASSUNTO BENCHMARK RAG")
        print("="*80)

        if results['comparison']['speed_ranking']:
            print("\n🏃‍♂️ CLASSIFICA VELOCITÀ:")
            for i, config in enumerate(results['comparison']['speed_ranking'][:5], 1):
                print(f"{i}. {config['config']}: {config['avg_time']:.3f}s")
        if results['comparison']['quality_ranking']:
            print("\n🎯 CLASSIFICA QUALITÀ:")
            for i, config in enumerate(results['comparison']['quality_ranking'][:5], 1):
                print(f"{i}. {config['config']}: {config['quality_score']:.3f}")
        if results['comparison']['overall_ranking']:
            print("\n🏆 CLASSIFICA COMPLESSIVA (VELOCITÀ + QUALITÀ):")
            for i, config in enumerate(results['comparison']['overall_ranking'][:5], 1):
                print(f"{i}. {config['config']}: overall={config['overall_score']:.3f} | speed={config['speed_score']:.3f} | quality={config['quality_score']:.3f}")
        print("\n" + "="*80)


def main():
    parser = argparse.ArgumentParser(description="Benchmark RAG System")
    parser.add_argument("--configs", nargs="*", help="Configurazioni da testare (default: tutte)")
    parser.add_argument("--speed-runs", type=int, default=3, help="Numero di run per test velocità")
    parser.add_argument("--output", help="File di output per i risultati")
    parser.add_argument("--skip-quality", action="store_true", help="Salta test qualità")
    parser.add_argument("--quick", action="store_true", help="Usa dataset ridotto (quick_test_questions.json) per esecuzione rapida")

    args = parser.parse_args()

    # Percorsi
    benchmark_dir = Path(__file__).parent.parent
    configs_path = benchmark_dir / "configs" / "benchmark_configs.yaml"
    test_data_path = benchmark_dir / "test_data" / ("quick_test_questions.json" if args.quick else "test_questions.json")
    results_dir = benchmark_dir / "results"

    # Inizializza benchmark
    benchmark = RAGBenchmark(configs_path, test_data_path, results_dir)

    # Esegui benchmark
    configs_to_test = args.configs if args.configs else None
    try:
        results = benchmark.run_full_benchmark(configs_to_test, args.speed_runs)
    except Exception as e:
        print(f"❌ Errore benchmark: {e}")
        # Log traceback and produce a minimal results JSON to ensure --output is written
        tb = traceback.format_exc()
        try:
            err_path = results_dir / "last_error.txt"
            with open(err_path, 'a', encoding='utf-8') as ef:
                ef.write(tb + "\n")
        except Exception:
            pass
        results = {
            'benchmark_info': {
                'timestamp': datetime.now().isoformat(),
                'configs_tested': configs_to_test or list(benchmark.benchmark_configs.keys()),
                'num_questions': 0,
                'speed_runs_per_question': args.speed_runs
            },
            'speed_results': {},
            'quality_results': {},
            'comparison': {},
            'error': str(e),
            'traceback': tb
        }

    # Salva risultati
    output_file = benchmark.save_results(results, args.output)

    # Stampa riassunto
    benchmark.print_summary(results)

    print(f"\n✅ Benchmark completato! Risultati dettagliati in: {output_file}")


if __name__ == "__main__":
    main()
