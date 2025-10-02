"""
Sistema di configurazione centralizzato con Pydantic.

Fornisce validazione schema, type safety e gestione configurazioni YAML
per tutti i componenti del sistema RAG.
"""

import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field, validator, field_validator
from pydantic_settings import BaseSettings


# ============================================================================
# Core Config
# ============================================================================


class OllamaConfig(BaseModel):
    """Configurazione client Ollama."""

    host: str = Field(default="http://localhost:11434", description="Host Ollama")
    timeout: int = Field(default=30, description="Timeout richieste in secondi", gt=0)
    max_retries: int = Field(default=3, description="Numero massimo di retry", ge=0)
    retry_delay: float = Field(default=1.0, description="Delay tra retry in secondi", ge=0)
    embedding_model: str = Field(default="bge-m3:latest", description="Modello per embedding")
    generation_model: str = Field(default="llama3:8b", description="Modello per generazione")


class LoggingConfig(BaseModel):
    """Configurazione logging."""

    level: str = Field(default="INFO", description="Livello di log")
    log_dir: Optional[Path] = Field(default=None, description="Directory log file")
    console: bool = Field(default=True, description="Log su console")
    max_bytes: int = Field(default=10_485_760, description="Max dimensione file log", gt=0)
    backup_count: int = Field(default=5, description="Numero backup log", ge=0)

    @field_validator("level")
    @classmethod
    def validate_level(cls, v):
        """Valida il livello di log."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Livello log deve essere uno di: {', '.join(valid_levels)}")
        return v.upper()


# ============================================================================
# Enrichment Config
# ============================================================================


class NERConfig(BaseModel):
    """Configurazione Named Entity Recognition."""

    use_regex: bool = Field(default=True, description="Usa estrazione basata su regex")
    use_llm: bool = Field(default=True, description="Usa estrazione basata su LLM")
    llm_timeout: int = Field(default=30, description="Timeout LLM per NER", gt=0)
    max_text_length: int = Field(default=4000, description="Lunghezza massima testo per LLM", gt=0)


class GraphConfig(BaseModel):
    """Configurazione knowledge graph."""

    build_hierarchy: bool = Field(default=True, description="Costruisci relazioni gerarchiche")
    build_references: bool = Field(default=True, description="Estrai riferimenti da contenuto")
    build_semantic: bool = Field(default=False, description="Costruisci relazioni semantiche")
    semantic_threshold: float = Field(default=0.7, description="Soglia similarità semantica", ge=0, le=1)


class EnrichmentConfig(BaseModel):
    """Configurazione completa enrichment."""

    ner: NERConfig = Field(default_factory=NERConfig)
    graph: GraphConfig = Field(default_factory=GraphConfig)
    parallel_workers: int = Field(default=4, description="Worker paralleli", ge=1)


# ============================================================================
# Retrieval Config
# ============================================================================


class RetrieverWeights(BaseModel):
    """Pesi per fusion ibrida dei retriever."""

    tfidf: float = Field(default=0.3, description="Peso TF-IDF", ge=0, le=1)
    bm25: float = Field(default=0.3, description="Peso BM25", ge=0, le=1)
    embedding: float = Field(default=0.4, description="Peso embedding", ge=0, le=1)

    @field_validator("embedding")
    @classmethod
    def validate_sum(cls, v, info):
        """Valida che la somma dei pesi sia 1.0."""
        if hasattr(info, "data"):
            tfidf = info.data.get("tfidf", 0)
            bm25 = info.data.get("bm25", 0)
            total = tfidf + bm25 + v
            if not (0.99 <= total <= 1.01):  # Tolleranza per floating point
                raise ValueError(f"La somma dei pesi deve essere 1.0, ottenuto: {total}")
        return v


class RetrievalConfig(BaseModel):
    """Configurazione retrieval."""

    top_k: int = Field(default=5, description="Numero documenti da recuperare", ge=1)
    weights: RetrieverWeights = Field(default_factory=RetrieverWeights)
    use_reranker: bool = Field(default=False, description="Usa reranking")
    reranker_model: Optional[str] = Field(default=None, description="Modello per reranking")
    reranker_top_k: int = Field(default=3, description="Top K dopo reranking", ge=1)


# ============================================================================
# Generation Config
# ============================================================================


class PromptConfig(BaseModel):
    """Configurazione prompt generation."""

    template: str = Field(default="detailed", description="Template prompt da usare")
    include_citations: bool = Field(default=True, description="Includi citazioni documenti")
    max_context_length: int = Field(default=4000, description="Lunghezza massima contesto", gt=0)


class LLMConfig(BaseModel):
    """Configurazione LLM generation."""

    model: Optional[str] = Field(default=None, description="Modello LLM (None = usa default Ollama)")
    temperature: float = Field(default=0.1, description="Temperature generazione", ge=0, le=2)
    top_p: float = Field(default=0.9, description="Top-p sampling", ge=0, le=1)
    max_tokens: int = Field(default=500, description="Numero massimo token", gt=0)
    stream: bool = Field(default=False, description="Streaming risposta")


class ValidationConfig(BaseModel):
    """Configurazione validazione risposte."""

    enabled: bool = Field(default=True, description="Abilita validazione")
    must_include_terms: List[str] = Field(default_factory=list, description="Termini obbligatori")
    max_regenerations: int = Field(default=2, description="Max rigenerazioni", ge=0)


class ReflectionConfig(BaseModel):
    """Configurazione self-reflection."""

    enable_reflection: bool = Field(default=True, description="Abilita self-reflection")
    max_reflection_iterations: int = Field(default=2, description="Max iterazioni reflection", ge=0)
    reflection_threshold: float = Field(default=0.7, description="Soglia qualità reflection", ge=0, le=1)
    check_hallucinations: bool = Field(default=True, description="Controlla allucinazioni")
    check_unsupported_claims: bool = Field(default=True, description="Controlla claim non supportati")
    check_missing_context: bool = Field(default=True, description="Controlla contesto mancante")


class CitationConfig(BaseModel):
    """Configurazione citation verification."""

    enable_citation_check: bool = Field(default=True, description="Abilita verifica citazioni")
    min_citation_accuracy: float = Field(default=0.8, description="Accuratezza minima citazioni", ge=0, le=1)
    extract_claims_with_llm: bool = Field(default=True, description="Estrai claim con LLM")
    require_explicit_citations: bool = Field(default=True, description="Richiedi citazioni esplicite")
    citation_pattern: str = Field(default=r'\[([^\]]+)\]', description="Pattern regex citazioni")


class SourceQualityConfig(BaseModel):
    """Configurazione source quality scoring."""

    use_source_quality: bool = Field(default=True, description="Usa quality scoring")
    quality_weight: float = Field(default=0.3, description="Peso qualità", ge=0, le=1)
    min_relevance_score: float = Field(default=0.3, description="Score rilevanza minimo", ge=0, le=1)
    density_weight: float = Field(default=0.4, description="Peso densità info", ge=0, le=1)
    trust_weight: float = Field(default=0.3, description="Peso affidabilità", ge=0, le=1)
    relevance_weight: float = Field(default=0.3, description="Peso rilevanza", ge=0, le=1)


class ConversationConfig(BaseModel):
    """Configurazione conversation handler."""

    max_context_turns: int = Field(default=5, description="Max turni in contesto", gt=0)
    summarize_after_n_turns: int = Field(default=10, description="Riassumi dopo N turni", gt=0)
    max_tokens_per_turn: int = Field(default=500, description="Max token per turno", gt=0)
    track_conversation_state: bool = Field(default=True, description="Traccia stato conversazione")
    enable_auto_summarization: bool = Field(default=True, description="Abilita auto-riassunto")


class StreamingConfig(BaseModel):
    """Configurazione streaming."""

    track_metrics: bool = Field(default=True, description="Traccia metriche streaming")
    emit_metadata_chunks: bool = Field(default=True, description="Emetti chunk metadata")
    include_citations_inline: bool = Field(default=True, description="Includi citazioni inline")
    buffer_size: int = Field(default=1, description="Dimensione buffer", gt=0)


class GenerationConfig(BaseModel):
    """Configurazione completa generation."""

    prompt: PromptConfig = Field(default_factory=PromptConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    reflection: ReflectionConfig = Field(default_factory=ReflectionConfig)
    citation: CitationConfig = Field(default_factory=CitationConfig)
    source_quality: SourceQualityConfig = Field(default_factory=SourceQualityConfig)
    conversation: ConversationConfig = Field(default_factory=ConversationConfig)
    streaming: StreamingConfig = Field(default_factory=StreamingConfig)


# ============================================================================
# Vector Store Config
# ============================================================================


class VectorStoreConfig(BaseModel):
    """Configurazione base vector store."""

    type: str = Field(description="Tipo vector store (chroma, faiss, qdrant)")
    persist_dir: Path = Field(default=Path("data/indices/vectorstore"), description="Directory persistenza indice")
    collection_name: str = Field(default="documents", description="Nome collezione")
    embedding_dimension: int = Field(default=1024, description="Dimensione embedding", gt=0)

    @field_validator("type")
    @classmethod
    def validate_type(cls, v):
        """Valida il tipo di vector store."""
        valid_types = ["chroma", "faiss", "qdrant"]
        if v.lower() not in valid_types:
            raise ValueError(f"Tipo vector store deve essere uno di: {', '.join(valid_types)}")
        return v.lower()


class ChromaConfig(VectorStoreConfig):
    """Configurazione ChromaDB."""

    type: str = Field(default="chroma", frozen=True)
    hnsw_m: int = Field(default=32, description="HNSW M parameter", gt=0)
    hnsw_ef_construction: int = Field(default=200, description="HNSW ef construction", gt=0)
    hnsw_ef_search: int = Field(default=64, description="HNSW ef search", gt=0)


class FAISSConfig(VectorStoreConfig):
    """Configurazione FAISS."""

    type: str = Field(default="faiss", frozen=True)
    index_type: str = Field(default="IndexHNSWFlat", description="Tipo indice FAISS")
    hnsw_m: int = Field(default=16, description="HNSW M parameter", gt=0)
    hnsw_ef_construction: int = Field(default=100, description="HNSW ef construction", gt=0)
    hnsw_ef_search: int = Field(default=50, description="HNSW ef search", gt=0)


class QdrantConfig(VectorStoreConfig):
    """Configurazione Qdrant."""

    type: str = Field(default="qdrant", frozen=True)
    host: Optional[str] = Field(default=None, description="Qdrant host (None = locale)")
    port: Optional[int] = Field(default=None, description="Qdrant port", gt=0)
    hnsw_m: int = Field(default=16, description="HNSW M parameter", gt=0)
    hnsw_ef_construct: int = Field(default=100, description="HNSW ef construct", gt=0)
    hnsw_ef_search: int = Field(default=40, description="HNSW ef search", gt=0)


# ============================================================================
# Evaluation Config
# ============================================================================


class RAGASConfig(BaseModel):
    """Configurazione RAGAS evaluation."""

    enabled: bool = Field(default=True, description="Abilita RAGAS evaluation")
    metrics: List[str] = Field(
        default=["faithfulness", "answer_relevancy", "context_precision", "context_recall"],
        description="Metriche RAGAS da calcolare"
    )
    model: Optional[str] = Field(default=None, description="Modello per evaluation")
    temperature: float = Field(default=0.0, description="Temperature evaluation", ge=0, le=2)
    batch_size: int = Field(default=10, description="Batch size evaluation", gt=0)


class SyntheticConfig(BaseModel):
    """Configurazione synthetic test set generation."""

    num_questions: int = Field(default=50, description="Numero domande da generare", gt=0)
    difficulty_distribution: Dict[str, float] = Field(
        default={"easy": 0.3, "medium": 0.5, "hard": 0.2},
        description="Distribuzione difficoltà"
    )
    question_types: List[str] = Field(
        default=["factual", "reasoning", "comparison"],
        description="Tipi di domande"
    )
    model: Optional[str] = Field(default=None, description="Modello per generazione")
    temperature: float = Field(default=0.7, description="Temperature generazione", ge=0, le=2)


# Alias for backwards compatibility
SyntheticGenerationConfig = SyntheticConfig


class RegressionConfig(BaseModel):
    """Configurazione regression testing."""

    enabled: bool = Field(default=True, description="Abilita regression testing")
    baseline_path: Path = Field(
        default=Path("data/evaluation/baseline.json"),
        description="Path baseline"
    )
    alert_threshold: Dict[str, float] = Field(
        default={
            "faithfulness": -0.05,
            "answer_relevancy": -0.05,
            "context_precision": -0.05,
            "context_recall": -0.05,
            "latency": 0.20,
        },
        description="Soglie alert per regressione"
    )


class ABTestingConfig(BaseModel):
    """Configurazione A/B testing."""

    significance_level: float = Field(default=0.05, description="Livello significatività", ge=0, le=1)
    min_sample_size: int = Field(default=30, description="Min sample size", gt=0)
    parallel_execution: bool = Field(default=True, description="Esecuzione parallela")


class EvaluationConfig(BaseModel):
    """Configurazione completa evaluation."""

    ragas: RAGASConfig = Field(default_factory=RAGASConfig)
    synthetic: SyntheticConfig = Field(default_factory=SyntheticConfig)
    regression: RegressionConfig = Field(default_factory=RegressionConfig)
    ab_testing: ABTestingConfig = Field(default_factory=ABTestingConfig)
    test_set_dir: Path = Field(default=Path("data/test_sets"), description="Directory test sets")
    results_dir: Path = Field(default=Path("data/evaluation/results"), description="Directory results")
    reports_dir: Path = Field(default=Path("data/evaluation/reports"), description="Directory reports")


# ============================================================================
# Monitoring Config
# ============================================================================


class MetricsCollectorConfig(BaseModel):
    """Configurazione metrics collector."""

    retention_hours: int = Field(default=24, description="Ore ritenzione metriche", gt=0)
    max_points_in_memory: int = Field(default=100000, description="Max punti in memoria", gt=0)
    persist_to_disk: bool = Field(default=True, description="Persisti su disco")
    db_path: Path = Field(default=Path("logs/metrics/metrics.db"), description="Path database")


class SystemMonitorConfig(BaseModel):
    """Configurazione system monitor."""

    cpu_threshold: float = Field(default=90.0, description="Soglia CPU %", ge=0, le=100)
    memory_threshold: float = Field(default=80.0, description="Soglia RAM %", ge=0, le=100)
    gpu_threshold: float = Field(default=95.0, description="Soglia GPU %", ge=0, le=100)
    disk_threshold: float = Field(default=90.0, description="Soglia disco %", ge=0, le=100)
    ollama_timeout: float = Field(default=5.0, description="Timeout health check Ollama", gt=0)


class PerformanceTrackerConfig(BaseModel):
    """Configurazione performance tracker."""

    max_queries_tracked: int = Field(default=1000, description="Max query tracciate", gt=0)


class BackgroundTasksConfig(BaseModel):
    """Configurazione background tasks."""

    metrics_interval: float = Field(default=30.0, description="Intervallo metriche (s)", gt=0)
    health_check_interval: float = Field(default=30.0, description="Intervallo health check (s)", gt=0)
    cleanup_interval: float = Field(default=3600.0, description="Intervallo cleanup (s)", gt=0)
    export_interval: float = Field(default=86400.0, description="Intervallo export (s)", gt=0)
    export_dir: Path = Field(default=Path("logs/metrics"), description="Directory export")


class DashboardConfig(BaseModel):
    """Configurazione dashboard."""

    enable_websocket_streaming: bool = Field(default=True, description="Abilita WebSocket streaming")
    websocket_update_interval: float = Field(default=1.0, description="Intervallo update WebSocket (s)", gt=0)
    max_websocket_connections: int = Field(default=10, description="Max connessioni WebSocket", gt=0)


class MonitoringConfig(BaseModel):
    """Configurazione completa monitoring."""

    metrics_collector: MetricsCollectorConfig = Field(default_factory=MetricsCollectorConfig)
    system_monitor: SystemMonitorConfig = Field(default_factory=SystemMonitorConfig)
    performance_tracker: PerformanceTrackerConfig = Field(default_factory=PerformanceTrackerConfig)
    background_tasks: BackgroundTasksConfig = Field(default_factory=BackgroundTasksConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)


# ============================================================================
# Pipeline Config
# ============================================================================


class PipelineConfig(BaseModel):
    """Configurazione completa pipeline RAG."""

    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    enrichment: EnrichmentConfig = Field(default_factory=EnrichmentConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    vectorstore: Union[ChromaConfig, FAISSConfig, QdrantConfig] = Field(
        default_factory=ChromaConfig,
        description="Configurazione vector store"
    )
    evaluation: Optional[EvaluationConfig] = Field(
        default=None,
        description="Configurazione evaluation (opzionale)"
    )
    monitoring: Optional[MonitoringConfig] = Field(
        default=None,
        description="Configurazione monitoring (opzionale)"
    )


# Alias for backwards compatibility
RAGConfig = PipelineConfig


# ============================================================================
# Config Loading
# ============================================================================


def load_config(config_path: Union[str, Path]) -> PipelineConfig:
    """
    Carica configurazione da file YAML.

    Args:
        config_path: Path al file YAML

    Returns:
        PipelineConfig validato

    Raises:
        FileNotFoundError: Se il file non esiste
        ValueError: Se la configurazione è invalida

    Example:
        >>> config = load_config("configs/pipeline.yaml")
        >>> print(config.retrieval.top_k)
        5
    """
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"File configurazione non trovato: {config_path}")

    # Carica YAML
    with open(config_path, "r", encoding="utf-8") as f:
        config_dict = yaml.safe_load(f)

    # Valida e crea config
    try:
        return PipelineConfig(**config_dict)
    except Exception as e:
        raise ValueError(f"Configurazione invalida: {e}")


def save_config(config: PipelineConfig, output_path: Union[str, Path]) -> None:
    """
    Salva configurazione in file YAML.

    Args:
        config: Configurazione da salvare
        output_path: Path del file di output

    Example:
        >>> config = PipelineConfig()
        >>> save_config(config, "configs/pipeline.yaml")
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Converti in dict
    config_dict = config.model_dump()

    # Salva YAML
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True)


def create_default_config(output_path: Union[str, Path]) -> PipelineConfig:
    """
    Crea e salva configurazione di default.

    Args:
        output_path: Path del file di output

    Returns:
        PipelineConfig di default

    Example:
        >>> config = create_default_config("configs/default.yaml")
    """
    config = PipelineConfig()
    save_config(config, output_path)
    return config
