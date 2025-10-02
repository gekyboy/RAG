# Best Practices: Prompting Small LLM Models for RAG

**Date**: 2025-10-02
**Models**: llama3.2:3b-instruct-q4_K_M vs llama3:8b
**Use Case**: Retrieval-Augmented Generation (RAG) systems

---

## Problem: Small Models Ignoring Context

### Symptom
When switching from larger models (8B+ parameters) to smaller quantized models (3B), the model may:
- Ignore provided document contexts
- Respond from general knowledge/training data
- Fail to cite specific sources
- Produce creative but unfaithful answers

### Root Causes
1. **Reduced instruction-following capacity**: Smaller models have fewer parameters dedicated to following complex instructions
2. **Quantization effects**: q4_K_M (4-bit) quantization reduces model precision
3. **Prompt template too implicit**: Templates that work for large models may be too subtle for small ones
4. **Temperature too high**: Small models need deterministic behavior (temp=0.0) to stay on task

---

## Solution: Stricter Prompt Engineering

### 1. Use Explicit, Numbered Instructions

**❌ Bad (Implicit)**:
```
Answer the question using the contexts provided. Cite your sources.

Question: {question}
Contexts: {contexts}
```

**✅ Good (Explicit)**:
```
Sei un assistente esperto in documentazione tecnica industriale.
Il tuo compito è rispondere a domande specifiche utilizzando ESCLUSIVAMENTE
le informazioni fornite nei contesti.

Domanda: {question}

Contesti:
{contexts}

Segui queste istruzioni con attenzione:
1. Basa la tua risposta SOLO sulle informazioni presenti nei contesti forniti
2. Cita specificamente i documenti di origine (es. "Secondo IL-08_21...")
3. Includi tutti i dettagli tecnici rilevanti (norme, valori numerici, codici)
4. Se i contesti contengono informazioni contraddittorie, segnalalo
5. Se i contesti non contengono informazioni sufficienti, rispondi
   "Non ho abbastanza informazioni per rispondere a questa domanda"
6. NON inventare o dedurre informazioni che non sono esplicitamente presenti

Risposta:
```

**Why This Works**:
- Numbered steps are easier to follow
- Repetition of "ONLY from contexts" reinforces constraint
- Explicit fallback instruction for missing info
- Prohibition against invention stated clearly

### 2. Reduce Temperature to 0.0

**Configuration**:
```yaml
generation:
  llm:
    model: "llama3.2:3b-instruct-q4_K_M"
    temperature: 0.0  # Deterministic, no creativity
    max_tokens: 1024
```

**Rationale**:
- `temperature: 0.0` → Always select highest-probability token
- Eliminates creative/inventive behavior
- Forces model to stay grounded in context
- Large models can handle 0.1-0.3, small models need 0.0

### 3. Choose Stricter Prompt Templates

**Available Templates** (from `rag/generation/prompt_builder.py`):

| Template | Instruction Style | Best For |
|----------|------------------|----------|
| `base` | Minimal, implicit | 🚫 Not for small models |
| `concise` | Brief, 3-4 instructions | 🤔 Maybe for 5B+ models |
| `detailed` | Explicit, 6+ numbered steps | ✅ Best for 3B models |
| `technical` | Domain-specific, strict | ✅ Best for technical RAG |

**Recommendation**: Use `detailed` or `technical` for models <5B parameters.

### 4. Enable Response Validation

**Configuration**:
```yaml
generation:
  validation:
    enabled: true
    max_regenerations: 2
```

**Validation Checks** (from codebase):
- Response cites at least one document
- Response contains specific references (codes, numbers)
- Response length appropriate (not too short)
- No generic phrases like "In general, ..." or "Typically, ..."

If validation fails, regenerate with more explicit prompt.

---

## Verification: Did It Work?

### Test Query
```json
{
  "question": "Cosa dice il documento PS-07_03 sulla gestione dei documenti?",
  "session_id": "strict-test",
  "include_contexts": true
}
```

### Expected Behavior

**❌ Bad Response (Ignoring Context)**:
```
La gestione documentale è il processo di creazione, archiviazione e controllo
dei documenti aziendali. In generale, include...
```
→ Generic knowledge, no document citation

**✅ Good Response (Following Context)**:
```
Secondo il documento PS-07_03_Rev02_Gestione dei documenti, la procedura di
gestione dei documenti del Sistema è descritta nel paragrafo 1) SCOPO E
GENERALITÀ, nella quale si afferma che: "...la presente Procedura descrive
le modalità di gestione e di controllo della documentazione facente parte
del Sistema di Gestione adottato da OVV."

Anche il paragrafo 5.8) Archiviazione specifica che la responsabilità
dell'archiviazione dei documenti è affidata al Responsabile dei sistemi
di Gestione...
```
→ Specific document citation, exact quotes, paragraph references

---

## Model Comparison

| Aspect | llama3:8b | llama3.2:3b-instruct-q4_K_M |
|--------|-----------|---------------------------|
| **Parameters** | 8 billion | 3 billion (quantized 4-bit) |
| **Instruction Following** | Strong (0.1-0.3 temp OK) | Weaker (needs 0.0 temp) |
| **Prompt Template** | `concise` works | Needs `detailed` or `technical` |
| **Citation Behavior** | Cites naturally | Needs explicit instruction to cite |
| **Inference Speed** | ~200ms/token | ~80ms/token (2.5x faster) |
| **Memory Usage** | ~8GB VRAM | ~2.5GB VRAM (3.2x less) |
| **Quantization** | f16/f32 | q4_K_M (4-bit) |
| **Use Case** | High-quality RAG | Fast RAG with careful prompting |

---

## When to Use Small Models

### ✅ Good Scenarios
- Fast inference required (< 100ms)
- Limited GPU memory (< 4GB)
- High query volume (cost optimization)
- Domain-specific RAG with strict templates
- Simple Q&A (no complex reasoning)

### ❌ Bad Scenarios
- Complex multi-step reasoning
- Nuanced interpretation required
- Creative content generation
- Implicit instruction following expected
- Low tolerance for errors

---

## Configuration Example (Complete)

```yaml
# rag/configs/default.yaml

ollama:
  host: "http://localhost:11434"
  embedding_model: "bge-m3:latest"  # Keep same (1024-dim)
  generation_model: "llama3.2:3b-instruct-q4_K_M"

generation:
  llm:
    model: "llama3.2:3b-instruct-q4_K_M"
    temperature: 0.0  # ⚠️ CRITICAL for small models
    max_tokens: 1024
    top_p: 0.9
  prompt:
    template: "detailed"  # ⚠️ Use explicit template
    include_citations: true
    max_context_length: 2000
  validation:
    enabled: true  # ⚠️ Enable validation
    max_regenerations: 2
```

---

## Troubleshooting

### Problem: Model still ignoring contexts

**Checklist**:
1. ✅ Temperature set to 0.0?
2. ✅ Using "detailed" or "technical" template?
3. ✅ Prompt explicitly says "ONLY from contexts"?
4. ✅ Validation enabled?
5. ✅ Model is `-instruct` variant (not base)?

**Advanced Fix**: Add negative examples to prompt
```
BAD EXAMPLE: "In general, document management is..."
GOOD EXAMPLE: "According to PS-07_03, document management is..."
```

### Problem: Responses too short

**Solution**: Adjust `max_tokens` and add length instruction
```yaml
generation:
  llm:
    max_tokens: 2048  # Increase from 1024
```
Add to prompt: "Provide a detailed response (at least 3 sentences)."

### Problem: Hallucinations still occurring

**Solution**:
1. Check if contexts are actually relevant (retrieval issue, not generation)
2. Add explicit prohibition: "DO NOT add information not in contexts"
3. Consider moving to 5B+ model if quality critical

---

## References

- **Session**: 2025-10-02 model switch (llama3:8b → llama3.2:3b)
- **Code**: `rag/generation/prompt_builder.py` (template definitions)
- **Config**: `rag/configs/default.yaml`
- **Validation**: `rag/generation/response_validator.py`

---

## Key Takeaway

> **Smaller models require MORE explicit instructions, not less.**
> Don't assume small models will "figure it out" - they need step-by-step guidance.

Temperature = 0.0 + Detailed Template + Validation = Quality from 3B models
