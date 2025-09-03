# -*- coding: utf-8 -*-
"""
Legge data/corpus.jsonl e stampa:
- numero di chunk
- lunghezze min/max/mediana/media
- quanti chunk contengono intestazioni legali tipiche (scopo, campo di applicazione, ...)
"""
import json, statistics, re
from pathlib import Path

corpus = Path('data/corpus.jsonl')
if not corpus.exists():
    raise SystemExit('corpus.jsonl non trovato: eseguire index prima')

HDR = re.compile(r"(?i)\b(scopo|campo di applicazione|riferimenti|termini e definizioni|responsabilita|responsabilità|modulistica|registrazioni|art\.|articolo|capo|sezione|paragrafo|titolo)\b")

lengths = []
hit_hdr = 0
n = 0

with open(corpus, 'r', encoding='utf-8') as f:
    for line in f:
        n += 1
        rec = json.loads(line)
        txt = rec.get('text') or rec.get('content') or ''
        lengths.append(len(txt))
        if HDR.search(txt):
            hit_hdr += 1

print(f"Chunk: {n}")
print(f"Len min/max: {min(lengths)} / {max(lengths)}")
print(f"Len media/mediana: {sum(lengths)/n:.1f} / {statistics.median(lengths):.1f}")
print(f"Chunk con intestazioni legali (match regex): {hit_hdr} ({hit_hdr*100.0/n:.1f}%)")
