#!/usr/bin/env python3
"""
Daily runner script for CMS Hospital Data Downloader.

This script can be used with a task scheduler to run the downloader daily.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cms_hospital_downloader import CMSHospitalDownloader

def main():
    """Run the CMS Hospital downloader."""
    base_url = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items"
    
    downloader = CMSHospitalDownloader(
        base_url=base_url,
        output_dir="data/hospital_data",
        metadata_db="data/metadata.db",
        max_workers=5
    )
    
    try:
        results = downloader.run()
        
        if results.get('status') == 'completed':
            print(f"\n✓ Run completed successfully")
            print(f"  Updated: {results['datasets_updated']} datasets")
            print(f"  Skipped: {results['datasets_skipped']} datasets")
            sys.exit(0)
        else:
            print(f"\n✗ Run completed with errors: {results.get('reason', 'Unknown error')}")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n✗ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
