import logging
from abc import ABC, abstractmethod
from typing import List, Optional
import numpy as np

from src.app.core.config import get_settings
from src.app.core.exceptions import EmbeddingError, LLMConfigurationError

logger = logging.getLogger(__name__)
settings = get_settings()


class BaseEmbeddingProvider(ABC):
    """Abstract interface for real embedding generation."""

    @abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """Embeds a single text string into a normalized dense vector."""
        pass

    @abstractmethod
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embeds a batch of text strings into normalized dense vectors."""
        pass


class SentenceTransformersProvider(BaseEmbeddingProvider):
    """Generates dense embeddings locally using SentenceTransformers models."""

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self._model = None

    @property
    def model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(f"Loading SentenceTransformers model: {self.model_name}")
                # Try cached local files first to avoid remote ping timeouts
                try:
                    self._model = SentenceTransformer(self.model_name, local_files_only=True)
                except Exception:
                    self._model = SentenceTransformer(self.model_name)
            except Exception as e:
                logger.warning(
                    f"SentenceTransformer load failed ({e}). Using deterministic offline embedding fallback."
                )
                self._model = "fallback"
        return self._model

    def _fallback_embedding(self, text: str, dim: int = 384) -> List[float]:
        """Deterministic pseudo-embedding fallback when PyTorch or HuggingFace is unreachable."""
        import hashlib
        words = text.lower().split()
        vec = np.zeros(dim, dtype=np.float32)
        for i, word in enumerate(words):
            h = int(hashlib.md5(word.encode()).hexdigest(), 16)
            idx = h % dim
            sign = 1.0 if (h >> 4) % 2 == 0 else -1.0
            vec[idx] += sign / (1.0 + (i * 0.1))
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        else:
            vec[0] = 1.0
        return vec.tolist()

    def embed_text(self, text: str) -> List[float]:
        if not text or not text.strip():
            raise EmbeddingError("Cannot embed empty text.")
        if self.model == "fallback":
            return self._fallback_embedding(text)
        try:
            vector = self.model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
            return vector.tolist()
        except Exception as e:
            logger.warning(f"SentenceTransformers embedding failed ({e}). Using deterministic fallback.")
            return self._fallback_embedding(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if self.model == "fallback":
            return [self._fallback_embedding(t) for t in texts]
        try:
            # Replace empty strings with a single space to avoid tokenizer errors
            safe_texts = [t if t and t.strip() else " " for t in texts]
            vectors = self.model.encode(
                safe_texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return [v.tolist() for v in vectors]
        except Exception as e:
            logger.warning(f"SentenceTransformers batch embedding failed ({e}). Using deterministic fallback.")
            return [self._fallback_embedding(t) for t in texts]


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    """Generates embeddings via Google Gemini GenAI API with graceful fallback to local models."""

    def __init__(self, api_key: Optional[str] = None, model: str = "models/text-embedding-004"):
        self.api_key = api_key
        self.model = model
        self._fallback_provider = SentenceTransformersProvider()

    def _resolve_key(self) -> Optional[str]:
        if self.api_key and not self.api_key.startswith("mock_"):
            return self.api_key
        from src.app.services.llm.key_manager import get_key_manager
        km_key = get_key_manager().get_active_key()
        if km_key:
            return km_key
        primary = settings.GEMINI_API_KEY
        if primary and not primary.startswith("mock_"):
            return primary
        return None

    def embed_text(self, text: str) -> List[float]:
        if not text or not text.strip():
            raise EmbeddingError("Cannot embed empty text.")
        active_k = self._resolve_key()
        if not active_k:
            return self._fallback_provider.embed_text(text)
        try:
            from src.app.services.llm.gemini_client import embed_gemini_content
            return embed_gemini_content(api_key=active_k, model=self.model, text=text)
        except Exception as e:
            logger.warning(f"Gemini embedding API failed ({e}). Falling back to local SentenceTransformers provider.")
            return self._fallback_provider.embed_text(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        active_k = self._resolve_key()
        if not active_k:
            return self._fallback_provider.embed_batch(texts)
        try:
            from src.app.services.llm.gemini_client import embed_gemini_content
            return [embed_gemini_content(api_key=active_k, model=self.model, text=t) for t in texts]
        except Exception as e:
            logger.warning(f"Gemini batch embedding failed ({e}). Falling back to local SentenceTransformers provider.")
            return self._fallback_provider.embed_batch(texts)


_cached_embedding_service: Optional[BaseEmbeddingProvider] = None


def get_embedding_service() -> BaseEmbeddingProvider:
    """Returns singleton instance of the configured embedding provider."""
    global _cached_embedding_service
    if _cached_embedding_service is None:
        provider = settings.EMBEDDING_PROVIDER.lower()
        if provider == "gemini":
            _cached_embedding_service = GeminiEmbeddingProvider()
        else:
            _cached_embedding_service = SentenceTransformersProvider()
    return _cached_embedding_service
