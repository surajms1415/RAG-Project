import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class GoldenTestCase:
    id: str
    category: str
    document_type: str
    document_title: str
    question: str
    ground_truth: str
    contexts: List[str]
    page_number: Optional[int]
    section: Optional[str]
    expected_behavior: str

    @property
    def is_negative(self) -> bool:
        return self.expected_behavior == "refusal_insufficient_evidence"


def load_golden_dataset(json_path: Optional[str] = None) -> List[GoldenTestCase]:
    """Loads and parses the golden evaluation dataset from JSON."""
    if json_path is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        json_path = os.path.join(base_dir, "golden_dataset.json")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    test_cases: List[GoldenTestCase] = []
    for item in data.get("test_cases", []):
        test_cases.append(
            GoldenTestCase(
                id=item["id"],
                category=item["category"],
                document_type=item["document_type"],
                document_title=item["document_title"],
                question=item["question"],
                ground_truth=item["ground_truth"],
                contexts=item.get("contexts", []),
                page_number=item.get("page_number"),
                section=item.get("section"),
                expected_behavior=item.get("expected_behavior", "answer_with_citations"),
            )
        )
    return test_cases
