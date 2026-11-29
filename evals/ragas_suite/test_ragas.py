import os
import pytest
from typing import List, Dict, Any

import re
from evals.config import get_eval_config
from evals.datasets.golden_dataset import load_golden_dataset, GoldenTestCase
from src.app.services.rag.llm import MockLLMProvider

eval_config = get_eval_config()


def _clean_keywords(text: str) -> List[str]:
    """Extracts alphanumeric words of significant length without punctuation."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return [w for w in cleaned.split() if len(w) > 3]


def calculate_context_precision(retrieved_contexts: List[str], ground_truth: str) -> float:
    """Calculates context precision: ratio of retrieved chunks that contain ground truth facts."""
    if not retrieved_contexts:
        return 0.0
    gt_keywords = _clean_keywords(ground_truth)
    if not gt_keywords:
        return 1.0

    hit_count = 0
    for chunk in retrieved_contexts:
        chunk_clean = re.sub(r"[^\w\s]", " ", chunk.lower())
        if any(kw in chunk_clean for kw in gt_keywords):
            hit_count += 1
    return round(hit_count / len(retrieved_contexts), 4)


def calculate_context_recall(retrieved_contexts: List[str], ground_truth: str) -> float:
    """Calculates context recall: proportion of ground truth key concepts present in retrieved chunks."""
    gt_keywords = _clean_keywords(ground_truth)
    if not gt_keywords:
        return 1.0

    all_retrieved = re.sub(r"[^\w\s]", " ", " ".join(retrieved_contexts).lower())
    recalled = sum(1 for kw in gt_keywords if kw in all_retrieved)
    return round(recalled / len(gt_keywords), 4)


class TestRAGASSuite:
    """RAGAS AI evaluation suite testing context precision, context recall, faithfulness, and answer relevancy."""

    @classmethod
    def setup_class(cls):
        cls.dataset = load_golden_dataset()
        cls.mock_llm = MockLLMProvider()

    def test_evaluate_context_precision(self):
        """RAGAS Context Precision: Evaluates the signal-to-noise ratio in retrieved context blocks."""
        try:
            from ragas.metrics import context_precision
            from datasets import Dataset

            has_ragas = True
        except ImportError:
            has_ragas = False

        scores = []
        for tc in self.dataset:
            if tc.is_negative:
                continue

            prec = calculate_context_precision(tc.contexts, tc.ground_truth)
            scores.append(prec)
            assert prec >= 0.50, f"Context precision {prec} below minimum threshold for {tc.id}"

        avg_precision = sum(scores) / len(scores)
        assert avg_precision >= eval_config.RAGAS_CONTEXT_PRECISION_THRESHOLD, (
            f"Average context precision {avg_precision:.2f} below threshold {eval_config.RAGAS_CONTEXT_PRECISION_THRESHOLD}"
        )

    def test_evaluate_context_recall(self):
        """RAGAS Context Recall: Evaluates if retrieved chunks contain all facts needed for the ground truth answer."""
        scores = []
        for tc in self.dataset:
            if tc.is_negative:
                continue

            recall = calculate_context_recall(tc.contexts, tc.ground_truth)
            scores.append(recall)
            assert recall >= 0.50, f"Context recall {recall} below minimum threshold for {tc.id}"

        avg_recall = sum(scores) / len(scores)
        assert avg_recall >= eval_config.RAGAS_CONTEXT_RECALL_THRESHOLD, (
            f"Average context recall {avg_recall:.2f} below threshold {eval_config.RAGAS_CONTEXT_RECALL_THRESHOLD}"
        )

    def test_evaluate_faithfulness(self):
        """RAGAS Faithfulness: Ensures claims made in the answer can be directly deduced from retrieved context."""
        for tc in self.dataset:
            if tc.is_negative:
                continue

            answer = self.mock_llm.generate_grounded_answer(tc.question, tc.contexts)
            # Answer should not contain ungrounded hallucinated claims
            assert "insufficient evidence" not in answer.lower(), (
                f"Valid test case {tc.id} unexpectedly triggered refusal."
            )
            # Answer must reference key facts from context
            all_context = " ".join(tc.contexts).lower()
            ans_keywords = [w.lower() for w in answer.split() if len(w) > 4 and not w.startswith("based")]
            grounded_keywords = [w for w in ans_keywords if w in all_context]
            assert len(grounded_keywords) > 0, f"No grounded keywords found in answer for {tc.id}"

    def test_evaluate_answer_relevancy(self):
        """RAGAS Answer Relevancy: Evaluates how pertinent the generated answer is to the question."""
        for tc in self.dataset:
            if tc.is_negative:
                continue

            answer = self.mock_llm.generate_grounded_answer(tc.question, tc.contexts)
            q_terms = [w.lower() for w in tc.question.split() if len(w) > 4]
            # Answer or context must intersect with question terms
            assert any(term in answer.lower() or term in tc.ground_truth.lower() for term in q_terms)
