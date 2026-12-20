# Differential Privacy with R2T

HKUST IP

This project implements Race-to-the-Top (R2T) to answer multi-table SQL queries under differential privacy. It evaluates query accuracy and runtime on synthetic TPC-H data at scale factor 0.5.

# Introduction

The experiments cover two queries on orders placed in 1995. Query A counts line items received after the commit date. Query B sums discounted revenue for parts whose type ends in BRASS. Query A protects customers, while Query B protects both customers and suppliers.

We examine how the privacy budget ε and the global sensitivity bound G affect query accuracy. We also compare serial and parallel solving and measure the effect of early stopping.

# Experimental Environment

- Ubuntu 22.04 LTS
- Python 3.8.10 and Jupyter Notebook
- SQLite 3.36.0
- SciPy 1.10.1 with the HiGHS solver

# Experiment Steps

**Step 1.** Install the dependencies from the project root.

```bash
python -m pip install -r requirements.txt
```

**Step 2.** Generate TPC-H data using DBGEN with `dbgen -s 0.5`. Place the generated `.tbl` files in `data/sf0.5/`.

**Step 3.** Import the data into SQLite and export the query inputs to a new or empty directory.

```bash
python prepare_queries.py --data-dir data/sf0.5 --output-dir runs/sf0.5
```

**Step 4.** Set `PROJECT_DIR` in `r2t_formal_experiments.ipynb` and `ROOT` in `r2t_parallel_early_stop.ipynb` to the absolute path of your project folder.

**Step 5.** Run `r2t_formal_experiments.ipynb` to evaluate query accuracy across five privacy budgets and three sensitivity bounds per query, then review the serial runtime measurements.

**Step 6.** Run `r2t_parallel_early_stop.ipynb` to compare the four solver configurations and verify that they produce the same R2T estimate in each trial.

Both notebooks include saved outputs from a repeat run. Runtime measurements may differ from those in the report.
