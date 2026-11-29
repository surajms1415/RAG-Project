import json
import logging
import os
import re
import time
from dataclasses import asdict, dataclass
from typing import Callable, Dict, List, Optional, Tuple, Any

from src.app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

STORAGE_FILE = os.path.join(os.getcwd(), ".api_keys_store.json")


def mask_key(key: str) -> str:
    """Masks an API key for safe display in UI, e.g. AIzaSy...3d12."""
    if not key:
        return ""
    k = key.strip()
    if len(k) <= 10:
        return k[:3] + "..." + k[-2:]
    return k[:8] + "..." + k[-4:]


def clean_gemini_key(raw_key: str) -> str:
    """Sanitizes raw API key strings by removing quotes, whitespace, and formatting anomalies."""
    if not raw_key:
        return ""
    cleaned = raw_key.strip().strip("'\"").strip()
    return cleaned


@dataclass
class ManagedKey:
    key: str
    masked_key: str
    is_active: bool = True
    cooldown_until: float = 0.0
    total_requests: int = 0
    rate_limit_count: int = 0
    last_used: float = 0.0
    last_error: Optional[str] = None


class GeminiKeyManager:
    """Manages a pool of Google Gemini API keys with automatic failover, 429 rotation, and persistence."""

    def __init__(self):
        self._keys: List[ManagedKey] = []
        self._load_keys()

    def _load_keys(self) -> None:
        """Loads keys from persistent JSON store and environment variables."""
        loaded_keys: List[str] = []

        # 1. Load from persistent storage file if present
        if os.path.exists(STORAGE_FILE):
            try:
                with open(STORAGE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        loaded_keys.extend([clean_gemini_key(k) for k in data if clean_gemini_key(k)])
            except Exception as e:
                logger.warning(f"Failed to read {STORAGE_FILE}: {e}")

        # 2. Load from environment variable (GEMINI_API_KEYS comma-separated)
        env_keys = os.getenv("GEMINI_API_KEYS", "")
        if env_keys:
            for k in env_keys.split(","):
                ck = clean_gemini_key(k)
                if ck and ck not in loaded_keys:
                    loaded_keys.append(ck)

        # 3. Load from primary GEMINI_API_KEY if not placeholder
        primary_key = clean_gemini_key(settings.GEMINI_API_KEY or "")
        if primary_key and not primary_key.startswith("mock_") and primary_key not in loaded_keys:
            loaded_keys.insert(0, primary_key)

        self._keys = [
            ManagedKey(
                key=k,
                masked_key=mask_key(k),
                is_active=True,
            )
            for k in loaded_keys
        ]
        logger.info(f"GeminiKeyManager initialized with {len(self._keys)} key(s).")

    def _persist_keys(self) -> None:
        """Saves current keys to local JSON file."""
        try:
            raw_keys = [k.key for k in self._keys]
            with open(STORAGE_FILE, "w", encoding="utf-8") as f:
                json.dump(raw_keys, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist keys to {STORAGE_FILE}: {e}")

    def get_keys_status(self) -> List[Dict[str, Any]]:
        """Returns metadata and rate-limit status for all registered keys."""
        now = time.time()
        results = []
        for idx, k in enumerate(self._keys):
            is_cooling = k.cooldown_until > now
            cooldown_remaining = max(0, int(k.cooldown_until - now)) if is_cooling else 0
            results.append({
                "index": idx,
                "masked_key": k.masked_key,
                "is_primary": idx == 0,
                "is_rate_limited": is_cooling,
                "cooldown_remaining_sec": cooldown_remaining,
                "total_requests": k.total_requests,
                "rate_limit_count": k.rate_limit_count,
                "last_error": k.last_error,
            })
        return results

    def add_key(self, raw_key: str) -> Tuple[bool, str]:
        """Validates and adds a new Gemini API key to the rotation pool."""
        clean = clean_gemini_key(raw_key)
        if not clean:
            return False, "API key cannot be empty."

        if any(k.key == clean for k in self._keys):
            return False, "This API key is already registered in the pool."

        # Quick structural sanity check for Gemini keys
        if not clean.startswith("AIzaSy") and len(clean) < 20:
            return False, "Key does not appear to be a valid Google Gemini API key (must start with AIzaSy)."

        self._keys.append(
            ManagedKey(
                key=clean,
                masked_key=mask_key(clean),
                is_active=True,
            )
        )
        self._persist_keys()
        logger.info(f"Added new Gemini API key to pool ({mask_key(clean)}). Total keys: {len(self._keys)}")
        return True, "API key added successfully."

    def remove_key(self, index: int) -> bool:
        """Removes an API key from the pool by index."""
        if 0 <= index < len(self._keys):
            removed = self._keys.pop(index)
            self._persist_keys()
            logger.info(f"Removed API key {removed.masked_key} from pool. Remaining: {len(self._keys)}")
            return True
        return False

    def get_active_key(self) -> Optional[str]:
        """Finds the first available key that is not currently on rate-limit cooldown."""
        now = time.time()
        for k in self._keys:
            if k.is_active and k.cooldown_until <= now:
                return k.key

        # If all keys are on cooldown, check if any key will recover soonest
        if self._keys:
            sorted_keys = sorted(self._keys, key=lambda x: x.cooldown_until)
            logger.warning(
                f"All {len(self._keys)} Gemini keys are currently rate-limited. Earliest cooldown expires in {max(0, int(sorted_keys[0].cooldown_until - now))}s."
            )
            return sorted_keys[0].key

        return None

    def mark_rate_limited(self, key: str, cooldown_seconds: int = 65, error_msg: Optional[str] = None) -> None:
        """Marks a key as rate-limited/exhausted and puts it on temporary cooldown."""
        for k in self._keys:
            if k.key == key:
                k.rate_limit_count += 1
                k.cooldown_until = time.time() + cooldown_seconds
                k.last_error = error_msg or "429 Quota Exhausted"
                logger.warning(
                    f"Gemini API key {k.masked_key} hit rate limit / quota exhaustion. On cooldown for {cooldown_seconds}s."
                )
                break

    def record_success(self, key: str) -> None:
        """Records a successful API call for the given key."""
        for k in self._keys:
            if k.key == key:
                k.total_requests += 1
                k.last_used = time.time()
                k.last_error = None
                break

    def execute_with_failover(self, operation: Callable[[str], Any]) -> Any:
        """Executes an LLM operation with automatic key rotation upon hitting 429 quota exhaustion."""
        now = time.time()
        # Find candidates not currently cooling down, plus candidates sorted by cooldown
        candidates = [k for k in self._keys if k.is_active and k.cooldown_until <= now]
        if not candidates and self._keys:
            candidates = sorted(self._keys, key=lambda x: x.cooldown_until)

        if not candidates:
            # Fall back to configured settings key if no managed keys
            primary = clean_gemini_key(settings.GEMINI_API_KEY or "")
            if primary and not primary.startswith("mock_"):
                return operation(primary)
            raise RuntimeError("No valid Gemini API keys configured.")

        last_exc: Optional[Exception] = None
        for managed_k in candidates:
            k_str = managed_k.key
            try:
                res = operation(k_str)
                self.record_success(k_str)
                return res
            except Exception as exc:
                err_str = str(exc).lower()
                is_quota_exhausted = (
                    "429" in err_str
                    or "resource_exhausted" in err_str
                    or "quota" in err_str
                    or "rate limit" in err_str
                )

                if is_quota_exhausted:
                    logger.warning(
                        f"Key {managed_k.masked_key} exhausted. Rotating to next available key in pool."
                    )
                    self.mark_rate_limited(k_str, cooldown_seconds=65, error_msg=str(exc))
                    last_exc = exc
                    continue
                else:
                    # Non-quota error (e.g., prompt error or network timeout)
                    raise exc

        raise last_exc or RuntimeError("All Gemini API keys in the pool failed or are exhausted.")

    def test_key(self, raw_key: str) -> Dict[str, Any]:
        """Performs a live test call to Google Gemini with the provided key to verify validity and latency."""
        clean = clean_gemini_key(raw_key)
        if not clean:
            return {"valid": False, "message": "Key is empty"}

        start_t = time.time()
        try:
            from google import genai

            client = genai.Client(api_key=clean)
            # Test with standard lightweight model
            model_to_test = settings.GEMINI_MODEL
            try:
                response = client.models.generate_content(
                    model=model_to_test,
                    contents="Respond with the word: READY",
                )
            except Exception:
                # Fallback model test
                model_to_test = "gemini-1.5-flash"
                response = client.models.generate_content(
                    model=model_to_test,
                    contents="Respond with the word: READY",
                )

            latency_ms = round((time.time() - start_t) * 1000, 1)
            reply_text = (response.text or "").strip()
            return {
                "valid": True,
                "message": f"Verified! Model responded: '{reply_text}'",
                "latency_ms": latency_ms,
                "model": model_to_test,
            }
        except Exception as e:
            latency_ms = round((time.time() - start_t) * 1000, 1)
            err_msg = str(e)
            if "API_KEY_INVALID" in err_msg or "invalid api key" in err_msg.lower():
                return {"valid": False, "message": "Invalid API Key: Rejected by Google Gemini.", "error": err_msg}
            if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                return {"valid": False, "message": "Key is valid, but currently rate-limited (429 Quota Exhausted).", "error": err_msg}
            return {"valid": False, "message": f"Connection error: {err_msg}", "error": err_msg}


# Singleton instance
_key_manager_instance: Optional[GeminiKeyManager] = None


def get_key_manager() -> GeminiKeyManager:
    global _key_manager_instance
    if _key_manager_instance is None:
        _key_manager_instance = GeminiKeyManager()
    return _key_manager_instance
