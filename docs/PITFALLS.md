# Common Figure Pitfalls & 60-Second Pre-Submission Checklist

## High-Frequency Engineering & Manuscript Pitfalls
1. **Word rasterizes embedded figures**: verify final exported PDF with `paper-figures check --paper manuscript.pdf` to detect low-DPI or rasterized line art.
2. **Orphaned captions**: keep figure + caption together ("Keep with next" in Word / `figure` float in LaTeX).
3. **Overshrinking figures**: keep width `>= 70 mm` (half-column default `71.0 mm`, full width `146.4 mm`) and final rendered text `>= 6.0 pt`.
4. **Overcrowded panels**: keep `<= 4` main panels per figure; move diagnostics to appendix.
5. **Numbering & citation drift**: verify no duplicate captions, no missing numbers, no uncited figures, and reference-before-caption order (`paper-figures check --paper ... --docx ... --strict`).
6. **Duplicated data**: do not repeat identical numbers in both a body figure and a body table; use the figure for patterns and move exact lookup tables to appendix.
7. **Missing uncertainty definitions**: always name SD / SE / 95% CI / IQR / illustrative interval, plus `n`, units, and conditions.
8. **Missing glyphs & unembedded fonts**: test mixed CJK/Latin titles, spaces, and minus signs (`U+2212`) with `--strict-glyphs` and check PDFs for replacement fonts (e.g. `LastResort`).
9. **Transparent PNG backgrounds**: export opaque white (`facecolor="white"`) so dark-mode viewers or PDF compositors do not invert contrast.
10. **Stale figures after data updates**: always rebuild via `paper-figures build` and verify `figure_registry.csv` hashes before submission.

## 60-Second Pre-Submission Checklist
- [ ] `paper-figures check --spec figures.yaml --strict` passes with 0 FAIL/WARN/UNKNOWN
- [ ] `paper-figures check --registry figure_registry.csv --figure ... --strict` passes for all outputs
- [ ] `paper-figures check --paper manuscript.pdf --docx manuscript.docx --strict` shows zero PDF/DOCX label mismatches
- [ ] Visual spot-check confirms no overlapping labels, no missing CJK/minus glyphs, and clear grayscale contrast
- [ ] Every caption states claim, `n`, units, conditions, and uncertainty definition, and matches body text numbers
