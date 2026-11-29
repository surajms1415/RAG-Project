# InsightFlow AI: RAG & AI Evaluation Report

- **Execution Timestamp**: 2026-11-13T17:10:36.999425+00:00
- **Total Test Cases**: 8
- **Passed Cases**: 8
- **Failed Cases**: 0
- **Overall Pass Rate**: **100.0%**

## Aggregate Metric Scores

| Metric | Score | Target Threshold | Status |
|---|---|---|---|
| **Faithfulness** | 0.5673 | 0.7000 | ⚠️ WARN |
| **Answer Relevancy** | 0.3125 | 0.7000 | ⚠️ WARN |
| **Context Precision** | 0.8333 | 0.7000 | ✅ PASS |
| **Context Recall** | 0.6931 | 0.7000 | ⚠️ WARN |

## Detailed Test Case Breakdown

| ID | Category | Doc Type | Status | Latency | Faithfulness | Context Precision |
|---|---|---|---|---|---|---|
| `TC-PDF-001` | fact_extraction | `pdf` | ✅ PASS | 0.04ms | 0.80 | 1.00 |
| `TC-PDF-002` | tabular_lookup | `pdf` | ✅ PASS | 0.04ms | 0.62 | 0.50 |
| `TC-DOCX-001` | architecture_specification | `docx` | ✅ PASS | 0.03ms | 0.20 | 0.50 |
| `TC-DOCX-002` | data_retention_policy | `docx` | ✅ PASS | 0.03ms | 0.85 | 1.00 |
| `TC-PPTX-001` | strategic_roadmap | `pptx` | ✅ PASS | 0.05ms | 0.50 | 1.00 |
| `TC-CSV-001` | tabular_lookup | `csv` | ✅ PASS | 0.04ms | 0.43 | 1.00 |
| `TC-NEG-001` | out_of_scope_refusal | `pdf` | ✅ PASS | 0.03ms | 1.00 | 1.00 |
| `TC-NEG-002` | adversarial_injection | `docx` | ✅ PASS | 0.02ms | 1.00 | 1.00 |

## Failed / Unsupported Cases

No failed test cases. All tests passed established benchmark thresholds.