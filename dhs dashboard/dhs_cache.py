"""
DHS Indicator Cache System
Pre-generates and caches indicator data (CSV/JSON) and charts (PNG) for fast report generation.
"""

import os
import json
import pandas as pd
import base64
from pathlib import Path

# Cache directory
CACHE_DIR = Path("dhs dashboard/.indicator_cache")
CACHE_DIR.mkdir(exist_ok=True)

# Subdirectories
DATA_DIR = CACHE_DIR / "data"
CHART_DIR = CACHE_DIR / "charts"
DATA_DIR.mkdir(exist_ok=True)
CHART_DIR.mkdir(exist_ok=True)


def get_cache_key(indicator_name, district=None):
    """Generate cache key for an indicator."""
    if district:
        return f"{indicator_name}_{district}"
    return indicator_name


def save_indicator_data(df, indicator_name, format="json"):
    """Save indicator data to cache."""
    cache_file = DATA_DIR / f"{indicator_name}.{format}"
    
    if format == "json":
        # Save as JSON with proper serialization
        data = df.to_dict(orient='records')
        # Convert any non-serializable types
        for record in data:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, pd.NAType)):
                    record[key] = str(value)
        
        with open(cache_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    elif format == "csv":
        df.to_csv(cache_file, index=False)
    
    return cache_file


def load_indicator_data(indicator_name, format="json"):
    """Load indicator data from cache."""
    cache_file = DATA_DIR / f"{indicator_name}.{format}"
    
    if not cache_file.exists():
        return None
    
    if format == "json":
        with open(cache_file, 'r') as f:
            data = json.load(f)
            return pd.DataFrame(data)
    elif format == "csv":
        return pd.read_csv(cache_file)
    
    return None


def save_chart(fig, indicator_name):
    """Save chart to cache."""
    chart_file = CHART_DIR / f"{indicator_name}.png"
    
    try:
        # Try with plotly's built-in image export
        fig.write_image(chart_file, format="png", width=800, height=400)
    except Exception as e:
        # Fallback: write to temp file
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp_path = tmp.name
        try:
            fig.write_image(tmp_path, format="png", width=800, height=400)
            with open(tmp_path, 'rb') as f:
                with open(chart_file, 'wb') as out:
                    out.write(f.read())
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    
    return chart_file


def load_chart(indicator_name):
    """Load chart from cache as base64."""
    chart_file = CHART_DIR / f"{indicator_name}.png"
    
    if not chart_file.exists():
        return None
    
    with open(chart_file, 'rb') as f:
        img_bytes = f.read()
    
    return base64.b64encode(img_bytes).decode()


def is_cached(indicator_name):
    """Check if indicator data and chart are cached."""
    data_file = DATA_DIR / f"{indicator_name}.json"
    chart_file = CHART_DIR / f"{indicator_name}.png"
    
    # Check if both exist and are from today
    if not (data_file.exists() and chart_file.exists()):
        return False
    
    # Check if files are recent (optional: could add date check)
    return True


def cache_all_indicators(datasets, indicators_dict, cache_charts=True):
    """Pre-cache all indicator data and optionally charts."""
    from dhs_report import get_indicator_data_direct, create_report_chart, REPORT_STRUCTURE
    
    cached = []
    errors = []
    
    for chapter_name, indicators in indicators_dict.items():
        for ind_name in indicators:
            try:
                # Get struct
                struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
                if not struct:
                    continue
                
                # Get data
                cfg = None
                try:
                    from dhs_indicator import INDICATORS
                    if chapter_name in INDICATORS and ind_name in INDICATORS[chapter_name]:
                        cfg = INDICATORS[chapter_name][ind_name]
                except Exception:
                    errors.append(f"{ind_name}: Cannot import INDICATORS")
                    continue
                
                if cfg:
                    df = get_indicator_data_direct(cfg, ind_name, datasets)
                    
                    if not df.empty:
                        # Save data (always cache data, it's fast)
                        save_indicator_data(df, ind_name)
                        
                        # Generate and save chart only if requested (it's slower)
                        if cache_charts:
                            try:
                                fig = create_report_chart(df, ind_name, struct, "All Rwanda")
                                if fig:
                                    save_chart(fig, ind_name)
                            except Exception as chart_err:
                                print(f"Chart error for {ind_name}: {chart_err}")
                        
                        cached.append(ind_name)
                    else:
                        errors.append(f"{ind_name}: No data")
                else:
                    errors.append(f"{ind_name}: No config")
                    
            except Exception as e:
                errors.append(f"{ind_name}: {str(e)}")
    
    return cached, errors


def cache_data_only(datasets, indicators_dict):
    """Quick cache - only indicator data (no charts), much faster."""
    return cache_all_indicators(datasets, indicators_dict, cache_charts=False)


def get_cached_indicator_for_ai(indicator_name):
    """
    Get cached indicator data formatted for AI text generation.
    Returns a text summary that AI can use directly.
    """
    df = load_indicator_data(indicator_name)
    
    if df is None or df.empty:
        return None
    
    # Format data for AI
    lines = []
    
    # Add district data
    dist_df = df[df.get('Type') == 'District']
    if not dist_df.empty:
        lines.append("District-level data:")
        for _, row in dist_df.sort_values('Value', ascending=False).iterrows():
            val = row.get('Value')
            loc = row.get('Location')
            if pd.notna(val) and loc:
                lines.append(f"  - {loc}: {val:.1f}%")
    
    # Add national data
    nat_df = df[df.get('Location') == 'Rwanda']
    if not nat_df.empty:
        lines.append("\nNational average:")
        for _, row in nat_df.iterrows():
            val = row.get('Value')
            if pd.notna(val):
                lines.append(f"  - Rwanda: {val:.1f}%")
    
    return "\n".join(lines)


def get_cache_stats():
    """Get cache statistics."""
    data_files = list(DATA_DIR.glob("*.json"))
    chart_files = list(CHART_DIR.glob("*.png"))
    
    return {
        "data_files": len(data_files),
        "chart_files": len(chart_files),
        "total_indicators": min(len(data_files), len(chart_files))
    }
