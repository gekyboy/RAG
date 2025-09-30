#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Chat interattiva avanzata con il sistema RAG ottimizzato.
Utilizza risultati precalcolati e permette di confrontare le risposte con i risultati ottimizzati.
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
        logging.FileHandler("chat_rag_enhanced.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EnhancedChatRAG:
    """
    Chat interattiva avanzata con il sistema RAG ottimizzato.
    """
    
    def __init__(self, 
                 results_dir: str = "results_llama",
                 model: str = "llama3:8b",
                 ollama_host: str = "http://localhost:11434",
                 output_dir: str = "chat_results"):
        """
        Inizializza la chat RAG avanzata.
        
        Args:
            results_dir (str): Directory contenente i risultati precalcolati
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
            output_dir (str): Directory di output per le risposte
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        self.results_dir = results_dir
        self.output_dir = output_dir
        self.cached_results = {}
        
        # Crea la directory di output se non esiste
        os.makedirs(output_dir, exist_ok=True)
        
        # Carica i risultati precalcolati
        self._load_cached_results()
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Generazione di risposte non disponibile")
            self.ollama_available = False
        
        print("Sistema RAG avanzato pronto per la chat!")
        print()
    
    def _load_cached_results(self):
        """
        Carica i risultati precalcolati.
        """
        if not os.path.exists(self.results_dir):
            logger.warning(f"Directory {self.results_dir} non trovata")
            return
        
        # Carica tutti i file JSON nella directory
        for filename in os.listdir(self.results_dir):
            if filename.endswith('.json'):
                try:
                    with open(os.path.join(self.results_dir, filename), 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        question = data.get('question', '')
                        if question:
                            self.cached_results[question.lower()] = data
                except Exception as e:
                    logger.error(f"Errore nel caricamento di {filename}: {e}")
        
        logger.info(f"Caricati {len(self.cached_results)} risultati precalcolati")
        print(f"Caricati {len(self.cached_results)} risultati precalcolati")
    
    def get_cached_answer(self, question: str):
        """
        Ottiene una risposta dai risultati precalcolati.
        
        Args:
            question (str): Domanda dell'utente
            
        Returns:
            dict: Dati della risposta o None se non trovata
        """
        return self.cached_results.get(question.lower())
    
    def answer_question(self, question: str, use_cache: bool = True):
        """
        Risponde a una domanda utilizzando i risultati precalcolati o Ollama.
        
        Args:
            question (str): Domanda dell'utente
            use_cache (bool): Se utilizzare i risultati precalcolati
            
        Returns:
            dict: Dati della risposta
        """
        # Cerca nei risultati precalcolati
        if use_cache:
            cached_result = self.get_cached_answer(question)
            if cached_result:
                logger.info(f"Risposta trovata nei risultati precalcolati")
                return {
                    "question": question,
                    "answer": cached_result.get('answer', ''),
                    "source": "cached",
                    "contexts": cached_result.get('contexts', []),
                    "validation": cached_result.get('validation', {})
                }
        
        # Se non trovata nei risultati precalcolati o use_cache è False, genera una risposta con Ollama
        if self.ollama_available:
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
                response_data = {
                    "question": question,
                    "answer": answer,
                    "source": "ollama",
                    "contexts": [],
                    "validation": {"valid": None}
                }
                
                self._save_response(response_data)
                
                return response_data
                
            except Exception as e:
                logger.error(f"Errore nella generazione della risposta: {e}")
                return {
                    "question": question,
                    "answer": f"Errore: {str(e)}",
                    "source": "error",
                    "contexts": [],
                    "validation": {"valid": False}
                }
        else:
            return {
                "question": question,
                "answer": "Errore: Ollama non disponibile",
                "source": "error",
                "contexts": [],
                "validation": {"valid": False}
            }
    
    def _save_response(self, response_data):
        """
        Salva la risposta in un file JSON.
        
        Args:
            response_data (dict): Dati della risposta
        """
        # Genera un nome file basato sul timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_file = os.path.join(self.output_dir, f"chat_enhanced_{timestamp}.json")
        
        # Aggiungi il timestamp
        response_data["timestamp"] = datetime.now().isoformat()
        response_data["model"] = self.model
        
        # Salva la risposta
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(response_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Risposta salvata in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio della risposta: {e}")

def format_contexts(contexts):
    """
    Formatta i contesti per la visualizzazione.
    
    Args:
        contexts (list): Lista di contesti
        
    Returns:
        str: Contesti formattati
    """
    if not contexts:
        return "Nessun contesto disponibile"
    
    formatted = []
    for i, ctx in enumerate(contexts[:3]):  # Mostra solo i primi 3 contesti
        source = ctx.get('metadata', {}).get('source', 'Sconosciuto')
        if source:
            source = os.path.basename(source)
        page = ctx.get('metadata', {}).get('page', '')
        score = ctx.get('score', 0.0)
        
        text = ctx.get('text', '')
        if len(text) > 200:
            text = text[:200] + "..."
        
        formatted.append(f"[{i+1}] {source} (pagina {page}, score: {score:.4f})\n{text}\n")
    
    if len(contexts) > 3:
        formatted.append(f"... e altri {len(contexts) - 3} contesti")
    
    return "\n".join(formatted)

def main():
    parser = argparse.ArgumentParser(description='Chat interattiva avanzata con il sistema RAG')
    parser.add_argument('--results-dir', '-r', default='results_llama', help='Directory contenente i risultati precalcolati')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--output-dir', '-o', default='chat_results', help='Directory di output per le risposte')
    parser.add_argument('--no-cache', action='store_true', help='Non utilizzare i risultati precalcolati')
    parser.add_argument('--show-contexts', '-s', action='store_true', help='Mostra i contesti recuperati')
    
    args = parser.parse_args()
    
    try:
        # Inizializza la chat
        chat = EnhancedChatRAG(
            results_dir=args.results_dir,
            model=args.model,
            ollama_host=args.host,
            output_dir=args.output_dir
        )
        
        # Loop di chat
        print("=" * 60)
        print("Chat RAG Avanzata")
        print("=" * 60)
        print("Digita 'exit' o 'quit' per uscire")
        print("Digita 'cache on' o 'cache off' per attivare/disattivare l'uso dei risultati precalcolati")
        print("Digita 'contexts on' o 'contexts off' per mostrare/nascondere i contesti")
        print()
        
        use_cache = not args.no_cache
        show_contexts = args.show_contexts
        
        while True:
            try:
                question = input("Domanda: ")
                
                if question.lower() in ['exit', 'quit']:
                    break
                elif question.lower() == 'cache on':
                    use_cache = True
                    print("Uso dei risultati precalcolati attivato")
                    continue
                elif question.lower() == 'cache off':
                    use_cache = False
                    print("Uso dei risultati precalcolati disattivato")
                    continue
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
                
                print("Generazione risposta...")
                result = chat.answer_question(question, use_cache)
                
                print("\nRisposta:")
                print(result['answer'])
                
                if result['source'] == 'cached':
                    print("\n[Risposta dai risultati precalcolati ottimizzati]")
                    
                    if show_contexts and result.get('contexts'):
                        print("\nContesti utilizzati:")
                        print(format_contexts(result['contexts']))
                    
                    validation = result.get('validation', {})
                    if validation:
                        valid = validation.get('valid', None)
                        if valid is True:
                            print("\n[Risposta validata: Contiene tutti i termini richiesti]")
                        elif valid is False:
                            print("\n[Risposta non validata: Termini mancanti]")
                            missing = validation.get('missing_terms', [])
                            if missing:
                                print(f"Termini mancanti: {', '.join(missing)}")
                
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
