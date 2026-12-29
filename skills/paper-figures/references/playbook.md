# Paper Figures Playbook (Skill Reference)

Follow the 7-step evidence-first workflow before writing any plotting code:
1. Write a 1-sentence claim (subject, direction, condition).
2. Classify evidence type (`comparison`, `trend`, `distribution`, `relationship`, `composition`, `workflow`, `sensitivity`).
3. Pick chart type from `references/chart-selector.md`.
4. Plan panels (`<= 4` main panels) and physical width (`146.4 mm` full / `71.0 mm` half).
5. Decide placement (`body` vs `appendix`) and first in-text reference.
6. Draft caption with `references/captions.md` (NEVER fabricate `n`, units, or CI definitions — use `[TBD]` placeholders).
7. Run `paper-figures check --spec` -> `paper-figures build --strict-glyphs` (respecting declared outputs; `status: final` enforces strict glyph & replacement-font blocking automatically) -> `paper-figures check --registry --figure <actual artifacts> --strict`, then visually inspect rendered outputs.
