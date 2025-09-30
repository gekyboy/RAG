#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per l'interfaccia con i modelli LLM.
Supporta diversi backend LLM, inclusi Ollama, OpenAI e altri.
"""

import os
import re
import json
import time
import requests
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger

logger = get_component_logger("generation.llm")

@dataclass
class LLMResponse:
    """Risposta di un modello LLM."""
    text: str
    model: str
    elapsed_time: float
    tokens_input: int = 0
    tokens_output: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class LLMProvider:
    """
    Classe base per i provider LLM.
    """
    
    def __init__(self):
        """Inizializza il provider LLM."""
        pass
    
    def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """
        Genera una risposta dal modello LLM.
        
        Args:
            prompt: Prompt per il modello
            **kwargs: Parametri aggiuntivi
            
        Returns:
            LLMResponse: Risposta del modello
        """
        raise NotImplementedError("Metodo non implementato")


class OllamaProvider(LLMProvider):
    """
    Provider LLM per Ollama.
    """
    
    def __init__(
        self, 
        model: str = "llama3:8b",
        host: str = "http://localhost",
        port: int = 11434,
        timeout: int = 60,
        retry_count: int = 3,
        retry_delay: int = 2
    ):
        """
        Inizializza il provider Ollama.
        
        Args:
            model: Nome del modello
            host: Host del server Ollama
            port: Porta del server Ollama
            timeout: Timeout per le richieste
            retry_count: Numero di tentativi in caso di errore
            retry_delay: Ritardo tra i tentativi
        """
        super().__init__()
        
        self.model = model
        self.host = host
        self.port = port
        self.timeout = timeout
        self.retry_count = retry_count
        self.retry_delay = retry_delay
        
        # Costruisci l'URL dell'API
        self.api_url = f"{self.host}:{self.port}/api/generate"
        
        logger.info(f"OllamaProvider inizializzato: model={model}, host={host}, port={port}")
    
    def generate(
        self, 
        prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        stop_sequences: Optional[List[str]] = None,
        stream: bool = False,
        callback: Optional[Callable[[str], None]] = None,
        **kwargs
    ) -> LLMResponse:
        """
        Genera una risposta dal modello Ollama.
        
        Args:
            prompt: Prompt per il modello
            temperature: Temperatura di generazione
            max_tokens: Numero massimo di token da generare
            stop_sequences: Sequenze di stop
            stream: Se True, restituisce la risposta in streaming
            callback: Funzione di callback per lo streaming
            **kwargs: Parametri aggiuntivi
            
        Returns:
            LLMResponse: Risposta del modello
        """
        # Prepara i parametri della richiesta
        params = {
            "model": self.model,
            "prompt": prompt,
            "temperature": temperature,
            "num_predict": max_tokens,
            "stream": stream
        }
        
        # Aggiungi le sequenze di stop
        if stop_sequences:
            params["stop"] = stop_sequences
        
        # Aggiungi i parametri aggiuntivi
        for key, value in kwargs.items():
            if key not in params:
                params[key] = value
        
        # Misura il tempo di generazione
        start_time = time.time()
        
        try:
            # Se lo streaming è abilitato
            if stream and callback:
                return self._generate_stream(params, callback, start_time)
            
            # Altrimenti, genera la risposta in una sola richiesta
            return self._generate_sync(params, start_time)
        
        except Exception as e:
            logger.error(f"Errore nella generazione con Ollama: {e}")
            
            # Riprova in caso di errore
            for i in range(self.retry_count):
                logger.info(f"Tentativo {i+1}/{self.retry_count}...")
                
                try:
                    time.sleep(self.retry_delay)
                    
                    if stream and callback:
                        return self._generate_stream(params, callback, start_time)
                    else:
                        return self._generate_sync(params, start_time)
                
                except Exception as e:
                    logger.error(f"Errore nel tentativo {i+1}: {e}")
            
            # Se tutti i tentativi falliscono, restituisci una risposta vuota
            elapsed_time = time.time() - start_time
            
            return LLMResponse(
                text="",
                model=self.model,
                elapsed_time=elapsed_time,
                tokens_input=0,
                tokens_output=0,
                metadata={"error": str(e)}
            )
    
    def _generate_sync(self, params: Dict[str, Any], start_time: float) -> LLMResponse:
        """
        Genera una risposta in modo sincrono.
        
        Args:
            params: Parametri della richiesta
            start_time: Tempo di inizio
            
        Returns:
            LLMResponse: Risposta del modello
        """
        # Esegui la richiesta
        response = requests.post(
            self.api_url,
            json=params,
            timeout=self.timeout
        )
        
        # Verifica la risposta
        response.raise_for_status()
        result = response.json()
        
        # Estrai la risposta
        text = result.get("response", "")
        
        # Calcola il tempo trascorso
        elapsed_time = time.time() - start_time
        
        # Estrai i token
        tokens_input = result.get("prompt_eval_count", 0)
        tokens_output = result.get("eval_count", 0)
        
        # Crea la risposta
        return LLMResponse(
            text=text,
            model=self.model,
            elapsed_time=elapsed_time,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
            metadata={
                "done": result.get("done", False),
                "total_duration": result.get("total_duration", 0)
            }
        )
    
    def _generate_stream(
        self, 
        params: Dict[str, Any], 
        callback: Callable[[str], None],
        start_time: float
    ) -> LLMResponse:
        """
        Genera una risposta in streaming.
        
        Args:
            params: Parametri della richiesta
            callback: Funzione di callback per lo streaming
            start_time: Tempo di inizio
            
        Returns:
            LLMResponse: Risposta del modello
        """
        # Esegui la richiesta in streaming
        response = requests.post(
            self.api_url,
            json=params,
            timeout=self.timeout,
            stream=True
        )
        
        # Verifica la risposta
        response.raise_for_status()
        
        # Variabili per la risposta
        text = ""
        tokens_input = 0
        tokens_output = 0
        done = False
        total_duration = 0
        
        # Elabora lo stream
        for line in response.iter_lines():
            if not line:
                continue
            
            # Decodifica la linea
            try:
                data = json.loads(line.decode("utf-8"))
                
                # Estrai il testo
                chunk = data.get("response", "")
                text += chunk
                
                # Aggiorna i token
                tokens_input = data.get("prompt_eval_count", tokens_input)
                tokens_output = data.get("eval_count", tokens_output)
                
                # Aggiorna lo stato
                done = data.get("done", False)
                total_duration = data.get("total_duration", total_duration)
                
                # Chiama la callback
                callback(chunk)
                
                # Se la generazione è terminata, esci
                if done:
                    break
            
            except json.JSONDecodeError:
                logger.warning(f"Impossibile decodificare la risposta: {line}")
        
        # Calcola il tempo trascorso
        elapsed_time = time.time() - start_time
        
        # Crea la risposta
        return LLMResponse(
            text=text,
            model=self.model,
            elapsed_time=elapsed_time,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
            metadata={
                "done": done,
                "total_duration": total_duration
            }
        )


class LLMManager:
    """
    Gestore di modelli LLM.
    """
    
    def __init__(
        self, 
        provider: Optional[LLMProvider] = None,
        default_model: str = "llama3:8b",
        default_temperature: float = 0.2,
        default_max_tokens: int = 1024
    ):
        """
        Inizializza il gestore di modelli LLM.
        
        Args:
            provider: Provider LLM
            default_model: Modello predefinito
            default_temperature: Temperatura predefinita
            default_max_tokens: Numero massimo di token predefinito
        """
        self.provider = provider or OllamaProvider(model=default_model)
        self.default_model = default_model
        self.default_temperature = default_temperature
        self.default_max_tokens = default_max_tokens
        
        logger.info(f"LLMManager inizializzato: default_model={default_model}, default_temperature={default_temperature}, default_max_tokens={default_max_tokens}")
    
    def generate(
        self, 
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        stream: bool = False,
        callback: Optional[Callable[[str], None]] = None,
        **kwargs
    ) -> LLMResponse:
        """
        Genera una risposta dal modello LLM.
        
        Args:
            prompt: Prompt per il modello
            model: Nome del modello
            temperature: Temperatura di generazione
            max_tokens: Numero massimo di token da generare
            stop_sequences: Sequenze di stop
            stream: Se True, restituisce la risposta in streaming
            callback: Funzione di callback per lo streaming
            **kwargs: Parametri aggiuntivi
            
        Returns:
            LLMResponse: Risposta del modello
        """
        # Usa i valori predefiniti se non specificati
        model = model or self.default_model
        temperature = temperature if temperature is not None else self.default_temperature
        max_tokens = max_tokens or self.default_max_tokens
        
        # Se il modello è diverso da quello predefinito, crea un nuovo provider
        if model != self.provider.model and isinstance(self.provider, OllamaProvider):
            provider = OllamaProvider(
                model=model,
                host=self.provider.host,
                port=self.provider.port,
                timeout=self.provider.timeout,
                retry_count=self.provider.retry_count,
                retry_delay=self.provider.retry_delay
            )
        else:
            provider = self.provider
        
        # Genera la risposta
        return provider.generate(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            stop_sequences=stop_sequences,
            stream=stream,
            callback=callback,
            **kwargs
        )


def create_llm_manager(
    model: str = "llama3:8b",
    host: str = "http://localhost",
    port: int = 11434,
    temperature: float = 0.2,
    max_tokens: int = 1024
) -> LLMManager:
    """
    Crea un gestore di modelli LLM.
    
    Args:
        model: Nome del modello
        host: Host del server Ollama
        port: Porta del server Ollama
        temperature: Temperatura predefinita
        max_tokens: Numero massimo di token predefinito
        
    Returns:
        LLMManager: Gestore di modelli LLM
    """
    # Crea il provider
    provider = OllamaProvider(
        model=model,
        host=host,
        port=port
    )
    
    # Crea il gestore
    return LLMManager(
        provider=provider,
        default_model=model,
        default_temperature=temperature,
        default_max_tokens=max_tokens
    )


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea un gestore di modelli LLM
    llm_manager = create_llm_manager(
        model="llama3:8b",
        temperature=0.2,
        max_tokens=1024
    )
    
    # Genera una risposta
    prompt = "Qual è la capitale dell'Italia?"
    
    print(f"Prompt: {prompt}")
    print("Generazione risposta...")
    
    response = llm_manager.generate(prompt)
    
    print(f"Risposta: {response.text}")
    print(f"Modello: {response.model}")
    print(f"Tempo: {response.elapsed_time:.2f} secondi")
    print(f"Token input: {response.tokens_input}")
    print(f"Token output: {response.tokens_output}")
    
    # Esempio di streaming
    print("\nGenerazione risposta in streaming...")
    
    def print_chunk(chunk):
        print(chunk, end="", flush=True)
    
    response = llm_manager.generate(prompt, stream=True, callback=print_chunk)
    
    print(f"\nTempo: {response.elapsed_time:.2f} secondi")
    print(f"Token input: {response.tokens_input}")
    print(f"Token output: {response.tokens_output}")
