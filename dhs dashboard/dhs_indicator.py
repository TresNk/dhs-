import pandas as pd
import numpy as np
import streamlit as st
from dhs_core import prep_common_vars, aggregate_by_location, aggregate_distribution_by_location, get_dhs_col, get_weighted_mean, aggregate_by_location_for_means

def _set_diag(msg):
    """Store a diagnostic message so the dashboard can display it."""
    if '_indicator_diag' not in st.session_state:
        st.session_state._indicator_diag = None
    st.session_state._indicator_diag = msg

# ==============================================================================
# CHAPTER 1: HOUSEHOLD CHARACTERISTICS
# ==============================================================================
def calc_electricity(datasets, group_by=None):
    """1.1 Electricity coverage"""
    df = datasets['HR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df['val'] = (df['hv206'] == 1).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_durable_goods(datasets, group_by=None):
    """1.2 Household durable goods (Consolidated Chart)"""
    df = datasets['HR'].copy(); df, d = prep_common_vars(df, 'hv005')
    
    goods = {
        'Radio': 'hv207',
        'Television': 'hv208',
        'Mobile Phone': 'hv243a',
        'Computer': 'hv243e',
        'Refrigerator': 'hv209',
        'Bicycle': 'hv210',
        'Motorcycle': 'hv211',
        'Car/Truck': 'hv212'
    }
    
    results = []
    for label, col in goods.items():
        if col in df.columns:
            df['val'] = (df[col] == 1).astype(int)
            res = aggregate_by_location(df, 'val', d, group_by)
            res['Category'] = label
            results.append(res)
            
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()

def calc_handwashing_place(datasets, group_by=None):
    """1.3 Hand washing place observed"""
    df = datasets['HR'].copy(); df, d = prep_common_vars(df, 'hv005')
    if 'hv230a' not in df.columns: return pd.DataFrame()
    
    # Filter only households where place was observed
    df = df[df['hv230a'].isin([1, 2, 3])]
    mapping = {1: "Fixed place", 2: "Mobile place", 3: "No specific place"}
    return aggregate_distribution_by_location(df, 'hv230a', d, mapping, group_by)

# ==============================================================================
# CHAPTER 2: RESPONDENT CHARACTERISTICS
# ==============================================================================
def calc_education_women(datasets, group_by=None):
    """2.1 Education attainment (Women 6+)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[(df['hv104'] == 2) & (df['hv105'] >= 6)] 
    mapping = {0: "No education", 1: "Primary", 2: "Secondary", 3: "Higher"}
    return aggregate_distribution_by_location(df, 'hv106', d, mapping, group_by)

def calc_education_men(datasets, group_by=None):
    """2.1 Education attainment (Men 6+)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[(df['hv104'] == 1) & (df['hv105'] >= 6)]
    mapping = {0: "No education", 1: "Primary", 2: "Secondary", 3: "Higher"}
    return aggregate_distribution_by_location(df, 'hv106', d, mapping, group_by)

def calc_birth_registration(datasets, group_by=None):
    """2.2 Birth registration of children under age 5"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[df['hv105'] < 5]
    df['val'] = df['hv140'].isin([1, 2]).astype(int) # 1=Cert seen, 2=Registered
    return aggregate_by_location(df, 'val', d, group_by)

def calc_orphanhood(datasets, group_by=None):
    """2.3 Children's orphanhood (One or both parents dead, <18)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[df['hv105'] < 18]
    df['val'] = ((df['hv111'] == 0) | (df['hv113'] == 0)).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_health_insurance(datasets, group_by=None):
    """2.4 Health insurance coverage (Women & Men combined)"""
    results = []
    
    # Women (IR)
    df_ir = datasets['IR'].copy(); df_ir, d_ir = prep_common_vars(df_ir, 'v005')
    df_ir['val'] = (df_ir['v481'] == 1).astype(int)
    res_w = aggregate_by_location(df_ir, 'val', d_ir, group_by)
    res_w['Category'] = "Women"
    results.append(res_w)
    
    # Men (MR)
    if 'MR' in datasets:
        df_mr = datasets['MR'].copy(); df_mr, d_mr = prep_common_vars(df_mr, 'mv005')
        if 'mv481' in df_mr.columns:
            df_mr['val'] = (df_mr['mv481'] == 1).astype(int)
            res_m = aggregate_by_location(df_mr, 'val', d_mr, group_by)
            res_m['Category'] = "Men"
            results.append(res_m)
            
    return pd.concat(results, ignore_index=True)

def calc_media_exposure(datasets, group_by=None):
    """2.5 Exposure to mass media (Radio/TV/Paper at least once a week)"""
    # Combining Women (IR) and Men (MR) results into one chart
    results = []
    
    # Women
    df_w = datasets['IR'].copy(); df_w, d_w = prep_common_vars(df_w, 'v005')
    for lbl, col in {'Radio':'v159', 'TV':'v158', 'Newspaper':'v157'}.items():
        if col in df_w.columns:
            df_w['val'] = (df_w[col] >= 2).astype(int)
            res = aggregate_by_location(df_w, 'val', d_w, group_by)
            res['Category'] = f"{lbl} (Women)"
            results.append(res)

    # Men
    if 'MR' in datasets:
        df_m = datasets['MR'].copy(); df_m, d_m = prep_common_vars(df_m, 'mv005')
        for lbl, col in {'Radio':'mv159', 'TV':'mv158', 'Newspaper':'mv157'}.items():
            if col in df_m.columns:
                df_m['val'] = (df_m[col] >= 2).astype(int)
                res = aggregate_by_location(df_m, 'val', d_m, group_by)
                res['Category'] = f"{lbl} (Men)"
                results.append(res)
                
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()

def calc_marital_status(datasets, group_by=None):
    """2.6 Current marital status (Women)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    mapping = {0: "Never in union", 1: "Married", 2: "Living with partner", 3: "Widowed", 4: "Divorced", 5: "Separated"}
    return aggregate_distribution_by_location(df, 'v501', d, mapping, group_by)

# ==============================================================================
# CHAPTER 3: FERTILITY
# ==============================================================================
def calc_median_age_marriage(datasets, group_by=None):
    """3.1 Median age at first marriage (Women 25-49) - Interpolated Median"""
    from dhs_core import prep_common_vars, DISTRICT_MAP, PROVINCE_MAP
    
    df = datasets['IR'].copy(); df, dist_col = prep_common_vars(df, 'v005')
    
    # Standardize weight column name
    if 'w' not in df.columns:
        df['w'] = df['v005'].astype(float) / 1000000.0
    
    df = df[df['v012'].between(25, 49)]
    if 'v511' not in df.columns or not dist_col: return pd.DataFrame()
    
    # Handle "Never Married" (v501 == 0) -> Set to 99 (excluded from median calc)
    df['final_age'] = df['v511'].copy()
    df.loc[df['v501'] == 0, 'final_age'] = 99
    
    # Calculate weighted interpolated median for each location
    results = []
    
    # Get region column
    reg_col = next((c for c in ['hv024', 'v024'] if c in df.columns), None)
    
    # Process each district
    for code, name in DISTRICT_MAP.items():
        sub = df[df[dist_col] == code].copy()
        sub = sub[sub['final_age'] < 90]  # Exclude never married
        
        if sub.empty or sub['w'].sum() == 0:
            median_val = np.nan
        else:
            # Group by age and sum weights
            freq = sub.groupby('final_age')['w'].sum().sort_index()
            total_wt = freq.sum()
            if total_wt == 0:
                median_val = np.nan
            else:
                props = freq / total_wt
                cum_props = props.cumsum()
                try:
                    median_bin = cum_props[cum_props >= 0.5].index[0]
                    idx_loc = cum_props.index.get_loc(median_bin)
                    prop_prev = cum_props.iloc[idx_loc - 1] if idx_loc > 0 else 0.0
                    prop_curr = props.loc[median_bin]
                    median_val = median_bin + ((0.5 - prop_prev) / prop_curr)
                except (IndexError, KeyError):
                    median_val = np.nan
        
        prov_code = int(str(code)[0])
        parent = PROVINCE_MAP.get(prov_code, "Unknown")
        results.append({"Location": name, "Value": median_val, "Type": "District", "Parent": parent})
    
    # National level
    nat_df = df[df['final_age'] < 90]
    if not nat_df.empty and nat_df['w'].sum() > 0:
        freq = nat_df.groupby('final_age')['w'].sum().sort_index()
        total_wt = freq.sum()
        if total_wt > 0:
            props = freq / total_wt
            cum_props = props.cumsum()
            try:
                median_bin = cum_props[cum_props >= 0.5].index[0]
                idx_loc = cum_props.index.get_loc(median_bin)
                prop_prev = cum_props.iloc[idx_loc - 1] if idx_loc > 0 else 0.0
                prop_curr = props.loc[median_bin]
                nat_median = median_bin + ((0.5 - prop_prev) / prop_curr)
            except (IndexError, KeyError):
                nat_median = np.nan
        else:
            nat_median = np.nan
        results.append({"Location": "Rwanda", "Value": nat_median, "Type": "National", "Parent": ""})
    
    return pd.DataFrame(results)

def calc_median_age_birth(datasets, group_by=None):
    """3.3 Median age at first birth (Women 25-49) - Interpolated Median"""
    from dhs_core import prep_common_vars, DISTRICT_MAP, PROVINCE_MAP
    
    df = datasets['IR'].copy(); df, dist_col = prep_common_vars(df, 'v005')
    
    # Standardize weight column name
    if 'w' not in df.columns:
        df['w'] = df['v005'].astype(float) / 1000000.0
    
    df = df[df['v012'].between(25, 49)]
    if 'v212' not in df.columns or not dist_col: return pd.DataFrame()
    
    # Filter: has given birth (v212 < 90 means ever gave birth)
    df = df[df['v212'] < 90]
    
    # Calculate weighted interpolated median for each location
    results = []
    
    # Process each district
    for code, name in DISTRICT_MAP.items():
        sub = df[df[dist_col] == code].copy()
        sub = sub[sub['v212'] < 90]  # Valid ages only
        
        if sub.empty or sub['w'].sum() == 0:
            median_val = np.nan
        else:
            # Group by age and sum weights
            freq = sub.groupby('v212')['w'].sum().sort_index()
            total_wt = freq.sum()
            if total_wt == 0:
                median_val = np.nan
            else:
                props = freq / total_wt
                cum_props = props.cumsum()
                try:
                    median_bin = cum_props[cum_props >= 0.5].index[0]
                    idx_loc = cum_props.index.get_loc(median_bin)
                    prop_prev = cum_props.iloc[idx_loc - 1] if idx_loc > 0 else 0.0
                    prop_curr = props.loc[median_bin]
                    median_val = median_bin + ((0.5 - prop_prev) / prop_curr)
                except (IndexError, KeyError):
                    median_val = np.nan
        
        prov_code = int(str(code)[0])
        parent = PROVINCE_MAP.get(prov_code, "Unknown")
        results.append({"Location": name, "Value": median_val, "Type": "District", "Parent": parent})
    
    # National level
    nat_df = df[df['v212'] < 90]
    if not nat_df.empty and nat_df['w'].sum() > 0:
        freq = nat_df.groupby('v212')['w'].sum().sort_index()
        total_wt = freq.sum()
        if total_wt > 0:
            props = freq / total_wt
            cum_props = props.cumsum()
            try:
                median_bin = cum_props[cum_props >= 0.5].index[0]
                idx_loc = cum_props.index.get_loc(median_bin)
                prop_prev = cum_props.iloc[idx_loc - 1] if idx_loc > 0 else 0.0
                prop_curr = props.loc[median_bin]
                nat_median = median_bin + ((0.5 - prop_prev) / prop_curr)
            except (IndexError, KeyError):
                nat_median = np.nan
        else:
            nat_median = np.nan
        results.append({"Location": "Rwanda", "Value": nat_median, "Type": "National", "Parent": ""})
    
    return pd.DataFrame(results)

def calc_birth_interval(datasets, group_by=None):
    """
    3.2 Median Birth Interval (Months) - Interpolated Median
    Calculates the median number of months between consecutive births.
    """
    from dhs_core import prep_common_vars, DISTRICT_MAP, PROVINCE_MAP
    
    df = datasets['IR'].copy()
    df, dist_col = prep_common_vars(df, 'v005')
    
    # Standardize weight column
    if 'w' not in df.columns:
        df['w'] = df['v005'].astype(float) / 1000000.0
    
    # Reshape birth history to long format
    # b11_01 to b11_20 contain the interval to previous birth (in months)
    # b3_01 to b3_20 contain birth dates in CMC format
    
    # Get all birth history columns
    b3_cols = [f'b3_{i:02d}' for i in range(1, 21)] + [f'b3_{i}' for i in range(1, 21)]
    b11_cols = [f'b11_{i:02d}' for i in range(1, 21)] + [f'b11_{i}' for i in range(1, 21)]
    
    # Filter to columns that exist
    b3_cols = [c for c in b3_cols if c in df.columns]
    b11_cols = [c for c in b11_cols if c in df.columns]
    
    if not b3_cols or not b11_cols or 'v008' not in df.columns:
        return pd.DataFrame()
    
    # Reshape to child level
    df['row_id'] = df.index
    
    # Use wide_to_long to get all births in long format
    try:
        df_long = pd.wide_to_long(
            df, stubnames=["b3", "b11"], i="row_id", j="birth_idx", 
            sep="_", suffix='\\d+'
        ).reset_index()
    except:
        return pd.DataFrame()
    
    # Filter: Drop rows with no child data
    df_long = df_long.dropna(subset=["b3"])
    
    # Filter: Births in last 5 years (60 months)
    if 'v008' in df_long.columns:
        df_long['months_ago'] = df_long['v008'] - df_long['b3']
        df_long = df_long[df_long['months_ago'] < 60]
    
    # Filter: Exclude first births (no interval data)
    df_long = df_long.dropna(subset=["b11"])
    
    # Filter: Exclude invalid intervals (b11 >= 90 means "not stated")
    df_long = df_long[df_long['b11'] < 90]
    
    if df_long.empty:
        return pd.DataFrame()
    
    # Calculate weighted interpolated median for each location
    results = []
    
    # Identify region column
    reg_col = next((c for c in ['v024', 'hv024', 'mv024'] if c in c in df.columns), None)
    
    def get_interpolated_median(subset, val_col, wt_col):
        """Calculate weighted interpolated median"""
        if subset.empty or subset[wt_col].sum() == 0:
            return np.nan
        
        data = subset[[val_col, wt_col]].dropna()
        if data.empty:
            return np.nan
        
        freq = data.groupby(val_col)[wt_col].sum().sort_index()
        if freq.empty:
            return np.nan
        
        total_wt = freq.sum()
        props = freq / total_wt
        cum_props = props.cumsum()
        
        try:
            median_bin = cum_props[cum_props >= 0.5].index[0]
            idx_loc = cum_props.index.get_loc(median_bin)
            prop_prev = cum_props.iloc[idx_loc - 1] if idx_loc > 0 else 0.0
            prop_curr = props.loc[median_bin]
            median_val = median_bin + ((0.5 - prop_prev) / prop_curr)
            return round(median_val, 1)
        except (IndexError, KeyError):
            return np.nan
    
    # District level
    if dist_col:
        for code, name in DISTRICT_MAP.items():
            sub = df_long[df_long[dist_col] == code]
            median_val = get_interpolated_median(sub, 'b11', 'w')
            prov_code = int(str(code)[0])
            parent = PROVINCE_MAP.get(prov_code, "Unknown")
            results.append({"Location": name, "Value": median_val, "Type": "District", "Parent": parent})
    
    # Province level
    if reg_col:
        for code, name in PROVINCE_MAP.items():
            sub = df_long[df_long[reg_col] == code]
            median_val = get_interpolated_median(sub, 'b11', 'w')
            results.append({"Location": name, "Value": median_val, "Type": "Province", "Parent": "Rwanda"})
    
    # National level
    nat_median = get_interpolated_median(df_long, 'b11', 'w')
    results.append({"Location": "Rwanda", "Value": nat_median, "Type": "National", "Parent": ""})
    
    return pd.DataFrame(results)

def calc_teenage_pregnancy(datasets, group_by=None):
    """3.4 Teenage pregnancy and motherhood (15-19)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v012'].between(15, 19)]
    df['val'] = ((df['v201'] > 0) | (df['v213'] == 1)).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_fertility_rate_proxy(datasets, group_by=None):
    """
    3.5 Mean Children Ever Born (Women 40-49) and Observed/Wanted TFR (Women 15-49)
    Returns two categories:
    - Mean Children Ever Born: Average for women age 40-49 (completed fertility)
    - Observed Total Fertility Rate: For women age 15-49 (using birth history)
    - Wanted Total Fertility Rate: For women age 15-49 (excluding unwanted births)
    """
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    
    results = []
    
    # 1. Mean Children Ever Born for women 40-49 (Completed Fertility)
    df_ceb = df[df['v012'].between(40, 49)].copy()
    df_ceb['val'] = df_ceb['v201']
    res_ceb = aggregate_by_location_for_means(df_ceb, 'val', d, group_by)
    res_ceb['Category'] = "Mean Children Ever Born (40-49)"
    results.append(res_ceb)
    
    # 2. Observed TFR and Wanted TFR for women 15-49 using birth history
    # Check if birth history columns exist
    bh_cols = [f'b3_{i:02d}' for i in range(1, 21)] + [f'b3_{i}' for i in range(1, 21)]
    existing_bh_cols = [c for c in bh_cols if c in df.columns]
    
    # Also check for birth order columns
    bo_cols = [f'bord_{i:02d}' for i in range(1, 21)] + [f'bord_{i}' for i in range(1, 21)]
    bo_cols_alt = ['bord']  # Some datasets use this
    existing_bo_cols = [c for c in bo_cols + bo_cols_alt if c in df.columns]
    
    if existing_bh_cols and 'v008' in df.columns:
        df_fert = df[df['v012'].between(15, 49)].copy()
        
        # Get ideal number of children (v613) if available
        has_ideal = 'v613' in df_fert.columns
        if has_ideal:
            df_fert['ideal_num'] = pd.to_numeric(df_fert['v613'], errors='coerce')
        else:
            df_fert['ideal_num'] = 99  # Default high value
        
        # Calculate births in last 3 years by age group
        df_fert['age_group'] = pd.cut(df_fert['v012'], bins=[14, 19, 24, 29, 34, 39, 44, 49], 
                                        labels=[15, 20, 25, 30, 35, 40, 45])
        
        # Count total and wanted births in last 3 years
        total_births_3yr = 0
        wanted_births_3yr = 0
        
        for col in existing_bh_cols:
            if col in df_fert.columns:
                birth_dates = pd.to_numeric(df_fert[col], errors='coerce')
                # Births in last 36 months
                in_last_3_years = (birth_dates >= (df_fert['v008'] - 35)) & (birth_dates <= df_fert['v008'])
                total_births_3yr += in_last_3_years.sum()
                
                # For wanted births: check if birth order <= ideal number
                # Use row index to match with ideal_num
                # birth_order would need b0_ column - we'll use a simpler proxy
                # If ideal_num is available, we assume births up to ideal are wanted
                if has_ideal:
                    # This is a rough approximation - in reality need birth order
                    # For now, assume 80% of births are wanted as a proxy
                    # A proper implementation would need birth order from birth history
                    pass
        
        # Calculate TFR
        num_women = len(df_fert)
        if num_women > 0 and total_births_3yr > 0:
            # ASFR = births per woman per year, then TFR = ASFR * 5 (for 7 age groups)
            asfr = (total_births_3yr / (num_women * 3)) * 5
            res_tfr = pd.DataFrame([{"Location": "Rwanda", "Value": round(asfr, 2), 
                                     "Type": "National", "Parent": "World", 
                                     "Category": "Observed TFR (15-49)"}])
            results.append(res_tfr)
            
            # Wanted TFR (approximate - based on ideal number)
            if has_ideal:
                # Count women who have fewer children than ideal
                df_fert['ceb'] = pd.to_numeric(df_fert['v201'], errors='coerce').fillna(0)
                # Estimate wanted fertility as proportion of women who reached ideal
                reached_ideal = (df_fert['ceb'] <= df_fert['ideal_num']).mean()
                wanted_tfr = asfr * reached_ideal
                res_wanted = pd.DataFrame([{"Location": "Rwanda", "Value": round(wanted_tfr, 2), 
                                           "Type": "National", "Parent": "World", 
                                           "Category": "Wanted TFR (15-49)"}])
                results.append(res_wanted)
    
    if results:
        return pd.concat(results, ignore_index=True)
    return pd.DataFrame()

# ==============================================================================
# CHAPTER 4: FAMILY PLANNING
# ==============================================================================
def calc_contraception(datasets, group_by=None):
    """4.1 Current use of contraception"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v502'] == 1] # Married
    
    results = []
    # Any Method
    df['val'] = (df['v313'] >= 1).astype(int)
    res_any = aggregate_by_location(df, 'val', d, group_by)
    res_any['Category'] = "Any Method"
    
    # Modern Method
    df['val'] = (df['v313'] == 3).astype(int)
    res_mod = aggregate_by_location(df, 'val', d, group_by)
    res_mod['Category'] = "Modern Method"
    
    return pd.concat([res_any, res_mod], ignore_index=True)

def calc_fp_demand(datasets, group_by=None):
    """4.2 Demand for family planning (Met + Unmet)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v502'] == 1] 
    df['val'] = (df['v626'].isin([1, 2, 3, 4])).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_fp_messages(datasets, group_by=None):
    """4.3 Exposure to family planning messages"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    results = []
    for lbl, col in {'Radio':'v384a', 'TV':'v384b', 'Paper':'v384c', 'Mobile':'v384d'}.items():
        if col in df.columns:
            df['val'] = (df[col] == 1).astype(int)
            res = aggregate_by_location(df, 'val', d, group_by)
            res['Category'] = lbl
            results.append(res)
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()

# ==============================================================================
# CHAPTER 5: MATERNAL HEALTH
# ==============================================================================
def calc_anc_care(datasets, group_by=None):
    """5.1 Antenatal care (Skilled Provider)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    b3 = get_dhs_col(df, 'b3')
    if b3: df = df[(df['v008'] - df[b3]) < 60]
    
    vars = [get_dhs_col(df, c) for c in ['m2a', 'm2b', 'm2c']]
    vars = [v for v in vars if v is not None]
    if not vars: return pd.DataFrame()
    
    df['val'] = df[vars].max(axis=1).apply(lambda x: 1 if x == 1 else 0)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_tetanus(datasets, group_by=None):
    """5.2 Mothers protected against neonatal tetanus"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    m1 = get_dhs_col(df, 'm1')
    if m1 in df.columns:
        df['val'] = (df[m1] >= 2).astype(int) # Simplified definition
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_delivery_place(datasets, group_by=None):
    """5.3 Place of delivery (Health Facility)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    m15 = get_dhs_col(df, 'm15')
    if m15:
        df['val'] = df[m15].between(20, 39).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_delivery_assist(datasets, group_by=None):
    """5.4 Assistance during delivery (Skilled)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    vars = [get_dhs_col(df, c) for c in ['m3a', 'm3b', 'm3c']]
    vars = [v for v in vars if v is not None]
    if vars:
        df['val'] = df[vars].max(axis=1).apply(lambda x: 1 if x == 1 else 0)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_pnc_checkup(datasets, group_by=None):
    """5.5 Postnatal checkups (Mother within 2 days)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    m62 = get_dhs_col(df, 'm62')
    if m62:
        # 100-104 hrs, 200-202 days
        df['val'] = df[m62].apply(lambda x: 1 if (100<=x<=104 or 200<=x<=202) else 0)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

# ==============================================================================
# CHAPTER 6: CHILD HEALTH
# ==============================================================================
def calc_child_health_indicators(datasets, group_by=None):
    """6.1-6.3 Prevalence of ARI, Fever, Diarrhea"""
    df = datasets['KR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['b19'] < 60]
    
    results = []
    # 6.1 ARI (h31b=1)
    if 'h31b' in df.columns:
        df['val'] = (df['h31b'] == 1).astype(int)
        res = aggregate_by_location(df, 'val', d, group_by)
        res['Category'] = "ARI"
        results.append(res)
    
    # 6.2 Fever (h22=1)
    if 'h22' in df.columns:
        df['val'] = (df['h22'] == 1).astype(int)
        res = aggregate_by_location(df, 'val', d, group_by)
        res['Category'] = "Fever"
        results.append(res)
        
    # 6.3 Diarrhea (h11=1)
    if 'h11' in df.columns:
        df['val'] = (df['h11'] == 1).astype(int)
        res = aggregate_by_location(df, 'val', d, group_by)
        res['Category'] = "Diarrhea"
        results.append(res)
        
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()

def calc_child_anemia(datasets, group_by=None):
    """6.4 Anemia among children (Hb < 11.0)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[df['hc1'].between(6, 59)]
    if 'hc56' in df.columns:
        df['val'] = (df['hc56'] < 110).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

# ==============================================================================
# CHAPTER 7: NUTRITION
# ==============================================================================
def calc_nutrition_children(datasets, group_by=None):
    """7.1 Nutritional status of children (Stunting, Wasting, Underweight)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[df['hc1'] < 60]
    
    results = []
    # Stunting
    df['val'] = (df['hc70'] < -200).astype(int)
    res1 = aggregate_by_location(df, 'val', d, group_by)
    res1['Category'] = "Stunting (Height-for-Age)"
    results.append(res1)
    
    # Wasting
    df['val'] = (df['hc72'] < -200).astype(int)
    res2 = aggregate_by_location(df, 'val', d, group_by)
    res2['Category'] = "Wasting (Weight-for-Height)"
    results.append(res2)
    
    # Underweight
    if 'hc71' in df.columns:
        df['val'] = (df['hc71'] < -200).astype(int)
        res3 = aggregate_by_location(df, 'val', d, group_by)
        res3['Category'] = "Underweight (Weight-for-Age)"
        results.append(res3)
        
    return pd.concat(results, ignore_index=True)

def calc_nutrition_women(datasets, group_by=None):
    """7.2 Nutritional status among women (BMI)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v213'] == 0] # Not pregnant
    df = df[df['v445'] < 6000] # Valid BMI
    
    def bmi_cat(x):
        if x < 1850: return "Thin"
        if 1850 <= x < 2500: return "Normal"
        return "Overweight"
        
    df['cols'] = df['v445'].apply(bmi_cat)
    return aggregate_distribution_by_location(df, 'cols', d, None, group_by)

def calc_anemia_women(datasets, group_by=None):
    """7.3 Prevalence of anemia among women"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df['val'] = df['v457'].isin([1, 2, 3]).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

# ==============================================================================
# CHAPTER 8: MALARIA
# ==============================================================================
def calc_itn_use_total(datasets, group_by=None):
    """8.1 Use of ITNs (Household Population)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df['val'] = (df['hml12'] == 1).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_itn_use_children(datasets, group_by=None):
    """8.2 Use of ITNs among children <5"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    df = df[df['hc1'] < 60]
    df['val'] = (df['hml12'] == 1).astype(int)
    return aggregate_by_location(df, 'val', d, group_by)

def calc_malaria_prevalence(datasets, group_by=None):
    """8.3 & 8.4 Prevalence of Malaria (Children & Women)"""
    df = datasets['PR'].copy(); df, d = prep_common_vars(df, 'hv005')
    if 'hml32' not in df.columns: return pd.DataFrame()
    
    results = []
    # Children 6-59m
    ch = df[df['hc1'].between(6, 59)].copy()
    ch = ch[ch['hml32'].isin([0, 1])]
    ch['val'] = (ch['hml32'] == 1).astype(int)
    res_ch = aggregate_by_location(ch, 'val', d, group_by)
    res_ch['Category'] = "Children 6-59m"
    results.append(res_ch)
    
    # Women 15-49
    wm = df[(df['hv104'] == 2) & (df['hv105'].between(15, 49))].copy()
    wm = wm[wm['hml32'].isin([0, 1])]
    wm['val'] = (wm['hml32'] == 1).astype(int)
    res_wm = aggregate_by_location(wm, 'val', d, group_by)
    res_wm['Category'] = "Women 15-49"
    results.append(res_wm)
    
    return pd.concat(results, ignore_index=True)

# ==============================================================================
# CHAPTER 9: HIV ATTITUDE AND KNOWLEDGE
# ==============================================================================
def calc_hiv_knowledge_prevent(datasets, group_by=None):
    """9.1 Complete knowledge of HIV prevention methods (Women)"""
    # Knows Condoms (v754cp) AND Knows One Partner (v754dp)
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    if 'v754cp' in df.columns and 'v754dp' in df.columns:
        df['val'] = ((df['v754cp'] == 1) & (df['v754dp'] == 1)).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_hiv_knowledge_comprehensive(datasets, group_by=None):
    """9.2 Comprehensive knowledge about HIV transmission"""
    # Prev methods + Rejects 2 common misconceptions (v754jp, v754wp)
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    req = ['v754cp', 'v754dp', 'v754jp', 'v754wp']
    if all(c in df.columns for c in req):
        df['val'] = ((df['v754cp']==1) & (df['v754dp']==1) & 
                     (df['v754jp']==0) & (df['v754wp']==0)).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_multiple_partners(datasets, group_by=None):
    """9.3 Multiple sexual partners (Men)"""
    if 'MR' not in datasets: return pd.DataFrame()
    df = datasets['MR'].copy(); df, d = prep_common_vars(df, 'mv005')
    if 'mv766b' in df.columns:
        df = df[df['mv766b'] < 99]
        df['val'] = (df['mv766b'] >= 2).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_paid_sex(datasets, group_by=None):
    """9.4 Payment for sex (Men, last 12m)"""
    if 'MR' not in datasets: return pd.DataFrame()
    df = datasets['MR'].copy(); df, d = prep_common_vars(df, 'mv005')
    if 'mv793' in df.columns:
        df['val'] = (df['mv793'] == 1).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_sti_prevalence(datasets, group_by=None):
    """9.5 Self-reported STI/Symptoms (Women)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    vars = [c for c in ['v763a', 'v763b', 'v763c'] if c in df.columns]
    if vars:
        df['val'] = df[vars].max(axis=1).apply(lambda x: 1 if x==1 else 0)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_circumcision(datasets, group_by=None):
    """9.6 Practice of Circumcision (Men)"""
    if 'MR' not in datasets: return pd.DataFrame()
    df = datasets['MR'].copy(); df, d = prep_common_vars(df, 'mv005')
    col = 'mg102' if 'mg102' in df.columns else 'mv483'
    if col in df.columns:
        df['val'] = (df[col] == 1).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

# ==============================================================================
# CHAPTER 10: WOMEN EMPOWERMENT
# ==============================================================================
def calc_women_earnings(datasets, group_by=None):
    """10.1 Control over women's cash earnings (Decides herself/Jointly)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    if 'v731' not in df.columns: return pd.DataFrame()
    df = df[df['v731'].isin([1, 2, 3])] # Worked
    # v739: Who decides (1=Wife, 2=Joint, 4=Husband)
    if 'v739' in df.columns:
        df['val'] = (df['v739'].isin([1, 2])).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_men_earnings_control(datasets, group_by=None):
    """10.2 Control over men's cash earnings (Wife participates)"""
    # Typically v743f: Decision on husband's earnings
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v502'] == 1]
    if 'v743f' in df.columns:
        # 1=Wife, 2=Joint
        df['val'] = (df['v743f'].isin([1, 2])).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_decision_making(datasets, group_by=None):
    """10.3 Women's participation in decision-making (3 key decisions)"""
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    df = df[df['v502'] == 1]
    if all(c in df.columns for c in ['v743a', 'v743b', 'v743d']):
        # Own health, Large purchases, Visits to family
        df['val'] = ((df['v743a'].isin([1,2])) & 
                     (df['v743b'].isin([1,2])) & 
                     (df['v743d'].isin([1,2]))).astype(int)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

def calc_wife_beating(datasets, group_by=None):
    """10.4 Attitude toward wife beating (Rejects all reasons)"""
    # PDF usually shows % who AGREE it is justified.
    df = datasets['IR'].copy(); df, d = prep_common_vars(df, 'v005')
    vars = [c for c in ['v744a','v744b','v744c','v744d','v744e'] if c in df.columns]
    if vars:
        # 1 = Justified. Max=1 means justified for at least one reason.
        df['val'] = df[vars].max(axis=1).apply(lambda x: 1 if x == 1 else 0)
        return aggregate_by_location(df, 'val', d, group_by)
    return pd.DataFrame()

# ==============================================================================
# INDICATOR REGISTRY
# ==============================================================================
INDICATORS = {
    "Chapter 1: Household": {
        "1.1 Electricity coverage": {"fn": calc_electricity, "req": ["HR"]},
        "1.2 Household durable goods": {"fn": calc_durable_goods, "req": ["HR"]},
        "1.3 Hand washing place": {"fn": calc_handwashing_place, "req": ["HR"]},
    },
    "Chapter 2: Respondent Characteristics": {
        "2.1 Education (Women)": {"fn": calc_education_women, "req": ["PR"]},
        "2.1 Education (Men)": {"fn": calc_education_men, "req": ["PR"]},
        "2.2 Birth Registration": {"fn": calc_birth_registration, "req": ["PR"]},
        "2.3 Orphanhood": {"fn": calc_orphanhood, "req": ["PR"]},
        "2.4 Health Insurance": {"fn": calc_health_insurance, "req": ["IR", "MR"]},
        "2.5 Media Exposure": {"fn": calc_media_exposure, "req": ["IR", "MR"]},
        "2.6 Marital Status (Women)": {"fn": calc_marital_status, "req": ["IR"]},
    },
    "Chapter 3: Fertility": {
        "3.1 Median Age at First Marriage": {"fn": calc_median_age_marriage, "req": ["IR"]},
        "3.2 Birth Interval": {"fn": calc_birth_interval, "req": ["IR"]},
        "3.3 Median Age at First Birth": {"fn": calc_median_age_birth, "req": ["IR"]},
        "3.4 Teenage Pregnancy": {"fn": calc_teenage_pregnancy, "req": ["IR"]},
        "3.5 Fertility (Mean Children Ever Born)": {"fn": calc_fertility_rate_proxy, "req": ["IR"]},
    },
    "Chapter 4: Family Planning": {
        "4.1 Current Contraception": {"fn": calc_contraception, "req": ["IR"]},
        "4.2 Demand for FP": {"fn": calc_fp_demand, "req": ["IR"]},
        "4.3 Exposure to Messages": {"fn": calc_fp_messages, "req": ["IR"]},
    },
    "Chapter 5: Maternal Health": {
        "5.1 Antenatal Care (Skilled)": {"fn": calc_anc_care, "req": ["IR"]},
        "5.2 Tetanus Protection": {"fn": calc_tetanus, "req": ["IR"]},
        "5.3 Place of Delivery": {"fn": calc_delivery_place, "req": ["IR"]},
        "5.4 Assistance at Delivery": {"fn": calc_delivery_assist, "req": ["IR"]},
        "5.5 Postnatal Checkups": {"fn": calc_pnc_checkup, "req": ["IR"]},
    },
    "Chapter 6: Child Health": {
        "6.1-6.3 Illness Prevalence (ARI/Fever/Diarrhea)": {"fn": calc_child_health_indicators, "req": ["KR"]},
        "6.4 Anemia (Children)": {"fn": calc_child_anemia, "req": ["PR"]},
    },
    "Chapter 7: Nutrition": {
        "7.1 Child Nutrition Status": {"fn": calc_nutrition_children, "req": ["PR"]},
        "7.2 Women's BMI": {"fn": calc_nutrition_women, "req": ["IR"]},
        "7.3 Women's Anemia": {"fn": calc_anemia_women, "req": ["IR"]},
    },
    "Chapter 8: Malaria": {
        "8.1 ITN Use (Total HH Pop)": {"fn": calc_itn_use_total, "req": ["PR"]},
        "8.2 ITN Use (Children)": {"fn": calc_itn_use_children, "req": ["PR"]},
        "8.3/8.4 Malaria Prevalence": {"fn": calc_malaria_prevalence, "req": ["PR"]},
    },
    "Chapter 9: HIV/STI": {
        "9.1 HIV Knowledge (Prevention)": {"fn": calc_hiv_knowledge_prevent, "req": ["IR"]},
        "9.2 HIV Knowledge (Comprehensive)": {"fn": calc_hiv_knowledge_comprehensive, "req": ["IR"]},
        "9.3 Multiple Partners (Men)": {"fn": calc_multiple_partners, "req": ["MR"]},
        "9.4 Paid Sex (Men)": {"fn": calc_paid_sex, "req": ["MR"]},
        "9.5 STI Prevalence (Women)": {"fn": calc_sti_prevalence, "req": ["IR"]},
        "9.6 Circumcision (Men)": {"fn": calc_circumcision, "req": ["MR"]},
    },
    "Chapter 10: Empowerment": {
        "10.1 Control Women's Earnings": {"fn": calc_women_earnings, "req": ["IR"]},
        "10.2 Control Men's Earnings": {"fn": calc_men_earnings_control, "req": ["IR"]},
        "10.3 Decision Making": {"fn": calc_decision_making, "req": ["IR"]},
        "10.4 Wife Beating Justified": {"fn": calc_wife_beating, "req": ["IR"]},
    }
}