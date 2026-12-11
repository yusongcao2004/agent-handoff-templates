# Tile tally handoff

The last successful step was to recompute the totals from the base and
extra batches and compare them with `evidence/result.csv`. The two bar
rows contribute 2 and 5 tiles, so the merged bar row should contain 7.

From this package directory, run `python3 convert.py --check` first.
It reads the input batches again and checks the header, row order and
every cell against the saved CSV. A mismatch exits with status 1.
To inspect the expected CSV, run `python3 convert.py`.
