# Open True Sight.Rproj, then source("scripts/read_data.R").
if (!requireNamespace("jsonlite", quietly = TRUE)) {
  stop('Please install jsonlite first: install.packages("jsonlite")')
}
if (!file.exists("True Sight.Rproj")) stop("Please open True Sight.Rproj first.")
read_json <- function(path) jsonlite::fromJSON(path, simplifyDataFrame = TRUE)
truesight <- list(
  overview = read_json("assets/data/overview.json"),
  quality = read_json("assets/data/data-quality.json"),
  coverage = read_json("assets/data/tournament-coverage.json")$tournaments,
  region_stage = read_json("assets/data/region-stage-summary.json")$groups
)
private_path <- ".local-data/grid/clean-player-games.json"
if (file.exists(private_path)) {
  truesight$players <- read_json(private_path)
  message("Loaded ", nrow(truesight$players), " local player-game records.")
} else {
  message("Loaded public summaries. Private player records are available on the data owner's computer.")
}
message("Ready: truesight$region_stage, truesight$coverage, truesight$quality")
