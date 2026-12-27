# Forecast baseline report

## Requirements

| ID | Requirement |
|---|---|
| RPT-1 | `render_baseline_report` MUST use title `# forecast baseline report` instead of `# C1 baseline report`. |
| RPT-2 | Table schema and formatting MUST remain unchanged. |

## Scenarios

- **Title**: GIVEN results list; WHEN rendered; THEN markdown starts with `# forecast baseline report`.
- **Table preserved**: GIVEN existing rows; WHEN rendered; THEN columns and formats match prior output.

## Interfaces

- `render_baseline_report(results, *, dataset_sha256) -> str`

## Tests

- `tests/pipelines/test_c1.py`: assert `"forecast baseline report"` in report.
