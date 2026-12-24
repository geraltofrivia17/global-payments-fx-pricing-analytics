# Data

The World Bank files are downloaded, not stored here. `payments-pricing ingest` fetches what is missing into `data/raw/`, checks the SHA-256 in `manifest.json` and loads the warehouse.

If the download is blocked, get the file by hand from the official page named in `manifest.json`, save it in `data/raw/` under the file name given there, and run the same command. An altered or different file is refused.

Why the rows are not in this repository: see [data licensing](../docs/data_licensing.md). Tests use `tests/synthetic_source.py`, which invents every provider and price.
