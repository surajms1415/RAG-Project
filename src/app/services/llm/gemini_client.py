import logging
from typing import Any, List, Optional, Union

logger = logging.getLogger(__name__)


def generate_gemini_content(api_key: str, model: str, prompt: str) -> str:
    """Invokes Google Gemini content generation, supporting both google-genai and google-generativeai SDKs."""
    clean_key = (api_key or "").strip().strip("'\"")
    if not clean_key or clean_key.startswith("mock_"):
        raise ValueError("Invalid or missing GEMINI_API_KEY")

    # Attempt 1: New official SDK (google-genai)
    try:
        from google import genai
        client = genai.Client(api_key=clean_key)
        try:
            res = client.models.generate_content(model=model, contents=prompt)
            return (res.text or "").strip()
        except Exception as me:
            if "not found" in str(me).lower() or "model" in str(me).lower():
                res = client.models.generate_content(model="gemini-1.5-flash", contents=prompt)
                return (res.text or "").strip()
            raise me
    except (ImportError, AttributeError) as imp_err:
        logger.debug(f"google-genai import failed ({imp_err}), attempting google-generativeai fallback.")

    # Attempt 2: Legacy SDK (google-generativeai)
    try:
        import google.generativeai as legacy_genai
        legacy_genai.configure(api_key=clean_key)
        try:
            m = legacy_genai.GenerativeModel(model_name=model)
            res = m.generate_content(prompt)
            return (res.text or "").strip()
        except Exception as me:
            if "not found" in str(me).lower() or "model" in str(me).lower():
                m = legacy_genai.GenerativeModel(model_name="gemini-1.5-flash")
                res = m.generate_content(prompt)
                return (res.text or "").strip()
            raise me
    except Exception as legacy_err:
        raise RuntimeError(
            f"Failed to initialize Gemini client. Neither 'google.genai' nor 'google.generativeai' is available or functional: {legacy_err}"
        )


def embed_gemini_content(api_key: str, model: str, text: str) -> List[float]:
    """Generates embedding for a single text using either google-genai or google-generativeai."""
    clean_key = (api_key or "").strip().strip("'\"")
    if not clean_key or clean_key.startswith("mock_"):
        raise ValueError("Invalid or missing GEMINI_API_KEY")

    # Attempt 1: New official SDK
    try:
        from google import genai
        import numpy as np

        client = genai.Client(api_key=clean_key)
        result = client.models.embed_content(model=model, contents=text)
        embedding = result.embedding.values
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = [float(x / norm) for x in embedding]
        return embedding
    except (ImportError, AttributeError):
        pass

    # Attempt 2: Legacy SDK
    try:
        import google.generativeai as legacy_genai
        import numpy as np

        legacy_genai.configure(api_key=clean_key)
        res = legacy_genai.embed_content(model=model, content=text)
        embedding = res["embedding"]
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = [float(x / norm) for x in embedding]
        return embedding
    except Exception as err:
        raise RuntimeError(f"Gemini embedding failed with both SDKs: {err}")
