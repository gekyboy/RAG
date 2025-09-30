#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sistema di configurazione modulare per il framework RAG.
Supporta caricamento da YAML, override da CLI e validazione.
"""

import os
import yaml
import logging
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

@dataclass
class EmbeddingConfig:
    """Configurazione per il modello di embedding."""
    model: str = "bge-m3:latest"
    dimension: int = 1024
    normalize: bool = True
    batch_size: int = 32
    cache_dir: str = "data/embeddings"
    cache_enabled: bool = True

@dataclass
class OllamaConfig:
    """Configurazione per Ollama."""
    host: str = "http://localhost"
    port: int = 11434
    timeout: int = 60
    retry_count: int = 3
    retry_delay: int = 2

@dataclass
class VectorStoreConfig:
    """Configurazione base per vector store."""
    type: str = "chroma"  # chroma, faiss, qdrant
    collection_name: str = "docs_default"
    persist_directory: str = "data/indices"
    
    # Parametri HNSW
    hnsw_m: int = 16
    hnsw_ef_construction: int = 100
    hnsw_ef_search: int = 40
    
    # Parametri specifici per vector store
    store_specific: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ChromaConfig(VectorStoreConfig):
    """Configurazione specifica per ChromaDB."""
    type: str = "chroma"
    collection_name: str = "docs_chroma"
    hnsw_m: int = 32
    hnsw_ef_construction: int = 200
    hnsw_ef_search: int = 64
    
    # Parametri specifici ChromaDB
    store_specific: Dict[str, Any] = field(default_factory=lambda: {
        "anonymized_telemetry": False,
        "allow_reset": True
    })

@dataclass
class FaissConfig(VectorStoreConfig):
    """Configurazione specifica per FAISS."""
    type: str = "faiss"
    collection_name: str = "docs_faiss"
    hnsw_m: int = 16
    hnsw_ef_construction: int = 100
    hnsw_ef_search: int = 50
    
    # Parametri specifici FAISS
    store_specific: Dict[str, Any] = field(default_factory=lambda: {
        "metric_type": "inner_product",
        "nprobe": 8
    })

@dataclass
class QdrantConfig(VectorStoreConfig):
    """Configurazione specifica per Qdrant."""
    type: str = "qdrant"
    collection_name: str = "docs_qdrant"
    hnsw_m: int = 16
    hnsw_ef_construction: int = 100
    hnsw_ef_search: int = 40
    
    # Parametri specifici Qdrant
    store_specific: Dict[str, Any] = field(default_factory=lambda: {
        "host": "localhost",
        "port": 6333,
        "prefer_grpc": False,
        "timeout": 30
    })

@dataclass
class IngestConfig:
    """Configurazione per l'ingestione dei documenti."""
    chunk_size: int = 800
    chunk_overlap: int = 200
    semantic_chunking: bool = False
    hybrid_chunking: bool = True
    pdf_ocr_enabled: bool = False
    min_chunk_size: int = 100
    max_chunk_size: int = 1500
    
    # Strategie di chunking
    chunking_strategy: str = "hybrid"  # hybrid, semantic, simple
    chunking_params: Dict[str, Any] = field(default_factory=lambda: {
        "semantic_model": "llama3:8b",
        "semantic_prompt_template": "chunk_semantic.txt",
        "fallback_enabled": True
    })

@dataclass
class EnrichmentConfig:
    """Configurazione per l'arricchimento dei dati."""
    ner_enabled: bool = True
    knowledge_graph_enabled: bool = True
    metadata_enrichment_enabled: bool = True
    
    # NER
    ner_strategy: str = "hybrid"  # hybrid, regex, llm
    ner_params: Dict[str, Any] = field(default_factory=lambda: {
        "model": "llama3:8b",
        "prompt_template": "ner_extraction.txt",
        "max_input_length": 8000,
        "fallback_enabled": True
    })
    
    # Knowledge Graph
    kg_params: Dict[str, Any] = field(default_factory=lambda: {
        "relation_types": ["hierarchical", "reference", "semantic"],
        "visualization_enabled": False
    })
    
    # Metadata
    metadata_params: Dict[str, Any] = field(default_factory=lambda: {
        "extract_doc_structure": True,
        "extract_doc_type": True,
        "extract_doc_code": True,
        "extract_revision": True
    })

@dataclass
class RetrievalConfig:
    """Configurazione per il retrieval."""
    top_k_dense: int = 10
    top_k_sparse: int = 5
    top_k_rerank: int = 5
    hybrid_search_enabled: bool = True
    hybrid_alpha: float = 0.7  # Peso dense vs sparse
    
    # BM25/TF-IDF
    sparse_params: Dict[str, Any] = field(default_factory=lambda: {
        "algorithm": "bm25",  # bm25, tfidf
        "k1": 1.5,
        "b": 0.75
    })
    
    # Reranking
    rerank_params: Dict[str, Any] = field(default_factory=lambda: {
        "strategy": "weighted",  # weighted, semantic, simple
        "semantic_model": "llama3:8b"
    })

@dataclass
class GenerationConfig:
    """Configurazione per la generazione di risposte."""
    model: str = "llama3:8b"
    temperature: float = 0.2
    max_tokens: int = 1024
    prompt_template: str = "prompt_default.txt"
    
    # Validazione
    validation_enabled: bool = True
    validation_params: Dict[str, Any] = field(default_factory=lambda: {
        "max_attempts": 2,
        "min_similarity": 0.7
    })

@dataclass
class ChatConfig:
    """Configurazione per l'interfaccia chat."""
    history_enabled: bool = True
    max_history_messages: int = 10
    archive_enabled: bool = True
    archive_directory: str = "chat_results"
    
    # Formattazione
    format_params: Dict[str, Any] = field(default_factory=lambda: {
        "show_sources": True,
        "show_scores": False,
        "max_sources_displayed": 3
    })

@dataclass
class PathsConfig:
    """Configurazione dei percorsi."""
    pdf_dir: str = "data/pdfs"
    corpus_jsonl: str = "data/corpus.jsonl"
    templates_dir: str = "templates"
    output_dir: str = "results"
    logs_dir: str = "logs"

@dataclass
class AppConfig:
    """Configurazione completa dell'applicazione."""
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    vectorstore: VectorStoreConfig = field(default_factory=VectorStoreConfig)
    ingest: IngestConfig = field(default_factory=IngestConfig)
    enrichment: EnrichmentConfig = field(default_factory=EnrichmentConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    chat: ChatConfig = field(default_factory=ChatConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)
    
    # Configurazione generale
    profile: str = "default"  # default, fast, quality
    log_level: str = "INFO"
    debug: bool = False

    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'AppConfig':
        """Crea un oggetto AppConfig da un dizionario."""
        config = cls()
        
        # Aggiorna la configurazione con i valori dal dizionario
        if "embedding" in config_dict:
            config.embedding = EmbeddingConfig(**config_dict["embedding"])
        
        if "ollama" in config_dict:
            config.ollama = OllamaConfig(**config_dict["ollama"])
        
        if "vectorstore" in config_dict:
            vs_type = config_dict["vectorstore"].get("type", "chroma")
            vs_config = config_dict["vectorstore"]
            
            if vs_type == "chroma":
                config.vectorstore = ChromaConfig(**vs_config)
            elif vs_type == "faiss":
                config.vectorstore = FaissConfig(**vs_config)
            elif vs_type == "qdrant":
                config.vectorstore = QdrantConfig(**vs_config)
            else:
                config.vectorstore = VectorStoreConfig(**vs_config)
        
        if "ingest" in config_dict:
            config.ingest = IngestConfig(**config_dict["ingest"])
        
        if "enrichment" in config_dict:
            config.enrichment = EnrichmentConfig(**config_dict["enrichment"])
        
        if "retrieval" in config_dict:
            config.retrieval = RetrievalConfig(**config_dict["retrieval"])
        
        if "generation" in config_dict:
            config.generation = GenerationConfig(**config_dict["generation"])
        
        if "chat" in config_dict:
            config.chat = ChatConfig(**config_dict["chat"])
        
        if "paths" in config_dict:
            config.paths = PathsConfig(**config_dict["paths"])
        
        # Aggiorna i campi generali
        for key, value in config_dict.items():
            if key not in ["embedding", "ollama", "vectorstore", "ingest", 
                          "enrichment", "retrieval", "generation", "chat", "paths"]:
                setattr(config, key, value)
        
        return config
    
    def to_dict(self) -> Dict[str, Any]:
        """Converte l'oggetto AppConfig in un dizionario."""
        return asdict(self)
    
    def update_from_dict(self, update_dict: Dict[str, Any]) -> None:
        """Aggiorna la configurazione con i valori dal dizionario."""
        for key, value in update_dict.items():
            if hasattr(self, key):
                if isinstance(value, dict) and hasattr(self, key) and not isinstance(getattr(self, key), dict):
                    # Se il valore è un dizionario e l'attributo è un oggetto, aggiorna l'oggetto
                    obj = getattr(self, key)
                    for k, v in value.items():
                        if hasattr(obj, k):
                            setattr(obj, k, v)
                else:
                    # Altrimenti, aggiorna direttamente l'attributo
                    setattr(self, key, value)


def load_config(config_path: str) -> AppConfig:
    """
    Carica la configurazione da un file YAML.
    
    Args:
        config_path: Percorso al file di configurazione YAML
        
    Returns:
        AppConfig: Oggetto configurazione
        
    Raises:
        FileNotFoundError: Se il file di configurazione non esiste
        yaml.YAMLError: Se il file YAML non è valido
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config non trovata: {config_path}")
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_dict = yaml.safe_load(f)
        
        # Crea l'oggetto AppConfig dal dizionario
        config = AppConfig.from_dict(config_dict)
        
        logger.info(f"Configurazione caricata da {config_path}")
        return config
    
    except yaml.YAMLError as e:
        logger.error(f"Errore nel parsing del file YAML: {e}")
        raise
    except Exception as e:
        logger.error(f"Errore nel caricamento della configurazione: {e}")
        raise


def save_config(config: AppConfig, config_path: str) -> None:
    """
    Salva la configurazione in un file YAML.
    
    Args:
        config: Oggetto configurazione
        config_path: Percorso dove salvare il file di configurazione
        
    Raises:
        IOError: Se non è possibile scrivere il file
    """
    try:
        # Crea la directory se non esiste
        os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
        
        # Converti l'oggetto AppConfig in un dizionario
        config_dict = config.to_dict()
        
        # Salva il dizionario come YAML
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        
        logger.info(f"Configurazione salvata in {config_path}")
    
    except Exception as e:
        logger.error(f"Errore nel salvataggio della configurazione: {e}")
        raise


def create_profile_config(profile: str = "default") -> AppConfig:
    """
    Crea una configurazione predefinita per un profilo specifico.
    
    Args:
        profile: Nome del profilo (default, fast, quality)
        
    Returns:
        AppConfig: Oggetto configurazione
    """
    config = AppConfig()
    config.profile = profile
    
    if profile == "fast":
        # Configurazione ottimizzata per velocità
        config.vectorstore = FaissConfig(
            collection_name="docs_fast",
            hnsw_m=8,
            hnsw_ef_construction=80,
            hnsw_ef_search=32
        )
        config.ingest.chunk_size = 600
        config.ingest.chunk_overlap = 150
        config.ingest.semantic_chunking = False
        config.ingest.hybrid_chunking = False
        config.enrichment.ner_enabled = False
        config.enrichment.knowledge_graph_enabled = False
        config.retrieval.top_k_dense = 5
        config.retrieval.top_k_sparse = 3
        config.retrieval.hybrid_search_enabled = False
        config.generation.model = "phi3:mini"
        
    elif profile == "quality":
        # Configurazione ottimizzata per qualità
        config.vectorstore = ChromaConfig(
            collection_name="docs_quality",
            hnsw_m=32,
            hnsw_ef_construction=200,
            hnsw_ef_search=64
        )
        config.ingest.chunk_size = 800
        config.ingest.chunk_overlap = 200
        config.ingest.semantic_chunking = True
        config.ingest.hybrid_chunking = True
        config.enrichment.ner_enabled = True
        config.enrichment.knowledge_graph_enabled = True
        config.retrieval.top_k_dense = 10
        config.retrieval.top_k_sparse = 5
        config.retrieval.hybrid_search_enabled = True
        config.generation.model = "llama3:8b"
    
    return config


def merge_configs(base_config: AppConfig, override_config: AppConfig) -> AppConfig:
    """
    Unisce due configurazioni, con override_config che ha la precedenza.
    
    Args:
        base_config: Configurazione base
        override_config: Configurazione di override
        
    Returns:
        AppConfig: Configurazione unita
    """
    # Converti entrambe le configurazioni in dizionari
    base_dict = base_config.to_dict()
    override_dict = override_config.to_dict()
    
    # Funzione ricorsiva per unire dizionari
    def deep_merge(d1, d2):
        result = d1.copy()
        for key, value in d2.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    # Unisci i dizionari
    merged_dict = deep_merge(base_dict, override_dict)
    
    # Crea un nuovo oggetto AppConfig dal dizionario unito
    return AppConfig.from_dict(merged_dict)


def get_vectorstore_config(config: AppConfig) -> Union[ChromaConfig, FaissConfig, QdrantConfig, VectorStoreConfig]:
    """
    Ottiene la configurazione specifica per il vector store.
    
    Args:
        config: Configurazione completa
        
    Returns:
        Union[ChromaConfig, FaissConfig, QdrantConfig, VectorStoreConfig]: Configurazione vector store
    """
    vs_type = config.vectorstore.type
    
    if vs_type == "chroma":
        return ChromaConfig(**asdict(config.vectorstore))
    elif vs_type == "faiss":
        return FaissConfig(**asdict(config.vectorstore))
    elif vs_type == "qdrant":
        return QdrantConfig(**asdict(config.vectorstore))
    else:
        return config.vectorstore


if __name__ == "__main__":
    # Esempio di utilizzo
    # Crea una configurazione predefinita
    config = create_profile_config("quality")
    
    # Salva la configurazione
    save_config(config, "configs/quality_example.yaml")
    
    # Carica la configurazione
    loaded_config = load_config("configs/quality_example.yaml")
    
    # Stampa la configurazione
    print(yaml.dump(loaded_config.to_dict(), default_flow_style=False, sort_keys=False, allow_unicode=True))
