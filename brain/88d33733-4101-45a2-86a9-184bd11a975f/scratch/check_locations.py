import pandas as pd
from pathlib import Path

csv_path = Path("dhs dashboard/dhs_final_data.csv")
if csv_path.exists():
    df = pd.read_csv(csv_path)
    print("Columns:", df.columns.tolist())
    print("Unique Locations:", sorted(df['Location'].dropna().unique().tolist()))
    print("Unique Parents:", sorted(df['Parent'].dropna().unique().tolist()) if 'Parent' in df.columns else 'No Parent')
    print("Unique Types:", sorted(df['Type'].dropna().unique().tolist()) if 'Type' in df.columns else 'No Type')
else:
    print("dhs_final_data.csv not found")
