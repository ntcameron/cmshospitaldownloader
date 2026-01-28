# CMS Hospital Data Downloader

This Python script downloads all datasets related to the "Hospitals" theme from the CMS provider data metastore, processes CSV files in parallel, converts column names to snake_case, and tracks metadata to only download files that have been modified since the previous run.

## Features

- **Automatic Dataset Discovery**: Fetches all datasets from the CMS metastore API and filters for Hospital-themed datasets
- **Incremental Downloads**: Tracks metadata in SQLite database to only download files modified since last run
- **Parallel Processing**: Downloads and processes multiple CSV files concurrently for improved performance
- **Column Name Normalization**: Converts mixed-case column names with spaces and special characters to snake_case format
- **Metadata Tracking**: Maintains a database of download history and run statistics

## Requirements

- Python 3.7 or higher
- See `requirements.txt` for Python package dependencies

## Installation

1. Clone or download this repository
2. Install required packages:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Basic Usage

Run the main script:
```bash
python main.py
```

Or run the module directly:
```bash
python -m src.cms_hospital_downloader
```

### Configuration

You can modify the script's behavior by editing the `main()` function or instantiating `CMSHospitalDownloader` directly:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from cms_hospital_downloader import CMSHospitalDownloader

downloader = CMSHospitalDownloader(
    base_url="https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items",
    output_dir="data/hospital_data",      # Directory for downloaded files
    metadata_db="data/metadata.db",        # SQLite database for tracking
    max_workers=5                         # Number of parallel workers
)

results = downloader.run()
```

### Scheduled Execution

To run this script daily, you can use:

**Windows Task Scheduler:**
1. Open Task Scheduler
2. Create Basic Task
3. Set trigger to Daily
4. Set action to run: `python C:\path\to\scripts\run_daily.py`

**Linux Cron:**
Add to crontab (`crontab -e`):
```
0 2 * * * /usr/bin/python3 /path/to/scripts/run_daily.py >> /path/to/logfile.log 2>&1
```

## Project Structure

```
cms_hospital_downloader/
├── src/                          # Source code
│   ├── __init__.py
│   └── cms_hospital_downloader.py
├── tests/                        # Test files
│   ├── __init__.py
│   └── test_snake_case.py
├── scripts/                      # Utility scripts
│   └── run_daily.py
├── docs/                         # Documentation
│   ├── README.md
│   ├── PROJECT_SUMMARY.md
│   └── example_output.txt
├── data/                         # Data directory (created at runtime)
│   ├── hospital_data/           # Downloaded CSV files
│   └── metadata.db              # SQLite database
├── main.py                       # Main entry point
├── requirements.txt              # Python dependencies
├── .gitignore                    # Git ignore rules
└── cms_hospital_downloader.code-workspace  # Cursor workspace file
```

## Output

The script creates:

1. **`data/hospital_data/` directory**: Contains downloaded and processed CSV files
   - Raw CSV files: Original downloaded files
   - `processed_*.csv`: Files with normalized snake_case column names

2. **`data/metadata.db`**: SQLite database tracking:
   - `download_metadata`: Per-dataset download history and status
   - `run_history`: Overall run statistics

## Column Name Conversion

Column names are converted from mixed case with spaces and special characters to snake_case:

- **Before**: `"Patients' rating of the facility linear mean score"`
- **After**: `"patients_rating_of_the_facility_linear_mean_score"`

The conversion handles:
- Apostrophes and special quotes (`'`, `'`, `` ` ``)
- Spaces and hyphens
- Special characters
- Multiple consecutive spaces/underscores

## Example Output

```
============================================================
Starting CMS Hospital Data Download - 2024-01-15T10:30:00
============================================================
Fetching datasets from https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items...
Found 150 total datasets
Found 25 datasets related to Hospitals theme

Processing 25 datasets with 5 workers...
Downloading: Hospital Compare - Overall Hospital Quality Star Rating
Processing: Hospital Compare - Overall Hospital Quality Star Rating
Successfully processed: Hospital Compare - Overall Hospital Quality Star Rating (4500 rows, 12 columns)
...

============================================================
RUN SUMMARY
============================================================
Total datasets processed: 25
Successfully updated: 8
Skipped (not modified): 17
Errors: 0
Elapsed time: 45.23 seconds
============================================================
```

## Database Schema

### download_metadata
- `dataset_id` (TEXT PRIMARY KEY): Unique dataset identifier
- `dataset_name` (TEXT): Human-readable dataset name
- `last_modified` (TEXT): Last modified date from API
- `download_date` (TEXT): When the file was downloaded
- `file_path` (TEXT): Path to processed CSV file
- `status` (TEXT): Download status (success/error)

### run_history
- `run_id` (INTEGER PRIMARY KEY): Auto-incrementing run ID
- `run_date` (TEXT): ISO timestamp of run
- `datasets_processed` (INTEGER): Total datasets processed
- `datasets_updated` (INTEGER): Successfully updated datasets
- `datasets_skipped` (INTEGER): Skipped (unchanged) datasets
- `status` (TEXT): Run status

## Error Handling

The script handles:
- Network errors during API calls or downloads
- Missing CSV URLs in dataset metadata
- Invalid CSV files
- Database errors

Failed downloads are logged in the metadata database with error details.

## Testing

Run the test suite:
```bash
python tests/test_snake_case.py
```

## Notes

- The script is designed to run on standard Windows or Linux systems
- No cloud-specific dependencies (AWS, Databricks, etc.)
- Uses standard Python libraries plus `requests` and `pandas`
- Thread-safe database operations for parallel processing

## License

This script is provided as-is for the CMS data download task.
