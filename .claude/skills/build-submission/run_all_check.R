# Simulate RStudio "Run All": run every chunk of the Rmd in one session, in the
# folder that holds the Rmd, twice in a row (a grader may press Run All again).
# Usage (working directory = Submission/):
#   Rscript --vanilla run_all_check.R Yerevan_Housing_Research.Rmd
args <- commandArgs(trailingOnly = TRUE)
rmd <- args[1]
code <- tempfile(fileext = ".R")
knitr::purl(rmd, output = code, quiet = TRUE, documentation = 0)

problems <- character()
run_once <- function(pass) {
  withCallingHandlers(
    source(code, local = globalenv(), echo = FALSE),
    warning = function(w) {
      msg <- conditionMessage(w)
      # Version notes from library() depend on the machine, not on our code.
      if (!grepl("was built under R version", msg)) {
        problems <<- c(problems, paste0("pass ", pass, ": ", msg))
      }
      invokeRestart("muffleWarning")
    })
  cat("Run All pass", pass, "finished without errors\n")
}
run_once(1)
run_once(2)
if (length(problems)) {
  cat("WARNINGS:\n", paste(problems, collapse = "\n"), "\n")
  quit(status = 1)
}
cat("PASS: Run All works twice in a row with no errors or warnings\n")
