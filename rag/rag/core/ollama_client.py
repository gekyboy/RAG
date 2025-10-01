"""
Client HTTP per Ollama con retry, timeout e gestione errori.

Fornisce un'interfaccia robusta per comunicare con Ollama per
embedding e generazione, con retry automatico e logging dettagliato.
"""

import time
import requests
from typing import Dict, List, Any, Optional, Iterator
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import OllamaConfig
from .exceptions import OllamaError
from .logger import get_logger

logger = get_logger(__name__)


class OllamaClient:
    """
    Client HTTP per Ollama con retry automatico e gestione errori.

    Fornisce metodi per embedding e generazione con supporto streaming.

    Attributes:
        config: Configurazione Ollama
        session: Sessione HTTP con connection pooling
    """

    def __init__(self, config: Optional[OllamaConfig] = None):
        """
        Inizializza il client Ollama.

        Args:
            config: Configurazione Ollama (default se None)

        Example:
            >>> from rag.core.config import OllamaConfig
            >>> config = OllamaConfig(host="http://localhost:11434")
            >>> client = OllamaClient(config)
        """
        self.config = config or OllamaConfig()
        self.session = self._create_session()
        self._verify_connection()

    def _create_session(self) -> requests.Session:
        """
        Crea sessione HTTP con retry strategy e connection pooling.

        Returns:
            Sessione configurata
        """
        session = requests.Session()

        # Configura retry strategy
        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=self.config.retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
        )

        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=20,
        )

        session.mount("http://", adapter)
        session.mount("https://", adapter)

        return session

    def _verify_connection(self) -> None:
        """
        Verifica che Ollama sia raggiungibile.

        Raises:
            OllamaError: Se Ollama non è raggiungibile
        """
        try:
            response = self.session.get(
                f"{self.config.host}/api/tags",
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            logger.info(f"Connessione a Ollama stabilita: {self.config.host}")
        except requests.exceptions.RequestException as e:
            raise OllamaError(
                f"Impossibile connettersi a Ollama su {self.config.host}",
                details={"error": str(e)},
            )

    def embed(
        self,
        texts: List[str],
        model: Optional[str] = None,
        show_progress: bool = False,
    ) -> List[List[float]]:
        """
        Calcola embedding per una lista di testi.

        Args:
            texts: Lista di testi da embedare
            model: Modello embedding (default da config)
            show_progress: Mostra progress bar

        Returns:
            Lista di embedding (vettori)

        Raises:
            OllamaError: Se l'embedding fallisce

        Example:
            >>> client = OllamaClient()
            >>> embeddings = client.embed(["testo 1", "testo 2"])
            >>> len(embeddings)
            2
        """
        model = model or self.config.embedding_model
        embeddings = []

        # Import tqdm solo se necessario
        iterator = texts
        if show_progress:
            try:
                from tqdm import tqdm
                iterator = tqdm(texts, desc="Embedding")
            except ImportError:
                logger.warning("tqdm non disponibile, progress bar disabilitata")

        for text in iterator:
            try:
                embedding = self._embed_single(text, model)
                embeddings.append(embedding)
            except Exception as e:
                logger.error(f"Errore embedding testo: {e}")
                # Usa embedding zero come fallback
                embeddings.append([0.0] * 1024)  # Dimensione default

        return embeddings

    def _embed_single(self, text: str, model: str) -> List[float]:
        """
        Calcola embedding per un singolo testo.

        Args:
            text: Testo da embedare
            model: Modello embedding

        Returns:
            Vettore embedding

        Raises:
            OllamaError: Se l'embedding fallisce
        """
        try:
            response = self.session.post(
                f"{self.config.host}/api/embeddings",
                json={"model": model, "prompt": text},
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            result = response.json()
            return result.get("embedding", [])
        except requests.exceptions.RequestException as e:
            raise OllamaError(
                f"Errore durante embedding",
                details={"model": model, "error": str(e)},
            )

    def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        top_p: float = 0.9,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> str:
        """
        Genera testo da prompt.

        Args:
            prompt: Prompt di input
            model: Modello generazione (default da config)
            temperature: Temperature sampling
            top_p: Top-p sampling
            max_tokens: Numero massimo token
            stream: Se True, ritorna generator per streaming

        Returns:
            Testo generato

        Raises:
            OllamaError: Se la generazione fallisce

        Example:
            >>> client = OllamaClient()
            >>> response = client.generate("Ciao, come stai?")
            >>> print(response)
        """
        model = model or self.config.generation_model

        request_data = {
            "model": model,
            "prompt": prompt,
            "temperature": temperature,
            "top_p": top_p,
            "stream": stream,
        }

        if max_tokens:
            request_data["options"] = {"num_predict": max_tokens}

        try:
            if stream:
                return self._generate_stream(request_data)
            else:
                return self._generate_complete(request_data)
        except requests.exceptions.RequestException as e:
            raise OllamaError(
                f"Errore durante generazione",
                details={"model": model, "error": str(e)},
            )

    def _generate_complete(self, request_data: Dict[str, Any]) -> str:
        """
        Generazione completa (non streaming).

        Args:
            request_data: Dati richiesta

        Returns:
            Testo generato completo
        """
        response = self.session.post(
            f"{self.config.host}/api/generate",
            json=request_data,
            timeout=self.config.timeout,
        )
        response.raise_for_status()
        result = response.json()
        return result.get("response", "")

    def _generate_stream(self, request_data: Dict[str, Any]) -> Iterator[str]:
        """
        Generazione streaming.

        Args:
            request_data: Dati richiesta

        Yields:
            Token generati uno alla volta
        """
        response = self.session.post(
            f"{self.config.host}/api/generate",
            json=request_data,
            timeout=self.config.timeout,
            stream=True,
        )
        response.raise_for_status()

        for line in response.iter_lines():
            if line:
                try:
                    import json
                    data = json.loads(line)
                    if "response" in data:
                        yield data["response"]
                    if data.get("done", False):
                        break
                except json.JSONDecodeError:
                    logger.warning(f"Impossibile decodificare riga: {line}")
                    continue

    def generate_json(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        """
        Genera risposta in formato JSON.

        Args:
            prompt: Prompt di input
            model: Modello generazione
            temperature: Temperature sampling

        Returns:
            Risposta JSON parsed

        Raises:
            OllamaError: Se la generazione fallisce o JSON è invalido

        Example:
            >>> client = OllamaClient()
            >>> result = client.generate_json("Estrai entità: testo qui")
            >>> print(result)
        """
        model = model or self.config.generation_model

        request_data = {
            "model": model,
            "prompt": prompt,
            "temperature": temperature,
            "format": "json",
            "stream": False,
        }

        try:
            response = self.session.post(
                f"{self.config.host}/api/generate",
                json=request_data,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            result = response.json()
            response_text = result.get("response", "{}")

            # Parse JSON dalla risposta
            import json
            return json.loads(response_text)
        except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
            raise OllamaError(
                f"Errore durante generazione JSON",
                details={"model": model, "error": str(e)},
            )

    def list_models(self) -> List[str]:
        """
        Elenca modelli disponibili.

        Returns:
            Lista nomi modelli

        Raises:
            OllamaError: Se la richiesta fallisce

        Example:
            >>> client = OllamaClient()
            >>> models = client.list_models()
            >>> print(models)
            ['llama3:8b', 'bge-m3:latest', ...]
        """
        try:
            response = self.session.get(
                f"{self.config.host}/api/tags",
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            result = response.json()
            models = result.get("models", [])
            return [model.get("name") for model in models]
        except requests.exceptions.RequestException as e:
            raise OllamaError(
                f"Errore recupero modelli",
                details={"error": str(e)},
            )

    def close(self) -> None:
        """
        Chiude la sessione HTTP.

        Example:
            >>> client = OllamaClient()
            >>> client.close()
        """
        self.session.close()
        logger.info("Sessione Ollama chiusa")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
