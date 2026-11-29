import os
from typing import Dict, Any
from pydantic import BaseModel, Field

from src.app.core.config import get_settings

app_settings = get_settings()


class EvaluationConfig(BaseModel):
    """Configuration for AI evaluation suites (DeepEval, RAGAS, promptfoo)."""

    # Model configuration for LLM-as-a-judge
    JUDGE_MODEL: str = os.getenv("EVAL_JUDGE_MODEL", "gemini-2.5-flash")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", app_settings.GEMINI_API_KEY or "")

    # Thresholds for DeepEval metrics (0.0 to 1.0)
    DEEPEVAL_FAITHFULNESS_THRESHOLD: float = float(os.getenv("DEEPEVAL_FAITHFULNESS_THRESHOLD", "0.70"))
    DEEPEVAL_ANSWER_RELEVANCY_THRESHOLD: float = float(os.getenv("DEEPEVAL_ANSWER_RELEVANCY_THRESHOLD", "0.70"))
    DEEPEVAL_CONTEXTUAL_RELEVANCY_THRESHOLD: float = float(os.getenv("DEEPEVAL_CONTEXTUAL_RELEVANCY_THRESHOLD", "0.70"))
    DEEPEVAL_HALLUCINATION_THRESHOLD: float = float(os.getenv("DEEPEVAL_HALLUCINATION_THRESHOLD", "0.30"))

    # Thresholds for RAGAS metrics (0.0 to 1.0)
    RAGAS_CONTEXT_PRECISION_THRESHOLD: float = float(os.getenv("RAGAS_CONTEXT_PRECISION_THRESHOLD", "0.70"))
    RAGAS_CONTEXT_RECALL_THRESHOLD: float = float(os.getenv("RAGAS_CONTEXT_RECALL_THRESHOLD", "0.70"))
    RAGAS_FAITHFULNESS_THRESHOLD: float = float(os.getenv("RAGAS_FAITHFULNESS_THRESHOLD", "0.70"))
    RAGAS_ANSWER_RELEVANCY_THRESHOLD: float = float(os.getenv("RAGAS_ANSWER_RELEVANCY_THRESHOLD", "0.70"))

    # Reporting directory
    REPORT_DIR: str = os.getenv("EVAL_REPORT_DIR", "./eval_reports")


def get_eval_config() -> EvaluationConfig:
    return EvaluationConfig()
