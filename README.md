# Perovskite Solar Cell Tools

Python scripts for cleaning and plotting solar-cell J–V, box-plot, and EQE data.

## Setup

```bash
python -m pip install -r requirements.txt
```

Place source measurements under `data/original-data/` using the folder layout expected by `data_cleaner.py`. The scripts use the `data/` directory beside the scripts, so the project can be moved between computers without editing an absolute path.

## Workflow

1. Set `DATE` in `data_cleaner.py` to the experiment folder date (`M.DD`).
2. Run `python data_cleaner.py` to create cleaned JV, box, and EQE data under `data/clean-data/`.
3. Set the same `DATE` in `plot_all.py`, then run `python plot_all.py` to create figures under `data/data-figure/`.
4. Edit the optional channel labels, box groups, and axis settings in `plot_all.py` for each experiment.

`data/`, generated figures, and analysis outputs are excluded from version control. The reusable fish-color palette is included because `plot_all.py` can use it for consistent plot colors.

## Version 4.0

- Uses project-relative data paths instead of machine-specific absolute paths.
- Keeps the J–V, box-plot, and EQE workflows in the two reusable scripts.
- Adds the current plotting refinements for grouped box plots, consistent figure layout, and font fallback.
- Keeps experiment-specific labels and datasets out of the shared code defaults.
