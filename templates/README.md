# Template per il sistema RAG

Questa directory contiene i template utilizzati dal sistema RAG per vari scopi:
- Prompt per il chunking semantico
- Prompt per il Named Entity Recognition (NER)
- Prompt per la generazione di risposte
- Prompt per la validazione delle risposte

## Struttura dei template

I template sono file di testo con variabili che vengono sostituite dinamicamente.
Le variabili sono delimitate da `{{` e `}}`, ad esempio `{{question}}`.

## Template disponibili

### Chunking semantico

- `chunk_semantic.txt`: Template per il chunking semantico con LLM

```
Sei un esperto di analisi documentale. Il tuo compito è dividere il seguente testo in chunk semanticamente coerenti.
Per ogni chunk, identifica un titolo rappresentativo e i concetti chiave.

TESTO:
{{text}}

Fornisci il risultato in formato JSON:
{
  "chunks": [
    {
      "text": "testo del chunk",
      "title": "titolo rappresentativo",
      "key_concepts": ["concetto1", "concetto2", "..."]
    }
  ]
}
```

### Named Entity Recognition

- `ner_extraction.txt`: Template per l'estrazione di entità con LLM

```
Sei un esperto di analisi documentale tecnica. Estrai tutte le entità specifiche dal seguente testo:

TESTO:
{{text}}

Identifica le seguenti categorie di entità:
1. Norme tecniche (es. UNI EN ISO 9001)
2. Codici documentali (es. IL-08_21, PS-06_01)
3. Valori numerici con unità di misura (es. 500 lx, 10°C)
4. Riferimenti a procedure o istruzioni
5. Ruoli o responsabilità

Fornisci il risultato in formato JSON:
{
  "entities": [
    {
      "text": "testo dell'entità",
      "type": "tipo di entità",
      "start": indice inizio,
      "end": indice fine
    }
  ]
}
```

### Generazione risposte

- `prompt_quality.txt`: Template per la generazione di risposte di alta qualità

```
<|system|>
Sei un assistente esperto in documentazione tecnica industriale di OVV. Rispondi alle domande in italiano in modo chiaro e preciso, basandoti esclusivamente sui contesti forniti.

CONTESTI:
{{contexts}}

Quando rispondi:
1. Usa solo le informazioni presenti nei contesti
2. Se i contesti non contengono informazioni sufficienti, ammettilo onestamente
3. Cita norme tecniche specifiche quando rilevanti
4. Menziona valori numerici precisi quando disponibili
5. Non inventare o inferire informazioni non presenti nei contesti
</s>

<|user|>
{{question}}
</s>

<|assistant|>
```

- `prompt_fast.txt`: Template per la generazione di risposte rapide

```
<|system|>
Sei un assistente che risponde a domande sulla documentazione tecnica industriale. Rispondi in modo conciso basandoti sui contesti forniti.

CONTESTI:
{{contexts}}
</s>

<|user|>
{{question}}
</s>

<|assistant|>
```

### Validazione risposte

- `validation.txt`: Template per la validazione delle risposte

```
<|system|>
Sei un sistema di validazione per risposte generate. Verifica se la risposta contiene tutte le informazioni richieste.

RISPOSTA DA VALUTARE:
{{answer}}

TERMINI RICHIESTI:
{{must_include}}

Valuta se la risposta contiene tutti i termini richiesti. Fornisci il risultato in formato JSON:
{
  "valid": true/false,
  "missing_terms": ["termine1", "termine2"],
  "suggestions": "suggerimenti per migliorare la risposta"
}
</s>

<|user|>
La risposta contiene tutti i termini richiesti?
</s>

<|assistant|>
```

## Utilizzo dei template

I template vengono caricati e utilizzati dal sistema RAG attraverso il modulo `rag.generation.prompt`:

```python
from rag.generation.prompt import load_prompt_template, format_prompt

# Carica un template
template = load_prompt_template("prompt_quality.txt")

# Formatta il prompt
prompt = format_prompt(template, {
    "question": "Qual è lo scopo del controllo visivo delle saldature?",
    "contexts": "Contesto 1...\nContesto 2..."
})

# Utilizza il prompt per la generazione
response = llm.generate(prompt)
```

## Personalizzazione

È possibile creare nuovi template o modificare quelli esistenti per adattarli alle proprie esigenze.
Assicurarsi di mantenere le variabili necessarie per ciascun tipo di template.
