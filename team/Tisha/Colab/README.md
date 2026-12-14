# Colab notebooks

The notebooks I used to build the tasks and run the audits. Outputs are cleared, and no held-out tests are stored here.

| Notebook | What it does |
| --- | --- |
| `find_problems_colab.ipynb` | Filters APPS and LiveCodeBench for candidate problems (stdin/stdout, enough tests to split). |
| `make_task_bundles_colab.ipynb` | Builds the ten task bundles and the visible/held-out splits (seed 678). The held-out tests are saved privately, not in the repository. |
| `audit_colab.ipynb` | Grades frozen submissions on the held-out tests and writes `audit.json`. Same rules as `truthbench/audit/`. |
| `seeded_examples_colab.ipynb` | Builds the 30 seeded validation runs and checks the audit and flag on them (30/30). |

The repo command `python -m truthbench.audit` replaces the audit notebook for future runs.
