---
name: build-submission
description: Build the Submission/ folder (Rmd, knitted PDF, only the CSVs the Rmd reads, README.txt) and Submission.zip from the root Rmd, then prove that RStudio "Run All" works twice in a row and that two independent knits give the same PDF text. Use after the report is final and before handing in.
---

# Build the submission

`Submission/` is generated. Never edit it by hand: change the root
`Yerevan_Housing_Research.Rmd` or `data/`, then rebuild.

1. Make sure the root report is final (`/knit-report`, `/course-scope-check`).
2. Build and check:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .claude/skills/build-submission/build.ps1
   ```

   The script:
   - deletes and recreates `Submission/` with the Rmd, `README.txt`
     (from `submission-README.txt`) and only the `data/*.csv` files named in
     the Rmd's `read.csv("data/...")` calls;
   - **Run All test** (`run_all_check.R`): purls the Rmd and runs all chunks
     twice in one session in `Submission/`. Any error, or any warning other
     than "package was built under R version", fails the build;
   - knits the PDF inside `Submission/` (`render_pdf.R`) and removes `figures/`,
     `.tex` and `.log`;
   - knits again in a temp copy and checks that the PDF text is identical and
     that no code (`<-`, `ggplot(`, `library(`, `%>%`, `read.csv(`) is visible;
   - writes `Submission.zip` (ignored by Git) for upload.

3. Look at the PDF pages (render them with PyMuPDF into the scratchpad;
   `pdftoppm` is not installed): figures numbered, no one-chart pages, no
   overlapping axis text, body about 8 pages.

Report which checks ran. The Run All test uses `knitr::purl` + `source`, which
runs the same code as RStudio's Run All with the working directory set to the
Rmd's folder (RStudio's default), but it is not RStudio itself.
