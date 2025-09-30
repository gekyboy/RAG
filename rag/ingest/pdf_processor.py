#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per l'estrazione di testo da documenti PDF.
Supporta estrazione strutturata e OCR per documenti scansionati.
"""

import os
import re
import fitz  # PyMuPDF
import logging
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger

logger = get_component_logger("ingest.pdf")

@dataclass
class PDFPage:
    """Rappresentazione di una pagina PDF."""
    page_num: int
    text: str
    blocks: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PDFDocument:
    """Rappresentazione di un documento PDF."""
    path: str
    pages: List[PDFPage] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def text(self) -> str:
        """Ottiene il testo completo del documento."""
        return "\n\n".join(page.text for page in self.pages)
    
    @property
    def num_pages(self) -> int:
        """Ottiene il numero di pagine del documento."""
        return len(self.pages)


class PDFProcessor:
    """
    Classe per l'estrazione di testo da documenti PDF.
    Supporta estrazione strutturata e OCR per documenti scansionati.
    """
    
    def __init__(
        self, 
        ocr_enabled: bool = False, 
        ocr_language: str = "ita+eng", 
        extract_images: bool = False,
        extract_tables: bool = False,
        min_line_length: int = 1,
        detect_headers: bool = True,
        detect_page_numbers: bool = True
    ):
        """
        Inizializza il processore PDF.
        
        Args:
            ocr_enabled: Se True, utilizza OCR per i documenti scansionati
            ocr_language: Lingua per l'OCR
            extract_images: Se True, estrae le immagini dal PDF
            extract_tables: Se True, estrae le tabelle dal PDF
            min_line_length: Lunghezza minima delle linee da estrarre
            detect_headers: Se True, rileva gli header
            detect_page_numbers: Se True, rileva i numeri di pagina
        """
        self.ocr_enabled = ocr_enabled
        self.ocr_language = ocr_language
        self.extract_images = extract_images
        self.extract_tables = extract_tables
        self.min_line_length = min_line_length
        self.detect_headers = detect_headers
        self.detect_page_numbers = detect_page_numbers
        
        # Inizializza OCR se abilitato
        if self.ocr_enabled:
            try:
                import pytesseract
                self.pytesseract = pytesseract
                logger.info(f"OCR abilitato con lingua: {ocr_language}")
            except ImportError:
                logger.warning("Impossibile importare pytesseract. OCR disabilitato.")
                self.ocr_enabled = False
        
        logger.info(f"PDFProcessor inizializzato: ocr_enabled={ocr_enabled}, extract_images={extract_images}, extract_tables={extract_tables}")
    
    def process_file(self, pdf_path: str) -> PDFDocument:
        """
        Processa un file PDF.
        
        Args:
            pdf_path: Percorso del file PDF
            
        Returns:
            PDFDocument: Documento PDF elaborato
        """
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"File non trovato: {pdf_path}")
        
        try:
            # Apri il documento PDF
            doc = fitz.open(pdf_path)
            
            # Estrai i metadati
            metadata = self._extract_metadata(doc)
            
            # Crea il documento
            pdf_document = PDFDocument(
                path=pdf_path,
                metadata=metadata
            )
            
            # Processa ogni pagina
            for page_num, page in enumerate(doc):
                pdf_page = self._process_page(page, page_num)
                pdf_document.pages.append(pdf_page)
            
            logger.info(f"Processato PDF: {pdf_path} ({len(pdf_document.pages)} pagine)")
            return pdf_document
        
        except Exception as e:
            logger.error(f"Errore nel processamento di {pdf_path}: {e}")
            raise
    
    def _extract_metadata(self, doc: fitz.Document) -> Dict[str, Any]:
        """
        Estrae i metadati da un documento PDF.
        
        Args:
            doc: Documento PDF
            
        Returns:
            Dict[str, Any]: Metadati del documento
        """
        metadata = {}
        
        # Metadati standard
        for key in ["title", "author", "subject", "keywords", "creator", "producer", "creationDate", "modDate"]:
            value = doc.metadata.get(key)
            if value:
                metadata[key] = value
        
        # Informazioni sul documento
        metadata["page_count"] = len(doc)
        metadata["file_size"] = os.path.getsize(doc.name) if doc.name else 0
        
        # Estrai il nome del file
        if doc.name:
            metadata["filename"] = os.path.basename(doc.name)
            metadata["extension"] = os.path.splitext(doc.name)[1].lower()
        
        # Estrai il codice del documento dal nome del file
        if doc.name:
            filename = os.path.basename(doc.name)
            # Pattern per codici come IL-08_21, PS-06_01, ecc.
            doc_code_match = re.search(r'(IL|PS|MR|WO)-(\d+)[_-](\d+)', filename)
            if doc_code_match:
                doc_type = doc_code_match.group(1)
                chapter = doc_code_match.group(2)
                doc_number = doc_code_match.group(3)
                
                metadata["doc_type"] = doc_type
                metadata["chapter"] = chapter
                metadata["doc_number"] = doc_number
                metadata["doc_code"] = f"{doc_type}-{chapter}_{doc_number}"
            
            # Cerca la revisione (es. Rev01, Rev.02, ecc.)
            rev_match = re.search(r'Rev\.?(\d+)', filename, re.IGNORECASE)
            if rev_match:
                metadata["revision"] = rev_match.group(1)
        
        return metadata
    
    def _process_page(self, page: fitz.Page, page_num: int) -> PDFPage:
        """
        Processa una pagina PDF.
        
        Args:
            page: Pagina PDF
            page_num: Numero della pagina
            
        Returns:
            PDFPage: Pagina PDF elaborata
        """
        # Estrai il testo
        text = page.get_text()
        
        # Se il testo è vuoto o troppo corto e OCR è abilitato, prova con OCR
        if self.ocr_enabled and (not text or len(text.strip()) < 50):
            text = self._ocr_page(page)
        
        # Estrai i blocchi di testo
        blocks = self._extract_blocks(page)
        
        # Estrai le immagini se richiesto
        images = []
        if self.extract_images:
            images = self._extract_images(page)
        
        # Crea la pagina
        pdf_page = PDFPage(
            page_num=page_num,
            text=text,
            blocks=blocks,
            images=images,
            metadata={
                "page_num": page_num,
                "width": page.rect.width,
                "height": page.rect.height,
                "rotation": page.rotation
            }
        )
        
        return pdf_page
    
    def _extract_blocks(self, page: fitz.Page) -> List[Dict[str, Any]]:
        """
        Estrae i blocchi di testo da una pagina.
        
        Args:
            page: Pagina PDF
            
        Returns:
            List[Dict[str, Any]]: Lista di blocchi di testo
        """
        blocks = []
        
        # Estrai i blocchi di testo
        for block in page.get_text("dict")["blocks"]:
            if "lines" not in block:
                continue
            
            block_text = ""
            for line in block["lines"]:
                if "spans" not in line:
                    continue
                
                line_text = ""
                for span in line["spans"]:
                    line_text += span["text"]
                
                if line_text.strip() and len(line_text.strip()) >= self.min_line_length:
                    block_text += line_text + "\n"
            
            if block_text.strip():
                blocks.append({
                    "text": block_text.strip(),
                    "bbox": block["bbox"],
                    "type": block["type"],
                    "is_header": self._is_header(block) if self.detect_headers else False,
                    "is_page_number": self._is_page_number(block_text) if self.detect_page_numbers else False
                })
        
        return blocks
    
    def _is_header(self, block: Dict[str, Any]) -> bool:
        """
        Verifica se un blocco è un header.
        
        Args:
            block: Blocco di testo
            
        Returns:
            bool: True se il blocco è un header
        """
        # Verifica se il blocco è nella parte alta della pagina
        if block["bbox"][1] < 100:
            return True
        
        # Verifica se il blocco ha un font più grande
        if "lines" in block and block["lines"]:
            for line in block["lines"]:
                if "spans" in line and line["spans"]:
                    for span in line["spans"]:
                        if span.get("size", 0) > 12:  # Font size > 12
                            return True
        
        return False
    
    def _is_page_number(self, text: str) -> bool:
        """
        Verifica se un testo è un numero di pagina.
        
        Args:
            text: Testo da verificare
            
        Returns:
            bool: True se il testo è un numero di pagina
        """
        # Verifica se il testo è un numero
        text = text.strip()
        if text.isdigit() and len(text) <= 4:
            return True
        
        # Verifica formati come "Pagina 1 di 10"
        if re.match(r'^(page|pagina|p\.)\s*\d+(\s*(of|di)\s*\d+)?$', text, re.IGNORECASE):
            return True
        
        return False
    
    def _extract_images(self, page: fitz.Page) -> List[Dict[str, Any]]:
        """
        Estrae le immagini da una pagina.
        
        Args:
            page: Pagina PDF
            
        Returns:
            List[Dict[str, Any]]: Lista di immagini
        """
        images = []
        
        # Estrai le immagini
        for img_index, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            
            try:
                base_image = page.parent.extract_image(xref)
                if base_image:
                    images.append({
                        "index": img_index,
                        "bbox": img[1:5],
                        "width": base_image["width"],
                        "height": base_image["height"],
                        "xref": xref
                    })
            except Exception as e:
                logger.warning(f"Errore nell'estrazione dell'immagine {xref}: {e}")
        
        return images
    
    def _ocr_page(self, page: fitz.Page) -> str:
        """
        Esegue OCR su una pagina.
        
        Args:
            page: Pagina PDF
            
        Returns:
            str: Testo estratto con OCR
        """
        if not self.ocr_enabled or not hasattr(self, 'pytesseract'):
            return ""
        
        try:
            # Renderizza la pagina come immagine
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            
            # Converti in formato PIL
            from PIL import Image
            import io
            img = Image.open(io.BytesIO(pix.tobytes()))
            
            # Esegui OCR
            text = self.pytesseract.image_to_string(img, lang=self.ocr_language)
            
            return text
        
        except Exception as e:
            logger.error(f"Errore nell'OCR: {e}")
            return ""


def extract_text_from_pdf(
    pdf_path: str,
    ocr_enabled: bool = False,
    ocr_language: str = "ita+eng"
) -> Dict[str, Any]:
    """
    Estrae il testo da un file PDF.
    
    Args:
        pdf_path: Percorso del file PDF
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        ocr_language: Lingua per l'OCR
        
    Returns:
        Dict[str, Any]: Dizionario con il testo estratto e i metadati
    """
    processor = PDFProcessor(
        ocr_enabled=ocr_enabled,
        ocr_language=ocr_language
    )
    
    document = processor.process_file(pdf_path)
    
    return {
        "text": document.text,
        "metadata": document.metadata,
        "pages": [
            {
                "page_num": page.page_num,
                "text": page.text,
                "metadata": page.metadata
            }
            for page in document.pages
        ]
    }


def process_pdf_directory(
    pdf_dir: str,
    ocr_enabled: bool = False,
    ocr_lang: str = "ita+eng",
    max_files: Optional[int] = None
) -> Dict[str, Any]:
    """
    Processa tutti i file PDF in una directory.
    
    Args:
        pdf_dir: Directory contenente i file PDF
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        ocr_lang: Lingua per l'OCR
        max_files: Numero massimo di file da processare
        
    Returns:
        Dict[str, Any]: Dizionario con i documenti elaborati
    """
    if not os.path.exists(pdf_dir):
        raise FileNotFoundError(f"Directory non trovata: {pdf_dir}")
    
    # Trova tutti i file PDF nella directory
    pdf_files = []
    for root, _, files in os.walk(pdf_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                pdf_files.append(os.path.join(root, file))
    
    # Limita il numero di file se specificato
    if max_files is not None and max_files > 0:
        pdf_files = pdf_files[:max_files]
    
    logger.info(f"Trovati {len(pdf_files)} file PDF in {pdf_dir}")
    
    # Processa ogni file PDF
    documents = []
    
    for pdf_file in pdf_files:
        try:
            result = extract_text_from_pdf(
                pdf_path=pdf_file,
                ocr_enabled=ocr_enabled,
                ocr_language=ocr_lang
            )
            
            documents.append({
                "text": result["text"],
                "metadata": {
                    "source": pdf_file,
                    **result["metadata"]
                }
            })
            
            logger.info(f"Processato {pdf_file}")
        
        except Exception as e:
            logger.error(f"Errore nel processamento di {pdf_file}: {e}")
    
    return {
        "documents": documents,
        "count": len(documents)
    }


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Estrai il testo da un PDF
    pdf_path = "data/pdfs/IL-08_21_Rev01_Controllo visivo delle saldature.pdf"
    result = extract_text_from_pdf(pdf_path)
    
    print(f"Metadati: {result['metadata']}")
    print(f"Numero di pagine: {len(result['pages'])}")
    print(f"Testo della prima pagina: {result['pages'][0]['text'][:200]}...")
