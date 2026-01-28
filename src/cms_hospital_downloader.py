#!/usr/bin/env python3
"""
CMS Hospital Data Downloader

This script downloads all datasets related to the "Hospitals" theme from the CMS
provider data metastore, processes CSV files in parallel, converts column names
to snake_case, and tracks metadata to only download files that have been modified
since the previous run.
"""

import json
import os
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import pandas as pd
import requests


class CMSHospitalDownloader:
    """Main class for downloading and processing CMS Hospital datasets."""
    
    def __init__(self, base_url: str, output_dir: str = "data/hospital_data", 
                 metadata_db: str = "data/metadata.db", max_workers: int = 5):
        """
        Initialize the downloader.
        
        Args:
            base_url: Base URL for the CMS metastore API
            output_dir: Directory to save downloaded CSV files
            metadata_db: SQLite database file to track download metadata
            max_workers: Maximum number of parallel workers for downloads
        """
        self.base_url = base_url
        self.output_dir = Path(output_dir)
        self.metadata_db = metadata_db
        self.max_workers = max_workers
        
        # Create output directory if it doesn't exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Ensure data directory exists for database
        Path(metadata_db).parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize metadata database
        self._init_metadata_db()
    
    def _init_metadata_db(self):
        """Initialize SQLite database for tracking download metadata."""
        conn = sqlite3.connect(self.metadata_db)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS download_metadata (
                dataset_id TEXT PRIMARY KEY,
                dataset_name TEXT,
                last_modified TEXT,
                download_date TEXT,
                file_path TEXT,
                status TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS run_history (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_date TEXT,
                datasets_processed INTEGER,
                datasets_updated INTEGER,
                datasets_skipped INTEGER,
                status TEXT
            )
        ''')
        conn.commit()
        conn.close()
    
    def _to_snake_case(self, text: str) -> str:
        """
        Convert a string to snake_case.
        
        Args:
            text: Input string with mixed case, spaces, and special characters
            
        Returns:
            String in snake_case format
        """
        # Replace special characters and apostrophes with spaces
        text = re.sub(r"[''`]", '', text)
        # Replace non-alphanumeric characters (except spaces) with underscores
        text = re.sub(r'[^\w\s-]', '_', text)
        # Replace spaces and multiple underscores with single underscore
        text = re.sub(r'[\s_-]+', '_', text)
        # Convert to lowercase
        text = text.lower()
        # Remove leading/trailing underscores
        text = text.strip('_')
        return text
    
    def _normalize_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize all column names in a DataFrame to snake_case.
        
        Args:
            df: DataFrame with mixed-case column names
            
        Returns:
            DataFrame with snake_case column names
        """
        df.columns = [self._to_snake_case(col) for col in df.columns]
        return df
    
    def fetch_datasets(self) -> List[Dict]:
        """
        Fetch all datasets from the CMS metastore API.
        
        Returns:
            List of dataset dictionaries
        """
        print(f"Fetching datasets from {self.base_url}...")
        try:
            response = requests.get(self.base_url, timeout=30)
            response.raise_for_status()
            datasets = response.json()
            
            # API returns a list directly, but handle other formats for robustness
            if isinstance(datasets, dict):
                if 'dataset' in datasets:
                    datasets = datasets['dataset']
                elif 'data' in datasets:
                    datasets = datasets['data']
                else:
                    datasets = [datasets]
            elif not isinstance(datasets, list):
                datasets = [datasets]
            
            print(f"Found {len(datasets)} total datasets")
            return datasets
        except requests.exceptions.RequestException as e:
            print(f"Error fetching datasets: {e}")
            return []
    
    def filter_hospital_datasets(self, datasets: List[Dict]) -> List[Dict]:
        """
        Filter datasets to only include those related to Hospitals theme.
        
        Args:
            datasets: List of all datasets
            
        Returns:
            List of Hospital-themed datasets
        """
        hospital_datasets = []
        for dataset in datasets:
            # Check various fields that might indicate Hospitals theme
            theme = dataset.get('theme', [])
            if isinstance(theme, str):
                theme = [theme]
            
            # Also check in distribution or other fields
            title = dataset.get('title', '').lower()
            description = dataset.get('description', '').lower()
            
            if (any('hospital' in str(t).lower() for t in theme) or 
                'hospital' in title or 'hospital' in description):
                hospital_datasets.append(dataset)
        
        print(f"Found {len(hospital_datasets)} datasets related to Hospitals theme")
        return hospital_datasets
    
    def get_csv_download_url(self, dataset: Dict) -> Optional[str]:
        """
        Extract CSV download URL from dataset metadata.
        
        Args:
            dataset: Dataset dictionary
            
        Returns:
            CSV download URL or None if not found
        """
        # Check distribution field for CSV resources
        distribution = dataset.get('distribution', [])
        if isinstance(distribution, dict):
            distribution = [distribution]
        
        for dist in distribution:
            media_type = dist.get('mediaType', '').lower()
            format_type = dist.get('format', '').lower()
            download_url = dist.get('downloadURL') or dist.get('accessURL')
            
            if download_url and ('csv' in media_type or 'csv' in format_type):
                return download_url
        
        # Fallback: check for any download URL
        for dist in distribution:
            download_url = dist.get('downloadURL') or dist.get('accessURL')
            if download_url:
                return download_url
        
        return None
    
    def get_last_modified(self, dataset: Dict) -> Optional[str]:
        """
        Get last modified date from dataset metadata.
        
        Args:
            dataset: Dataset dictionary
            
        Returns:
            Last modified date string or None
        """
        return (dataset.get('modified') or 
                dataset.get('lastModified') or 
                dataset.get('issued'))
    
    def should_download(self, dataset_id: str, last_modified: Optional[str]) -> Tuple[bool, Optional[str]]:
        """
        Check if dataset should be downloaded based on metadata tracking.
        
        Args:
            dataset_id: Unique identifier for the dataset
            last_modified: Last modified date from API
            
        Returns:
            Tuple of (should_download, stored_last_modified)
        """
        conn = sqlite3.connect(self.metadata_db)
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT last_modified FROM download_metadata WHERE dataset_id = ?',
            (dataset_id,)
        )
        result = cursor.fetchone()
        conn.close()
        
        if result is None:
            # Never downloaded before
            return True, None
        
        stored_last_modified = result[0]
        if last_modified and last_modified != stored_last_modified:
            # File has been modified
            return True, stored_last_modified
        
        # File hasn't changed
        return False, stored_last_modified
    
    def download_and_process_csv(self, dataset: Dict) -> Dict:
        """
        Download and process a single CSV file.
        
        Args:
            dataset: Dataset dictionary
            
        Returns:
            Dictionary with processing results
        """
        dataset_id = dataset.get('identifier') or dataset.get('id', 'unknown')
        dataset_name = dataset.get('title', 'Unknown Dataset')
        csv_url = self.get_csv_download_url(dataset)
        last_modified = self.get_last_modified(dataset)
        
        result = {
            'dataset_id': dataset_id,
            'dataset_name': dataset_name,
            'status': 'skipped',
            'reason': '',
            'file_path': None
        }
        
        if not csv_url:
            result['reason'] = 'No CSV download URL found'
            return result
        
        # Check if download is needed
        should_download, stored_last_modified = self.should_download(dataset_id, last_modified)
        
        if not should_download:
            result['reason'] = f'File not modified (last modified: {stored_last_modified})'
            return result
        
        try:
            # Download CSV file
            print(f"Downloading: {dataset_name}")
            response = requests.get(csv_url, timeout=60, stream=True)
            response.raise_for_status()
            
            # Determine file name
            parsed_url = urlparse(csv_url)
            filename = os.path.basename(parsed_url.path) or f"{dataset_id}.csv"
            # Sanitize filename
            filename = re.sub(r'[^\w\s.-]', '_', filename)
            file_path = self.output_dir / filename
            
            # Save raw CSV
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Process CSV: normalize column names
            print(f"Processing: {dataset_name}")
            df = pd.read_csv(file_path, low_memory=False)
            df = self._normalize_column_names(df)
            
            # Save processed CSV
            processed_filename = f"processed_{filename}"
            processed_path = self.output_dir / processed_filename
            df.to_csv(processed_path, index=False)
            
            # Update metadata
            conn = sqlite3.connect(self.metadata_db)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO download_metadata 
                (dataset_id, dataset_name, last_modified, download_date, file_path, status)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (dataset_id, dataset_name, last_modified, 
                  datetime.now().isoformat(), str(processed_path), 'success'))
            conn.commit()
            conn.close()
            
            result['status'] = 'success'
            result['file_path'] = str(processed_path)
            result['rows'] = len(df)
            result['columns'] = list(df.columns)
            
            print(f"Successfully processed: {dataset_name} ({len(df)} rows, {len(df.columns)} columns)")
            
        except Exception as e:
            result['status'] = 'error'
            result['reason'] = str(e)
            print(f"Error processing {dataset_name}: {e}")
            
            # Update metadata with error status
            try:
                conn = sqlite3.connect(self.metadata_db)
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO download_metadata 
                    (dataset_id, dataset_name, last_modified, download_date, file_path, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (dataset_id, dataset_name, last_modified,
                      datetime.now().isoformat(), None, f'error: {str(e)}'))
                conn.commit()
                conn.close()
            except:
                pass
        
        return result
    
    def run(self) -> Dict:
        """
        Main execution method: fetch, filter, and process Hospital datasets.
        
        Returns:
            Dictionary with run statistics
        """
        start_time = time.time()
        run_date = datetime.now().isoformat()
        
        print("=" * 60)
        print(f"Starting CMS Hospital Data Download - {run_date}")
        print("=" * 60)
        
        # Fetch all datasets
        all_datasets = self.fetch_datasets()
        if not all_datasets:
            print("No datasets found. Exiting.")
            return {'status': 'error', 'reason': 'No datasets found'}
        
        # Filter for Hospitals theme
        hospital_datasets = self.filter_hospital_datasets(all_datasets)
        if not hospital_datasets:
            print("No Hospital datasets found. Exiting.")
            return {'status': 'error', 'reason': 'No Hospital datasets found'}
        
        # Process datasets in parallel
        results = []
        datasets_updated = 0
        datasets_skipped = 0
        datasets_errors = 0
        
        print(f"\nProcessing {len(hospital_datasets)} datasets with {self.max_workers} workers...")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_dataset = {
                executor.submit(self.download_and_process_csv, dataset): dataset
                for dataset in hospital_datasets
            }
            
            for future in as_completed(future_to_dataset):
                result = future.result()
                results.append(result)
                
                if result['status'] == 'success':
                    datasets_updated += 1
                elif result['status'] == 'skipped':
                    datasets_skipped += 1
                else:
                    datasets_errors += 1
        
        # Record run history
        elapsed_time = time.time() - start_time
        conn = sqlite3.connect(self.metadata_db)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO run_history 
            (run_date, datasets_processed, datasets_updated, datasets_skipped, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (run_date, len(hospital_datasets), datasets_updated, 
              datasets_skipped, 'completed'))
        conn.commit()
        conn.close()
        
        # Print summary
        print("\n" + "=" * 60)
        print("RUN SUMMARY")
        print("=" * 60)
        print(f"Total datasets processed: {len(hospital_datasets)}")
        print(f"Successfully updated: {datasets_updated}")
        print(f"Skipped (not modified): {datasets_skipped}")
        print(f"Errors: {datasets_errors}")
        print(f"Elapsed time: {elapsed_time:.2f} seconds")
        print("=" * 60)
        
        return {
            'status': 'completed',
            'run_date': run_date,
            'datasets_processed': len(hospital_datasets),
            'datasets_updated': datasets_updated,
            'datasets_skipped': datasets_skipped,
            'datasets_errors': datasets_errors,
            'elapsed_time': elapsed_time,
            'results': results
        }


def main():
    """Main entry point for the script."""
    base_url = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items"
    
    downloader = CMSHospitalDownloader(
        base_url=base_url,
        output_dir="data/hospital_data",
        metadata_db="data/metadata.db",
        max_workers=5
    )
    
    results = downloader.run()
    
    # Print sample output
    if results.get('status') == 'completed' and results.get('results'):
        print("\n" + "=" * 60)
        print("SAMPLE OUTPUT")
        print("=" * 60)
        successful_results = [r for r in results['results'] if r['status'] == 'success']
        if successful_results:
            sample = successful_results[0]
            print(f"\nDataset: {sample['dataset_name']}")
            print(f"File: {sample['file_path']}")
            if 'columns' in sample:
                print(f"\nFirst 10 column names (snake_case):")
                for col in sample['columns'][:10]:
                    print(f"  - {col}")
                if len(sample['columns']) > 10:
                    print(f"  ... and {len(sample['columns']) - 10} more columns")
            if 'rows' in sample:
                print(f"\nRows: {sample['rows']}")
            
            # Show actual CSV sample
            if sample['file_path'] and os.path.exists(sample['file_path']):
                print(f"\nFirst 3 rows of processed CSV:")
                df_sample = pd.read_csv(sample['file_path'], nrows=3)
                print(df_sample.to_string())


if __name__ == "__main__":
    main()
