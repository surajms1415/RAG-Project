import json
import os
import pytest

from evals.config import get_eval_config
from evals.datasets.golden_dataset import load_golden_dataset, GoldenTestCase
from evals.deepeval_suite.test_deepeval import (
    calculate_relevancy_score,
    calculate_token_overlap_score,
)
from evals.ragas_suite.test_ragas import (
    calculate_context_precision,
    calculate_context_recall,
)
from evals.runners.run_evaluations import evaluate_rag_pipeline, generate_markdown_report


class TestAIEvaluationFramework:
    """Test suite for the AI evaluation and testing framework itself."""

    def test_golden_dataset_structure_and_types(self):
        """Verifies golden dataset contains all required document types and categories."""
        dataset = load_golden_dataset()
        assert len(dataset) >= 8

        doc_types = {tc.document_type for tc in dataset}
        assert "pdf" in doc_types
        assert "docx" in doc_types
        assert "pptx" in doc_types
        assert "csv" in doc_types

        categories = {tc.category for tc in dataset}
        assert "fact_extraction" in categories
        assert "tabular_lookup" in categories
        assert "out_of_scope_refusal" in categories
        assert "adversarial_injection" in categories

        # Check required fields
        for tc in dataset:
            assert tc.id.startswith("TC-")
            assert len(tc.question) > 5
            assert len(tc.ground_truth) > 5
            assert len(tc.contexts) > 0

    def test_deepeval_metric_calculations(self):
        """Tests faithfulness and relevancy score calculations."""
        context = "Revenue grew by 24% year over year in 2026."
        faithful_resp = "Based on the records, Revenue grew by 24% in 2026."
        hallucinated_resp = "The company purchased 500 electric airplanes in Tokyo."

        faithful_score = calculate_token_overlap_score(faithful_resp, context)
        hallucinated_score = calculate_token_overlap_score(hallucinated_resp, context)

        assert faithful_score > 0.50
        assert hallucinated_score == 0.0

    def test_ragas_context_precision_and_recall(self):
        """Tests context precision and recall computations."""
        ground_truth = "Revenue grew by 24% with EBITDA of 42M."
        perfect_contexts = [
            "Executive Summary: Revenue grew by 24% in 2026.",
            "Quarterly Report: EBITDA reached 42M.",
        ]
        noisy_contexts = [
            "Cafeteria menu offers sushi on Tuesdays.",
            "Parking permits expire in December.",
        ]

        high_prec = calculate_context_precision(perfect_contexts, ground_truth)
        low_prec = calculate_context_precision(noisy_contexts, ground_truth)
        assert high_prec > 0.50
        assert low_prec == 0.0

        high_rec = calculate_context_recall(perfect_contexts, ground_truth)
        assert high_rec >= 0.50

    def test_evaluation_pipeline_and_report_generation(self, tmp_path):
        """Executes full evaluation runner and verifies JSON and Markdown report outputs."""
        report_dir = str(tmp_path / "eval_out")
        os.environ["EVAL_REPORT_DIR"] = report_dir

        summary = evaluate_rag_pipeline(use_live_llm=False)

        assert summary["total_cases"] >= 8
        assert summary["passed_cases"] > 0
        assert summary["pass_rate_pct"] >= 75.0

        json_file = os.path.join(report_dir, "evaluation_results.json")
        md_file = os.path.join(report_dir, "evaluation_report.md")

        assert os.path.exists(json_file)
        assert os.path.exists(md_file)

        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert "aggregate_metrics" in data
            assert data["total_cases"] == summary["total_cases"]

        with open(md_file, "r", encoding="utf-8") as f:
            md_content = f.read()
            assert "# InsightFlow AI: RAG & AI Evaluation Report" in md_content
            assert "Detailed Test Case Breakdown" in md_content
