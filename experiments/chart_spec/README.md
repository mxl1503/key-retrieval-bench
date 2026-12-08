# Chart Spec (Measured Only)

This workflow uses **real orchestrator/client/server experiments** and plots from measured outputs.

## 1) Generate chart config files

```bash
python experiments/chart_spec/generate_configs.py
```

Creates:

- `experiments/chart_spec/configs/chart1.yaml`
- `experiments/chart_spec/configs/chart2.yaml`
- `experiments/chart_spec/configs/chart3.yaml`
- `experiments/chart_spec/configs/chart4.yaml`
- `experiments/chart_spec/configs/chart5.yaml`
- `experiments/chart_spec/configs/chart6.yaml`

## 2) Run a chart's experiments

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart1
```

Use `--chart chart2` ... `--chart chart6` similarly.

Optional quick run while testing:

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart1 --limit 30
```

## 3) Plot a chart from measured results

```bash
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart1
```

Use `--chart chart2` ... `--chart chart6` similarly.

Outputs are written to `results/charts/`.

---

## Per-chart commands (run + plot)

### Chart 1

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart1
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart1
```

### Chart 2

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart2
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart2
```

### Chart 3

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart3
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart3
```

### Chart 4

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart4
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart4
```

### Chart 5

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart5
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart5
```

### Chart 6

```bash
PYTHONPATH=src python experiments/chart_spec/run_chart.py --chart chart6
PYTHONPATH=src python experiments/chart_spec/plot_chart.py --chart chart6
```
# Chart Specification Experiment Matrix

This directory contains utilities for generating a benchmark matrix that matches
the capstone chart specification.

## Generate configs

```bash
python experiments/chart_spec/generate_matrix.py
```

This writes:

- `experiments/chart_spec/configs/chart1.yaml`
- `experiments/chart_spec/configs/chart2.yaml`
- `experiments/chart_spec/configs/chart3.yaml`
- `experiments/chart_spec/configs/chart4.yaml`
- `experiments/chart_spec/configs/chart5.yaml`
- `experiments/chart_spec/configs.yaml` (combined, kept for compatibility)

Each file includes:

- Charts 1-6 parameter coverage
- 10 repetitions per point
- shuffled run order (to spread transient noise)
- server profile metadata embedded per config
- `embarrassingly_parallel: true` so each N-file run uses `num_workers = num_files`

## Run configs

Each top-level key in a chart file can be executed using:

```bash
python -m orchestrator --config "experiments/chart_spec/configs/chart1.yaml::<key>"
```

## Render chart-spec outputs

```bash
python -m orchestrator --plot-chart-spec results/chart_spec results/charts
```
