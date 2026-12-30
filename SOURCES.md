# Sources, Provenance, and Licensing Status

## 1. Repository License Status
- **Own source code (`src/paper_figures/`, `tests/`, `docs/`, `skills/paper-figures/`)**:
  Licensed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)** — see [LICENSE](LICENSE).
- **Independent dependency license**: `pymupdf` is a separate third-party package dual-licensed under AGPL-3.0 or a commercial license from Artifex.
- **Important distinction**: `paper-figures` itself is licensed under `AGPL-3.0-or-later` by its authors. Replacing `pymupdf` or obtaining a commercial `pymupdf` license from Artifex does **not** relicense `paper-figures` itself.

## 2. Provenance of Included Files
| Path | Origin | Notes |
| :--- | :--- | :--- |
| `src/paper_figures/**/*.py` | Author-written (refactored from internal competition visualization workflow v2) | Standalone rewrite with strict schema, safety boundaries, and QA checks |
| `docs/*.md`, `skills/paper-figures/**` | Author-written & de-identified | Past competition case numbers and proprietary terms removed; uses pure synthetic demo data |
| `skills/paper-figures/assets/demo/data/demo.csv` | Synthetic | Purely fabricated demo numbers (`Method A/B/C`) for reproducible build/QA verification |
| `PALETTE` in `src/paper_figures/style.py` | Derived from Okabe–Ito colorblind-safe palette | Extended to 8 series hues; standard scientific visualization convention |

## 3. Direct Third-Party Dependencies
Dependencies are declared in `pyproject.toml` and are NOT vendored into this repository:

| Package | Version Constraint | Role | Upstream License Note |
| :--- | :--- | :--- | :--- |
| `matplotlib` | `>=3.8` | Figure rendering | PSF-based (Matplotlib license) |
| `numpy` | `>=1.24` | Numerical arrays | BSD-3-Clause |
| `pymupdf` | `>=1.24.3` | PDF parsing & font/image inspection | **Dual-licensed: AGPL-3.0 or commercial license** — review before choosing a repo license or redistributing bundled binaries |
| `Pillow` | `>=10.0` | PNG DPI & alpha inspection | HPND / MIT-CMU |
| `PyYAML` | `>=6.0` | `figures.yaml` & profile parsing | MIT |
| `python-docx` (optional `[docx]`) | `>=1.1` | DOCX caption/table QA | MIT |
| `pytest` (optional `[test]`) | `>=8.0` | Automated test suite | MIT |

## 4. Excluded Materials
- Legacy `v1` scripts, past competition figure numbers/pages, personal paths, and `__pycache__/*.pyc` artifacts are excluded from this release tree.
- No third-party Agent Skills from external directories are bundled or referenced.
