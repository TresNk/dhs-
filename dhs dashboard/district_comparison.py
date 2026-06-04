"""
District Comparison Tool - Standalone module for comparing multiple districts
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

def _get_indicator_data(cfg, name, group_by=None):
    """Use preloaded data if available, else compute from raw DTA datasets."""
    import pandas as pd
    if st.session_state.get('data_mode') == 'preloaded':
        master_df = st.session_state.get('master_df')
        if master_df is not None:
            result = master_df[master_df['Indicator'] == name].copy()
            if 'Year' in result.columns and 'selected_year' in st.session_state:
                result = result[result['Year'] == st.session_state.selected_year].copy()
            return result if not result.empty else pd.DataFrame()
    if all(r in st.session_state.datasets for r in cfg['req']):
        return cfg['fn'](st.session_state.datasets, group_by=group_by)
    return pd.DataFrame()

def render_district_comparison():
    """Render side-by-side comparison of selected districts"""
    st.markdown("<h1>Compare Districts</h1>", unsafe_allow_html=True)
    
    if not st.session_state.datasets and st.session_state.data_mode != 'preloaded':
        st.info("Upload datasets in the sidebar to compare districts")
        return
    
    from dhs_core import DISTRICT_MAP, PROVINCE_MAP
    from dhs_indicator import INDICATORS
    
    st.markdown("### Select Locations and Indicators to Compare")
    
    # Build location options: National + Provinces + Districts
    location_options = (
        ["Rwanda"] +
        list(PROVINCE_MAP.values()) +
        list(DISTRICT_MAP.values())
    )

    # District/Province Selection
    col1, col2 = st.columns([2, 1])
    with col1:
        selected_districts = st.multiselect(
            "Locations to Compare (Districts, Provinces, or National)",
            location_options,
            default=location_options[:3] if len(location_options) >= 3 else location_options
        )
    
    with col2:
        comparison_mode = st.radio("View Mode", ["Side-by-Side", "Radar Chart"])
    
    if len(selected_districts) < 2:
        st.warning("Please select at least 2 locations to compare")
        return
    
    # Indicator Selection
    chapter = st.selectbox("Chapter", list(INDICATORS.keys()))
    selected_indicators = st.multiselect(
        "Select Indicators",
        list(INDICATORS[chapter].keys()),
        default=list(INDICATORS[chapter].keys())[:3]
    )
    
    if not selected_indicators:
        st.warning("Please select at least one indicator")
        return
    
    # Calculate data for selected indicators
    comparison_data = []
    for indicator_name in selected_indicators:
        cfg = INDICATORS[chapter][indicator_name]
        try:
            df = _get_indicator_data(cfg, indicator_name, group_by=None)
            if df.empty:
                continue
            
            for location in selected_districts:
                loc_row = df[df['Location'] == location]
                if not loc_row.empty:
                    # For multi-category indicators, average the values
                    value = loc_row['Value'].mean()
                    comparison_data.append({
                        'District': location,
                        'Indicator': indicator_name,
                        'Value': round(value, 1)
                    })
        except:
            pass
    
    if not comparison_data:
        st.error("No data available for the selected indicators and districts")
        return
    
    comp_df = pd.DataFrame(comparison_data)
    
    # Visualization
    if comparison_mode == "Side-by-Side":
        st.markdown("### Comparison Chart")
        fig = px.bar(
            comp_df,
            x='Indicator',
            y='Value',
            color='District',
            barmode='group',
            height=500,
            title=f"District Comparison - {chapter}"
        )
        fig.update_layout(
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)',
            font=dict(color="#1e293b")
        )
        st.plotly_chart(fig, width="stretch")
    
    else:  # Radar Chart
        st.markdown("### Radar Chart Comparison")
        fig = go.Figure()
        
        for district in selected_districts:
            district_data = comp_df[comp_df['District'] == district]
            fig.add_trace(go.Scatterpolar(
                r=district_data['Value'].values,
                theta=district_data['Indicator'].values,
                fill='toself',
                name=district
            ))
        
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100],
                    gridcolor='rgba(15,23,42,0.15)'
                ),
                bgcolor='rgba(0,0,0,0)'
            ),
            showlegend=True,
            height=600,
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)',
            font=dict(color="#1e293b")
        )
        st.plotly_chart(fig, width="stretch")
    
    # Data Table
    st.markdown("### Comparison Table")
    pivot_table = comp_df.pivot(index='Indicator', columns='District', values='Value')
    pivot_table['Difference'] = pivot_table.max(axis=1) - pivot_table.min(axis=1)
    pivot_table = pivot_table.round(1)
    
    st.dataframe(pivot_table, width="stretch")
    
    # Gap Analysis
    st.markdown("### Gap Analysis")
    for indicator in selected_indicators:
        ind_data = comp_df[comp_df['Indicator'] == indicator]
        if not ind_data.empty:
            max_dist = ind_data.loc[ind_data['Value'].idxmax(), 'District']
            min_dist = ind_data.loc[ind_data['Value'].idxmin(), 'District']
            gap = ind_data['Value'].max() - ind_data['Value'].min()
            
            if gap > 10:
                st.warning(f"**{indicator}**: {gap:.1f}% gap between {max_dist} ({ind_data['Value'].max():.1f}%) and {min_dist} ({ind_data['Value'].min():.1f}%)")
            else:
                st.success(f"**{indicator}**: Low variance ({gap:.1f}% gap)")
