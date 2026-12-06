---
name: update-companion
description: Rebuild Yerevan_Housing_Code_Companion.docx from the current Rmd so its chunk labels, order, code and eight charts match exactly, then check the rendered pages. Use whenever Rmd code, chunk labels, charts or results change.
---

# Update the Word code companion

The Word guide must explain the **exact** Rmd code. Never retype code by hand.

1. Run `/knit-report` (default mode) first, so `figures/` and
   `outputs/checks/results.json` are current.
2. If chunks were added, removed, renamed or changed, edit
   `.claude/skills/update-companion/companion-guide.json`. It has one entry per
   chunk in Rmd order: `label`, `title`, `plain` (the idea in everyday words),
   `purpose`, optional `figure` with `read_chart` (how to read it),
   `formulas` (ids of formula cards, e.g. "F3"), `blocks` (line ranges +
   plain-English explanations for a beginner; `**bold**` and `` `code` ``
   markup and `\n` line breaks are allowed), `expected`, `interpretation`,
   `hypothesis` and `ask` (likely exam questions with answers). Line ranges
   count from 1 inside each chunk. Avoid typing computed results in the JSON.
   The formula cards (F1–F10) live in `formula_cards()` in the builder: every
   worked example is recomputed from `data/*.csv` and `results.json` and the
   build stops if it does not match R. If the Rmd changes a constant or a
   formula, update the card.
3. Validate without writing:

   ```powershell
   python .claude/skills/update-companion/build_companion.py --check-only
   ```

4. Build (overwrites the root `.docx` and writes `outputs/checks/companion-manifest.json`):

   ```powershell
   python .claude/skills/update-companion/build_companion.py
   ```

   The builder re-opens the saved file and fails if the Word code differs from
   the Rmd or if a chart image is missing.

5. Check the pages visually. Export to PDF with Microsoft Word (the archived
   `_archive/revision-tools/render_word.ps1` shows a safe read-only method; copy
   its approach and send output to a temp folder, not `_archive/`; on this
   machine `ExportAsFixedFormat` hangs since Dec 2026, so call
   `$doc.SaveAs2([string]$pdf, 17)` instead), then read
   the PDF pages (Poppler is not on PATH; `pypdfium2` in Python renders them)
   with Read. Look for code
   overflowing, charts split from their headings, and unreadable text.

Report which checks ran. If page rendering wasn't possible, say so; don't
claim the Word layout was verified.
