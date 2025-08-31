#!/usr/bin/env python3
"""
Script per analizzare e visualizzare i risultati del benchmark RAG
"""

import json
import argparse
from pathlib import Path
from typing import Dict, List, Any
try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None
import numpy as np
from datetime import datetime


class BenchmarkAnalyzer:
    """Classe per analizzare i risultati del benchmark"""

    def __init__(self, results_file: str):
        self.results_file = Path(results_file)
        with open(self.results_file, 'r', encoding='utf-8') as f:
            self.results = json.load(f)

    def generate_report(self, output_dir: str = None):
        """Genera un report completo dei risultati"""
        if output_dir is None:
            output_dir = self.results_file.parent

        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True)

        # Report testuale
        self._generate_text_report(output_dir)

        # Report grafico (se matplotlib disponibile)
        if plt is None:
            print("⚠️  Matplotlib non disponibile, salto generazione grafici")
        else:
            self._generate_plots(output_dir)

        print(f"📊 Report generato in: {output_dir}")

    def _generate_text_report(self, output_dir: Path):
        """Genera report testuale dettagliato"""
        report_file = output_dir / "benchmark_report.txt"

        with open(report_file, 'w', encoding='utf-8') as f:
            f.write("="*80 + "\n")
            f.write("📊 REPORT BENCHMARK RAG\n")
            f.write("="*80 + "\n\n")

            # Info benchmark
            info = self.results['benchmark_info']
            f.write(f"📅 Data esecuzione: {info['timestamp']}\n")
            f.write(f"📝 Domande testate: {info['num_questions']}\n")
            f.write(f"⚙️  Configurazioni testate: {len(info['configs_tested'])}\n")
            f.write(f"🔄 Run velocità per domanda: {info['speed_runs_per_question']}\n\n")

            # Risultati velocità
            if self.results['speed_results']:
                f.write("🏃‍♂️ RISULTATI VELOCITÀ\n")
                f.write("-"*50 + "\n")

                speed_data = []
                for config_name, data in self.results['speed_results'].items():
                    if 'error' not in data:
                        speed_data.append({
                            'config': config_name,
                            'avg_time': data['avg_response_time'],
                            'std_time': data['std_response_time']
                        })

                speed_data.sort(key=lambda x: x['avg_time'])

                for i, config in enumerate(speed_data, 1):
                    f.write(f"{i:2d}. {config['config']:<30} avg={config['avg_time']:.3f}s  std={config['std_time']:.3f}s")

                    # Aggiungi info configurazione
                    if config['config'] in self.results.get('quality_results', {}):
                        quality_data = self.results['quality_results'][config['config']]
                        if 'error' not in quality_data:
                            f.write(f"  quality={quality_data['avg_quality_score']:.3f}")
                    f.write("\n")

                f.write("\n")

            # Risultati qualità
            if self.results['quality_results']:
                f.write("🎯 RISULTATI QUALITÀ\n")
                f.write("-"*50 + "\n")

                quality_data = []
                for config_name, data in self.results['quality_results'].items():
                    if 'error' not in data:
                        quality_data.append({
                            'config': config_name,
                            'quality_score': data['avg_quality_score'],
                            'avg_time': data['avg_response_time']
                        })

                quality_data.sort(key=lambda x: x['quality_score'], reverse=True)

                for i, config in enumerate(quality_data, 1):
                    f.write(f"{i:2d}. {config['config']:<30} quality={config['quality_score']:.3f}  avg_time={config['avg_time']:.3f}s\n")

                f.write("\n")

            # Confronto velocità vs qualità
            if self.results['comparison']['overall_ranking']:
                f.write("🏆 CLASSIFICA COMPLESSIVA\n")
                f.write("-"*50 + "\n")

                for i, config in enumerate(self.results['comparison']['overall_ranking'], 1):
                    f.write(f"{i:2d}. {config['config']:<30} overall={config['overall_score']:.3f}  speed={config['speed_score']:.3f}  quality={config['quality_score']:.3f}\n")

                f.write("\n")

            # Raccomandazioni
            self._generate_recommendations(f)

        print(f"📄 Report testuale salvato: {report_file}")

    def _generate_recommendations(self, f):
        """Genera raccomandazioni basate sui risultati"""
        f.write("💡 RACCOMANDAZIONI\n")
        f.write("-"*50 + "\n")

        if not self.results['comparison']['overall_ranking']:
            f.write("❌ Nessun dato sufficiente per raccomandazioni\n")
            return

        best_overall = self.results['comparison']['overall_ranking'][0]
        best_speed = self.results['comparison']['speed_ranking'][0]
        best_quality = self.results['comparison']['quality_ranking'][0]

        f.write(f"🏆 Migliore configurazione complessiva: {best_overall['config']}\n")
        f.write(f"   Punteggio totale: {best_overall['overall_score']:.3f}\n")
        f.write(f"   Velocità: {best_overall['speed_score']:.3f}\n")
        f.write(f"   Qualità: {best_overall['quality_score']:.3f}\n")
        f.write("\n")

        if best_speed['config'] != best_overall['config']:
            f.write(f"🏃‍♂️ Configurazione più veloce: {best_speed['config']} ")
            f.write(f"({best_speed['avg_time']:.3f}s)")
            f.write("\n")

        if best_quality['config'] != best_overall['config']:
            f.write(f"🎯 Configurazione migliore qualità: {best_quality['config']} ")
            f.write(f"({best_quality['quality_score']:.3f})")
            f.write("\n")

        # Analisi trade-off
        speed_range = max(c['avg_time'] for c in self.results['comparison']['speed_ranking']) - \
                     min(c['avg_time'] for c in self.results['comparison']['speed_ranking'])

        if speed_range > 1.0:  # Se c'è differenza significativa di velocità
            f.write("\n⚖️  TRADE-OFF VELOCITÀ/QUALITÀ:\n")
            f.write("- Le configurazioni con reranker offrono migliore qualità ma sono più lente\n")
            f.write("- Per uso real-time, considera configurazioni senza reranker\n")
            f.write("- Per analisi approfondite, privilegia la qualità\n")

        f.write("\n📈 SUGGERIMENTI PER OTTIMIZZAZIONE:\n")
        f.write("- Monitora l'utilizzo di memoria VRAM con diverse configurazioni\n")
        f.write("- Considera il batch processing per migliorare throughput\n")
        f.write("- Valuta l'uso di modelli quantizzati per velocità\n")
        f.write("- Testa diverse dimensioni di chunk per il trade-off qualità/velocità\n")

    def _generate_plots(self, output_dir: Path):
        """Genera grafici di confronto"""
        if not self.results['comparison']['overall_ranking']:
            return

        # Prepara dati
        configs = []
        speed_times = []
        quality_scores = []
        overall_scores = []

        for config_data in self.results['comparison']['overall_ranking']:
            configs.append(config_data['config'])
            overall_scores.append(config_data['overall_score'])

            # Trova dati velocità e qualità
            if config_data['config'] in self.results['speed_results']:
                speed_data = self.results['speed_results'][config_data['config']]
                if 'error' not in speed_data:
                    speed_times.append(speed_data['avg_response_time'])
                else:
                    speed_times.append(0)

            if config_data['config'] in self.results['quality_results']:
                quality_data = self.results['quality_results'][config_data['config']]
                if 'error' not in quality_data:
                    quality_scores.append(quality_data['avg_quality_score'])
                else:
                    quality_scores.append(0)

        # Grafico velocità vs qualità
        fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15, 5))

        # Velocità
        if speed_times:
            bars1 = ax1.bar(range(len(configs)), speed_times, color='skyblue')
            ax1.set_title('Velocità Risposta (secondi)')
            ax1.set_xticks(range(len(configs)))
            ax1.set_xticklabels(configs, rotation=45, ha='right')
            ax1.set_ylabel('Tempo (s)')

            for bar, time in zip(bars1, speed_times):
                ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                        f"{time:.2f}", ha='center', va='bottom')

        # Qualità
        if quality_scores:
            bars2 = ax2.bar(range(len(configs)), quality_scores, color='lightgreen')
            ax2.set_title('Punteggio Qualità')
            ax2.set_xticks(range(len(configs)))
            ax2.set_xticklabels(configs, rotation=45, ha='right')
            ax2.set_ylabel('Punteggio (0-1)')
            ax2.set_ylim(0, 1)

            for bar, score in zip(bars2, quality_scores):
                ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                        f"{score:.2f}", ha='center', va='bottom')

        # Punteggio complessivo
        bars3 = ax3.bar(range(len(configs)), overall_scores, color='gold')
        ax3.set_title('Punteggio Complessivo')
        ax3.set_xticks(range(len(configs)))
        ax3.set_xticklabels(configs, rotation=45, ha='right')
        ax3.set_ylabel('Punteggio (0-1)')
        ax3.set_ylim(0, 1)

        for bar, score in zip(bars3, overall_scores):
            ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                    f"{score:.2f}", ha='center', va='bottom')

        plt.tight_layout()
        plot_file = output_dir / "benchmark_comparison.png"
        plt.savefig(plot_file, dpi=300, bbox_inches='tight')
        plt.close()

        print(f"📈 Grafico salvato: {plot_file}")

    def compare_results(self, other_results_file: str):
        """Confronta con risultati precedenti"""
        other_results = Path(other_results_file)
        if not other_results.exists():
            print(f"❌ File risultati non trovato: {other_results}")
            return

        with open(other_results, 'r', encoding='utf-8') as f:
            other_data = json.load(f)

        print("\n🔄 CONFRONTO CON RISULTATI PRECEDENTI")
        print("="*60)

        # Confronta classifiche
        current_best = self.results['comparison']['overall_ranking'][0]['config']
        other_best = other_data['comparison']['overall_ranking'][0]['config']

        print(f"Attuale migliore: {current_best}")
        print(f"Precedente migliore: {other_best}")

        if current_best != other_best:
            print("⚠️  Cambiamento nella configurazione migliore!")
        else:
            print("✅ Configurazione migliore stabile")


def main():
    parser = argparse.ArgumentParser(description="Analizza risultati benchmark RAG")
    parser.add_argument("results_file", help="File JSON dei risultati del benchmark")
    parser.add_argument("--output-dir", help="Directory di output per il report")
    parser.add_argument("--compare", help="Confronta con file risultati precedente")

    args = parser.parse_args()

    analyzer = BenchmarkAnalyzer(args.results_file)
    analyzer.generate_report(args.output_dir)

    if args.compare:
        analyzer.compare_results(args.compare)


if __name__ == "__main__":
    main()
