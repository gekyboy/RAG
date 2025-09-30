#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il chunking di testo.
Implementa diverse strategie di chunking: semplice, sovrapposto, semantico e ibrido.
"""

import re
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger

logger = get_component_logger("ingest.chunking")

@dataclass
class TextChunk:
    """Rappresentazione di un chunk di testo."""
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Posizione nel testo originale
    start_char: int = 0
    end_char: int = 0
    
    # Informazioni semantiche
    title: Optional[str] = None
    key_concepts: List[str] = field(default_factory=list)
    
    @property
    def size(self) -> int:
        """Ottiene la dimensione del chunk."""
        return len(self.text)


class TextChunker:
    """
    Classe base per il chunking di testo.
    """
    
    def __init__(
        self, 
        chunk_size: int = 800, 
        chunk_overlap: int = 200,
        min_chunk_size: int = 100,
        max_chunk_size: int = 1500
    ):
        """
        Inizializza il chunker.
        
        Args:
            chunk_size: Dimensione target dei chunk
            chunk_overlap: Sovrapposizione tra chunk consecutivi
            min_chunk_size: Dimensione minima dei chunk
            max_chunk_size: Dimensione massima dei chunk
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        
        logger.info(f"TextChunker inizializzato: chunk_size={chunk_size}, chunk_overlap={chunk_overlap}, min_chunk_size={min_chunk_size}, max_chunk_size={max_chunk_size}")
    
    def create_chunks(
        self, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Crea chunk da un testo.
        
        Args:
            text: Testo da dividere in chunk
            metadata: Metadati da associare ai chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        if not text:
            logger.warning("Testo vuoto, nessun chunk creato")
            return []
        
        # Crea i chunk
        chunks = self._chunk_text(text)
        
        # Aggiungi i metadati
        for chunk in chunks:
            if metadata:
                # Copia i metadati per evitare riferimenti condivisi
                chunk.metadata.update(metadata.copy())
        
        logger.info(f"Creati {len(chunks)} chunk da un testo di {len(text)} caratteri")
        return chunks
    
    def _chunk_text(self, text: str) -> List[TextChunk]:
        """
        Divide il testo in chunk.
        
        Args:
            text: Testo da dividere in chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        # Implementazione di base: chunking con sovrapposizione
        chunks = []
        
        # Se il testo è più corto della dimensione minima, restituisci un solo chunk
        if len(text) <= self.min_chunk_size:
            return [TextChunk(
                text=text,
                start_char=0,
                end_char=len(text)
            )]
        
        # Dividi il testo in chunk
        start = 0
        while start < len(text):
            # Calcola la fine del chunk
            end = start + self.chunk_size
            
            # Se siamo vicini alla fine, prendi tutto il testo rimanente
            if end >= len(text) - self.min_chunk_size:
                end = len(text)
            else:
                # Cerca un punto di interruzione naturale
                end = self._find_break_point(text, end)
            
            # Crea il chunk
            chunk = TextChunk(
                text=text[start:end],
                start_char=start,
                end_char=end
            )
            
            # Aggiungi il chunk alla lista
            chunks.append(chunk)
            
            # Aggiorna il punto di inizio per il prossimo chunk
            start = end - self.chunk_overlap
            
            # Assicurati che il punto di inizio sia valido
            if start < 0:
                start = 0
        
        return chunks
    
    def _find_break_point(self, text: str, position: int) -> int:
        """
        Trova un punto di interruzione naturale vicino alla posizione specificata.
        
        Args:
            text: Testo da analizzare
            position: Posizione target
            
        Returns:
            int: Posizione del punto di interruzione
        """
        # Cerca un punto di interruzione naturale (fine paragrafo, frase, ecc.)
        # Cerca prima un paragrafo
        for i in range(min(position + 100, len(text) - 1), max(position - 100, 0), -1):
            if text[i] == '\n' and (i + 1 >= len(text) or text[i + 1] == '\n'):
                return i + 2  # Salta i caratteri di newline
        
        # Cerca una frase
        for i in range(min(position + 50, len(text) - 1), max(position - 50, 0), -1):
            if text[i] in ['.', '!', '?'] and (i + 1 >= len(text) or text[i + 1] == ' ' or text[i + 1] == '\n'):
                return i + 1
        
        # Cerca uno spazio
        for i in range(min(position + 20, len(text) - 1), max(position - 20, 0), -1):
            if text[i] == ' ':
                return i + 1
        
        # Se non troviamo un punto di interruzione naturale, usa la posizione originale
        return position


class SentenceChunker(TextChunker):
    """
    Chunker che rispetta i confini delle frasi.
    """
    
    def _chunk_text(self, text: str) -> List[TextChunk]:
        """
        Divide il testo in chunk rispettando i confini delle frasi.
        
        Args:
            text: Testo da dividere in chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        # Dividi il testo in frasi
        sentences = self._split_into_sentences(text)
        
        # Raggruppa le frasi in chunk
        chunks = []
        current_chunk = ""
        current_start = 0
        
        for sentence in sentences:
            # Se il chunk corrente più la nuova frase supera la dimensione massima
            # e il chunk corrente non è vuoto, aggiungi il chunk alla lista
            if len(current_chunk) + len(sentence) > self.max_chunk_size and current_chunk:
                chunks.append(TextChunk(
                    text=current_chunk,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk)
                ))
                
                # Inizia un nuovo chunk con sovrapposizione
                overlap_text = self._get_overlap_text(current_chunk)
                current_chunk = overlap_text + sentence
                current_start = current_start + len(current_chunk) - len(overlap_text) - len(sentence)
            else:
                # Aggiungi la frase al chunk corrente
                current_chunk += sentence
            
            # Se il chunk corrente supera la dimensione target e non siamo alla fine
            # aggiungi il chunk alla lista e inizia un nuovo chunk
            if len(current_chunk) >= self.chunk_size:
                chunks.append(TextChunk(
                    text=current_chunk,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk)
                ))
                
                # Inizia un nuovo chunk con sovrapposizione
                overlap_text = self._get_overlap_text(current_chunk)
                current_chunk = overlap_text
                current_start = current_start + len(current_chunk) - len(overlap_text)
        
        # Aggiungi l'ultimo chunk se non è vuoto
        if current_chunk:
            chunks.append(TextChunk(
                text=current_chunk,
                start_char=current_start,
                end_char=current_start + len(current_chunk)
            ))
        
        return chunks
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Divide il testo in frasi.
        
        Args:
            text: Testo da dividere in frasi
            
        Returns:
            List[str]: Lista di frasi
        """
        # Pattern per dividere il testo in frasi
        pattern = r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?|\!)\s'
        sentences = re.split(pattern, text)
        
        # Assicurati che ogni frase termini con uno spazio
        for i in range(len(sentences)):
            if sentences[i] and not sentences[i].endswith(' '):
                sentences[i] += ' '
        
        return sentences
    
    def _get_overlap_text(self, text: str) -> str:
        """
        Ottiene il testo di sovrapposizione dalla fine del chunk.
        
        Args:
            text: Testo del chunk
            
        Returns:
            str: Testo di sovrapposizione
        """
        # Prendi gli ultimi N caratteri, dove N è la sovrapposizione
        if len(text) <= self.chunk_overlap:
            return text
        
        overlap_text = text[-self.chunk_overlap:]
        
        # Cerca l'inizio di una frase
        match = re.search(r'(?<=\.|\?|\!)\s+', overlap_text)
        if match:
            # Prendi il testo dalla prima frase completa
            return overlap_text[match.end():]
        
        return overlap_text


class ParagraphChunker(TextChunker):
    """
    Chunker che rispetta i confini dei paragrafi.
    """
    
    def _chunk_text(self, text: str) -> List[TextChunk]:
        """
        Divide il testo in chunk rispettando i confini dei paragrafi.
        
        Args:
            text: Testo da dividere in chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        # Dividi il testo in paragrafi
        paragraphs = self._split_into_paragraphs(text)
        
        # Raggruppa i paragrafi in chunk
        chunks = []
        current_chunk = ""
        current_start = 0
        
        for paragraph in paragraphs:
            # Se il paragrafo è più grande della dimensione massima, dividilo
            if len(paragraph) > self.max_chunk_size:
                # Aggiungi il chunk corrente se non è vuoto
                if current_chunk:
                    chunks.append(TextChunk(
                        text=current_chunk,
                        start_char=current_start,
                        end_char=current_start + len(current_chunk)
                    ))
                    current_chunk = ""
                
                # Dividi il paragrafo in frasi
                sentence_chunker = SentenceChunker(
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap,
                    min_chunk_size=self.min_chunk_size,
                    max_chunk_size=self.max_chunk_size
                )
                paragraph_chunks = sentence_chunker._chunk_text(paragraph)
                
                # Aggiungi i chunk del paragrafo
                for chunk in paragraph_chunks:
                    chunks.append(TextChunk(
                        text=chunk.text,
                        start_char=current_start + chunk.start_char,
                        end_char=current_start + chunk.end_char
                    ))
                
                # Aggiorna il punto di inizio
                current_start += len(paragraph)
                continue
            
            # Se il chunk corrente più il nuovo paragrafo supera la dimensione massima
            # e il chunk corrente non è vuoto, aggiungi il chunk alla lista
            if len(current_chunk) + len(paragraph) > self.max_chunk_size and current_chunk:
                chunks.append(TextChunk(
                    text=current_chunk,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk)
                ))
                
                # Inizia un nuovo chunk
                current_chunk = paragraph
                current_start = current_start + len(current_chunk) - len(paragraph)
            else:
                # Aggiungi il paragrafo al chunk corrente
                current_chunk += paragraph
            
            # Se il chunk corrente supera la dimensione target e non siamo alla fine
            # aggiungi il chunk alla lista e inizia un nuovo chunk
            if len(current_chunk) >= self.chunk_size:
                chunks.append(TextChunk(
                    text=current_chunk,
                    start_char=current_start,
                    end_char=current_start + len(current_chunk)
                ))
                
                # Inizia un nuovo chunk con sovrapposizione
                overlap_paragraphs = self._get_overlap_paragraphs(current_chunk)
                current_chunk = overlap_paragraphs
                current_start = current_start + len(current_chunk) - len(overlap_paragraphs)
        
        # Aggiungi l'ultimo chunk se non è vuoto
        if current_chunk:
            chunks.append(TextChunk(
                text=current_chunk,
                start_char=current_start,
                end_char=current_start + len(current_chunk)
            ))
        
        return chunks
    
    def _split_into_paragraphs(self, text: str) -> List[str]:
        """
        Divide il testo in paragrafi.
        
        Args:
            text: Testo da dividere in paragrafi
            
        Returns:
            List[str]: Lista di paragrafi
        """
        # Dividi il testo in paragrafi
        paragraphs = re.split(r'\n\s*\n', text)
        
        # Assicurati che ogni paragrafo termini con due newline
        for i in range(len(paragraphs)):
            if paragraphs[i] and not paragraphs[i].endswith('\n\n'):
                paragraphs[i] = paragraphs[i].rstrip() + '\n\n'
        
        return paragraphs
    
    def _get_overlap_paragraphs(self, text: str) -> str:
        """
        Ottiene i paragrafi di sovrapposizione dalla fine del chunk.
        
        Args:
            text: Testo del chunk
            
        Returns:
            str: Paragrafi di sovrapposizione
        """
        # Dividi il testo in paragrafi
        paragraphs = self._split_into_paragraphs(text)
        
        # Calcola quanti paragrafi includere nella sovrapposizione
        overlap_size = 0
        overlap_paragraphs = []
        
        for paragraph in reversed(paragraphs):
            overlap_paragraphs.insert(0, paragraph)
            overlap_size += len(paragraph)
            
            if overlap_size >= self.chunk_overlap:
                break
        
        return ''.join(overlap_paragraphs)


class RecursiveChunker(TextChunker):
    """
    Chunker che utilizza un approccio ricorsivo per dividere il testo.
    """
    
    def _chunk_text(self, text: str) -> List[TextChunk]:
        """
        Divide il testo in chunk utilizzando un approccio ricorsivo.
        
        Args:
            text: Testo da dividere in chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        # Se il testo è più corto della dimensione massima, restituisci un solo chunk
        if len(text) <= self.max_chunk_size:
            return [TextChunk(
                text=text,
                start_char=0,
                end_char=len(text)
            )]
        
        # Cerca di dividere il testo in sezioni
        sections = self._split_into_sections(text)
        
        # Se abbiamo trovato sezioni, elaborale ricorsivamente
        if len(sections) > 1:
            chunks = []
            current_start = 0
            
            for section in sections:
                # Elabora ricorsivamente la sezione
                section_chunks = self._chunk_text(section)
                
                # Aggiungi i chunk della sezione
                for chunk in section_chunks:
                    chunks.append(TextChunk(
                        text=chunk.text,
                        start_char=current_start + chunk.start_char,
                        end_char=current_start + chunk.end_char
                    ))
                
                # Aggiorna il punto di inizio
                current_start += len(section)
            
            return chunks
        
        # Se non abbiamo trovato sezioni, prova a dividere in paragrafi
        paragraph_chunker = ParagraphChunker(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            min_chunk_size=self.min_chunk_size,
            max_chunk_size=self.max_chunk_size
        )
        
        return paragraph_chunker._chunk_text(text)
    
    def _split_into_sections(self, text: str) -> List[str]:
        """
        Divide il testo in sezioni in base a pattern di intestazione.
        
        Args:
            text: Testo da dividere in sezioni
            
        Returns:
            List[str]: Lista di sezioni
        """
        # Pattern per le intestazioni
        header_patterns = [
            # Titoli numerati (es. "1. Introduzione", "1.1 Contesto")
            r'\n\s*\d+(\.\d+)*\s+[A-Z]',
            # Titoli in maiuscolo
            r'\n\s*[A-Z][A-Z\s]+\n',
            # Titoli con markdown (es. "# Titolo", "## Sottotitolo")
            r'\n\s*#+\s+',
            # Titoli con asterischi (es. "* Titolo", "** Sottotitolo")
            r'\n\s*\*+\s+',
            # Titoli con trattini (es. "- Titolo", "-- Sottotitolo")
            r'\n\s*-+\s+'
        ]
        
        # Cerca le intestazioni
        splits = []
        for pattern in header_patterns:
            matches = list(re.finditer(pattern, text))
            splits.extend([(m.start(), pattern) for m in matches])
        
        # Se non abbiamo trovato intestazioni, restituisci il testo intero
        if not splits:
            return [text]
        
        # Ordina i punti di divisione
        splits.sort()
        
        # Dividi il testo in sezioni
        sections = []
        start = 0
        
        for pos, _ in splits:
            # Aggiungi la sezione
            sections.append(text[start:pos])
            start = pos
        
        # Aggiungi l'ultima sezione
        sections.append(text[start:])
        
        return sections


def create_chunker(
    strategy: str = "hybrid",
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    min_chunk_size: int = 100,
    max_chunk_size: int = 1500
) -> TextChunker:
    """
    Crea un chunker in base alla strategia specificata.
    
    Args:
        strategy: Strategia di chunking ('simple', 'sentence', 'paragraph', 'recursive', 'hybrid')
        chunk_size: Dimensione target dei chunk
        chunk_overlap: Sovrapposizione tra chunk consecutivi
        min_chunk_size: Dimensione minima dei chunk
        max_chunk_size: Dimensione massima dei chunk
        
    Returns:
        TextChunker: Chunker configurato
    """
    if strategy == "simple":
        return TextChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )
    elif strategy == "sentence":
        return SentenceChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )
    elif strategy == "paragraph":
        return ParagraphChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )
    elif strategy == "recursive":
        return RecursiveChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )
    elif strategy == "hybrid":
        # Il chunking ibrido è implementato in semantic_chunking.py
        # Qui utilizziamo RecursiveChunker come fallback
        return RecursiveChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )
    else:
        logger.warning(f"Strategia di chunking non riconosciuta: {strategy}. Utilizzo 'recursive'.")
        return RecursiveChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size
        )


def chunk_text(
    text: str,
    strategy: str = "hybrid",
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    min_chunk_size: int = 100,
    max_chunk_size: int = 1500,
    metadata: Optional[Dict[str, Any]] = None
) -> List[TextChunk]:
    """
    Divide un testo in chunk.
    
    Args:
        text: Testo da dividere in chunk
        strategy: Strategia di chunking ('simple', 'sentence', 'paragraph', 'recursive', 'hybrid')
        chunk_size: Dimensione target dei chunk
        chunk_overlap: Sovrapposizione tra chunk consecutivi
        min_chunk_size: Dimensione minima dei chunk
        max_chunk_size: Dimensione massima dei chunk
        metadata: Metadati da associare ai chunk
        
    Returns:
        List[TextChunk]: Lista di chunk
    """
    chunker = create_chunker(
        strategy=strategy,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        min_chunk_size=min_chunk_size,
        max_chunk_size=max_chunk_size
    )
    
    return chunker.create_chunks(text, metadata)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Testo di esempio
    text = """
    # Introduzione
    
    Questo è un testo di esempio per il chunking. Il chunking è un processo importante per la preparazione dei dati per i modelli di linguaggio.
    
    ## Motivazione
    
    Il chunking è necessario perché i modelli di linguaggio hanno una finestra di contesto limitata. Dividendo il testo in chunk più piccoli, possiamo elaborare documenti più lunghi.
    
    ## Approcci
    
    Esistono diversi approcci al chunking:
    
    1. Chunking semplice: divide il testo in chunk di dimensione fissa.
    2. Chunking con sovrapposizione: divide il testo in chunk di dimensione fissa, ma con sovrapposizione tra chunk consecutivi.
    3. Chunking semantico: divide il testo in base al significato, cercando di mantenere insieme le informazioni correlate.
    4. Chunking ibrido: combina approcci strutturali e semantici.
    
    # Implementazione
    
    In questo modulo, implementiamo diverse strategie di chunking:
    
    - TextChunker: chunking di base con sovrapposizione
    - SentenceChunker: rispetta i confini delle frasi
    - ParagraphChunker: rispetta i confini dei paragrafi
    - RecursiveChunker: approccio ricorsivo per documenti strutturati
    
    ## Configurazione
    
    Ogni chunker può essere configurato con i seguenti parametri:
    
    - chunk_size: dimensione target dei chunk
    - chunk_overlap: sovrapposizione tra chunk consecutivi
    - min_chunk_size: dimensione minima dei chunk
    - max_chunk_size: dimensione massima dei chunk
    
    # Conclusioni
    
    Il chunking è un passo fondamentale nel processo di RAG (Retrieval-Augmented Generation). La scelta della strategia di chunking può influenzare significativamente la qualità dei risultati.
    """
    
    # Crea i chunk con diverse strategie
    strategies = ["simple", "sentence", "paragraph", "recursive", "hybrid"]
    
    for strategy in strategies:
        chunks = chunk_text(text, strategy=strategy)
        print(f"\nStrategia: {strategy}")
        print(f"Numero di chunk: {len(chunks)}")
        
        for i, chunk in enumerate(chunks):
            print(f"  Chunk {i+1}: {len(chunk.text)} caratteri")
            print(f"    Inizio: {chunk.text[:50]}...")
            print(f"    Fine: ...{chunk.text[-50:]}")
