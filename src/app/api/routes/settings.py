import logging
from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from src.app.services.llm.key_manager import get_key_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings", tags=["Settings & Key Pool"])


class AddKeyRequest(BaseModel):
    key: str = Field(..., min_length=15, description="Google Gemini API key (starts with AIzaSy...)")


class TestKeyRequest(BaseModel):
    key: str = Field(..., min_length=15, description="Google Gemini API key to test")


@router.get("/keys", status_code=status.HTTP_200_OK)
def list_keys() -> Dict[str, Any]:
    """Returns the list of managed API keys, rotation status, and cooldown metrics."""
    km = get_key_manager()
    keys = km.get_keys_status()
    active_key = km.get_active_key()
    return {
        "keys": keys,
        "total_keys": len(keys),
        "has_active_key": active_key is not None,
    }


@router.post("/keys", status_code=status.HTTP_201_CREATED)
def add_api_key(payload: AddKeyRequest) -> Dict[str, Any]:
    """Adds a new Gemini API key to the active rotation pool."""
    km = get_key_manager()
    success, message = km.add_key(payload.key)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {
        "success": True,
        "message": message,
        "keys": km.get_keys_status(),
    }


@router.delete("/keys/{index}", status_code=status.HTTP_200_OK)
def remove_api_key(index: int) -> Dict[str, Any]:
    """Removes an API key from the rotation pool by index."""
    km = get_key_manager()
    success = km.remove_key(index)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key index not found")
    return {
        "success": True,
        "message": "Key removed from pool.",
        "keys": km.get_keys_status(),
    }


@router.post("/keys/test", status_code=status.HTTP_200_OK)
def test_api_key(payload: TestKeyRequest) -> Dict[str, Any]:
    """Tests a Gemini API key with a live ping to verify validity and measure latency."""
    km = get_key_manager()
    result = km.test_key(payload.key)
    return result
