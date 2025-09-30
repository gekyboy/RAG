#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la validazione delle risposte generate.
Implementa diverse strategie di validazione per garantire la qualità delle risposte.
"""

import os
import re
import json
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Set
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger
from rag.generation.llm import LLMManager, create_llm_manager
from rag.generation.prompt import PromptManager, load_prompt_template, format_prompt

logger = get_component_logger("generation.validator")

@dataclass
class ValidationResult:
    """Risultato della validazione di una risposta."""
    valid: bool
    score: float
    missing_terms: List[str] = field(default_factory=list)
    suggestions: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class ResponseValidator:
    """
    Classe base per la validazione delle risposte.
    """
    
    def __init__(self):
        """Inizializza il validatore."""
        pass
    
    def validate(
        self, 
        response: str, 
        query: str, 
        contexts: List[Dict[str, Any]],
        **kwargs
    ) -> ValidationResult:
        """
        Valida una risposta.
        
        Args:
            response: Risposta da validare
            query: Query originale
            contexts: Contesti utilizzati per generare la risposta
            **kwargs: Parametri aggiuntivi
            
        Returns:
            ValidationResult: Risultato della validazione
        """
        raise NotImplementedError("Metodo non implementato")


class TermPresenceValidator(ResponseValidator):
    """
    Validatore che verifica la presenza di termini specifici nella risposta.
    """
    
    def __init__(self, min_score: float = 0.7):
        """
        Inizializza il validatore di presenza dei termini.
        
        Args:
            min_score: Punteggio minimo per considerare la risposta valida
        """
        super().__init__()
        
        self.min_score = min_score
        
        logger.info(f"TermPresenceValidator inizializzato: min_score={min_score}")
    
    def validate(
        self, 
        response: str, 
        query: str, 
        contexts: List[Dict[str, Any]],
        must_include: Optional[List[str]] = None,
        **kwargs
    ) -> ValidationResult:
        """
        Valida una risposta verificando la presenza di termini specifici.
        
        Args:
            response: Risposta da validare
            query: Query originale
            contexts: Contesti utilizzati per generare la risposta
            must_include: Lista di termini che devono essere presenti nella risposta
            **kwargs: Parametri aggiuntivi
            
        Returns:
            ValidationResult: Risultato della validazione
        """
        # Se non ci sono termini da verificare, la risposta è valida
        if not must_include:
            return ValidationResult(
                valid=True,
                score=1.0
            )
        
        # Verifica la presenza dei termini
        missing_terms = []
        found_terms = []
        
        for term in must_include:
            if self._term_present(term, response):
                found_terms.append(term)
            else:
                missing_terms.append(term)
        
        # Calcola il punteggio
        if len(must_include) > 0:
            score = len(found_terms) / len(must_include)
        else:
            score = 1.0
        
        # Determina se la risposta è valida
        valid = score >= self.min_score
        
        # Crea suggerimenti per i termini mancanti
        suggestions = ""
        if missing_terms:
            suggestions = f"La risposta dovrebbe includere i seguenti termini: {', '.join(missing_terms)}"
        
        logger.info(f"Validazione risposta: valid={valid}, score={score:.2f}, missing_terms={len(missing_terms)}")
        
        return ValidationResult(
            valid=valid,
            score=score,
            missing_terms=missing_terms,
            suggestions=suggestions,
            metadata={
                "found_terms": found_terms,
                "total_terms": len(must_include)
            }
        )
    
    def _term_present(self, term: str, text: str) -> bool:
        """
        Verifica se un termine è presente nel testo.
        
        Args:
            term: Termine da cercare
            text: Testo in cui cercare
            
        Returns:
            bool: True se il termine è presente, False altrimenti
        """
        # Normalizza il testo e il termine
        text_norm = text.lower()
        term_norm = term.lower()
        
        # Verifica la presenza del termine
        return term_norm in text_norm


class SemanticValidator(ResponseValidator):
    """
    Validatore che utilizza un modello LLM per valutare la qualità semantica della risposta.
    """
    
    def __init__(
        self, 
        llm_manager: Optional[LLMManager] = None,
        prompt_template: str = "validation.txt",
        templates_dir: str = "templates",
        min_score: float = 0.7
    ):
        """
        Inizializza il validatore semantico.
        
        Args:
            llm_manager: Gestore di modelli LLM
            prompt_template: Template per il prompt di validazione
            templates_dir: Directory dei template
            min_score: Punteggio minimo per considerare la risposta valida
        """
        super().__init__()
        
        self.llm_manager = llm_manager or create_llm_manager()
        self.prompt_template = prompt_template
        self.templates_dir = templates_dir
        self.min_score = min_score
        
        # Carica il template del prompt
        self.template = self._load_template()
        
        logger.info(f"SemanticValidator inizializzato: prompt_template={prompt_template}, min_score={min_score}")
    
    def _load_template(self) -> str:
        """
        Carica il template del prompt.
        
        Returns:
            str: Template del prompt
        """
        template_path = os.path.join(self.templates_dir, self.prompt_template)
        
        try:
            return load_prompt_template(template_path)
        except Exception as e:
            logger.error(f"Errore nel caricamento del template {template_path}: {e}")
            # Template di fallback
            return """
            <|system|>
            Sei un sistema di validazione per risposte generate. Verifica se la risposta contiene tutte le informazioni richieste.

            RISPOSTA DA VALUTARE:
            ${answer}

            TERMINI RICHIESTI:
            ${must_include}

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
            """
    
    def validate(
        self, 
        response: str, 
        query: str, 
        contexts: List[Dict[str, Any]],
        must_include: Optional[List[str]] = None,
        **kwargs
    ) -> ValidationResult:
        """
        Valida una risposta utilizzando un modello LLM.
        
        Args:
            response: Risposta da validare
            query: Query originale
            contexts: Contesti utilizzati per generare la risposta
            must_include: Lista di termini che devono essere presenti nella risposta
            **kwargs: Parametri aggiuntivi
            
        Returns:
            ValidationResult: Risultato della validazione
        """
        # Se non ci sono termini da verificare, utilizza un validatore semplice
        if not must_include:
            validator = TermPresenceValidator()
            return validator.validate(response, query, contexts)
        
        try:
            # Formatta il prompt
            prompt = format_prompt(self.template, {
                "answer": response,
                "query": query,
                "must_include": ", ".join(must_include)
            })
            
            # Genera la validazione
            llm_response = self.llm_manager.generate(prompt)
            
            # Analizza la risposta
            validation_data = self._parse_validation_response(llm_response.text)
            
            # Estrai i risultati
            valid = validation_data.get("valid", False)
            missing_terms = validation_data.get("missing_terms", [])
            suggestions = validation_data.get("suggestions", "")
            
            # Calcola il punteggio
            if len(must_include) > 0:
                score = (len(must_include) - len(missing_terms)) / len(must_include)
            else:
                score = 1.0
            
            # Assicurati che lo stato di validità sia coerente con il punteggio
            valid = valid and score >= self.min_score
            
            logger.info(f"Validazione semantica: valid={valid}, score={score:.2f}, missing_terms={len(missing_terms)}")
            
            return ValidationResult(
                valid=valid,
                score=score,
                missing_terms=missing_terms,
                suggestions=suggestions,
                metadata={
                    "llm_response": llm_response.text,
                    "total_terms": len(must_include)
                }
            )
        
        except Exception as e:
            logger.error(f"Errore nella validazione semantica: {e}")
            
            # Fallback al validatore di presenza dei termini
            validator = TermPresenceValidator()
            return validator.validate(response, query, contexts, must_include)
    
    def _parse_validation_response(self, response: str) -> Dict[str, Any]:
        """
        Analizza la risposta di validazione del modello LLM.
        
        Args:
            response: Risposta del modello
            
        Returns:
            Dict[str, Any]: Dati di validazione
        """
        try:
            # Cerca un oggetto JSON nella risposta
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # Se non c'è un blocco JSON, prova a estrarre l'intero testo
                json_str = response
            
            # Pulisci il JSON
            json_str = json_str.strip()
            if json_str.startswith('```') and json_str.endswith('```'):
                json_str = json_str[3:-3].strip()
            
            # Analizza il JSON
            data = json.loads(json_str)
            
            return data
        
        except Exception as e:
            logger.error(f"Errore nell'analisi della risposta di validazione: {e}")
            
            # Restituisci un risultato predefinito
            return {
                "valid": False,
                "missing_terms": [],
                "suggestions": "Errore nell'analisi della risposta di validazione"
            }


class HybridValidator(ResponseValidator):
    """
    Validatore ibrido che combina diversi approcci di validazione.
    """
    
    def __init__(
        self, 
        term_validator: Optional[TermPresenceValidator] = None,
        semantic_validator: Optional[SemanticValidator] = None,
        use_semantic: bool = True,
        min_score: float = 0.7
    ):
        """
        Inizializza il validatore ibrido.
        
        Args:
            term_validator: Validatore di presenza dei termini
            semantic_validator: Validatore semantico
            use_semantic: Se True, utilizza il validatore semantico
            min_score: Punteggio minimo per considerare la risposta valida
        """
        super().__init__()
        
        self.term_validator = term_validator or TermPresenceValidator(min_score=min_score)
        self.semantic_validator = semantic_validator or SemanticValidator(min_score=min_score)
        self.use_semantic = use_semantic
        self.min_score = min_score
        
        logger.info(f"HybridValidator inizializzato: use_semantic={use_semantic}, min_score={min_score}")
    
    def validate(
        self, 
        response: str, 
        query: str, 
        contexts: List[Dict[str, Any]],
        must_include: Optional[List[str]] = None,
        **kwargs
    ) -> ValidationResult:
        """
        Valida una risposta utilizzando un approccio ibrido.
        
        Args:
            response: Risposta da validare
            query: Query originale
            contexts: Contesti utilizzati per generare la risposta
            must_include: Lista di termini che devono essere presenti nella risposta
            **kwargs: Parametri aggiuntivi
            
        Returns:
            ValidationResult: Risultato della validazione
        """
        # Se non ci sono termini da verificare, la risposta è valida
        if not must_include:
            return ValidationResult(
                valid=True,
                score=1.0
            )
        
        # Prima validazione con il validatore di presenza dei termini
        term_result = self.term_validator.validate(response, query, contexts, must_include)
        
        # Se la risposta è valida secondo il validatore di termini, restituisci il risultato
        if term_result.valid:
            return term_result
        
        # Se il validatore semantico è disabilitato, restituisci il risultato del validatore di termini
        if not self.use_semantic:
            return term_result
        
        # Validazione con il validatore semantico
        semantic_result = self.semantic_validator.validate(response, query, contexts, must_include)
        
        # Combina i risultati
        combined_valid = term_result.valid or semantic_result.valid
        combined_score = max(term_result.score, semantic_result.score)
        
        # Unisci i termini mancanti
        missing_terms = list(set(term_result.missing_terms) & set(semantic_result.missing_terms))
        
        # Unisci i suggerimenti
        suggestions = ""
        if term_result.suggestions and semantic_result.suggestions:
            suggestions = f"{term_result.suggestions}\n{semantic_result.suggestions}"
        elif term_result.suggestions:
            suggestions = term_result.suggestions
        elif semantic_result.suggestions:
            suggestions = semantic_result.suggestions
        
        logger.info(f"Validazione ibrida: valid={combined_valid}, score={combined_score:.2f}, missing_terms={len(missing_terms)}")
        
        return ValidationResult(
            valid=combined_valid,
            score=combined_score,
            missing_terms=missing_terms,
            suggestions=suggestions,
            metadata={
                "term_result": term_result,
                "semantic_result": semantic_result
            }
        )


class ResponseGenerator:
    """
    Generatore di risposte con validazione e rigenerazione.
    """
    
    def __init__(
        self, 
        llm_manager: Optional[LLMManager] = None,
        prompt_manager: Optional[PromptManager] = None,
        validator: Optional[ResponseValidator] = None,
        max_attempts: int = 2,
        min_score: float = 0.7
    ):
        """
        Inizializza il generatore di risposte.
        
        Args:
            llm_manager: Gestore di modelli LLM
            prompt_manager: Gestore di prompt
            validator: Validatore di risposte
            max_attempts: Numero massimo di tentativi di generazione
            min_score: Punteggio minimo per considerare la risposta valida
        """
        from rag.generation.prompt import create_prompt_manager
        
        self.llm_manager = llm_manager or create_llm_manager()
        self.prompt_manager = prompt_manager or create_prompt_manager()
        self.validator = validator or HybridValidator(min_score=min_score)
        self.max_attempts = max_attempts
        self.min_score = min_score
        
        logger.info(f"ResponseGenerator inizializzato: max_attempts={max_attempts}, min_score={min_score}")
    
    def generate(
        self, 
        query: str, 
        results: List[Dict[str, Any]],
        must_include: Optional[List[str]] = None,
        template_name: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Genera una risposta con validazione e rigenerazione.
        
        Args:
            query: Query di ricerca
            results: Risultati di ricerca
            must_include: Lista di termini che devono essere presenti nella risposta
            template_name: Nome del template da utilizzare
            model: Nome del modello LLM
            temperature: Temperatura di generazione
            max_tokens: Numero massimo di token da generare
            **kwargs: Parametri aggiuntivi
            
        Returns:
            Dict[str, Any]: Risposta generata con metadati
        """
        # Converti i risultati in contesti
        contexts = []
        
        for result in results:
            context = {
                "text": result.get("text", ""),
                "metadata": result.get("metadata", {}),
                "score": result.get("score", 0.0)
            }
            contexts.append(context)
        
        # Genera la risposta
        attempts = 0
        best_response = None
        best_validation = None
        
        while attempts < self.max_attempts:
            attempts += 1
            
            # Ottieni il prompt
            prompt = self.prompt_manager.get_prompt(
                query=query,
                results=results,
                template_name=template_name
            )
            
            # Genera la risposta
            llm_response = self.llm_manager.generate(
                prompt=prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            # Valida la risposta
            validation = self.validator.validate(
                response=llm_response.text,
                query=query,
                contexts=contexts,
                must_include=must_include
            )
            
            # Se la risposta è valida, restituiscila
            if validation.valid:
                logger.info(f"Risposta valida generata al tentativo {attempts}")
                
                return {
                    "response": llm_response.text,
                    "validation": validation,
                    "attempts": attempts,
                    "model": llm_response.model,
                    "elapsed_time": llm_response.elapsed_time,
                    "tokens_input": llm_response.tokens_input,
                    "tokens_output": llm_response.tokens_output
                }
            
            # Altrimenti, tieni traccia della migliore risposta finora
            if not best_validation or validation.score > best_validation.score:
                best_response = llm_response
                best_validation = validation
            
            logger.info(f"Tentativo {attempts}: risposta non valida (score: {validation.score:.2f})")
            
            # Aggiorna il prompt con i suggerimenti
            if attempts < self.max_attempts and validation.suggestions:
                # Aggiungi i suggerimenti al prompt
                additional_vars = {
                    "suggestions": validation.suggestions,
                    "missing_terms": ", ".join(validation.missing_terms)
                }
                
                # Aumenta leggermente la temperatura per il prossimo tentativo
                temperature = (temperature or 0.2) + 0.1
        
        # Se tutti i tentativi falliscono, restituisci la migliore risposta
        logger.warning(f"Nessuna risposta valida generata dopo {attempts} tentativi")
        
        return {
            "response": best_response.text if best_response else "",
            "validation": best_validation,
            "attempts": attempts,
            "model": best_response.model if best_response else "",
            "elapsed_time": best_response.elapsed_time if best_response else 0.0,
            "tokens_input": best_response.tokens_input if best_response else 0,
            "tokens_output": best_response.tokens_output if best_response else 0
        }


def create_validator(
    strategy: str = "hybrid",
    llm_model: str = "llama3:8b",
    templates_dir: str = "templates",
    min_score: float = 0.7
) -> ResponseValidator:
    """
    Crea un validatore di risposte.
    
    Args:
        strategy: Strategia di validazione ('term', 'semantic', 'hybrid')
        llm_model: Modello LLM da utilizzare per la validazione semantica
        templates_dir: Directory dei template
        min_score: Punteggio minimo per considerare la risposta valida
        
    Returns:
        ResponseValidator: Validatore di risposte
    """
    if strategy == "term":
        return TermPresenceValidator(min_score=min_score)
    elif strategy == "semantic":
        llm_manager = create_llm_manager(model=llm_model)
        return SemanticValidator(
            llm_manager=llm_manager,
            templates_dir=templates_dir,
            min_score=min_score
        )
    elif strategy == "hybrid":
        llm_manager = create_llm_manager(model=llm_model)
        term_validator = TermPresenceValidator(min_score=min_score)
        semantic_validator = SemanticValidator(
            llm_manager=llm_manager,
            templates_dir=templates_dir,
            min_score=min_score
        )
        return HybridValidator(
            term_validator=term_validator,
            semantic_validator=semantic_validator,
            use_semantic=True,
            min_score=min_score
        )
    else:
        logger.warning(f"Strategia di validazione non riconosciuta: {strategy}. Utilizzo 'term'.")
        return TermPresenceValidator(min_score=min_score)


def validate_response(
    response: str,
    query: str,
    contexts: List[Dict[str, Any]],
    must_include: Optional[List[str]] = None,
    strategy: str = "term"
) -> ValidationResult:
    """
    Valida una risposta.
    
    Args:
        response: Risposta da validare
        query: Query originale
        contexts: Contesti utilizzati per generare la risposta
        must_include: Lista di termini che devono essere presenti nella risposta
        strategy: Strategia di validazione ('term', 'semantic', 'hybrid')
        
    Returns:
        ValidationResult: Risultato della validazione
    """
    validator = create_validator(strategy=strategy)
    return validator.validate(response, query, contexts, must_include)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea un validatore
    validator = create_validator(strategy="term")
    
    # Risposta da validare
    response = "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx secondo la norma UNI EN ISO 17637."
    
    # Query originale
    query = "Qual è il limite di luminosità per il controllo visivo delle saldature?"
    
    # Contesti
    contexts = [
        {
            "text": "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.",
            "metadata": {"source": "IL-08_21", "page": 1}
        }
    ]
    
    # Termini che devono essere presenti nella risposta
    must_include = ["500 lx", "UNI EN ISO 17637"]
    
    # Valida la risposta
    result = validator.validate(response, query, contexts, must_include)
    
    print(f"Risposta valida: {result.valid}")
    print(f"Punteggio: {result.score:.2f}")
    print(f"Termini mancanti: {result.missing_terms}")
    print(f"Suggerimenti: {result.suggestions}")
    
    # Crea un generatore di risposte
    generator = ResponseGenerator(max_attempts=2)
    
    # Genera una risposta
    result = generator.generate(
        query=query,
        results=[
            {
                "text": "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.",
                "metadata": {"source": "IL-08_21", "page": 1},
                "score": 0.9
            }
        ],
        must_include=["500 lx", "luxometro"]
    )
    
    print("\nRisposta generata:")
    print(result["response"])
    print(f"Valida: {result['validation'].valid}")
    print(f"Punteggio: {result['validation'].score:.2f}")
    print(f"Tentativi: {result['attempts']}")
    print(f"Tempo: {result['elapsed_time']:.2f} secondi")
