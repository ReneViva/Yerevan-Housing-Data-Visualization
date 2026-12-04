# Yerevan housing and commuting costs

DS116 Data Visualization project at the American University of Armenia.

**Question:** someone works in the centre of Yerevan. Is it cheaper to rent in
Kentron, or in another district and commute by bus, by car or by Yandex Taxi?

Authors: Rene Vartanian and Gor Sahakyan.

[R Markdown source](Yerevan_Housing_Research.Rmd) ·
[PDF report](outputs/Yerevan_Housing_Research.pdf) ·
[Submission folder](Submission/) ·
[Word code companion](Yerevan_Housing_Code_Companion.docx)

The report is written as a short research paper (abstract, literature review,
hypotheses, method, analysis with eight numbered figures, conclusion). The code
is hidden in the PDF; the Word companion explains every chunk.

## Run it

The simplest way is the **Submission** folder: open
`Submission/Yerevan_Housing_Research.Rmd` in RStudio and use **Run All** or
**Knit**. It contains the Rmd, the knitted PDF and only the CSV files the Rmd
reads. The root Rmd works the same way from the project folder.

Needed: R with ggplot2, dplyr, rmarkdown and knitr; a LaTeX installation
(TinyTeX) for the PDF. No internet connection is needed.

## Files

| Folder | What it contains |
|---|---|
| data | CSV inputs: rentals with road routes, tariffs, wages, Yandex taxi rates, Yandex traffic score, traffic facts, sources |
| data/raw | Saved source pages for the taxi and traffic data, with notes on how each number was made |
| Submission | What is handed in: Rmd, PDF, input CSVs and a README. Generated from the root files; do not edit by hand |
| figures | The eight charts, made by Knit |
| outputs | The rendered HTML and PDF |
| references | Sources and method, and the AI assistance record |
| _archive | The previous versions, original records, scripts and checks |
| .claude | Claude Code agents and skills used to maintain the project (see CLAUDE.md) |

The 276 advertisements are one agency's sample. Rents are observed asking
prices; travel times, taxi fares and household costs are modeled examples.

The first version is saved in Git as `before-visual-simplification` (`abcf7d5`)
and in `_archive/previous-version`.

Public repository: [ReneViva/Yerevan-Housing-Data-Visualization](https://github.com/ReneViva/Yerevan-Housing-Data-Visualization).
