# pre_process.py
import pandas as pd
import pyreadstat
import os
import sys
import argparse

# Add current directory to path to import local modules
sys.path.append(os.path.dirname(__file__))

from dhs_indicator import INDICATORS
from dhs_core import REQUIRED_VARS

def load_local_data(filepath):
    print(f"Loading {filepath}...")
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return None
    try:
        # Read metadata first to filter columns
        _, meta = pyreadstat.read_dta(filepath, metadataonly=True)
        cols_to_load = [c for c in meta.column_names if c.lower() in REQUIRED_VARS]
        
        if not cols_to_load:
            return pd.DataFrame()
        
        df, _ = pyreadstat.read_dta(filepath, usecols=cols_to_load)
        df.columns = df.columns.str.lower()
        return df
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        return None

def find_dta_file(directory, key):
    """Finds a Stata .dta file in directory containing 'key' in filename (case-insensitive)."""
    if not os.path.exists(directory):
        return None
    for f in os.listdir(directory):
        if f.lower().endswith(".dta") and key.lower() in f.lower():
            return os.path.join(directory, f)
    return None

def main():
    parser = argparse.ArgumentParser(description="DHS Indicator Data Pre-processing Script")
    parser.add_argument("--year", type=int, required=True, help="Survey Year (e.g. 2020)")
    parser.add_argument("--data_dir", type=str, default=None, help="Directory containing the raw Stata .dta files")
    
    # Allow running in interactive mode if arguments are missing (e.g. from IDE)
    # If no arguments are passed, we check if we can fallback to default behavior
    if len(sys.argv) == 1:
        print("No arguments provided. Running in default mode for Year 2020...")
        year = 2020
        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    else:
        args = parser.parse_args()
        year = args.year
        if args.data_dir:
            data_dir = args.data_dir
        else:
            base_data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
            year_dir = os.path.join(base_data_dir, str(year))
            if os.path.exists(year_dir):
                data_dir = year_dir
            else:
                data_dir = base_data_dir

    print(f"Running aggregation for Year: {year}")
    print(f"Looking for Stata datasets in: {data_dir}")

    # Load heavy datasets locally
    datasets = {}
    for k in ['IR', 'PR', 'KR', 'HR', 'MR']:
        file_path = find_dta_file(data_dir, k)
        if file_path:
            datasets[k] = load_local_data(file_path)
        else:
            print(f"Warning: {k} dataset not found in {data_dir}")

    # Remove None values
    datasets = {k: v for k, v in datasets.items() if v is not None}
    
    if not datasets:
        print("Error: No datasets could be loaded. Exiting.")
        sys.exit(1)

    all_results = []

    # Loop through every indicator and calculate
    for chapter, inds in INDICATORS.items():
        for name, cfg in inds.items():
            print(f"Processing {name}...")
            try:
                # Calculate breakdown by District
                df = cfg['fn'](datasets) 
                if not df.empty:
                    df['Indicator'] = name
                    df['Chapter'] = chapter
                    df['Year'] = int(year)
                    all_results.append(df)
            except Exception as e:
                print(f"Skipping {name}: {e}")

    # Save to a tiny Parquet file in the dashboard's data folder
    if all_results:
        final_df = pd.concat(all_results)
        
        output_dir = os.path.join(os.path.dirname(__file__), "data")
        os.makedirs(output_dir, exist_ok=True)
        parquet_path = os.path.join(output_dir, f"dhs_final_{year}.parquet")
        
        # Save as Parquet
        final_df.to_parquet(parquet_path, index=False)
        print(f"Done! Aggregated data saved to {parquet_path}")
        
        # Keep CSV fallback for backwards compatibility if needed, but in the data dir
        csv_path = os.path.join(output_dir, f"dhs_final_{year}.csv")
        final_df.to_csv(csv_path, index=False)
        print(f"Backward-compatible CSV saved to {csv_path}")
    else:
        print("No results calculated!")

if __name__ == "__main__":
    main()