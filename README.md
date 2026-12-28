# Proxy Press OSS

A small, local-only companion to [Silhouette Card Maker](https://github.com/alan-cha/silhouette-card-maker) for printing user-supplied custom cards and playtest material. It extracts the synthetic-bleed and print-sheet manifest logic used in the private Proxy Press workflow, and provides a new standalone command-line wrapper.

## What it does

- Prepares cards in the exact input order, with optional 3 mm synthetic edge bleed.
- Calls an existing Silhouette Card Maker installation for the standard eight-up A4 layout and three-point registration marks.
- Independently validates the output PDF page count and writes a per-card sheet/slot map and effective input DPI warning.
- Never fetches card images, contacts an online service, or sends a print job.

This is the initial public companion release, not the full private desktop application. External adoption has not yet been established. The upstream layout and matching cut templates belong to Silhouette Card Maker, not to this project.

## Installation and use

Install Python 3.10+ and the dependencies for this companion:

```sh
python -m pip install .
```

Follow [Silhouette Card Maker's setup](https://alan-cha.github.io/silhouette-card-maker/) in a separate checkout. Use a compatible version with A4, standard cards, three-point registration and the options below. Pass its Python interpreter if its dependencies are installed in a different virtual environment.

```sh
python -m proxy_press_oss --engine /path/to/silhouette-card-maker \
  --python /path/to/engine/venv/bin/python \
  --output cards.pdf first.png second.png
```

Use `--has-bleed` only when all input images include an existing 3 mm bleed. Otherwise the companion extends edge pixels rather than sacrificing the original card face. Inputs should have the standard 63 × 88 mm proportions. The output is A4 landscape at actual size; use the upstream matching A4 standard cutting template and verify registration with a test sheet before production. No printer or cutter is controlled by this tool.

The JSON sidecar maps the original input order to sheet and slot, records source resolution, and flags low effective DPI. DPI cannot establish photographic detail, especially for AI-upscaled files. It includes local input basenames; do not share the sidecar if those names are private.

## Scope and credits

- Companion code adapted from an existing locally maintained Proxy Press print workflow.
- Silhouette Card Maker: Alan Cha and contributors, MIT license. Its engine, templates, fonts and assets are not bundled here; preserve its license and documentation in your own checkout.
- This project is for original, authorized and clearly identifiable playtest material, not counterfeiting or misrepresenting official cards.
- No private artworks, account integrations, settings, credentials or print jobs are included.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests use synthetic images and an isolated simulated engine. The initial release was additionally checked against a local Silhouette Card Maker installation on Windows using nine synthetic images, producing two A4 PDF pages with independent page-count verification. Real printer/cutter alignment must be checked separately. Contributions about print accuracy, input validation, and reproducible test cases are welcome.
