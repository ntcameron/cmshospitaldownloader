#!/usr/bin/env python3
"""
Test script to verify snake_case conversion functionality.
"""

import sys
from pathlib import Path

# Add src to path to import the module
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cms_hospital_downloader import CMSHospitalDownloader

def test_snake_case_conversion():
    """Test the snake_case conversion function."""
    downloader = CMSHospitalDownloader(
        base_url="https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items",
        output_dir="test_output",
        metadata_db=":memory:",
        max_workers=1
    )
    
    # Test cases
    test_cases = [
        ("Patients' rating of the facility linear mean score", 
         "patients_rating_of_the_facility_linear_mean_score"),
        ("Hospital overall rating", "hospital_overall_rating"),
        ("Facility ID", "facility_id"),
        ("Phone Number", "phone_number"),
        ("Mortality - Lower is Better", "mortality_lower_is_better"),
        ("Safety of Care - Higher is Better", "safety_of_care_higher_is_better"),
        ("Patient's Rating", "patients_rating"),
        ("Cost/Charge Ratio", "cost_charge_ratio"),
        ("Readmission Rate (%)", "readmission_rate"),
    ]
    
    print("Testing snake_case conversion:")
    print("=" * 60)
    
    all_passed = True
    for original, expected in test_cases:
        result = downloader._to_snake_case(original)
        passed = result == expected
        all_passed = all_passed and passed
        status = "✓" if passed else "✗"
        print(f"{status} '{original}'")
        print(f"  → '{result}'")
        if not passed:
            print(f"  Expected: '{expected}'")
        print()
    
    if all_passed:
        print("All tests passed!")
        return 0
    else:
        print("Some tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(test_snake_case_conversion())
