# Rebuild from the private local snapshot; no network request or upload.
update_truesight_data <- function() {
  if (!file.exists("True Sight.Rproj")) stop("Please open True Sight.Rproj first.")
  program_files <- Sys.getenv("ProgramFiles", unset = "C:/Program Files")
  bundled <- Sys.glob(file.path(program_files, "WindowsApps",
    "OpenAI.CodexPrimaryRuntime.*", "dependencies", "python", "python.exe"))
  saved_python <- if (file.exists(".local-data/python-path.txt"))
    readLines(".local-data/python-path.txt", warn = FALSE, encoding = "UTF-8") else character()
  candidates <- unique(c(Sys.getenv("TRUE_SIGHT_PYTHON"), saved_python, bundled,
    unname(Sys.which(c("python", "python3")))))
  candidates <- candidates[nzchar(candidates) & file.exists(candidates)]
  python <- NULL
  for (candidate in candidates) {
    check <- tryCatch(suppressWarnings(system2(candidate,
      c("-c", shQuote("import sqlite3,json; print('ready')")),
      stdout = TRUE, stderr = TRUE)), error = function(e) character())
    if (is.null(attr(check, "status")) && any(trimws(check) == "ready")) {
      python <- candidate
      break
    }
  }
  if (is.null(python)) stop("Set TRUE_SIGHT_PYTHON to the path of a working Python 3 installation.")
  previous <- Sys.getenv("PYTHONIOENCODING", unset = NA_character_)
  on.exit(if (is.na(previous)) Sys.unsetenv("PYTHONIOENCODING") else
    Sys.setenv(PYTHONIOENCODING = previous), add = TRUE)
  Sys.setenv(PYTHONIOENCODING = "utf-8")
  status <- system2(python, shQuote(normalizePath("scripts/clean_grid.py")))
  if (status != 0) stop("Data cleaning failed; review the output above.")
  invisible(TRUE)
}
update_truesight_data()
source("scripts/read_data.R", encoding = "UTF-8")
