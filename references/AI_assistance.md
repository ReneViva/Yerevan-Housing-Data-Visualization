# AI assistance record

The DS116 instructor's AI policy has not been confirmed. This record keeps AI
use transparent. It does not claim permission under course policy.

## 5–6 November 2026: OpenAI Codex

The student supplied the research brief, the DS116 course repository and the
known requirements from previous homework. Codex planned the study, collected
public data (WSE.AM listings, OSRM routes, official tariffs, Armstat wages),
obtained an independent statistical review, wrote and executed the R Markdown,
built the Word companion, simplified the report into six charts at the
student's request, and published the repository. Independent QA agents checked
the calculations, code matching and rendered pages. The full original record is
in `_archive/previous-version/references/ai-assistance.md`, and verification
evidence is in `_archive/`.

## 24 November 2026: moved to Claude Code

At the student's request, Claude (Anthropic) reviewed the whole project and
replaced the Codex configuration with Claude Code equivalents:

- `AGENTS.md` became `CLAUDE.md`, with the DS116 course scope and the known
  instructor requirements made explicit.
- `.codex/agents/` (researcher, statistician) became `.claude/agents/`, plus a
  chart reviewer and a QA verifier.
- Project skills in `.claude/skills/` for knitting the report, rebuilding the
  Word companion and checking course scope. The companion builder and render
  checks were copied from `_archive/revision-tools/`, which is unchanged.

No analysis, data, chart or result was changed in this step.

## 24 November 2026: Yandex Taxi data, tidier report, taxi comparison

At the student's request, Claude:

- found and saved the taxi and traffic data (`data/taxi_tariffs.csv`,
  `data/traffic_score_weekday.csv`, `data/traffic_benchmarks.csv`). Hourly
  Yandex prices are not published. The traffic curve was read from a Yandex
  chart image; how each number was made is in
  `data/raw/taxi_traffic_2026-11-24/README.md`;
- proposed the traffic equation (k = 0.13), calibrated on the mayor's figure
  and checked against Numbeo. The student chose to use it for both car and taxi;
- rewrote the Rmd in the style of the DS116 lecture files. It removed custom
  CSS, tidyr, waterfall and dumbbell charts, and other code outside the course.
  Before adding the taxi, it checked that the tidy version gave exactly the same
  numbers as the approved version;
- added the taxi mode, two new charts and an updated conclusion. Bus results
  still match the archived analysis exactly; car and taxi results were checked
  by an independent hand calculation from the CSVs;
- ran an independent chart review and statistical review (Claude agents), and
  rebuilt the Word companion from the Rmd.

Car results changed on purpose: the car now uses the same traffic model as the
taxi instead of "1.5 × empty-road time".

## 4 December 2026: instructor's report guidelines and the Submission folder

The students received the instructor's "Guidelines for Reports". At their
request, Claude:

- restructured the Rmd as a research paper: author line (Rene Vartanian and
  Gor Sahakyan), abstract and keywords, overview, data description, literature
  review, four hypotheses (H1–H4), methodology, analysis, conclusion,
  references and an appendix. Code is hidden (`echo = FALSE`), the libraries
  moved to the setup chunk, chunk comments were removed, and figures are
  numbered with captions;
- wrote the new text. Every number in it still comes from inline R, and the
  sentences that state results in words are checked by `stopifnot` lines in
  `.claude/skills/knit-report/knit_and_check.R`;
- found the literature-review sources with a research agent and cited only
  sources whose existence was checked (see `references/Sources_and_method.md`
  for how far each one was read);
- improved chart labels and legends after an independent chart review: named
  axis and legend titles, sparse districts marked in Figure 1, no overlapping
  tick labels, negative heatmap values kept visible, and two supporting charts
  moved to the Appendix to stay near 8 pages;
- fixed one Run All problem: the rent chunk overwrote `rentals`, so running it
  twice failed. It now writes `rentals_plot`;
- added the `/build-submission` skill, which builds `Submission/` and checks
  that Run All works twice and that two knits give the same PDF text;
- rebuilt the Word companion as a study aid.

The analysis, data and numerical results did not change. The archived baseline
checks still pass.

## 6 December 2026: a friendlier Word companion

At the user's request ("I cannot understand it"), Claude (Claude Code) rewrote
the Word companion, which is a study aid and is not submitted:

- new design with colour-coded boxes (plain words, how to read the chart,
  code explanation, result, meaning, likely exam questions);
- a "big picture" page, a map of the chunks, and a glossary with everyday
  comparisons;
- ten formula cards (value of time, winter bill, traffic, travel time, taxi
  fare, transport cost, monthly totals, saving, break-even, what-if count).
  Each card colours every part of the formula and works it through with the
  real numbers of the hardest district. The builder recalculates every worked
  example and stops if it does not match R's own results;
- the code is shown piece by piece, each piece followed by its explanation,
  and is still extracted from the Rmd and checked line by line.

The Rmd, the data and the results did not change.

## Before submission



Both authors should be able to explain the code, methods and results
independently (the Word companion is for this), and should confirm the
instructor's AI-assistance rules.
