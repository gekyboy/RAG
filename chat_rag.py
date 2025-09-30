#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Chat interattiva con il sistema RAG ottimizzato.
Permette di porre domande al sistema e ricevere risposte in tempo reale.
"""

import os
import json
import logging
import argparse
import readline
from datetime import datetime

# Importa i moduli personalizzati
from tools.enhanced_retrieval import EnhancedRetriever, load_documents_from_jsonl
from tools.optimized_prompt import PromptGenerator
from tools.response_validator import ResponseValidator

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("chat_rag.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ChatRAG:
    """
    Chat interattiva con il sistema RAG ottimizzato.
    """
    
    def __init__(self, 
                 documents_path: str,
                 model: str = "llama3:8b",
                 ollama_host: str = "http://localhost:11434",
                 top_k: int = 5,
                 output_dir: str = "chat_results"):
        """
        Inizializza la chat RAG.
        
        Args:
            documents_path (str): Percorso al file JSONL contenente i documenti
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
            top_k (int): Numero di documenti da recuperare
            output_dir (str): Directory di output per le risposte
        """
        self.model = model
        self.ollama_host = ollama_host
        self.top_k = top_k
        self.output_dir = output_dir
        
        # Crea la directory di output se non esiste
        os.makedirs(output_dir, exist_ok=True)
        
        # Carica i documenti
        print(f"Caricamento documenti da {documents_path}...")
        self.documents = load_documents_from_jsonl(documents_path)
        if not self.documents:
            logger.error(f"Nessun documento caricato da {documents_path}")
            raise ValueError(f"Nessun documento caricato da {documents_path}")
        
        print(f"Caricati {len(self.documents)} documenti")
        
        # Inizializza il retriever
        print("Inizializzazione del retriever...")
        self.retriever = EnhancedRetriever(model=model, ollama_host=ollama_host)
        self.retriever.add_documents(self.documents)
        
        # Inizializza il generatore di prompt
        self.prompt_generator = PromptGenerator(model=model)
        
        # Inizializza il validatore di risposte
        self.validator = ResponseValidator(model=model, ollama_host=ollama_host)
        
        print("Sistema RAG pronto per la chat!")
        print()
    
    def answer_question(self, question: str, show_contexts: bool = False):
        """
        Risponde a una domanda.
        
        Args:
            question (str): Domanda dell'utente
            show_contexts (bool): Se mostrare i contesti recuperati
        """
        # Recupera i documenti rilevanti
        print("Ricerca documenti rilevanti...")
        contexts = self.retriever.search(question, top_k=self.top_k)
        
        # Mostra i contesti se richiesto
        if show_contexts:
            print("\nContesti recuperati:")
            for i, ctx in enumerate(contexts):
                source = ctx.get('metadata', {}).get('source', 'Sconosciuto')
                if source:
                    source = os.path.basename(source)
                page = ctx.get('metadata', {}).get('page', '')
                score = ctx.get('score', 0.0)
                
                print(f"{i+1}. {source} (pagina {page}, score: {score:.4f})")
                print(f"   {ctx.get('text', '')[:100]}...")
                print()
        
        # Genera il prompt
        prompt = self.prompt_generator.generate_prompt(question, contexts)
        
        # Genera la risposta
        print("Generazione risposta...")
        response_data = {
            "question": question,
            "contexts": contexts,
            "metadata": {
                "question_id": f"chat_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            }
        }
        
        # Invia il prompt al modello
        try:
            import requests
            response = requests.post(
                f"{self.ollama_host}/api/generate",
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
            response_data["answer"] = answer
            
            # Salva la risposta
            self._save_response(response_data)
            
            return answer
            
        except Exception as e:
            logger.error(f"Errore nella generazione della risposta: {e}")
            return f"Errore: {str(e)}"
    
    def _save_response(self, response_data):
        """
        Salva la risposta in un file JSON.
        
        Args:
            response_data (dict): Dati della risposta
        """
        # Genera un nome file basato sul timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_file = os.path.join(self.output_dir, f"chat_{timestamp}.json")
        
        # Aggiungi il timestamp
        response_data["timestamp"] = datetime.now().isoformat()
        
        # Salva la risposta
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(response_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Risposta salvata in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio della risposta: {e}")

def main():
    parser = argparse.ArgumentParser(description='Chat interattiva con il sistema RAG')
    parser.add_argument('--documents', '-d', default='data/corpus.enriched.jsonl', help='File JSONL contenente i documenti')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--top-k', '-k', type=int, default=5, help='Numero di documenti da recuperare')
    parser.add_argument('--output-dir', '-o', default='chat_results', help='Directory di output per le risposte')
    parser.add_argument('--show-contexts', '-s', action='store_true', help='Mostra i contesti recuperati')
    
    args = parser.parse_args()
    
    try:
        # Inizializza la chat
        chat = ChatRAG(
            documents_path=args.documents,
            model=args.model,
            ollama_host=args.host,
            top_k=args.top_k,
            output_dir=args.output_dir
        )
        
        # Loop di chat
        print("=" * 60)
        print("Chat RAG Ottimizzata")
        print("=" * 60)
        print("Digita 'exit' o 'quit' per uscire")
        print("Digita 'contexts on' o 'contexts off' per mostrare/nascondere i contesti")
        print()
        
        show_contexts = args.show_contexts
        
        while True:
            try:
                question = input("Domanda: ")
                
                if question.lower() in ['exit', 'quit']:
                    break
                elif question.lower() == 'contexts on':
                    show_contexts = True
                    print("Visualizzazione contesti attivata")
                    continue
                elif question.lower() == 'contexts off':
                    show_contexts = False
                    print("Visualizzazione contesti disattivata")
                    continue
                
                if not question.strip():
                    continue
                
                answer = chat.answer_question(question, show_contexts)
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
