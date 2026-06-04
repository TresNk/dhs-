import sys
from pathlib import Path
sys.path.append("dhs dashboard")

from dhs_indicator import INDICATORS
from dhs_report import REPORT_STRUCTURE

print("Checking Chapter Mismatches:")
for chap in REPORT_STRUCTURE.keys():
    if chap not in INDICATORS:
        print(f"  - REPORT_STRUCTURE has chapter '{chap}', which is NOT in INDICATORS")
for chap in INDICATORS.keys():
    if chap not in REPORT_STRUCTURE:
        print(f"  - INDICATORS has chapter '{chap}', which is NOT in REPORT_STRUCTURE")

print("\nChecking Indicator Mismatches:")
for chap, inds in REPORT_STRUCTURE.items():
    norm_chap = chap
    if chap == "Chapter 1: Household characteristics" and "Chapter 1: Household" in INDICATORS:
        norm_chap = "Chapter 1: Household"
        
    if norm_chap in INDICATORS:
        for ind in inds.keys():
            if ind == "intro":
                continue
            if ind not in INDICATORS[norm_chap]:
                print(f"  - In chapter '{chap}': REPORT_STRUCTURE has indicator '{ind}', which is NOT in INDICATORS")
                
for chap, inds in INDICATORS.items():
    norm_chap = chap
    if chap == "Chapter 1: Household" and "Chapter 1: Household characteristics" in REPORT_STRUCTURE:
        norm_chap = "Chapter 1: Household characteristics"
        
    if norm_chap in REPORT_STRUCTURE:
        for ind in inds.keys():
            if ind not in REPORT_STRUCTURE[norm_chap]:
                print(f"  - In chapter '{chap}': INDICATORS has indicator '{ind}', which is NOT in REPORT_STRUCTURE")
