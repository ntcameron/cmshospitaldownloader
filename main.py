#!/usr/bin/env python3
"""
Main entry point for CMS Hospital Data Downloader.

This is the primary script to run the downloader.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from cms_hospital_downloader import main

if __name__ == "__main__":
    main()
