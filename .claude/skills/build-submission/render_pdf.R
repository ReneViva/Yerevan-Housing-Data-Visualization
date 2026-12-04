# Knit the PDF in the current folder, in a fresh R session.
# Usage: Rscript --vanilla render_pdf.R Yerevan_Housing_Research.Rmd
args <- commandArgs(trailingOnly = TRUE)
if (.Platform$OS.type == "windows") invisible(Sys.setlocale("LC_CTYPE", "English_United States.utf8"))
options(tinytex.install_packages = FALSE)
rmarkdown::render(args[1], output_format = "pdf_document",
                  envir = new.env(), encoding = "UTF-8", quiet = TRUE)
cat("PASS: PDF knitted\n")
