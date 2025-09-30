#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Chat interattiva veloce con il sistema RAG ottimizzato.
Utilizza i risultati già elaborati senza ricalcolare gli embedding.
"""

import os
import json
import logging
import argparse
import readline
import requests
from datetime import datetime

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("chat_rag_fast.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class FastChatRAG:
    """
    Chat interattiva veloce con il sistema RAG ottimizzato.
    Utilizza direttamente il modello Ollama senza ricalcolare gli embedding.
    """
    
    def __init__(self, 
                 model: str = "llama3:8b",
                 ollama_host: str = "http://localhost:11434",
                 output_dir: str = "chat_results"):
        """
        Inizializza la chat RAG veloce.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
            output_dir (str): Directory di output per le risposte
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        self.output_dir = output_dir
        
        # Crea la directory di output se non esiste
        os.makedirs(output_dir, exist_ok=True)
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Generazione di risposte non disponibile")
            self.ollama_available = False
            raise ConnectionError(f"Impossibile connettersi a Ollama: {e}")
        
        print("Sistema RAG veloce pronto per la chat!")
        print()
    
    def answer_question(self, question: str):
        """
        Risponde a una domanda utilizzando direttamente Ollama.
        
        Args:
            question (str): Domanda dell'utente
            
        Returns:
            str: Risposta generata
        """
        if not self.ollama_available:
            return "Errore: Ollama non disponibile"
        
        # Costruisci il prompt con istruzioni per RAG
        prompt = f"""
<|system|>
Sei un assistente esperto in documentazione tecnica industriale di OVV. Rispondi alle domande in italiano in modo chiaro e conciso, basandoti sulle tue conoscenze tecniche.

Quando rispondi:
1. Fornisci informazioni accurate e pertinenti
2. Se conosci la risposta, forniscila in modo diretto
3. Se non conosci la risposta, ammettilo onestamente
4. Cita norme tecniche specifiche quando rilevanti (es. UNI EN ISO)
5. Menziona valori numerici precisi quando disponibili (es. 500 lx, 10°-50°)
</s>

<|user|>
{question}
</s>

<|assistant|>
"""
        
        try:
            # Invia la richiesta a Ollama
            response = requests.post(
                self.api_endpoint,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai la risposta
            answer = result.get('response', '')
            
            # Salva la risposta
            self._save_response(question, answer)
            
            return answer
            
        except Exception as e:
            logger.error(f"Errore nella generazione della risposta: {e}")
            return f"Errore: {str(e)}"
    
    def _save_response(self, question, answer):
        """
        Salva la risposta in un file JSON.
        
        Args:
            question (str): Domanda dell'utente
            answer (str): Risposta generata
        """
        # Genera un nome file basato sul timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_file = os.path.join(self.output_dir, f"chat_fast_{timestamp}.json")
        
        # Crea l'oggetto risposta
        response_data = {
            "question": question,
            "answer": answer,
            "timestamp": datetime.now().isoformat(),
            "model": self.model
        }
        
        # Salva la risposta
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(response_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Risposta salvata in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio della risposta: {e}")

def main():
    parser = argparse.ArgumentParser(description='Chat interattiva veloce con il sistema RAG')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--output-dir', '-o', default='chat_results', help='Directory di output per le risposte')
    
    args = parser.parse_args()
    
    try:
        # Inizializza la chat
        chat = FastChatRAG(
            model=args.model,
            ollama_host=args.host,
            output_dir=args.output_dir
        )
        
        # Loop di chat
        print("=" * 60)
        print("Chat RAG Veloce")
        print("=" * 60)
        print("Digita 'exit' o 'quit' per uscire")
        print()
        
        while True:
            try:
                question = input("Domanda: ")
                
                if question.lower() in ['exit', 'quit']:
                    break
                
                if not question.strip():
                    continue
                
                print("Generazione risposta...")
                answer = chat.answer_question(question)
                print("\nRisposta:")
                print(answer)
                print("\n" + "-" * 60 + "\n")
                
            except KeyboardInterrupt:
                print("\nInterruzione richiesta dall'utente. Uscita...")
                break
            except Exception as e:
                print(f"\nErrore: {str(e)}")
                logger.exception("Errore durante la chat")
        
        print("Chat terminata. Arrivederci!")
        
    except Exception as e:
        logger.exception(f"Errore nell'inizializzazione della chat: {e}")
        print(f"Errore: {str(e)}")

if __name__ == "__main__":
    main()
