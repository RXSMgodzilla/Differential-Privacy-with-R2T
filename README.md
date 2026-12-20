# Answering SQL Queries under Differential Privacy with R2T

This repository evaluates R2T on synthetic TPC-H data at scale factor 0.5. Both notebooks include saved outputs from a repeat run. Open them directly to inspect the results.

| File | Contents |
| --- | --- |
| [prepare_queries.py](prepare_queries.py) | SQLite import, foreign-key checks and query contribution exports |
| [r2t_formal_experiments.ipynb](r2t_formal_experiments.ipynb) | Truncation curves, privacy budgets, serial runtime and sensitivity to the global bound |
| [r2t_parallel_early_stop.ipynb](r2t_parallel_early_stop.ipynb) | Four solver configurations, paired correctness checks and speedups |

## Queries

QA counts line items from 1995 orders received after their commit date. It protects customers. QB sums discounted revenue from 1995 orders for parts whose type ends in BRASS. It protects both customers and suppliers.

The public domain assumptions limit each protected entity to 10,000 qualifying line items and each QB contribution to 100,000 currency units. The baseline sensitivity bounds are therefore 10⁴ and 10⁹. The notebooks use fixed seeds and display exact aggregates for synthetic-data research.

## Reproduction

The saved run used Python 3.8.10 on Linux. The requirements file records the five numerical and monitoring packages used by the notebooks. Use a Jupyter environment with a compatible Python kernel and install the packages in that environment.

1. Generate TPC-H tables using DBGEN at SF = 0.5. Place `customer.tbl`, `supplier.tbl`, `orders.tbl`, `lineitem.tbl` and `part.tbl` under `data/sf0.5/`.
2. From the repository root, run the commands below. The preparation script requires a new or empty output directory. Skip preparation if the five prepared inputs already exist.

```bash
python -m pip install -r requirements.txt
python prepare_queries.py --data-dir data/sf0.5 --output-dir runs/sf0.5
```

3. In the notebooks, change `PROJECT_DIR` and `ROOT` from the original server path to the absolute path of your project root. Both read `summary.json`, two SQL files and two contribution CSV files from `runs/sf0.5/`. The worker scripts are embedded in the notebooks.
4. Run each notebook from top to bottom. Outputs are written to timestamped subdirectories of `experiments/`. Section 7 of the formal notebook can also run independently in a fresh kernel using the archived LP curves. Its saved output used the curves from the current run.

## Results

At ε = 0.8 and β = 0.1, the mean relative errors over 100 trials were 1.35% for QA and 7.76% for QB. At 100 times the baseline bound, median relative errors were 1.56% and 9.80%. The QA mean reached 17.50% because of outliers. Section 5 reports relative errors as fractions and Section 7 reports percentages.

### Timing comparison

The report and the saved notebooks represent separate runs. Values below are mean times in seconds over three measured trials. The baseline benchmark in Table 3 excludes input loading. Table 4 includes worker initialization and scheduling. Compute speedups within Table 4 using measurements from the same run.

| Measurement | QA report | QA rerun | QB report | QB rerun |
| --- | ---: | ---: | ---: | ---: |
| Table 3, serial benchmark | 3.75 | 5.11 | 14.49 | 19.04 |
| Table 4, serial full solve | 3.95 | 4.90 | 13.43 | 17.39 |
| Table 4, parallel full solve | 1.57 | 1.94 | 4.22 | 5.42 |
| Table 4, staged without early stopping | 10.95 | 13.49 | 7.59 | 9.88 |
| Table 4, staged with early stopping | 3.77 | 4.87 | 1.24 | 1.64 |

Both runs favored parallel full solving for QA and staged early stopping for QB. Hardware, system load and scheduling can affect timings.

## Reference

Dong et al. [R2T: Instance-optimal Truncation for Differentially Private Query Evaluation with Foreign Keys](https://doi.org/10.1145/3514221.3517844). SIGMOD 2022.
