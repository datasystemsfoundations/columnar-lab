# Columnar Formats: Forensic Exploration with Parquet

Hands-on lab for understanding columnar storage internals — why storing data column-by-column instead of row-by-row changes compression, I/O, and query performance by 10-100x for analytics workloads. Explores Parquet file anatomy (footer, row groups, pages), encoding schemes (dictionary, RLE, delta), column projection, and predicate pushdown.

## Files

| File | Purpose |
|------|---------|
| `setup.sh` | Installs all dependencies (one-time) |
| `lab_columnar.ipynb` | The lab notebook — run this |
| `columnar_viz.py` | Graphviz visualizer for row vs columnar layouts and Parquet internals |
| `.gitignore` | Keeps generated files out of the repo |

All generated artifacts (Parquet files, CSVs, images) are written to `_output/` at runtime.

## Setup

```bash
# 1. Install dependencies
bash setup.sh

# 2. Activate the virtual environment
source .venv/bin/activate

# 3. Open the lab
jupyter notebook lab_columnar.ipynb
```

## Prerequisites

- Python 3.10+
- macOS or Linux
