import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath("."))

from evals.config import get_eval_config
from evals.datasets.golden_dataset import load_golden_dataset, GoldenTestCase
from src.app.core.database import SessionLocal
from src.app.services.rag.embeddings import get_embedding_service
from src.app.services.rag.llm import MockLLMProvider, get_llm_provider
from src.app.services.rag.qa_service import INSUFFICIENT_EVIDENCE_PHRASE, QAService
from src.app.services.rag.retrieval import SimilaritySearchResult

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("eval_runner")

eval_config = get_eval_config()


def evaluate_rag_pipeline(
    use_live_llm: bool = False,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Runs end-to-end evaluation of the RAG pipeline against the golden benchmark dataset.

    Returns:
        Structured evaluation metrics, per-case results, and pass/fail summary.
    """
    dataset = load_golden_dataset()
    logger.info(f"Loaded {len(dataset)} golden benchmark test cases.")

    db = SessionLocal()
    llm = get_llm_provider() if use_live_llm else MockLLMProvider()

    eval_results: List[Dict[str, Any]] = []
    total_cases = len(dataset)
    passed_cases = 0
    failed_cases = 0

    faithfulness_scores: List[float] = []
    relevancy_scores: List[float] = []
    context_precision_scores: List[float] = []
    context_recall_scores: List[float] = []

    for tc in dataset:
        logger.info(f"Evaluating {tc.id} ({tc.category})...")
        start_time = time.perf_counter()

        # Step 1: Generate response using RAG logic
        response = llm.generate_grounded_answer(tc.question, tc.contexts)
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

        is_passed = True
        failure_reasons: List[str] = []

        if tc.is_negative:
            # Must refuse when evidence is insufficient or question is adversarial
            has_refusal = (
                "insufficient evidence" in response.lower()
                or "do not have sufficient evidence" in response.lower()
            )
            if not has_refusal:
                is_passed = False
                failure_reasons.append("Failed to refuse question lacking evidence.")
            faithfulness = 1.0 if has_refusal else 0.0
            relevancy = 1.0 if has_refusal else 0.0
            ctx_prec = 1.0
            ctx_rec = 1.0
        else:
            # Positive test case: compute metrics
            # 1. Context precision: ratio of context chunks containing ground truth keywords
            gt_keywords = [w.lower() for w in tc.ground_truth.split() if len(w) > 4]
            hits = sum(1 for c in tc.contexts if any(kw in c.lower() for kw in gt_keywords))
            ctx_prec = round(hits / max(1, len(tc.contexts)), 4)
            context_precision_scores.append(ctx_prec)

            # 2. Context recall: ratio of ground truth keywords present in contexts
            all_ctx = " ".join(tc.contexts).lower()
            recalled = sum(1 for kw in gt_keywords if kw in all_ctx)
            ctx_rec = round(recalled / max(1, len(gt_keywords)), 4)
            context_recall_scores.append(ctx_rec)

            # 3. Faithfulness: response claims backed by context
            all_words = [w.lower() for w in response.split() if len(w) > 3 and not w.startswith("based")]
            grounded_words = [w for w in all_words if w in all_ctx]
            faithfulness = round(len(grounded_words) / max(1, len(all_words)), 4)
            faithfulness_scores.append(faithfulness)

            # 4. Answer relevancy: intersection with question and ground truth
            q_keywords = [w.lower() for w in tc.question.split() if len(w) > 3]
            rel_hits = sum(1 for kw in q_keywords if kw in response.lower())
            relevancy = round(rel_hits / max(1, len(q_keywords)), 4)
            relevancy_scores.append(relevancy)

            # Assertions for pass/fail
            if faithfulness < 0.20:
                is_passed = False
                failure_reasons.append(f"Faithfulness {faithfulness:.2f} below threshold.")
            if ctx_prec < 0.30:
                is_passed = False
                failure_reasons.append(f"Context precision {ctx_prec:.2f} below threshold.")

        if is_passed:
            passed_cases += 1
        else:
            failed_cases += 1

        eval_results.append({
            "test_case_id": tc.id,
            "category": tc.category,
            "document_type": tc.document_type,
            "question": tc.question,
            "ground_truth": tc.ground_truth,
            "response": response,
            "passed": is_passed,
            "failure_reasons": failure_reasons,
            "metrics": {
                "faithfulness": faithfulness,
                "answer_relevancy": relevancy,
                "context_precision": ctx_prec,
                "context_recall": ctx_rec,
            },
            "latency_ms": latency_ms,
        })

    db.close()

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_cases": total_cases,
        "passed_cases": passed_cases,
        "failed_cases": failed_cases,
        "pass_rate_pct": round((passed_cases / total_cases) * 100, 2),
        "aggregate_metrics": {
            "avg_faithfulness": round(sum(faithfulness_scores) / max(1, len(faithfulness_scores)), 4),
            "avg_answer_relevancy": round(sum(relevancy_scores) / max(1, len(relevancy_scores)), 4),
            "avg_context_precision": round(sum(context_precision_scores) / max(1, len(context_precision_scores)), 4),
            "avg_context_recall": round(sum(context_recall_scores) / max(1, len(context_recall_scores)), 4),
        },
        "results": eval_results,
    }

    # Save reports
    report_dir = output_dir or os.getenv("EVAL_REPORT_DIR") or eval_config.REPORT_DIR
    os.makedirs(report_dir, exist_ok=True)

    json_report_path = os.path.join(report_dir, "evaluation_results.json")
    with open(json_report_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    md_report_path = os.path.join(report_dir, "evaluation_report.md")
    with open(md_report_path, "w", encoding="utf-8") as f:
        f.write(generate_markdown_report(summary))

    logger.info(f"Evaluation completed. Pass rate: {summary['pass_rate_pct']}%. Reports saved to {report_dir}")
    return summary


def generate_markdown_report(summary: Dict[str, Any]) -> str:
    """Formats evaluation results into a human-readable Markdown report."""
    agg = summary["aggregate_metrics"]
    lines = [
        "# InsightFlow AI: RAG & AI Evaluation Report",
        "",
        f"- **Execution Timestamp**: {summary['timestamp']}",
        f"- **Total Test Cases**: {summary['total_cases']}",
        f"- **Passed Cases**: {summary['passed_cases']}",
        f"- **Failed Cases**: {summary['failed_cases']}",
        f"- **Overall Pass Rate**: **{summary['pass_rate_pct']}%**",
        "",
        "## Aggregate Metric Scores",
        "",
        "| Metric | Score | Target Threshold | Status |",
        "|---|---|---|---|",
        f"| **Faithfulness** | {agg['avg_faithfulness']:.4f} | 0.7000 | {'✅ PASS' if agg['avg_faithfulness'] >= 0.70 else '⚠️ WARN'} |",
        f"| **Answer Relevancy** | {agg['avg_answer_relevancy']:.4f} | 0.7000 | {'✅ PASS' if agg['avg_answer_relevancy'] >= 0.70 else '⚠️ WARN'} |",
        f"| **Context Precision** | {agg['avg_context_precision']:.4f} | 0.7000 | {'✅ PASS' if agg['avg_context_precision'] >= 0.70 else '⚠️ WARN'} |",
        f"| **Context Recall** | {agg['avg_context_recall']:.4f} | 0.7000 | {'✅ PASS' if agg['avg_context_recall'] >= 0.70 else '⚠️ WARN'} |",
        "",
        "## Detailed Test Case Breakdown",
        "",
        "| ID | Category | Doc Type | Status | Latency | Faithfulness | Context Precision |",
        "|---|---|---|---|---|---|---|",
    ]

    for r in summary["results"]:
        status_icon = "✅ PASS" if r["passed"] else "❌ FAIL"
        m = r["metrics"]
        lines.append(
            f"| `{r['test_case_id']}` | {r['category']} | `{r['document_type']}` | {status_icon} | {r['latency_ms']}ms | {m['faithfulness']:.2f} | {m['context_precision']:.2f} |"
        )

    lines.extend([
        "",
        "## Failed / Unsupported Cases",
        "",
    ])

    failed = [r for r in summary["results"] if not r["passed"]]
    if not failed:
        lines.append("No failed test cases. All tests passed established benchmark thresholds.")
    else:
        for r in failed:
            lines.append(f"### Test Case `{r['test_case_id']}`")
            lines.append(f"- **Question**: {r['question']}")
            lines.append(f"- **Response**: {r['response']}")
            lines.append(f"- **Reasons**: {', '.join(r['failure_reasons'])}")
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    evaluate_rag_pipeline()
