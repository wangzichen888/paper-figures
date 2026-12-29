# Contributing

Thank you for your interest in improving `paper-figures`!

## Development Setup
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test,docx]"
.venv/bin/python -B -m pytest tests -q
```

## Before Opening a Pull Request
1. Run the full test suite (`pytest tests -q -ra`).
2. Run the repository hygiene / privacy scanner:
   ```bash
   python tools/privacy_scan.py --target . --ignore-dev-dirs --json
   ```
3. If you add or modify a visual recipe, regenerate gallery assets with `python tools/render_gallery.py --out docs/gallery` and visually inspect the rendered PNGs for overlap, clipping, and grayscale readability.
4. Keep changes pure Matplotlib + NumPy (no heavy extra runtime dependencies without discussion).
5. All contributions are licensed under **GNU AGPL-3.0-or-later** (see [LICENSE](LICENSE)).
