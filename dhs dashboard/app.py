import streamlit as st
import pandas as pd
import plotly.express as px
from dhs_core import load_data
from dhs_indicator import INDICATORS
import numpy as np
import plotly.graph_objects as go
import json
import os
from district_comparison import render_district_comparison
from dhs_report import render_report_generation_ui
from dhs_ai_report import render_ai_config_ui, generate_ai_chapter_html
from dhs_report import render_report_viewer
from io import BytesIO
try:
    import xlsxwriter
except ImportError:
    xlsxwriter = None

# ==========================================
# 1. SETUP & CUSTOM CSS
# ==========================================
st.set_page_config(page_title="Rwanda DHS Dashboard", layout="wide", page_icon="RW")

# Load background image and convert to base64
import base64
bg_path = os.path.join(os.path.dirname(__file__), "background.png")
if os.path.exists(bg_path):
    with open(bg_path, "rb") as f:
        bg_base64 = base64.b64encode(f.read()).decode()
    bg_style = f"background-image: url('data:image/png;base64,{bg_base64}'); background-size: cover; background-position: center; background-attachment: fixed;"
else:
    bg_style = "background: linear-gradient(135deg, #eff6ff 0%, #ffffff 100%);"

# Initialize session state for recent views
if 'recent_views' not in st.session_state:
    st.session_state.recent_views = []
if 'theme_mode' not in st.session_state:
    st.session_state.theme_mode = 'light'
if 'show_tour' not in st.session_state:
    st.session_state.show_tour = True

st.markdown(f"""
<style>
    .stApp {{ {bg_style} color: #0f172a; font-family: 'Inter', sans-serif; }}
    section[data-testid="stSidebar"] {{ background-color: #1e3a8a !important; border-right: 1px solid rgba(0, 0, 0, 0.05); }}
    section[data-testid="stSidebar"] .nav-header {{ font-size: 0.7rem; text-transform: uppercase; color: #cbd5e1 !important; font-weight: 700; margin: 20px 0 10px 10px; letter-spacing: 1px; }}
    section[data-testid="stSidebar"] .stButton button {{ color: #ffffff !important; background-color: rgba(255, 255, 255, 0.08) !important; border: 1px solid rgba(255, 255, 255, 0.15) !important; width: 100%; border-radius: 8px; transition: all 0.3s; }}
    section[data-testid="stSidebar"] .stButton button:hover {{ background-color: rgba(255, 255, 255, 0.18) !important; border-color: rgba(255, 255, 255, 0.3) !important; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }}
    .user-profile {{ display: flex; align-items: center; padding: 15px; background: rgba(255, 255, 255, 0.08); border-radius: 12px; margin-bottom: 25px; border: 1px solid rgba(255, 255, 255, 0.1); }}
    .user-avatar {{ width: 40px; height: 40px; background: #3b82f6; border-radius: 50%; margin-right: 12px; border: 2px solid rgba(255, 255, 255, 0.2); }}
    .metric-card {{ background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); border-radius: 16px; padding: 30px; border: 1px solid #e2e8f0; margin-bottom: 25px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03); transition: transform 0.2s, box-shadow 0.2s; }}
    .metric-card:hover {{ transform: translateY(-2px); box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.08), 0 4px 6px -4px rgba(0, 0, 0, 0.08); }}
    .metric-title {{ font-size: 1.05rem; color: #475569; margin-bottom: 8px; font-weight: 500; }}
    .metric-value {{ font-size: 3.5rem; font-weight: 800; color: #1e3a8a; display: flex; align-items: center; }}
    .trend-badge {{ font-size: 0.85rem; background: rgba(59, 130, 246, 0.1); color: #2563eb; padding: 5px 12px; border-radius: 20px; margin-left: 20px; border: 1px solid rgba(59, 130, 246, 0.2); font-weight: 600; }}
    .lib-card {{ background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); border-radius: 12px; padding: 20px; margin-bottom: 15px; border: 1px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.02); }}
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. FULL DHS METADATA (SYSTEM MANAGEMENT)
# ==========================================
DHS_VAR_DESCRIPTION = {
    "Chapter 1: Housing": {
        "hv201": "Source of drinking water", "hv205": "Type of toilet facility",
        "hv206": "Has electricity", "hv213": "Main floor material", "hv247": "Has a bank account",
        "hv230a": "Handwashing place observed (Fixed/Mobile)"
    },
    "Chapter 2: Characteristics": {
        "hv105": "Age of household members", "hv106": "Highest educational level (PR)",
        "mv106": "Highest educational level (Men)",
        "v155": "Literacy level (Women)", "v481": "Health insurance coverage",
        "v158": "Frequency of watching TV", "v157": "Frequency of reading newspaper",
        "v159": "Frequency of listening to radio", "hv140": "Birth Certificate",
        "hv103": "Slept last night (De-facto filter)"
    },
    "Chapter 3: Fertility": {
        "v201": "Total children ever born", "v213": "Currently pregnant",
        "v012": "Current age (Women)", "b11": "Birth interval"
    },
    "Chapter 4: Family Planning": {
        "v313": "Current use of FP method", "v626": "Unmet need for family planning",
        "v384a": "Exposed to FP on Radio"
    },
    "Chapter 5: Maternal Health": {
        "m14": "Number of ANC visits", "m15": "Place of delivery",
        "m3a": "Assistance by Doctor", "m1": "Tetanus Injection",
        "m62": "Postnatal check (Mother)", "m70": "Postnatal check (Newborn)"
    },
    "Chapter 6: Child Health": {
        "h22": "Had fever in last 2 weeks", "h11": "Had diarrhea in last 2 weeks",
        "h31": "Had cough/ARI symptoms", "hc56": "Hemoglobin level"
    },
    "Chapter 7: Nutrition": {
        "hc70": "Height-for-age z-score (Stunting)", "hc72": "Weight-for-height z-score (Wasting)",
        "v445": "Body Mass Index (Women)", "v457": "Anemia level in women"
    },
    "Chapter 8: Malaria": {
        "hml12": "Slept under ITN last night", "hml1": "Number of mosquito nets in HH",
        "hml32": "Malaria parasite (RDT)"
    },
    "Chapter 9: HIV/STI": {
        "v763a": "Had STI in last 12 months", "v781": "Ever tested for HIV",
        "v751": "Knowledge of HIV prevention",
        "v754cp": "Knows Condoms", "v754dp": "Knows One Partner"
    },
    "Chapter 10: Empowerment": {
        "v744a": "Wife beating justified", "v743a": "Decides on own health care",
        "v743f": "Decision on husband earnings", "v731": "Worked in last 12 months"
    },
    "Men's Characteristics": {
        "mv012": "Current age (Men)", "mv155": "Literacy level (Men)",
        "mv384a": "Exposed to FP on Radio (Men)", "mv384d": "Exposed to FP on Mobile (Men)",
        "mv157": "Reading newspaper (Men)", "mv501": "Marital status (Men)"
    }
}

# ==========================================
# 6. UI LOGIC
# ==========================================
# ==========================================
# DATA ACCESS HELPER
# ==========================================
def load_precalculated_data():
    """Scan and load all pre-calculated Parquet files or fall back to CSV."""
    import glob
    
    # 1. Try Parquet files in data/ subdirectory
    data_dir = os.path.join(os.path.dirname(__file__), "data")
    parquet_files = glob.glob(os.path.join(data_dir, "dhs_final_*.parquet"))
    
    # Fallback to current directory for parquet files
    if not parquet_files:
        parquet_files = glob.glob(os.path.join(os.path.dirname(__file__), "dhs_final_*.parquet"))
        
    if parquet_files:
        dfs = []
        for f in parquet_files:
            try:
                df = pd.read_parquet(f)
                if 'Year' not in df.columns:
                    import re
                    match = re.search(r'dhs_final_(\d{4})', os.path.basename(f))
                    df['Year'] = int(match.group(1)) if match else 2020
                dfs.append(df)
            except Exception as e:
                st.error(f"Error loading {os.path.basename(f)}: {e}")
        if dfs:
            return pd.concat(dfs, ignore_index=True)
            
    # 2. Try CSV files in data/ or current directory
    csv_files = glob.glob(os.path.join(data_dir, "dhs_final_*.csv"))
    if not csv_files:
        csv_files = glob.glob(os.path.join(os.path.dirname(__file__), "dhs_final_*.csv"))
        
    # Also check the fallback dhs_final_data.csv
    fallback_csv = os.path.join(os.path.dirname(__file__), "dhs_final_data.csv")
    if os.path.exists(fallback_csv) and fallback_csv not in csv_files:
        csv_files.append(fallback_csv)
        
    if csv_files:
        dfs = []
        for f in csv_files:
            try:
                df = pd.read_csv(f)
                if 'Year' not in df.columns:
                    import re
                    match = re.search(r'dhs_final_(\d{4})', os.path.basename(f))
                    df['Year'] = int(match.group(1)) if match else 2020
                dfs.append(df)
            except Exception as e:
                st.error(f"Error loading {os.path.basename(f)}: {e}")
        if dfs:
            return pd.concat(dfs, ignore_index=True)
            
    return None

def get_indicator_data(cfg, indicator_name, group_by=None):
    """
    Returns indicator DataFrame from either:
    - Pre-calculated Parquet/CSV (fast, no DTA required)
    - Live calculation from loaded DTA datasets
    Falls back gracefully.
    """
    # 1. Try pre-loaded master data first
    if st.session_state.get('data_mode') == 'preloaded':
        master_df = st.session_state.get('master_df')
        if master_df is not None:
            result = master_df[master_df['Indicator'] == indicator_name].copy()
            if 'Year' in result.columns and 'selected_year' in st.session_state:
                result = result[result['Year'] == st.session_state.selected_year].copy()
            return result if not result.empty else pd.DataFrame()

    # 2. Fallback to live calculation from raw DTA files
    if all(r in st.session_state.datasets for r in cfg['req']):
        return cfg['fn'](st.session_state.datasets, group_by=group_by)

    return pd.DataFrame()

def main():
    if 'page' not in st.session_state: st.session_state.page = "Executive Summary"
    if 'datasets' not in st.session_state: st.session_state.datasets = {}
    if 'data_mode' not in st.session_state: st.session_state.data_mode = None

    with st.sidebar:
        st.markdown('<div class="user-profile"><div class="user-avatar"></div><div><div style="font-weight:bold; color:#fff;">DHS RDA</div></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="nav-header">Navigation</div>', unsafe_allow_html=True)
        if st.button("Executive Summary", width="stretch"): st.session_state.page = "Executive Summary"
        if st.button("Dashboard", width="stretch"): st.session_state.page = "Dashboard"
        if st.button("Correlation", width="stretch"): st.session_state.page = "Correlation"
        if st.button("Compare Districts", width="stretch"): st.session_state.page = "Compare"
        if st.button("Library", width="stretch"): st.session_state.page = "Library"
        if st.button("Reports", width="stretch"): st.session_state.page = "Reports"
        if st.button("Report Library", width="stretch"): st.session_state.page = "Report Library"

        st.markdown('<div class="nav-header">Configuration</div>', unsafe_allow_html=True)

        # --- Check for pre-calculated data (Parquet/CSV) first ---
        master_df = load_precalculated_data()
        if master_df is not None:
            if st.session_state.data_mode != 'preloaded':
                st.session_state.master_df = master_df
                st.session_state.data_mode = 'preloaded'
            
            # Year Selection
            years = sorted(st.session_state.master_df['Year'].unique())
            if years:
                if st.session_state.get('selected_year') not in years:
                    st.session_state.selected_year = years[-1]
                
                st.session_state.selected_year = st.selectbox(
                    "Survey Year",
                    years,
                    index=years.index(st.session_state.selected_year),
                    help="Select the DHS survey year to display"
                )
            
            st.success(f"Pre-calculated data loaded ({len(years)} years)", icon="✅")
            
            if st.button("Reload Data", help="Re-read pre-calculated data from disk"):
                st.session_state.master_df = load_precalculated_data()
                st.session_state.data_mode = 'preloaded'
                st.rerun()
                
            # Add Admin Year Aggregator tool
            with st.expander("➕ Add Survey Year (Admin)", expanded=False):
                st.markdown("Upload raw Stata files to aggregate and add a new year to the dashboard.")
                
                # Show download button if there is a pending compiled file
                if st.session_state.get('pending_parquet'):
                    pending = st.session_state.pending_parquet
                    st.download_button(
                        label=f"📥 Download dhs_final_{pending['year']}.parquet",
                        data=pending['bytes'],
                        file_name=f"dhs_final_{pending['year']}.parquet",
                        mime="application/octet-stream",
                        help="Click to download the aggregated Parquet file. Commit this file to your git repository to host it permanently."
                    )
                    st.markdown("---")
                    
                upload_year = st.number_input("Survey Year:", min_value=1990, max_value=2030, value=2020, step=1)
                
                uploaded_dta = st.file_uploader(
                    "Upload .DTA files for this year:", 
                    accept_multiple_files=True,
                    key="admin_dta_upload"
                )
                
                if uploaded_dta and st.button("Aggregate and Save Year", type="primary"):
                    datasets = {}
                    for f in uploaded_dta:
                        k = next((x for x in ["IR", "KR", "PR", "HR", "MR"] if x in f.name.upper()), None)
                        if k:
                            with st.spinner(f"Loading {k} dataset..."):
                                df = load_data(f, version=4)
                                if df is not None and not df.empty:
                                    datasets[k] = df
                    
                    if not datasets:
                        st.error("No valid datasets loaded. Make sure filenames contain IR, PR, KR, HR, or MR.")
                    else:
                        with st.spinner("Aggregating indicators (running calculations)..."):
                            all_results = []
                            for chapter, inds in INDICATORS.items():
                                for name, cfg in inds.items():
                                    try:
                                        df_res = cfg['fn'](datasets) 
                                        if not df_res.empty:
                                            df_res['Indicator'] = name
                                            df_res['Chapter'] = chapter
                                            df_res['Year'] = int(upload_year)
                                            all_results.append(df_res)
                                    except Exception as e:
                                        pass
                            
                            if all_results:
                                final_df = pd.concat(all_results)
                                
                                # Save to Parquet
                                output_dir = os.path.join(os.path.dirname(__file__), "data")
                                os.makedirs(output_dir, exist_ok=True)
                                parquet_path = os.path.join(output_dir, f"dhs_final_{upload_year}.parquet")
                                final_df.to_parquet(parquet_path, index=False)
                                
                                # Save to CSV (backward compatibility)
                                csv_path = os.path.join(output_dir, f"dhs_final_{upload_year}.csv")
                                final_df.to_csv(csv_path, index=False)
                                
                                # Store bytes in session state for downloading
                                import io
                                buffer = io.BytesIO()
                                final_df.to_parquet(buffer, index=False)
                                buffer.seek(0)
                                st.session_state.pending_parquet = {
                                    'year': upload_year,
                                    'bytes': buffer.getvalue()
                                }
                                
                                # Reload master dataframe
                                st.session_state.master_df = load_precalculated_data()
                                st.session_state.selected_year = int(upload_year)
                                
                                st.success(f"Successfully aggregated and saved Year {upload_year} data!", icon="🎉")
                                st.rerun()
                            else:
                                st.error("Failed to calculate any indicators from the uploaded files.")
        else:
            # Fallback: upload raw DTA files
            uploaded = st.file_uploader("Upload .DTA files", accept_multiple_files=True)
            if uploaded:
                for f in uploaded:
                    k = next((x for x in ["IR", "KR", "PR", "HR", "MR"] if x in f.name.upper()), None)
                    if k:
                        with st.spinner(f"Loading {k} dataset..."):
                            df = load_data(f, version=4)
                            if df is not None and not df.empty:
                                st.session_state.datasets[k] = df
                                st.session_state.data_mode = 'raw'
                                st.success(f"Loaded {k}")

        st.markdown('<div class="nav-header">System Management</div>', unsafe_allow_html=True)
        if st.button("Reset Session & Clear Cache", help="Click if you get 'Variable not found' errors after an update"):
            st.session_state.datasets = {}
            st.session_state.data_mode = None
            st.session_state.master_df = None
            st.cache_data.clear()
            st.session_state.recent_views = []
            st.success("Session reset.")
            st.rerun()

        for c, vars in DHS_VAR_DESCRIPTION.items():
            with st.expander(f"{c}", expanded=False):
                for v, d in vars.items(): st.markdown(f"**{v}**: {d}")

    # Page routing
    if st.session_state.page == "Executive Summary": render_executive_summary()
    elif st.session_state.page == "Dashboard": render_dashboard()
    elif st.session_state.page == "Correlation": render_correlation()
    elif st.session_state.page == "Compare": render_district_comparison()
    elif st.session_state.page == "Reports": render_report_generation_ui()
    elif st.session_state.page == "Report Library": render_report_viewer()
    else: render_library()

def render_executive_summary():
    st.markdown("<h1>Executive Summary</h1>", unsafe_allow_html=True)
    
    if not st.session_state.datasets and st.session_state.data_mode != 'preloaded':
        st.info("Upload datasets in the sidebar to view executive summary")
        return
    
    st.markdown("### Rwanda DHS Dashboard - Key Indicators Overview")
    st.markdown("---")
    
    # Calculate a few key indicators for summary
    quick_indicators = []
    for chapter, indicators in list(INDICATORS.items())[:5]:  # First 5 chapters
        for name, cfg in list(indicators.items())[:2]:  # First 2 indicators per chapter
            try:
                df = get_indicator_data(cfg, name, group_by=None)
                if not df.empty:
                    rwanda_val = df[df['Location'] == 'Rwanda']['Value'].mean()
                    quick_indicators.append({
                        'Chapter': chapter,
                        'Indicator': name,
                        'Rwanda': rwanda_val
                    })
            except:
                pass
    
    if quick_indicators:
        # KPI Cards
        st.markdown("### Key Performance Indicators")
        cols = st.columns(min(4, len(quick_indicators)))
        for idx, ind in enumerate(quick_indicators[:4]):
            with cols[idx]:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-title">{ind['Indicator'][:30]}</div>
                    <div class="metric-value">{ind['Rwanda']:.1f}<span style="font-size:2rem">%</span></div>
                    <div style="color:#666; margin-top:10px; font-size:0.85rem">{ind['Chapter']}</div>
                </div>
                """, unsafe_allow_html=True)
        
        st.markdown("---")
        
        summary_df = pd.DataFrame(quick_indicators)
        
        # Quick Stats
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Indicators Analyzed", len(quick_indicators))
        with col2:
            avg_performance = summary_df['Rwanda'].mean()
            st.metric("Average Performance", f"{avg_performance:.1f}%")
        with col3:
            if st.session_state.get('data_mode') == 'preloaded' and st.session_state.master_df is not None:
                years = sorted(st.session_state.master_df['Year'].unique())
                years_str = ", ".join(map(str, years))
                st.metric("Available Years", years_str)
            else:
                st.metric("Datasets Loaded", len(st.session_state.datasets))
    
    else:
        st.info("Calculate indicators in Dashboard to see summary")
    
    # Interactive Tour for first-time users
    if st.session_state.show_tour:
        with st.expander("🎓 Quick Tour - Welcome!", expanded=True):
            st.markdown("### Welcome to the Rwanda DHS Dashboard!")
            tour_col1, tour_col2 = st.columns(2)
            with tour_col1:
                st.markdown("""
                **Quick Start Guide:**
                1. **Dashboard** - View individual indicators with maps and charts
                2. **Compare Districts** - Side-by-side performance comparison
                3. **Correlation** - Find relationships between indicators
                4. **Executive Summary** - High-level overview (you are here!)
                """)
            with tour_col2:
                st.markdown("""
                **Pro Tips:**
                - Use the search bar to quickly find indicators
                - Download charts as PNG/SVG for presentations
                - Export data to Excel for further analysis
                - Check "Recent Views" to revisit indicators
                """)
            if st.button("Don't show this again"):
                st.session_state.show_tour = False
                st.rerun()

def render_dashboard():
    st.markdown("<h1>Dashboard</h1>", unsafe_allow_html=True)
    
    # Global search across ALL chapters
    search_term = st.text_input("Search indicators across all chapters", placeholder="Type to search...")
    
    # Build global indicator list
    all_indicators_global = {}
    for chap, indicators in INDICATORS.items():
        for ind_name in indicators.keys():
            all_indicators_global[ind_name] = chap
    
    # Filter based on search
    if search_term:
        filtered_global = {name: chap for name, chap in all_indicators_global.items() 
                          if search_term.lower() in name.lower()}
    else:
        filtered_global = all_indicators_global
    
    # 1. Filters Row
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1])
    
    # If search is active and results found, auto-select chapter and indicator
    if search_term and filtered_global:
        # Show filtered results
        filtered_names = list(filtered_global.keys())
        selected_indicator = st.selectbox("Select Indicator from Search Results", filtered_names)
        chapter = filtered_global[selected_indicator]  # Auto-set chapter based on selection
        name = selected_indicator
        
        # Show chapter info
        st.info(f"Selected: **{name}** from **{chapter}**")
        
        with c3: scope = st.selectbox("Filter By", ["All Rwanda", "Kigali City", "South", "West", "North", "East"] + sorted([
            "Nyarugenge", "Gasabo", "Kicukiro",
            "Nyanza", "Gisagara", "Nyaruguru", "Huye", "Ruhango", "Nyamagabe", "Kamonyi", "Muhanga",
            "Karongi", "Rutsiro", "Rubavu", "Nyabihu", "Ngororero", "Rusizi", "Nyamasheke",
            "Rulindo", "Gakenke", "Musanze", "Burera", "Gicumbi",
            "Rwamagana", "Nyagatare", "Gatsibo", "Kayonza", "Kirehe", "Ngoma", "Bugesera"
        ]))
        with c4: group = st.selectbox("Disaggregate By", ["None", "Wealth Quintile", "Education Level"])
    else:
        # Normal chapter-based browsing
        with c1: 
            chapter = st.selectbox("Chapter", list(INDICATORS.keys()))
        
        with c2:
            all_indicators = list(INDICATORS[chapter].keys())
            name = st.selectbox("Indicator", all_indicators)
        
        with c3: scope = st.selectbox("Filter By", ["All Rwanda", "Kigali City", "South", "West", "North", "East"] + sorted([
            "Nyarugenge", "Gasabo", "Kicukiro",
            "Nyanza", "Gisagara", "Nyaruguru", "Huye", "Ruhango", "Nyamagabe", "Kamonyi", "Muhanga",
            "Karongi", "Rutsiro", "Rubavu", "Nyabihu", "Ngororero", "Rusizi", "Nyamasheke",
            "Rulindo", "Gakenke", "Musanze", "Burera", "Gicumbi",
            "Rwamagana", "Nyagatare", "Gatsibo", "Kayonza", "Kirehe", "Ngoma", "Bugesera"
        ]))
        with c4: group = st.selectbox("Disaggregate By", ["None", "Wealth Quintile", "Education Level"])
    
    # Recent views in a separate row
    if st.session_state.recent_views:
        with st.expander("Recent Views"):
            for view in st.session_state.recent_views[-5:][::-1]:
                st.caption(view)
    
    # Track recent views
    view_key = f"{chapter} > {name}"
    if view_key not in st.session_state.recent_views:
        st.session_state.recent_views.append(view_key)
        if len(st.session_state.recent_views) > 10:
            st.session_state.recent_views.pop(0)
    
    # Map friendly name to variable
    group_map = {"Wealth Quintile": "v190" if "Chapter 1" not in chapter else "hv270", 
                 "Education Level": "v106" if "Chapter 1" not in chapter else "hv106",
                 "None": None}
    group_var = group_map.get(group)
    # Fix for PR/KR using hv270/hv106 usually, IR using v190/v106. 
    # Simplified logic: Try to pass the var, if not found in DF, aggregate_by_location handles it? 
    # No, we need to pass the correct one. 
    # Let's rely on the function to find it? No, we pass the column name.
    # We'll try to pick the right one based on the dataset required.
    cfg = INDICATORS[chapter][name]
    req_ds = cfg['req'][0] # usually main dataset
    if group == "Wealth Quintile":
        group_var = "v190" if req_ds == "IR" else "hv270"
    elif group == "Education Level":
        group_var = "v106" if req_ds == "IR" else "hv106"
    
    # Check missing only if not in preloaded mode
    missing = []
    if st.session_state.data_mode != 'preloaded':
        missing = [r for r in cfg['req'] if r not in st.session_state.datasets]
        
    if missing: st.info(f"Upload: {', '.join(missing)}")
    else:
        try:
            # Clear any previous diagnostic message
            st.session_state._indicator_diag = None
            
            # Calculate with Grouping
            df = get_indicator_data(cfg, name, group_by=group_var)
            if df.empty:
                st.warning("No data found for this indicator.")
                diag = st.session_state.get('_indicator_diag')
                if diag:
                    st.info(f"Reason: {diag}")
                return

            # KPI Card: Always show National Average
            # If grouped, we show the aggregation for the filtered group? Or just overall?
            # If grouped, 'Location' == 'Rwanda' has multiple rows (one per group).
            rwanda_row = df[df['Location'] == "Rwanda"]
            val = rwanda_row['Value'].mean() # Approximation if multiple groups
            if not rwanda_row.empty and group_var is None:
                val = rwanda_row['Value'].values[0]
            
            st.markdown(f'<div class="metric-card"><div class="metric-title">{name}</div><div class="metric-value">{val:.1f}%<span class="trend-badge">High Confidence</span></div><div style="color:#666; margin-top:15px;">National Average / Mean.</div></div>', unsafe_allow_html=True)
            
            # Filter Data based on Scope
            provinces = ["Kigali City", "South", "West", "North", "East"]
            if scope == "All Rwanda":
                plot_df = df[df['Type'] == 'Province'].copy()
                title = "Comparison by Province"
            elif scope in provinces:
                # Districts of this province + the province itself
                districts_in_province = df[(df['Type'] == 'District') & (df['Parent'] == scope)].copy()
                province_row = df[df['Location'] == scope].copy()
                plot_df = pd.concat([districts_in_province, province_row], ignore_index=True)
                title = f"Districts in {scope}"
            else:
                # A specific district was selected — show district + its province + Rwanda
                district_row = df[df['Location'] == scope].copy()
                province_name = district_row['Parent'].values[0] if not district_row.empty and 'Parent' in district_row.columns else None
                province_row = df[df['Location'] == province_name].copy() if province_name else pd.DataFrame()
                plot_df = pd.concat([district_row, province_row], ignore_index=True)
                title = f"{scope}"

            # Always add National Average for context
            plot_df = pd.concat([plot_df, rwanda_row], ignore_index=True)
            
            # Visualization
            tab1, tab2, tab3 = st.tabs(["Chart", "Map", "Table"])
            
            with tab1:
                # Check if we have categories (for grouped/stacked bars)
                if 'Category' in plot_df.columns and plot_df['Category'].nunique() > 1:
                    # Grouped Bar Chart
                    fig = px.bar(plot_df, x='Location', y='Value', color='Category',
                                barmode='group', # Use 'group' for comparison, 'stack' for distributions
                                title=f"{name} by {scope}", height=550)
                elif 'Category' in plot_df.columns:
                     # Single category but column exists
                     fig = px.bar(plot_df, x='Location', y='Value',
                                title=f"{name} by {scope}", text_auto='.1f', height=500)
                else:
                    # Standard Single Indicator
                    fig = px.bar(plot_df, x='Location', y='Value',
                                title=f"{name} by {scope}", text_auto='.1f', height=500,
                                color='Value')

                fig.update_layout(
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)',
                    font=dict(color="#1e293b", family="Inter"),
                    xaxis_title=None,
                    showlegend='Category' in plot_df.columns and plot_df['Category'].nunique() > 1
                )
                st.plotly_chart(fig, width="stretch")

                # Download buttons
                col_dl1, col_dl2, col_dl3 = st.columns([1, 1, 2])
                with col_dl1:
                    try:
                        img_bytes = fig.to_image(format="png", width=1200, height=600, )
                        st.download_button("PNG", img_bytes, f"{name}_chart.png", "image/png")
                    except Exception as e:
                        html_str = fig.to_html()
                        st.download_button("HTML", html_str.encode(), f"{name}_chart.html", "text/html")
                        st.caption("PNG export unavailable - download HTML instead")
                with col_dl2:
                    try:
                        img_bytes = fig.to_image(format="svg", width=1200, height=600, )
                        st.download_button("SVG", img_bytes, f"{name}_chart.svg", "image/svg+xml")
                    except Exception as e:
                        st.caption("SVG export requires kaleido package")

            with tab2:
                # Map Visualization
                try:
                    geojson_path = os.path.join(os.path.dirname(__file__), 'geoBoundaries-RWA-ADM2.geojson')
                    with open(geojson_path) as f:
                        geojson = json.load(f)
                    
                    # Re-calculate for Map (always needs district level)
                    map_df = get_indicator_data(cfg, name, group_by=None)
                    map_df = map_df[map_df['Type'] == 'District'].copy()
                    
                    # Filter by scope/province if needed
                    if scope != "All Rwanda":
                        # Get districts in selected province
                        from dhs_core import DISTRICT_MAP, PROVINCE_MAP
                        province_districts = [dist for code, dist in DISTRICT_MAP.items() 
                                            if PROVINCE_MAP.get(int(str(code)[0])) == scope]
                        map_df = map_df[map_df['Location'].isin(province_districts)]
                        
                        # Filter GeoJSON features to only selected province
                        geojson_features = [f for f in geojson['features'] 
                                       if f['properties']['shapeName'] in province_districts]
                    else:
                        geojson_features = geojson['features']
                    
                    # If consolidated indicator has multiple categories, let user choose which to map
                    if 'Category' in map_df.columns:
                        sub_categories = map_df['Category'].unique()
                        if len(sub_categories) > 1:
                            target_sub = st.radio("Select Sub-Indicator for Map:", sub_categories, horizontal=True)
                            map_df = map_df[map_df['Category'] == target_sub]
                    
                    if not map_df.empty and len(geojson_features) > 0:
                        # Create a mapping of district names to values
                        value_map = dict(zip(map_df['Location'], map_df['Value']))
                        
                        # Assign values to each GeoJSON feature (0 for missing data)
                        for feature in geojson_features:
                            district_name = feature['properties']['shapeName']
                            feature['properties']['value'] = value_map.get(district_name, 0)
                        
                        # Create new GeoJSON with values
                        geojson_with_data = {
                            "type": "FeatureCollection",
                            "features": geojson_features
                        }
                        
                        # Extract data for plotting
                        locations = [f['properties']['shapeName'] for f in geojson_features]
                        values = [f['properties']['value'] for f in geojson_features]
                        
                        # Create choropleth using graph_objects for better control
                        import plotly.graph_objects as go
                        
                        fig_map = go.Figure(go.Choroplethmap(
                            geojson=geojson_with_data,
                            locations=locations,
                            z=values,
                            featureidkey="properties.shapeName",
                            colorscale=[
                                [0.0, '#E8F5E9'],    # Very light green (almost white)
                                [0.2, '#A5D6A7'],    # Light green
                                [0.4, '#66BB6A'],    # Medium green
                                [0.6, '#43A047'],    # Green
                                [0.8, '#2E7D32'],    # Dark green
                                [1.0, '#1B5E20']     # Forest green (darkest)
                            ],
                            zmin=min((v for v in values if v > 0), default=0),  # Safe dynamic min
                            zmax=max(values) if values and max(values) > 0 else 100,  # Dynamic max or 100
                            marker_opacity=0.85,
                            marker_line_width=2,
                            marker_line_color='black',  # Black boundaries
                            colorbar=dict(
                                title=dict(
                                    text=f"{name}<br>(%)",
                                    font=dict(size=14, color='#1e293b')
                                ),
                                thickness=20,
                                len=0.7,
                                x=1.02,
                                bgcolor='rgba(0,0,0,0)',
                                tickfont=dict(color='#1e293b', size=11),
                                tickmode='linear',
                                tick0=0,
                                dtick=20
                            ),
                            text=locations,
                            hovertemplate='<b style="font-size:14px">%{text}</b><br>' + 
                                        f'<span style="font-size:12px">{name}: %{{z:.1f}}%</span>' +
                                        '<extra></extra>'
                        ))
                        
                        # Update layout with interactive map
                        fig_map.update_layout(
                            map=dict(
                                style="open-street-map",  # Detailed street map
                                center=dict(lat=-1.9403, lon=29.8739),
                                zoom=7.5 if scope == "All Rwanda" else 8.5
                            ),
                            plot_bgcolor='rgba(0,0,0,0)', 
                            paper_bgcolor='rgba(0,0,0,0)', 
                            font=dict(color="#1e293b"),
                            margin={"r":50,"t":60,"l":0,"b":0},
                            height=650,
                            title={
                                'text': f"<b>{name}</b> - {scope}",
                                'x': 0.5,
                                'xanchor': 'center',
                                'font': {'size': 22, 'color': '#1e3a8a'}
                            },
                            hoverlabel=dict(
                                bgcolor="rgba(255,255,255,0.9)",
                                font_size=13,
                                font_color="#0f172a"
                            )
                        )
                        
                        # Enable zoom and pan controls
                        config = {
                            'scrollZoom': True,
                            'displayModeBar': True,
                            'displaylogo': False,
                            'modeBarButtonsToAdd': ['zoom2d', 'pan2d'],
                            'modeBarButtonsToRemove': ['select2d', 'lasso2d']
                        }
                        
                        st.plotly_chart(fig_map, width="stretch", config=config)
                        
                        # Stats summary
                        districts_with_data = sum(1 for v in values if v > 0)
                        st.markdown(f"**Displaying {len(locations)} districts** ({districts_with_data} with data) • Range: {min(v for v in values if v > 0):.1f}% - {max(values):.1f}%")
                    else:
                        st.info(f"No district-level data available for {scope}.")
                        
                except FileNotFoundError:
                    st.warning("GeoJSON file 'geoBoundaries-RWA-ADM2.geojson' not found. Cannot render map.")
                except Exception as e:
                    st.error(f"Error rendering map: {e}")
                    import traceback
                    st.code(traceback.format_exc())

            with tab3:
                st.dataframe(df, width="stretch")
                
                # Export Options
                col_exp1, col_exp2, col_exp3 = st.columns([1, 1, 2])
                with col_exp1:
                    csv_data = df.to_csv(index=False).encode('utf-8')
                    st.download_button("CSV", csv_data, f"{name}_data.csv", "text/csv")
                with col_exp2:
                    if xlsxwriter:
                        # Excel export with formatting
                        buffer = BytesIO()
                        with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                            df.to_excel(writer, sheet_name='Data', index=False)
                            workbook = writer.book
                            worksheet = writer.sheets['Data']
                            
                            # Format header
                            header_format = workbook.add_format({
                                'bold': True,
                                'bg_color': '#1B5E20',
                                'font_color': 'white',
                                'border': 1
                            })
                            for col_num, value in enumerate(df.columns.values):
                                worksheet.write(0, col_num, value, header_format)
                        
                        st.download_button("Excel", buffer.getvalue(), f"{name}_data.xlsx", 
                                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    else:
                        st.caption("Excel export requires xlsxwriter")
                with col_exp3:
                    if st.button("Copy Data"):
                        st.code(df.to_markdown(index=False), language="markdown")
            
            # --- ENHANCEMENTS ---
            
            # 1. AUTOMATED INSIGHTS
            st.subheader("Automated Insights")
            best = plot_df[plot_df['Type'] == 'District'].sort_values('Value', ascending=False).iloc[0] if not plot_df[plot_df['Type'] == 'District'].empty else None
            worst = plot_df[plot_df['Type'] == 'District'].sort_values('Value', ascending=True).iloc[0] if not plot_df[plot_df['Type'] == 'District'].empty else None
            
            if best is not None:
                st.info(f"**Top Performer**: **{best['Location']}** leads with **{best['Value']:.1f}%**. "
                        f"**{worst['Location']}** is lagging at **{worst['Value']:.1f}%**. "
                        f"The gap is **{(best['Value'] - worst['Value']):.1f}%**.")
            
            # 2. DISTRICT LEADERBOARD
            if scope == "All Rwanda" or scope != "All Rwanda": # Always show if districts available
                st.subheader("District Leaderboard (Top 5 & Bottom 5)")
                
                # Get all districts data (ignore scope filter for leaderboard to show national ranking)
                all_districts = df[df['Type'] == 'District'].sort_values('Value', ascending=False)
                if not all_districts.empty:
                    c1, c2 = st.columns(2)
                    with c1: 
                        st.caption("Top 5 Districts")
                        st.dataframe(all_districts.head(5)[['Location', 'Value', 'Parent']], hide_index=True, width="stretch")
                    with c2:
                        st.caption("Bottom 5 Districts")
                        st.dataframe(all_districts.tail(5)[['Location', 'Value', 'Parent']].sort_values('Value', ascending=True), hide_index=True, width="stretch")

                # --- REPORT INTERPRETATION & DRAFT BUILDER (Option 3) ---
                st.markdown("---")
                st.subheader("📝 Report Interpretation & Draft Builder")
                st.markdown("Write your interpretation/analysis for this indicator and add it to the report draft.")
                
                # Import helper functions
                from dhs_report import load_draft, save_draft, load_notes_library, add_to_notes_library, rich_text_editor
                
                # Prepare location name
                current_location = scope if scope else "All Rwanda"
                
                # Load Notes Library
                notes_lib = load_notes_library()
                prev_notes = notes_lib.get(name, {}).get(current_location, [])
                
                loaded_text = ""
                if prev_notes:
                    st.markdown("**Previous Notes Found:**")
                    for idx, note in enumerate(prev_notes[::-1]):
                        col_note, col_action = st.columns([4, 1])
                        with col_note:
                            st.caption(f"Version {len(prev_notes) - idx} (Created: {note['date']})")
                            st.text(note['text'])
                        with col_action:
                            if st.button("Load", key=f"load_note_{name}_{idx}"):
                                loaded_text = note['text']
                
                # Input text area
                st.markdown("**Interpretation Notes (Rich Text formatting enabled):**")
                draft_text = rich_text_editor(
                    key=f"editor_{name}",
                    default_value=loaded_text if loaded_text else st.session_state.get(f"editor_{name}", "")
                )
                
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    if st.button("Add to Draft Report", type="primary", use_container_width=True):
                        # Load current draft
                        draft = load_draft()
                        
                        # Check if indicator already in draft, update it, otherwise append
                        existing_idx = next((i for i, item in enumerate(draft) if item.get("type") == "indicator" and item.get("indicator_name") == name and item.get("location") == current_location), None)
                        
                        new_item = {
                            "type": "indicator",
                            "indicator_name": name,
                            "chapter_name": chapter,
                            "year": st.session_state.selected_year if 'selected_year' in st.session_state else 2020,
                            "location": current_location,
                            "interpretation": draft_text
                        }
                        
                        if existing_idx is not None:
                            draft[existing_idx] = new_item
                            st.success(f"Updated {name} in report draft!")
                        else:
                            draft.append(new_item)
                            st.success(f"Added {name} to report draft!")
                        
                        save_draft(draft)
                
                with col_btn2:
                    if st.button("Save to Notes Library", use_container_width=True):
                        if draft_text.strip():
                            add_to_notes_library(name, current_location, draft_text)
                            st.success("Note saved to library successfully!")
                            st.rerun()
                        else:
                            st.warning("Please type some notes before saving to library.")
        except Exception as e:
            st.error(f"⚠️ Error calculating {name}: {e}")
            st.info("Check if your dataset contains all required variables.")

def render_library():
    st.markdown("<h1>Library</h1>", unsafe_allow_html=True)
    for c, inds in INDICATORS.items():
        st.markdown(f"### {c}")
        for name, cfg in inds.items():
            st.markdown(f'<div class="lib-card"><div style="font-weight:600; font-size:1.1rem; color:#0078d4;">{name}</div><div style="color:#888; font-size:0.8rem;">Req: {", ".join(cfg["req"])}</div></div>', unsafe_allow_html=True)
            df = get_indicator_data(cfg, name)
            if not df.empty:
                try:
                    if df.empty: 
                        st.warning(f"No data available for {name}")
                        continue
                    
                    c1, c2, c3 = st.columns(3)
                    with c1: st.download_button(f"CSV", df.to_csv(index=False), f"{name}.csv", "text/csv", width="stretch")
                    with c2:
                        if 'Category' in df.columns:
                            pivot_df = df.pivot(index='Location', columns='Category', values='Value')
                            p_json = pivot_df.to_json(orient='index')
                        else:
                            p_json = df.set_index("Location")["Value"].to_json()
                        st.download_button(f"JSON (Pivot)", p_json, f"{name}_pivot.json", "application/json", width="stretch")
                    with c3: st.download_button(f"JSON (Long)", df.to_json(orient="records"), f"{name}_long.json", "application/json", width="stretch")
                except Exception as e:
                    st.error(f"⚠️ Could not calculate {name}: {e}")
            st.divider()

def render_correlation():
    st.markdown("<h1>Correlation Explorer</h1>", unsafe_allow_html=True)
    
    # Tabs for different views - NO EMOJIS to avoid Unicode errors
    tab1, tab2 = st.tabs(["Scatter Plot", "Heatmap Matrix"])
    
    with tab1:
        st.info("Compare two indicators to find relationships at the District level.")
        
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Indicator X (Horizontal)")
            chap_x = st.selectbox("Chapter X", list(INDICATORS.keys()), key="cx")
            name_x = st.selectbox("Indicator X", list(INDICATORS[chap_x].keys()), key="nx")
        
        with c2:
            st.subheader("Indicator Y (Vertical)")
            chap_y = st.selectbox("Chapter Y", list(INDICATORS.keys()), key="cy")
            name_y = st.selectbox("Indicator Y", list(INDICATORS[chap_y].keys()), key="ny")

        if st.button("Generate Scatter Plot", width="stretch"):
            cfg_x = INDICATORS[chap_x][name_x]
            cfg_y = INDICATORS[chap_y][name_y]
            
            # Check missing only if not in preloaded mode
            missing = []
            if st.session_state.data_mode != 'preloaded':
                missing = [r for r in set(cfg_x['req'] + cfg_y['req']) if r not in st.session_state.datasets]
                
            if missing:
                st.warning(f"Missing datasets: {', '.join(missing)}. Please upload them first.")
            else:
                try:
                    df_x = get_indicator_data(cfg_x, name_x, group_by=None)
                    df_y = get_indicator_data(cfg_y, name_y, group_by=None)

                    # Filter to district level
                    dx = df_x[df_x['Type'] == 'District'].copy()
                    dy = df_y[df_y['Type'] == 'District'].copy()

                    # For multi-category indicators, take mean per district
                    if 'Category' in dx.columns:
                        dx = dx.groupby('Location', as_index=False)['Value'].mean()
                    if 'Category' in dy.columns:
                        dy = dy.groupby('Location', as_index=False)['Value'].mean()

                    merged = pd.merge(
                        dx[['Location', 'Value']].rename(columns={'Value': 'X'}),
                        dy[['Location', 'Value']].rename(columns={'Value': 'Y'}),
                        on='Location'
                    )

                    if merged.empty:
                        st.warning("No matching district data to plot.")
                    else:
                        try:
                            import statsmodels
                            trendline = 'ols'
                        except ImportError:
                            trendline = None
                        fig = px.scatter(
                            merged, x='X', y='Y', text='Location',
                            labels={'X': name_x, 'Y': name_y},
                            title=f"{name_x} vs {name_y} (by District)",
                            trendline=trendline, height=550
                        )
                        fig.update_traces(textposition='top center')
                        fig.update_layout(
                            plot_bgcolor='rgba(0,0,0,0)',
                            paper_bgcolor='rgba(0,0,0,0)',
                            font=dict(color='#fff', family='Inter')
                        )
                        st.plotly_chart(fig, width="stretch")

                        corr = merged['X'].corr(merged['Y'])
                        st.metric("Pearson Correlation (r)", f"{corr:.3f}")
                except Exception as e:
                    st.error(f"Could not generate scatter plot: {e}")

    with tab2:
        st.info("View all districts across multiple indicators in a heatmap")
        
        # Select multiple indicators for heatmap
        selected_chapter = st.selectbox("Chapter", list(INDICATORS.keys()), key="hm_chap")
        selected_indicators = st.multiselect(
            "Select Indicators",
            list(INDICATORS[selected_chapter].keys()),
            default=list(INDICATORS[selected_chapter].keys())[:min(5, len(INDICATORS[selected_chapter]))]
        )
        
        if selected_indicators and st.button("Generate Heatmap"):
            # Build matrix
            heatmap_data = {}
            for ind_name in selected_indicators:
                cfg = INDICATORS[selected_chapter][ind_name]
                try:
                    df = get_indicator_data(cfg, ind_name, group_by=None)
                    if not df.empty:
                        district_df = df[df['Type'] == 'District'].copy()
                        if 'Category' in district_df.columns:
                            series = district_df.groupby('Location')['Value'].mean()
                        else:
                            series = district_df.set_index('Location')['Value']
                        heatmap_data[ind_name] = series
                except:
                    pass
            
            if heatmap_data:
                heatmap_df = pd.DataFrame(heatmap_data)
                
                # Create heatmap
                fig = px.imshow(
                    heatmap_df.T,
                    labels=dict(x="District", y="Indicator", color="Value (%)"),
                    x=heatmap_df.index,
                    y=heatmap_df.columns,
                    color_continuous_scale='RdYlGn',
                    aspect="auto",
                    height=600
                )
                fig.update_layout(
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)',
                    font=dict(color="#1e293b")
                )
                st.plotly_chart(fig, width="stretch")
                
                # Summary stats
                st.markdown("### Summary Statistics")
                st.dataframe(heatmap_df.describe(), width="stretch")
            else:
                st.warning("No data available for selected indicators")
        
        return  # Exit early if in heatmap tab
        
    if st.button("Generate Scatter Plot", width="stretch"):
        try:
            # Get Data X
            cfg_x = INDICATORS[chap_x][name_x]
            dists_x = get_indicator_data(cfg_x, name_x, group_by=None)
            dists_x = dists_x[dists_x['Type'] == 'District'][['Location', 'Value']].rename(columns={'Value': 'Value_X'})
            
            # Get Data Y
            cfg_y = INDICATORS[chap_y][name_y]
            dists_y = get_indicator_data(cfg_y, name_y, group_by=None)
            dists_y = dists_y[dists_y['Type'] == 'District'][['Location', 'Value']].rename(columns={'Value': 'Value_Y'})
            
            # Merge
            merged = pd.merge(dists_x, dists_y, on="Location")
            
            if merged.empty:
                st.warning("Could not merge data. Check if both indicators have district-level data.")
                return
                
            # Plot
            corr = merged['Value_X'].corr(merged['Value_Y'])
            
            fig = px.scatter(merged, x="Value_X", y="Value_Y", text="Location", 
                             title=f"Correlation: {corr:.2f}",
                             labels={"Value_X": name_x, "Value_Y": name_y},
                             trendline="ols")
            
            fig.update_traces(textposition='top center', marker=dict(size=12, color='#0078d4'))
            fig.update_layout(plot_bgcolor='rgba(0,0,0,0.03)', paper_bgcolor='rgba(0,0,0,0)', font=dict(color="#1e293b"))
            st.plotly_chart(fig, width="stretch")
            
            if abs(corr) > 0.7:
                st.success(f"Strong relationship detected! ({corr:.2f})")
            elif abs(corr) < 0.3:
                st.info(f"Weak or no relationship. ({corr:.2f})")
                
        except Exception as e:
            st.error(f"Error: {e}")


if __name__ == "__main__": main()