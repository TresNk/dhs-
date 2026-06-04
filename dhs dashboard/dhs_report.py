"""
DHS Report Generation Module - Version 2
Generates PDF/HTML reports following the Rwanda DHS 2019-20 District Profile format.
With dynamic text generation based on actual data values.
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from io import BytesIO
import base64
import streamlit as st
import os
import json
from datetime import datetime
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Try to import WeasyPrint for PDF generation
try:
    from weasyprint import HTML
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False

# Import AI config UI for use in report generation
try:
    from dhs_ai_report import render_ai_config_ui
except ImportError:
    # Fallback if dhs_ai_report not available
    def render_ai_config_ui():
        import streamlit as st
        st.warning("AI features require dhs_ai_report module")

# Reports directory configuration
REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

# Helper functions for Option 3 Report Drafts and Notes Library
def load_draft():
    draft_file = REPORTS_DIR / "draft_report.json"
    if draft_file.exists() and draft_file.stat().st_size > 0:
        try:
            with open(draft_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading draft: {e}")
    return []

def save_draft(draft):
    draft_file = REPORTS_DIR / "draft_report.json"
    try:
        with open(draft_file, 'w', encoding='utf-8') as f:
            json.dump(draft, f, indent=4)
    except Exception as e:
        logger.error(f"Error saving draft: {e}")

# Helper functions for Saved Drafts Library
SAVED_DRAFTS_DIR = REPORTS_DIR / "saved_drafts"
SAVED_DRAFTS_DIR.mkdir(exist_ok=True)

def list_saved_drafts():
    """List all saved draft names from the saved drafts directory."""
    files = SAVED_DRAFTS_DIR.glob("*.json")
    return sorted([f.stem for f in files])

def save_draft_to_library(name, draft):
    """Save a draft to the saved drafts directory."""
    safe_name = "".join([c for c in name if c.isalnum() or c in (' ', '_', '-')]).rstrip()
    if not safe_name:
        safe_name = "untitled_draft"
    file_path = SAVED_DRAFTS_DIR / f"{safe_name}.json"
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(draft, f, indent=4)

def load_draft_from_library(name):
    """Load a draft from the saved drafts directory."""
    file_path = SAVED_DRAFTS_DIR / f"{name}.json"
    if file_path.exists():
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading saved draft: {e}")
    return []

def delete_draft_from_library(name):
    """Delete a saved draft from the library."""
    file_path = SAVED_DRAFTS_DIR / f"{name}.json"
    if file_path.exists():
        file_path.unlink()

def markdown_to_html(text):
    """Convert standard markdown text into clean HTML block and inline elements."""
    if not text:
        return ""
    import re
    
    # Process line by line for block elements (headings, lists)
    lines = text.split("\n")
    processed_lines = []
    in_ul = False
    in_ol = False
    
    for line in lines:
        stripped = line.strip()
        
        # Unordered list item
        if stripped.startswith("- ") or stripped.startswith("* "):
            if not in_ul:
                if in_ol:
                    processed_lines.append("</ol>")
                    in_ol = False
                processed_lines.append("<ul>")
                in_ul = True
            item_text = stripped[2:]
            processed_lines.append(f"<li>{item_text}</li>")
            continue
            
        # Ordered list item
        elif re.match(r'^\d+\.\s', stripped):
            if not in_ol:
                if in_ul:
                    processed_lines.append("</ul>")
                    in_ul = False
                processed_lines.append("<ol>")
                in_ol = True
            item_text = re.sub(r'^\d+\.\s', '', stripped)
            processed_lines.append(f"<li>{item_text}</li>")
            continue
            
        else:
            # Close lists if we are not in a list item anymore
            if in_ul:
                processed_lines.append("</ul>")
                in_ul = False
            if in_ol:
                processed_lines.append("</ol>")
                in_ol = False
                
        # Headings
        if stripped.startswith("### "):
            processed_lines.append(f"<h3>{stripped[4:]}</h3>")
        elif stripped.startswith("## "):
            processed_lines.append(f"<h2>{stripped[3:]}</h2>")
        elif stripped.startswith("# "):
            processed_lines.append(f"<h1>{stripped[2:]}</h1>")
        elif stripped:
            processed_lines.append(f"<p>{stripped}</p>")
        else:
            processed_lines.append("<br>")
            
    # Close any open list tags at the end
    if in_ul:
        processed_lines.append("</ul>")
    if in_ol:
        processed_lines.append("</ol>")
        
    html = "\n".join(processed_lines)
    
    # Inline formatting (Bold, Italic, Underline)
    # Bold: **bold** or __bold__
    html = re.sub(r'\*\*(.*?)\*\*|__(.*?)__', lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", html)
    # Italic: *italic* or _italic_
    html = re.sub(r'\*(.*?)\*|_(.*?)_', lambda m: f"<em>{m.group(1) or m.group(2)}</em>", html)
    
    return html

def rich_text_editor(key, default_value=""):
    """Render a native Streamlit text editor supporting Markdown and HTML formatting."""
    # Ensure default_value is a string and not None
    if default_value is None:
        default_value = ""
        
    # State synchronization to prevent streamlit stale widget values
    last_val_key = f"last_val_{key}"
    if last_val_key not in st.session_state or st.session_state[last_val_key] != default_value:
        st.session_state[key] = default_value
        st.session_state[last_val_key] = default_value
        
    # 1. Render toolbar buttons
    c_bold, c_italic, c_head, c_list, c_clear = st.columns([1, 1, 1.2, 1.4, 1.4])
    with c_bold:
        if st.button("𝗕 Bold", key=f"b_{key}", use_container_width=True, help="Insert bold text"):
            st.session_state[key] = st.session_state.get(key, "") + " **bold text** "
            st.rerun()
    with c_italic:
        if st.button("𝘐 Italic", key=f"i_{key}", use_container_width=True, help="Insert italic text"):
            st.session_state[key] = st.session_state.get(key, "") + " *italic text* "
            st.rerun()
    with c_head:
        if st.button("𝗛 Heading", key=f"h_{key}", use_container_width=True, help="Insert heading"):
            st.session_state[key] = st.session_state.get(key, "") + "\n## Heading\n"
            st.rerun()
    with c_list:
        if st.button("𝗟 Bullet List", key=f"l_{key}", use_container_width=True, help="Insert list item"):
            st.session_state[key] = st.session_state.get(key, "") + "\n- List item\n"
            st.rerun()
    with c_clear:
        if st.button("🗑️ Clear All", key=f"clear_{key}", use_container_width=True, help="Clear text content"):
            st.session_state[key] = ""
            st.rerun()

    # 2. Standard text area pulling from session state
    val = st.text_area(
        label="Edit Notes:",
        key=key,
        height=140,
        placeholder="Write interpretation here... use the formatting buttons above to edit."
    )
    
    # 3. Live rendered preview of the formatting
    current_text = st.session_state.get(key, "")
    if current_text.strip():
        html_preview = markdown_to_html(current_text)
        st.markdown('<div style="font-size: 11px; font-weight: bold; color: #64748b; text-transform: uppercase; margin-bottom: 4px;">Live Preview</div>', unsafe_allow_html=True)
        st.markdown(f'<div style="border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; background-color: #f8fafc; font-size: 14px; color: #1e293b; min-height: 50px;">{html_preview}</div>', unsafe_allow_html=True)
        st.write("") # spacing
        
    return val if val is not None else default_value

def load_notes_library():
    lib_file = REPORTS_DIR / "indicator_notes_library.json"
    if lib_file.exists() and lib_file.stat().st_size > 0:
        try:
            with open(lib_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading notes library: {e}")
    return {}

def save_notes_library(library):
    lib_file = REPORTS_DIR / "indicator_notes_library.json"
    try:
        with open(lib_file, 'w', encoding='utf-8') as f:
            json.dump(library, f, indent=4)
    except Exception as e:
        logger.error(f"Error saving notes library: {e}")

def add_to_notes_library(indicator_name, location, text):
    library = load_notes_library()
    if indicator_name not in library:
        library[indicator_name] = {}
    if location not in library[indicator_name]:
        library[indicator_name][location] = []
    
    # Check if this note text is already the latest note
    notes_list = library[indicator_name][location]
    if notes_list and notes_list[-1].get("text") == text:
        return # Skip saving duplicate
    
    # Add new note
    new_note = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "text": text
    }
    notes_list.append(new_note)
    
    # Keep only the latest 5 notes
    library[indicator_name][location] = notes_list[-5:]
    save_notes_library(library)

# ==============================================================================
# REPORT STRUCTURE WITH DETAILED EXPLANATIONS
# ==============================================================================
# Each indicator has detailed explanation templates that will be filled with actual data

REPORT_STRUCTURE = {
    "Chapter 1: Household": {
        "intro": "The Rwanda Demographic Health Survey (RDHS_2019-20) collected household information. This chapter presents some of the indicators that were selected, namely; access to electricity, possession of selected durable goods, availability of hand washing place to evaluate the socioeconomic and living conditions of the household in the districts.",
        "1.1 Electricity coverage": {
            "title": "Electricity coverage",
            "description": "Access to electricity is a key indicator of socioeconomic development.",
            "format": "percentage",
            "has_trends": True
        },
        "1.2 Household durable goods": {
            "title": "Household durable goods",
            "description": "The possession of durable goods indicates the economic status of households.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Mobile Phone", "Radio", "Television", "Computer"]
        },
        "1.3 Hand washing place": {
            "title": "Hand washing place observed",
            "description": "Washing hands with water and soap before eating, while preparing food, and after leaving the toilet is a simple, inexpensive, and good practice that protects against many diseases.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Fixed place", "Mobile place", "Total"]
        }
    },
    "Chapter 2: Respondent Characteristics": {
        "intro": "This chapter presents data on the demographic and socioeconomic characteristics of the survey respondents.",
        "2.1 Education (Women)": {
            "title": "Education attainment",
            "description": "Education is a key determinant of health outcomes and socioeconomic status.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["No education", "Primary", "Secondary", "Higher"]
        },
        "2.1 Education (Men)": {
            "title": "Education attainment",
            "description": "Education is a key determinant of health outcomes and socioeconomic status.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["No education", "Primary", "Secondary", "Higher"]
        },
        "2.2 Birth Registration": {
            "title": "Birth registration of children under age 5",
            "description": "Registering a child's birth with civil authorities establishes the child's legal family ties and his or her right to a name and nationality prior to the age of majority.",
            "format": "percentage",
            "has_trends": True
        },
        "2.3 Orphanhood": {
            "title": "Children's orphanhood",
            "description": "Because the family is the primary safety net for children, any strategy aimed at protecting children must place a high priority on strengthening the family's capacity to care for children.",
            "format": "percentage",
            "has_trends": True
        },
        "2.4 Health Insurance": {
            "title": "Health insurance among adult women and men",
            "description": "Information on health insurance coverage was collected during the survey.",
            "format": "percentage",
            "has_trends": True
        },
        "2.5 Media Exposure": {
            "title": "Exposure to mass media",
            "description": "Data on the exposure of women and men to mass media are especially important to the development of education programs and the dissemination of all types of information, particularly information about health and family planning.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Radio", "TV", "Newspaper"]
        },
        "2.6 Marital Status (Women)": {
            "title": "Current marital status",
            "description": "The term married refers to men and women bound together legally, while living together refers to couples cohabiting in informal unions.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Never in union", "Married", "Living with partner", "Widowed", "Divorced", "Separated"]
        }
    },
    "Chapter 3: Fertility": {
        "intro": "This chapter analyzes the fertility data gathered in the RDHS 2019-20, presenting data on median age at first marriage, age at first birth and birth intervals, and concludes with an analysis of teenage fertility.",
        "3.1 Median Age at First Marriage": {
            "title": "Median age at first marriage",
            "description": "The median age at first union is an important indicator of fertility behavior.",
            "format": "years",
            "has_trends": True,
            "categories": ["Women", "Men"]
        },
        "3.2 Birth Interval": {
            "title": "Median birth interval",
            "description": "Median number of months between consecutive births.",
            "format": "months",
            "has_trends": True
        },
        "3.3 Median Age at First Birth": {
            "title": "Median age at first birth",
            "description": "Median age at first birth is an important indicator of reproductive health.",
            "format": "years",
            "has_trends": True
        },
        "3.4 Teenage Pregnancy": {
            "title": "Teenage pregnancy and motherhood",
            "description": "Teenage pregnancy is a major concern due to its health and social implications.",
            "format": "percentage",
            "has_trends": True
        },
        "3.5 Fertility (Mean Children Ever Born)": {
            "title": "Fertility (Mean Children Ever Born)",
            "description": "Mean number of children ever born to women age 40-49 (completed fertility).",
            "format": "number",
            "has_trends": True
        }
    },
    "Chapter 4: Family Planning": {
        "intro": "This chapter presents data on family planning knowledge, use, and demand.",
        "4.1 Current Contraception": {
            "title": "Current use of contraception",
            "description": "Contraceptive use is a key indicator of family planning program success.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Any Method", "Modern Method"]
        },
        "4.2 Demand for FP": {
            "title": "Demand for family planning",
            "description": "Total demand for family planning includes both met and unmet need.",
            "format": "percentage",
            "has_trends": True
        },
        "4.3 Exposure to Messages": {
            "title": "Exposure to family planning messages",
            "description": "Exposure to family planning messages through various media channels.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Radio", "TV", "Paper", "Mobile"]
        }
    },
    "Chapter 5: Maternal Health": {
        "intro": "This chapter presents data on maternal health care services including antenatal care, delivery care, and postnatal care.",
        "5.1 Antenatal Care (Skilled)": {
            "title": "Antenatal care (Skilled provider)",
            "description": "Antenatal care from a skilled provider is essential for maternal health.",
            "format": "percentage",
            "has_trends": True
        },
        "5.2 Tetanus Protection": {
            "title": "Protected against neonatal tetanus",
            "description": "Tetanus protection is important for maternal and newborn health.",
            "format": "percentage",
            "has_trends": True
        },
        "5.3 Place of Delivery": {
            "title": "Place of delivery",
            "description": "Delivery in a health facility is crucial for safe motherhood.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Health facility", "At home"]
        },
        "5.4 Assistance at Delivery": {
            "title": "Assistance at delivery",
            "description": "Assistance from a skilled health provider during delivery reduces maternal and neonatal mortality.",
            "format": "percentage",
            "has_trends": True
        },
        "5.5 Postnatal Checkups": {
            "title": "Postnatal checkups",
            "description": "Postnatal checkups within the first two days after delivery are critical for detecting complications.",
            "format": "percentage",
            "has_trends": True
        }
    },
    "Chapter 6: Child Health": {
        "intro": "This chapter presents data on child health indicators including illness prevalence and anemia.",
        "6.1-6.3 Illness Prevalence (ARI/Fever/Diarrhea)": {
            "title": "Illness prevalence",
            "description": "Illness prevalence data helps identify health intervention needs.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Fever", "Diarrhea", "ARI"]
        },
        "6.4 Anemia (Children)": {
            "title": "Anemia (Children)",
            "description": "Anemia is a major public health concern among children.",
            "format": "percentage",
            "has_trends": True
        }
    },
    "Chapter 7: Nutrition": {
        "intro": "This chapter presents data on nutrition status of children and women.",
        "7.1 Child Nutrition Status": {
            "title": "Child nutrition status",
            "description": "Child nutrition status is measured through stunting, wasting, and underweight.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Stunted", "Wasted", "Underweight"]
        },
        "7.2 Women's BMI": {
            "title": "Women's BMI",
            "description": "BMI is an indicator of nutritional status among women.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Underweight", "Normal", "Overweight", "Obese"]
        },
        "7.3 Women's Anemia": {
            "title": "Women's Anemia",
            "description": "Anemia among women of reproductive age is a significant health concern.",
            "format": "percentage",
            "has_trends": True
        }
    },
    "Chapter 8: Malaria": {
        "intro": "This chapter presents data on malaria prevention and prevalence.",
        "8.1 ITN Use (Total HH Pop)": {
            "title": "Use of ITNs (Total HH Population)",
            "description": "Insecticide-treated net (ITN) use is a key malaria prevention measure.",
            "format": "percentage",
            "has_trends": True
        },
        "8.2 ITN Use (Children)": {
            "title": "Use of ITNs (Children under 5)",
            "description": "Children under five are particularly vulnerable to malaria.",
            "format": "percentage",
            "has_trends": True
        },
        "8.3/8.4 Malaria Prevalence": {
            "title": "Prevalence of Malaria",
            "description": "Malaria prevalence data helps guide malaria control programs.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Children", "Women"]
        }
    },
    "Chapter 9: HIV/STI": {
        "intro": "This chapter presents data on HIV knowledge, attitudes, and behavior.",
        "9.1 HIV Knowledge (Prevention)": {
            "title": "Complete knowledge of HIV prevention methods",
            "description": "Knowledge of HIV prevention methods is essential for behavior change.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Women", "Men"]
        },
        "9.2 HIV Knowledge (Comprehensive)": {
            "title": "Comprehensive knowledge about HIV",
            "description": "Comprehensive knowledge includes knowing ways of preventing HIV transmission.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Women", "Men"]
        },
        "9.3 Multiple Partners (Men)": {
            "title": "Multiple sexual partners",
            "description": "Multiple sexual partners increase the risk of HIV transmission.",
            "format": "percentage",
            "has_trends": True
        },
        "9.4 Paid Sex (Men)": {
            "title": "Payment of sex",
            "description": "Payment for sex is associated with higher HIV risk.",
            "format": "percentage",
            "has_trends": True
        },
        "9.5 STI Prevalence (Women)": {
            "title": "Self-reported prevalence of STIs",
            "description": "STI prevalence is an indicator of sexual health.",
            "format": "percentage",
            "has_trends": True
        },
        "9.6 Circumcision (Men)": {
            "title": "Practice of Circumcision",
            "description": "Male circumcision is an HIV prevention strategy.",
            "format": "percentage",
            "has_trends": True
        }
    },
    "Chapter 10: Empowerment": {
        "intro": "This chapter presents data on women's empowerment and decision-making.",
        "10.1 Control Women's Earnings": {
            "title": "Control over women's cash earnings",
            "description": "Women's control over their earnings is an indicator of economic empowerment.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Wife alone", "Wife and husband", "Husband alone", "Someone else"]
        },
        "10.2 Control Men's Earnings": {
            "title": "Control over men's cash earnings",
            "description": "Decision-making about husband's earnings reflects women's participation in household decisions.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Wife alone", "Wife and husband", "Husband alone"]
        },
        "10.3 Decision Making": {
            "title": "Women's participation in decision-making",
            "description": "Women's participation in household decision-making is an empowerment indicator.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Own health", "Large purchases", "Family visits"]
        },
        "10.4 Wife Beating Justified": {
            "title": "Attitude toward wife beating",
            "description": "Attitudes toward wife beating reflect gender-based violence norms.",
            "format": "percentage",
            "has_trends": True,
            "categories": ["Women", "Men"]
        }
    }
}

# Report metadata structure
REPORT_METADATA = {
    "title": "",
    "location": "",
    "chapters": [],
    "generated_at": "",
    "format": "",
    "file_path": ""
}

def get_indicator_data_direct(cfg, indicator_name, datasets):
    """Get indicator data from datasets or preloaded master data."""
    from dhs_indicator import INDICATORS
    import streamlit as st
    
    try:
        if st.session_state.get('data_mode') == 'preloaded':
            master_df = st.session_state.get('master_df')
            if master_df is not None:
                result = master_df[master_df['Indicator'] == indicator_name].copy()
                if 'Year' in result.columns and 'selected_year' in st.session_state:
                    result = result[result['Year'] == st.session_state.selected_year].copy()
                return result if not result.empty else pd.DataFrame()
    except Exception:
        # Fallback if not running inside Streamlit context
        pass
    
    if all(r in datasets for r in cfg.get('req', [])):
        try:
            return cfg['fn'](datasets, group_by=None)
        except Exception as e:
            print(f"Error calculating {indicator_name}: {e}")
            return pd.DataFrame()
    
    return pd.DataFrame()

def generate_explanatory_text(df, indicator_name, struct, selected_location, use_ai=False):
    """Generate dynamic explanatory text based on actual data values."""
    
    # Try AI first if enabled
    if use_ai:
        try:
            from dhs_ai_report import generate_ai_explanation, check_ollama_available
            # Check if Ollama is available
            if check_ollama_available():
                ai_text, error = generate_ai_explanation(df, indicator_name, struct, selected_location)
                if ai_text:
                    return ai_text
                elif error:
                    print(f"AI error for {indicator_name}: {error}")
            else:
                print(f"Ollama not available for {indicator_name}")
            # If AI fails, fall through to template-based
        except Exception as e:
            print(f"AI generation failed: {e}")
    
    # Template-based generation (original code)
    if df.empty:
        return "Data not available for this indicator."
    
    text_parts = []
    fmt = struct.get("format", "percentage")
    
    # Get values for key locations
    location_values = {}
    
    if selected_location and selected_location != "All Rwanda":
        # Get values for the selected location
        loc_df = df[df['Location'] == selected_location]
        if not loc_df.empty:
            if 'Category' in df.columns:
                for cat in df['Category'].unique():
                    cat_val = loc_df[loc_df['Category'] == cat]['Value'].mean()
                    location_values[selected_location] = location_values.get(selected_location, {})
                    location_values[selected_location][cat] = cat_val
            else:
                location_values[selected_location] = loc_df['Value'].mean()
    
    # Get Rwanda national value
    rwanda_val = None
    if 'Rwanda' in df['Location'].values:
        rwanda_val = df[df['Location'] == 'Rwanda']['Value'].mean()
    
    # Generate text based on format type
    if fmt == "percentage":
        if rwanda_val is not None and selected_location:
            loc_val = location_values.get(selected_location)
            if loc_val is not None:
                if isinstance(loc_val, dict):
                    # For categories, just mention the main value
                    text_parts.append(f"Figure shows the {struct['title']} in {selected_location} compared to the national level.")
                else:
                    text_parts.append(f"Figure shows that {loc_val:.0f} percent in {selected_location} of households have access to this indicator compared to {rwanda_val:.0f} percent at the national level.")
        
        # Add specific district values if available
        if not df.empty:
            dist_df = df[df['Type'] == 'District'].copy()
            if not dist_df.empty and 'Category' not in df.columns:
                # Sort by value descending
                dist_df = dist_df.sort_values('Value', ascending=False)
                if len(dist_df) >= 1:
                    top_dist = dist_df.iloc[0]
                    text_parts.append(f"The highest percentage is in {top_dist['Location']} with {top_dist['Value']:.0f} percent.")
                if len(dist_df) >= 2:
                    low_dist = dist_df.iloc[-1]
                    text_parts.append(f"The lowest percentage is in {low_dist['Location']} with {low_dist['Value']:.0f} percent.")
    
    elif fmt == "years":
        if rwanda_val is not None and selected_location:
            loc_val = location_values.get(selected_location)
            if loc_val is not None:
                text_parts.append(f"Figure shows the median age at {struct['title'].lower().replace('median age at ', '')} in {selected_location} is {loc_val:.1f} years compared to {rwanda_val:.1f} years at the national level.")
    
    else:
        if rwanda_val is not None and selected_location:
            loc_val = location_values.get(selected_location)
            if loc_val is not None:
                text_parts.append(f"Figure shows that {selected_location} has a value of {loc_val:.1f} compared to the national average of {rwanda_val:.1f}.")
    
    # Add trend information note
    if struct.get("has_trends"):
        text_parts.append("Trends: Comparison with previous RDHS surveys shows the direction of change over time.")
    
    return " ".join(text_parts) if text_parts else f"Data for {struct['title']} is presented in the figure below."


def create_report_chart(df, indicator_name, struct, selected_location):
    """Create a Plotly chart for the report matching the dashboard's look."""
    import plotly.express as px
    import pandas as pd
    
    if df.empty:
        return None
        
    # Check if selected_location is a province
    from dhs_core import PROVINCE_MAP
    is_province = selected_location and selected_location in PROVINCE_MAP.values()
    
    rwanda_row = df[df['Location'] == "Rwanda"]
    
    # Filter Data based on Scope
    if not selected_location or selected_location == "All Rwanda":
        plot_df = df[df['Type'] == 'Province'].copy()
    else:
        if is_province:
            plot_df = df[df['Parent'] == selected_location].copy()
        else:
            # Selected location is a district, show ONLY that district directly
            plot_df = df[df['Location'] == selected_location].copy()
                
    # Always add National Average for context
    plot_df = pd.concat([plot_df, rwanda_row], ignore_index=True)
    
    # Determine unit suffix
    fmt = struct.get("format", "percentage")
    unit_suffix = ""
    if fmt == "percentage":
        unit_suffix = " (in percentage)"
    elif fmt == "years":
        unit_suffix = " (in years)"
    elif fmt == "months":
        unit_suffix = " (in months)"

    # Visualization using px.bar
    try:
        if 'Category' in plot_df.columns and plot_df['Category'].nunique() > 1:
            fig = px.bar(plot_df, x='Location', y='Value', color='Category',
                        barmode='group',
                        color_discrete_sequence=['#0284c7', '#0d9488', '#f59e0b', '#7c3aed', '#db2777'],
                        title=f"{indicator_name}{unit_suffix} by {selected_location or 'All Rwanda'}", height=450)
            show_legend = True
        else:
            # Highlight Rwanda in Slate Grey, selected location in Teal, and others in Sky Blue
            color_map = {}
            for loc in plot_df['Location'].unique():
                if loc == 'Rwanda':
                    color_map[loc] = '#475569'  # Premium Slate Grey
                elif loc == selected_location:
                    color_map[loc] = '#0d9488'  # Premium Teal
                else:
                    color_map[loc] = '#0284c7'  # Sky Blue
            
            fig = px.bar(plot_df, x='Location', y='Value', color='Location',
                        color_discrete_map=color_map,
                        title=f"{indicator_name}{unit_suffix} by {selected_location or 'All Rwanda'}", text_auto='.1f', height=400)
            show_legend = False

        fig.update_layout(
            plot_bgcolor='white',  # Print-friendly white background
            paper_bgcolor='white',
            font=dict(color="#1e293b", family="Arial"),
            xaxis_title=None,
            showlegend=show_legend
        )
        return fig
    except Exception as e:
        print(f"Error creating chart: {e}")
        return None


def format_value(val, format_type):
    """Format value based on the indicator format type."""
    if pd.isna(val):
        return "N/A"
    
    if format_type == "percentage":
        return f"{val:.1f}%"
    elif format_type == "years":
        return f"{val:.1f} years"
    elif format_type == "months":
        return f"{val:.1f} months"
    elif format_type == "number":
        return f"{val:.2f}"
    else:
        return f"{val:.1f}"


def generate_data_table_html(df, struct, selected_location=None):
    """Generate HTML table for indicator data tailored to the selected location."""
    if df.empty:
        return "<p>No data available</p>"
        
    from dhs_core import PROVINCE_MAP
    is_province = selected_location and selected_location in PROVINCE_MAP.values()
    
    # Filter Data based on Selected Location
    if is_province:
        show_df = df[(df['Parent'] == selected_location) | (df['Location'] == 'Rwanda')].copy()
    elif selected_location and selected_location != "All Rwanda":
        show_df = df[(df['Location'] == selected_location) | (df['Location'] == 'Rwanda')].copy()
    else:
        # For All Rwanda / National, show provinces plus Rwanda national average
        show_df = df[(df['Type'] == 'Province') | (df['Location'] == 'Rwanda')].copy()
    
    fmt = struct.get("format", "percentage")
    import pandas as pd
    
    # Pivot logic
    if 'Category' in show_df.columns and show_df['Category'].nunique() > 1:
        pivot_df = show_df.pivot(index='Location', columns='Category', values='Value').reset_index()
        
        # Sort alphabetically, put Rwanda at the bottom
        non_rwanda = pivot_df[pivot_df['Location'] != 'Rwanda'].sort_values('Location')
        rwanda_avg = pivot_df[pivot_df['Location'] == 'Rwanda']
        pivot_df = pd.concat([non_rwanda, rwanda_avg], ignore_index=True)
        
        categories = [c for c in pivot_df.columns if c != 'Location']
        
        html = '<table style="width:100%; border-collapse:collapse; margin-top:10px; font-size:12px;">'
        html += '<tr style="background-color:#f0f0f0;">'
        html += '<th style="padding:6px; border:1px solid #ddd; text-align:left;">Location</th>'
        for cat in categories:
            html += f'<th style="padding:6px; border:1px solid #ddd; text-align:right;">{cat}</th>'
        html += '</tr>'
        
        for _, row in pivot_df.iterrows():
            is_rw = row["Location"] == "Rwanda"
            bg_style = ' style="background-color:#f8fafc; font-weight:bold;"' if is_rw else ''
            html += f'<tr{bg_style}>'
            html += f'<td style="padding:6px; border:1px solid #ddd;">{row["Location"]}</td>'
            for cat in categories:
                html += f'<td style="padding:6px; border:1px solid #ddd; text-align:right;">{format_value(row[cat], fmt)}</td>'
            html += '</tr>'
        html += '</table>'
    else:
        # Sort alphabetically, put Rwanda at the bottom
        non_rwanda = show_df[show_df['Location'] != 'Rwanda'].sort_values('Location')
        rwanda_avg = show_df[show_df['Location'] == 'Rwanda']
        show_df = pd.concat([non_rwanda, rwanda_avg], ignore_index=True)
        
        # Determine value header based on unit
        val_header = "Value"
        if fmt == "percentage":
            val_header = "Value (%)"
        elif fmt == "years":
            val_header = "Value (years)"
        elif fmt == "months":
            val_header = "Value (months)"
            
        html = '<table style="width:100%; border-collapse:collapse; margin-top:10px; font-size:12px;">'
        html += '<tr style="background-color:#f0f0f0;">'
        html += '<th style="padding:6px; border:1px solid #ddd; text-align:left;">Location</th>'
        html += f'<th style="padding:6px; border:1px solid #ddd; text-align:right;">{val_header}</th>'
        html += '</tr>'
        
        for _, row in show_df.iterrows():
            is_rw = row["Location"] == "Rwanda"
            bg_style = ' style="background-color:#f8fafc; font-weight:bold;"' if is_rw else ''
            html += f'<tr{bg_style}>'
            html += f'<td style="padding:6px; border:1px solid #ddd;">{row["Location"]}</td>'
            html += f'<td style="padding:6px; border:1px solid #ddd; text-align:right;">{format_value(row["Value"], fmt)}</td>'
            html += '</tr>'
        html += '</table>'
        
    ind_title = struct.get("title", "Indicator values")
    unit_suffix = ""
    if fmt == "percentage":
        unit_suffix = " (in percentage)"
    elif fmt == "years":
        unit_suffix = " (in years)"
    elif fmt == "months":
        unit_suffix = " (in months)"
    
    table_title = f'<div style="font-size:12px; font-weight:bold; margin-top:15px; margin-bottom:4px; color:#1e293b;">Table: {ind_title}{unit_suffix}</div>\n'
    return table_title + html


def generate_chapter_html(chapter_name, indicators, datasets, selected_location=None, use_ai=False):
    """Generate HTML content for a chapter."""
    from dhs_indicator import INDICATORS
    
    html_parts = []
    
    # Chapter intro
    if "intro" in REPORT_STRUCTURE.get(chapter_name, {}):
        html_parts.append(f'<p>{REPORT_STRUCTURE[chapter_name]["intro"]}</p>')
    
    # Process each indicator
    for ind_name, ind_info in indicators.items():
        # ind_info could be the struct directly or a string reference
        if isinstance(ind_info, dict):
            struct = ind_info
        elif ind_name not in REPORT_STRUCTURE.get(chapter_name, {}):
            continue
        else:
            struct = REPORT_STRUCTURE[chapter_name].get(ind_name, {})
        
        # Skip if no valid struct
        if not struct or not isinstance(struct, dict):
            continue
        
        # Section heading
        title = struct.get("title", ind_name)
        html_parts.append(f'<h3 style="color:#333; margin-top:25px;">{ind_name}. {title}</h3>')
        
        # Description paragraph
        desc = struct.get("description", "")
        if desc:
            html_parts.append(f'<p>{desc}</p>')
        
        # Try to get and display data
        try:
            if chapter_name in INDICATORS and ind_name in INDICATORS[chapter_name]:
                cfg = INDICATORS[chapter_name][ind_name]
                df = get_indicator_data_direct(cfg, ind_name, datasets)
                
                if not df.empty:
                    # Generate dynamic explanatory text
                    explanation = generate_explanatory_text(df, ind_name, struct, selected_location, use_ai=use_ai)
                    html_parts.append(f'<p>{explanation}</p>')
                    
                    # Try to use cached chart first (much faster!)
                    chart_img = None
                    try:
                        from dhs_cache import load_chart
                        cached_chart = load_chart(ind_name)
                        if cached_chart:
                            chart_img = cached_chart
                    except Exception:
                        pass
                    
                    # If no cache, generate chart
                    if not chart_img:
                        fig = create_report_chart(df, ind_name, struct, selected_location)
                        if fig:
                            try:
                                # Try with default engine first (orca/kaleido)
                                try:
                                    img_bytes = fig.to_image(format="png", width=800, height=400)
                                except Exception:
                                    # Fallback: write to temp file and read back
                                    import tempfile
                                    import os
                                    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                                        tmp_path = tmp.name
                                    try:
                                        fig.write_image(tmp_path, format="png", width=800, height=400)
                                        with open(tmp_path, 'rb') as f:
                                            img_bytes = f.read()
                                    finally:
                                        if os.path.exists(tmp_path):
                                            os.remove(tmp_path)
                                chart_img = base64.b64encode(img_bytes).decode()
                            except Exception as e:
                                print(f"Chart error: {e}")
                    
                    # Add chart to report
                    if chart_img:
                        html_parts.append(f'<p style="font-weight:bold;">Figure: {struct["title"]}</p>')
                        html_parts.append(f'<img src="data:image/png;base64,{chart_img}" style="width:100%;max-width:800px; margin:10px 0;">')
                        html_parts.append(f'<p style="font-size:11px; color:#666;">Source: RDHS, 2019-20</p>')
                    
                    # Add data table
                    html_parts.append(generate_data_table_html(df, struct, selected_location))
                else:
                    html_parts.append('<p style="color:#666;">Data not available for this indicator.</p>')
        except Exception as e:
            print(f"Error processing {ind_name}: {e}")
            continue
    
    return '\n'.join(html_parts)


def generate_full_report_html(datasets, selected_location=None, chapters_to_include=None, use_ai=False):
    """Generate full report HTML content."""
    
    # Use filtered chapters if provided
    if chapters_to_include is None:
        chapters_to_include = list(REPORT_STRUCTURE.keys())
    
    structure = {k: v for k, v in REPORT_STRUCTURE.items() if k in chapters_to_include}
    
    # Report title
    if selected_location and selected_location != "All Rwanda":
        report_title = f"Rwanda Demographic and Health Survey 2019-20 - District Profile: {selected_location}"
    else:
        report_title = "Rwanda Demographic and Health Survey 2019-20 - National Report"
    
    html = f'''
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>{report_title}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                line-height: 1.6;
                color: #333;
                max-width: 900px;
                margin: 0 auto;
                padding: 20px;
                font-size: 14px;
            }}
            h1 {{
                color: #1a1a1a;
                border-bottom: 3px solid #0066cc;
                padding-bottom: 10px;
                text-align: center;
                font-size: 24px;
            }}
            h2 {{
                color: #0066cc;
                margin-top: 35px;
                border-bottom: 1px solid #ddd;
                padding-bottom: 5px;
                font-size: 20px;
            }}
            h3 {{
                color: #333;
                margin-top: 25px;
                font-size: 16px;
            }}
            p {{
                margin: 10px 0;
                text-align: justify;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
                font-size: 12px;
            }}
            th, td {{
                padding: 6px;
                border: 1px solid #ddd;
                text-align: left;
            }}
            th {{
                background-color: #f5f5f5;
            }}
            img {{
                display: block;
                margin: 10px 0;
            }}
            .source {{
                font-size: 10px;
                color: #666;
                margin-top: 3px;
            }}
            .page-break {{
                page-break-after: always;
            }}
            .header-info {{
                text-align: center;
                margin-bottom: 30px;
            }}
        </style>
    </head>
    <body>
        <h1>{report_title}</h1>
        <div class="header-info">
            <p><strong>National Institute of Statistics of Rwanda</strong></p>
            <p><strong>Ministry of Health</strong></p>
            <p><strong>The DHS Program - ICF</strong></p>
            <p>February, 2022</p>
        </div>
        
        <hr>
        
        <h2>Introduction</h2>
        <p>The National Institute of Statistics of Rwanda in collaboration with the worldwide Demographic and Health Surveys Program implemented the 2019-20 Rwanda Demographic and Health Survey (RDHS) to collect data for monitoring progress on health programs and policies in Rwanda.</p>
        <p>The key indicators and the main report have been produced and published at national level. This document is elaborated to disseminate RDHS 2019-20 results at {selected_location if selected_location else "national"} level. As for the main report, the chart book gives information on demographic and health indicators such as family planning, maternal and child health, nutrition status, and malaria prevalence.</p>
        <p>This document will help in the design and implementation of District Development Strategy (DDS).</p>
    '''
    
    # Generate chapters
    for chapter_name, indicators in structure.items():
        html += f'<div class="page-break"></div>\n'
        html += f'<h2>{chapter_name}</h2>\n'
        html += generate_chapter_html(chapter_name, indicators, datasets, selected_location, use_ai=use_ai)
    
    # Close HTML
    html += '''
        <hr>
        <p style="font-size:11px; color:#666;">
            <strong>Recommended citation:</strong><br>
            National Institute of Statistics of Rwanda (NISR), Rwanda Demographic and Health Survey 2019-20, 
            ''' + (f'District Profile, {selected_location}, ' if selected_location else 'National Report, ') + '''February 2022.<br>
            ISBN: 978-99977-43-09-1
        </p>
    </body>
    </html>
    '''
    
    return html


@st.cache_data
def convert_plotly_json_to_png(fig_json, width=800, height=400):
    import plotly.io as pio
    import os
    import tempfile
    
    fig = pio.from_json(fig_json)
    try:
        return fig.to_image(format="png", width=width, height=height)
    except Exception:
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp_path = tmp.name
        try:
            fig.write_image(tmp_path, format="png", width=width, height=height)
            with open(tmp_path, 'rb') as f_img:
                img_bytes = f_img.read()
            return img_bytes
        except Exception:
            return None
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

def generate_custom_draft_report_html(draft):
    """Generate HTML content for a custom report based on draft entries."""
    from dhs_indicator import INDICATORS
    from app import get_indicator_data
    
    report_title = "Rwanda Demographic and Health Survey - Custom Report"
    
    html = f'''
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>{report_title}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                line-height: 1.6;
                color: #333;
                max-width: 900px;
                margin: 0 auto;
                padding: 20px;
                font-size: 14px;
            }}
            h1 {{
                color: #1a1a1a;
                border-bottom: 3px solid #0066cc;
                padding-bottom: 10px;
                text-align: center;
                font-size: 24px;
            }}
            h2 {{
                color: #0066cc;
                margin-top: 35px;
                border-bottom: 2px solid #ddd;
                padding-bottom: 5px;
                font-size: 20px;
            }}
            h3 {{
                color: #2b6cb0;
                margin-top: 25px;
                border-bottom: 1px solid #e2e8f0;
                padding-bottom: 3px;
                font-size: 16px;
            }}
            p {{
                margin: 10px 0;
                text-align: justify;
            }}
            .user-notes {{
                background-color: #f8fafc;
                border-left: 4px solid #0284c7;
                padding: 12px 16px;
                margin: 15px 0;
                font-style: italic;
                color: #0f172a;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
                font-size: 12px;
            }}
            th, td {{
                padding: 6px;
                border: 1px solid #ddd;
                text-align: left;
            }}
            th {{
                background-color: #f5f5f5;
            }}
            img {{
                display: block;
                margin: 10px auto;
                max-width: 100%;
            }}
            .source {{
                font-size: 10px;
                color: #666;
                margin-top: 3px;
            }}
            .page-break {{
                page-break-after: always;
            }}
            .header-info {{
                text-align: center;
                margin-bottom: 30px;
            }}
            .chapter-block {{
                margin-top: 30px;
                padding: 10px 0;
            }}
            .indicator-block {{
                margin-bottom: 40px;
                page-break-inside: avoid;
            }}
        </style>
    </head>
    <body>
        <h1>{report_title}</h1>
        <div class="header-info">
            <p><strong>National Institute of Statistics of Rwanda</strong></p>
            <p><strong>Ministry of Health</strong></p>
            <p>Custom Report Compiled: {datetime.now().strftime("%B %d, %Y")}</p>
        </div>
        
        <hr>
    '''
    
    # 1. Executive Summary (if present)
    exec_summary_item = next((item for item in draft if item.get("type") == "executive_summary"), None)
    if exec_summary_item:
        html += f'<div class="chapter-block"><h2>Executive Summary</h2>\n'
        html += f'<h3>Key Findings</h3>\n'
        findings_html = markdown_to_html(exec_summary_item.get("key_findings", ""))
        html += f'<div class="user-notes">{findings_html}</div>\n'
        
        html += f'<h3>Recommendations</h3>\n'
        recs_html = markdown_to_html(exec_summary_item.get("recommendations", ""))
        html += f'<div class="user-notes">{recs_html}</div>\n'
        html += f'</div><div class="page-break"></div>\n'
        
    # 2. Render chapters, indicator blocks, and custom sections sequentially
    last_chapter = None
    
    for item_idx, item in enumerate(draft):
        if item.get("type") == "executive_summary":
            continue
            
        if item.get("type") == "custom_section":
            title = item.get("title", "Custom Section")
            content = item.get("content", "")
            
            # Reset last_chapter so that the next indicator block prints its chapter title
            last_chapter = None
            
            html += f'<div class="chapter-block"><h2>{title}</h2>\n'
            if content:
                content_html = markdown_to_html(content)
                html += f'<div class="user-notes">{content_html}</div>\n'
            html += f'</div>\n'
            
            # Put page breaks between sections
            if item_idx < len(draft) - 1:
                html += f'<div class="page-break"></div>\n'
                
        elif item.get("type") == "indicator":
            ind_name = item.get("indicator_name")
            chapter_name = item.get("chapter_name", "Other Indicators")
            location = item.get("location")
            year = item.get("year", 2020)
            notes = item.get("interpretation", "")
            
            # Print Chapter header if it changes
            if chapter_name != last_chapter:
                # If we were in another chapter before, close that chapter-block div first
                if last_chapter is not None:
                    html += f'</div>\n'
                    # Insert a page break before the new chapter header if desired, but we already have per-item page breaks
                last_chapter = chapter_name
                html += f'<div class="chapter-block"><h2>{chapter_name}</h2>\n'
                
            struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
            html += f'<div class="indicator-block">'
            html += f'<h3>{ind_name} ({location} - {year})</h3>\n'
            
            if notes:
                notes_html = markdown_to_html(notes)
                html += f'<div class="user-notes">{notes_html}</div>\n'
                
            try:
                cfg = INDICATORS.get(chapter_name, {}).get(ind_name)
                if cfg:
                    old_year = st.session_state.get('selected_year')
                    st.session_state.selected_year = year
                    
                    df = get_indicator_data(cfg, ind_name)
                    
                    if old_year is not None:
                        st.session_state.selected_year = old_year
                        
                    if not df.empty:
                        struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
                        fig = create_report_chart(df, ind_name, struct, location)
                        
                        chart_img = None
                        if fig:
                            try:
                                fig_json = fig.to_json()
                                img_bytes = convert_plotly_json_to_png(fig_json, width=800, height=400)
                                if img_bytes:
                                    chart_img = base64.b64encode(img_bytes).decode()
                            except Exception as chart_err:
                                print(f"Error compiling chart for {ind_name}: {chart_err}")
                        
                        if chart_img:
                            html += f'<img src="data:image/png;base64,{chart_img}" style="width:100%;max-width:800px; margin:10px 0;">\n'
                            html += f'<p style="font-size:11px; color:#666; text-align:center;">Figure: {ind_name} ({location} - {year})</p>\n'
                        
                        html += generate_data_table_html(df, struct, location)
                    else:
                        html += '<p style="color:#666;">Data not available for this indicator/year.</p>\n'
            except Exception as e:
                html += f'<p style="color:red;">Error loading data for this indicator: {e}</p>\n'
                
            html += f'</div>\n'
            
            # Put page breaks between indicators / sections
            if item_idx < len(draft) - 1:
                html += f'<div class="page-break"></div>\n'
                
    # Close any open chapter-block divs at the end of the loop
    if last_chapter is not None:
        html += f'</div>\n'
            
    html += '''
        <hr>
        <p style="font-size:11px; color:#666; text-align:center;">
            National Institute of Statistics of Rwanda (NISR)<br>
            Custom Report Builder Module
        </p>
    </body>
    </html>
    '''
    return html


def save_report_metadata(metadata):
    """Save report metadata to a JSON file."""
    metadata_file = REPORTS_DIR / "report_metadata.json"
    if metadata_file.exists():
        with open(metadata_file, 'r') as f:
            existing_data = json.load(f)
    else:
        existing_data = []
    
    existing_data.append(metadata)
    
    with open(metadata_file, 'w') as f:
        json.dump(existing_data, f, indent=2)


def list_reports():
    """List all generated reports with metadata."""
    metadata_file = REPORTS_DIR / "report_metadata.json"
    if not metadata_file.exists():
        return []
    
    with open(metadata_file, 'r') as f:
        reports = json.load(f)
    
    return reports


def get_report_by_id(report_id):
    """Get a specific report by ID."""
    reports = list_reports()
    for report in reports:
        if report.get("id") == report_id:
            return report
    return None


def delete_report(report_id):
    """Delete a report by ID."""
    reports = list_reports()
    report_to_delete = None
    
    for report in reports:
        if report.get("id") == report_id:
            report_to_delete = report
            break
    
    if report_to_delete:
        # Remove from metadata
        reports.remove(report_to_delete)
        with open(REPORTS_DIR / "report_metadata.json", 'w') as f:
            json.dump(reports, f, indent=2)
        
        # Delete the actual file
        report_file = REPORTS_DIR / report_to_delete.get("file_path")
        if report_file.exists():
            report_file.unlink()
        return True
    
    return False


def render_report_viewer():
    """Render the report viewer UI."""
    st.markdown("## 📂 Report Library")
    st.markdown("View and manage previously generated reports.")
    st.markdown("---")
    
    reports = list_reports()
    
    if not reports:
        st.info("No reports found. Generate a report first using the Report Generation page.")
        return
    
    # Show reports in a table
    st.markdown("### Generated Reports")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Reports", len(reports))
    with col2:
        st.metric("PDF Reports", len([r for r in reports if r.get("format") == "PDF"]))
    with col3:
        st.metric("HTML Reports", len([r for r in reports if r.get("format") == "HTML"]))
    with col4:
        st.metric("District Reports", len([r for r in reports if r.get("location") and r.get("location") != "All Rwanda"]))
    
    # Report table
    st.dataframe(pd.DataFrame(reports)[["id", "title", "location", "generated_at", "format"]])
    
    # Report preview
    report_id = st.selectbox("Select Report to Preview:", [r.get("id") for r in reports])
    selected_report = get_report_by_id(report_id)
    
    if selected_report:
        st.markdown(f"### 📄 {selected_report.get('title')}")
        st.markdown(f"**Location:** {selected_report.get('location') or 'National'}")
        st.markdown(f"**Generated:** {selected_report.get('generated_at')}")
        st.markdown(f"**Format:** {selected_report.get('format')}")
        
        # Show preview
        report_file = REPORTS_DIR / selected_report.get("file_path")
        if report_file.exists():
            if selected_report.get("format") == "HTML":
                with open(report_file, 'r') as f:
                    html_content = f.read()
                st.components.v1.html(html_content, height=600, scrolling=True)
            else:
                # PDF preview using base64
                import base64
                with open(report_file, 'rb') as f:
                    pdf_bytes = f.read()
                    b64 = base64.b64encode(pdf_bytes).decode()
                    
                # Show download button first
                st.download_button(
                    label="📥 Download PDF",
                    data=pdf_bytes,
                    file_name=selected_report.get("file_path"),
                    mime="application/pdf"
                )
                
                # PDF preview using iframe/embed
                st.markdown("### 📄 PDF Preview")
                st.markdown(f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="600" type="application/pdf"></iframe>', unsafe_allow_html=True)
                
                # Alternative: show PDF in container using base64 link
                st.markdown("""
                <a href="data:application/pdf;base64,{b64}" download="report.pdf" style="
                    display: inline-block;
                    padding: 10px 20px;
                    background-color: #4CAF50;
                    color: white;
                    text-decoration: none;
                    border-radius: 5px;
                    ">Open in New Tab</a>
                """.format(b64=b64), unsafe_allow_html=True)
        
        # Actions
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("Download"):
                if selected_report.get("format") == "HTML":
                    with open(report_file, 'r') as f:
                        html_bytes = f.read().encode('utf-8')
                    st.download_button(
                        "📥 Download HTML",
                        html_bytes,
                        selected_report.get("title").replace(" ", "_") + ".html",
                        "text/html"
                    )
                else:
                    st.download_button(
                        "📥 Download PDF",
                        report_file.read_bytes(),
                        selected_report.get("title").replace(" ", "_") + ".pdf",
                        "application/pdf"
                    )
        with col2:
            if st.button("Delete"):
                if delete_report(report_id):
                    st.success("Report deleted successfully!")
                    st.rerun()
                else:
                    st.error("Error deleting report")
        with col3:
            if st.button("Generate New Version"):
                st.session_state.report_generation_params = {
                    "location": selected_report.get("location"),
                    "chapters": selected_report.get("chapters"),
                    "format": selected_report.get("format")
                }
                st.success("Parameters loaded. Go to Report Generation page to create new version.")
                st.rerun()


def render_report_generation_ui():
    """Render the report generation UI in Streamlit."""
    import streamlit as st
    from datetime import datetime
    from dhs_core import DISTRICT_MAP, PROVINCE_MAP
    from dhs_report import REPORT_STRUCTURE
    from dhs_indicator import INDICATORS
    
    st.markdown("## 📄 Custom Report Workspace")
    st.markdown("Create a hybrid report: interpretation is created by you, graphs and tables are generated by the dashboard.")
    st.markdown("---")
    
    # Initialize report draft in session state if not done
    if 'report_draft' not in st.session_state:
        st.session_state.report_draft = load_draft()
        
    # Global Report Target Scope Configuration (Top of Workspace)
    st.markdown("### ⚙️ Global Report Scope")
    st.markdown("Select the target region and profile for the entire report. All draft content, graphs, and preview will automatically tailor to this scope.")
    
    c_p1, c_p2 = st.columns(2)
    with c_p1:
        report_type = st.radio("Report Type:", ["National Report", "Province Profile", "District Profile"], horizontal=True, key="draft_report_type")
    with c_p2:
        selected_location = "All Rwanda"
        if report_type == "District Profile":
            district_names = ["All Rwanda"] + sorted(DISTRICT_MAP.values())
            selected_location = st.selectbox("Select District:", district_names, key="draft_district_select")
        elif report_type == "Province Profile":
            province_names = ["All Rwanda"] + sorted(PROVINCE_MAP.values())
            selected_location = st.selectbox("Select Province:", province_names, key="draft_province_select")
            
    # Automatically synchronize draft items' location and year with global selections
    updated = False
    current_year = st.session_state.get('selected_year', 2020)
    for item in st.session_state.report_draft:
        if item.get("type") == "indicator":
            if item.get("location") != selected_location or item.get("year") != current_year:
                item["location"] = selected_location
                item["year"] = current_year
                updated = True
    if updated:
        save_draft(st.session_state.report_draft)
        
    st.markdown("---")
        
    # Divide the workspace into tabs: Editor, Preview, Export, and Legacy Report Library
    tab_edit, tab_prev, tab_export, tab_history = st.tabs([
        "✏️ Edit Report Draft",
        "👁️ Live Preview",
        "📥 Compile & Export",
        "📚 Report History & Cache"
    ])
    
    with tab_edit:
        st.markdown("### ⚙️ Initialize Draft Workspace")
        st.markdown(f"Auto-populate your report draft with indicators for: **{selected_location}** ({current_year}).")
        
        all_chapters = list(REPORT_STRUCTURE.keys())
        selected_chapters = st.multiselect(
            "Select Chapters to Include:",
            all_chapters,
            default=all_chapters,
            key="draft_chapters_multiselect"
        )
        
        col_load1, col_load2 = st.columns(2)
        with col_load1:
            if st.button("🔄 Initialize Draft from Selection", type="primary", use_container_width=True):
                new_draft = []
                existing_exec = next((item for item in st.session_state.report_draft if item.get("type") == "executive_summary"), None)
                if existing_exec:
                    new_draft.append(existing_exec)
                else:
                    new_draft.append({
                        "type": "executive_summary",
                        "key_findings": "Key Findings:\n- \n- \n- ",
                        "recommendations": "Recommendations:\n- \n- \n- "
                    })
                
                from dhs_report import load_notes_library
                notes_lib = load_notes_library()
                
                added_count = 0
                for chap in selected_chapters:
                    if chap in INDICATORS:
                        for ind_name in INDICATORS[chap].keys():
                            prev_notes = notes_lib.get(ind_name, {}).get(selected_location, [])
                            notes_val = ""
                            if prev_notes:
                                notes_val = prev_notes[-1]["text"]
                                
                            new_draft.append({
                                "type": "indicator",
                                "indicator_name": ind_name,
                                "chapter_name": chap,
                                "year": current_year,
                                "location": selected_location,
                                "interpretation": notes_val
                            })
                            added_count += 1
                
                st.session_state.report_draft = new_draft
                save_draft(new_draft)
                st.success(f"Initialized draft with {added_count} indicators for {selected_location}!")
                st.rerun()
                
        with col_load2:
            if st.button("🧹 Clear Workspace Draft", use_container_width=True):
                st.session_state.report_draft = []
                save_draft([])
                st.success("Draft cleared!")
                st.rerun()
                
        st.markdown("---")
        
        # Saved Drafts Library Panel
        st.markdown("### 📁 Saved Drafts Library")
        st.markdown("Save your current workspace draft under a name to work on it later, or load/delete a previously saved draft.")
        
        from dhs_report import list_saved_drafts, save_draft_to_library, load_draft_from_library, delete_draft_from_library
        saved_names = list_saved_drafts()
        
        col_lib1, col_lib2 = st.columns(2)
        with col_lib1:
            # Save Current Draft
            new_save_name = st.text_input("Save Current Workspace Draft As:", value="", placeholder="e.g. Kigali Health Draft", key="new_save_name_input")
            if st.button("💾 Save Current Draft to Library", use_container_width=True):
                if new_save_name.strip():
                    save_draft_to_library(new_save_name.strip(), st.session_state.report_draft)
                    st.success(f"Saved draft '{new_save_name.strip()}' successfully!")
                    st.rerun()
                else:
                    st.warning("Please enter a name for the draft.")
                    
        with col_lib2:
            # Load / Delete Drafts
            if saved_names:
                selected_saved = st.selectbox("Select Saved Draft:", saved_names, key="selected_saved_draft")
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    if st.button("📂 Load Selected Draft", use_container_width=True):
                        loaded = load_draft_from_library(selected_saved)
                        st.session_state.report_draft = loaded
                        save_draft(loaded)
                        st.success(f"Loaded draft '{selected_saved}'!")
                        st.rerun()
                with col_btn2:
                    if st.button("❌ Delete Selected Draft", use_container_width=True):
                        delete_draft_from_library(selected_saved)
                        st.success(f"Deleted draft '{selected_saved}'!")
                        st.rerun()
            else:
                st.info("No saved drafts in library yet.")
                
        st.markdown("---")
        st.markdown("### Report Outline & Chapters")
        
        has_exec_summary = any(item.get("type") == "executive_summary" for item in st.session_state.report_draft)
        
        # Add Executive Summary or Custom Text Section Panel
        col_add_s1, col_add_s2 = st.columns(2)
        with col_add_s1:
            if not has_exec_summary:
                if st.button("➕ Add Executive Summary Section", use_container_width=True):
                    new_item = {
                        "type": "executive_summary",
                        "key_findings": "Key Findings:\n- \n- \n- ",
                        "recommendations": "Recommendations:\n- \n- \n- "
                    }
                    st.session_state.report_draft.insert(0, new_item)
                    save_draft(st.session_state.report_draft)
                    st.rerun()
            else:
                st.info("ℹ️ Executive Summary added.")
                
        with col_add_s2:
            with st.popover("➕ Add Custom Text Section", use_container_width=True):
                custom_title = st.text_input("Section Title:", placeholder="e.g. Chapter 4: Qualitative Observations")
                custom_content = st.text_area("Narrative Content (Markdown supported):", placeholder="Write your qualitative findings or summary here...")
                if st.button("Add Section to Report", type="primary", use_container_width=True):
                    if custom_title.strip():
                        new_custom = {
                            "type": "custom_section",
                            "title": custom_title.strip(),
                            "content": custom_content
                        }
                        st.session_state.report_draft.append(new_custom)
                        save_draft(st.session_state.report_draft)
                        st.success(f"Added custom section '{custom_title.strip()}'!")
                        st.rerun()
                    else:
                        st.warning("Please enter a section title.")
        
        # Render the draft list
        if not st.session_state.report_draft:
            st.info("Your report draft is currently empty. Initialize it above or go to the Dashboard page, select an indicator, write your interpretation, and click 'Add to Draft Report'!")
        else:
            draft = st.session_state.report_draft.copy()
            for i, item in enumerate(draft):
                if item.get("type") == "executive_summary":
                    with st.container():
                        st.markdown("#### 📄 Executive Summary")
                        
                        col_text, col_act = st.columns([6, 1])
                        with col_text:
                            findings = st.text_area(
                                "Key Findings:",
                                value=item.get("key_findings", ""),
                                key=f"edit_exec_findings_{i}",
                                height=150
                            )
                            recs = st.text_area(
                                "Recommendations:",
                                value=item.get("recommendations", ""),
                                key=f"edit_exec_recs_{i}",
                                height=150
                            )
                            
                            if findings != item.get("key_findings") or recs != item.get("recommendations"):
                                st.session_state.report_draft[i]["key_findings"] = findings
                                st.session_state.report_draft[i]["recommendations"] = recs
                                save_draft(st.session_state.report_draft)
                                
                        with col_act:
                            st.write("")
                            st.write("")
                            if st.button("❌ Remove", key=f"del_exec_{i}"):
                                st.session_state.report_draft.pop(i)
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                    st.divider()
                    
                elif item.get("type") == "custom_section":
                    title = item.get("title", "Custom Section")
                    content = item.get("content", "")
                    
                    with st.container():
                        st.markdown(f"### ✍️ {title} (Custom Narrative)")
                        
                        new_title = st.text_input(
                            "Section/Chapter Title:",
                            value=title,
                            key=f"edit_custom_title_{i}"
                        )
                        
                        from dhs_report import rich_text_editor
                        new_content = rich_text_editor(
                            key=f"edit_custom_content_{i}",
                            default_value=content
                        )
                        
                        if new_title != title or new_content != content:
                            st.session_state.report_draft[i]["title"] = new_title
                            st.session_state.report_draft[i]["content"] = new_content
                            save_draft(st.session_state.report_draft)
                            
                        # Controls
                        st.markdown("---")
                        col_up, col_down, col_del = st.columns(3)
                        with col_up:
                            can_move_up = False
                            if i > 0:
                                if i > 1 or st.session_state.report_draft[0].get("type") != "executive_summary":
                                    can_move_up = True
                            if st.button("▲ Move Section Up", key=f"move_up_{i}", disabled=not can_move_up, use_container_width=True):
                                st.session_state.report_draft[i], st.session_state.report_draft[i-1] = st.session_state.report_draft[i-1], st.session_state.report_draft[i]
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                        with col_down:
                            can_move_down = i < len(st.session_state.report_draft) - 1
                            if st.button("▼ Move Section Down", key=f"move_down_{i}", disabled=not can_move_down, use_container_width=True):
                                st.session_state.report_draft[i], st.session_state.report_draft[i+1] = st.session_state.report_draft[i+1], st.session_state.report_draft[i]
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                        with col_del:
                            if st.button("❌ Remove Section", key=f"del_custom_{i}", use_container_width=True):
                                st.session_state.report_draft.pop(i)
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                    st.divider()
                    
                elif item.get("type") == "indicator":
                    ind_name = item.get("indicator_name")
                    chapter_name = item.get("chapter_name")
                    location = item.get("location")
                    year = item.get("year", 2020)
                    
                    with st.container():
                        # Determine unit suffix
                        struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
                        fmt = struct.get("format", "percentage")
                        unit_suffix = "percentage" if fmt == "percentage" else fmt
                        
                        st.markdown(f"### 📊 {ind_name}")
                        st.caption(f"Location: **{location}** • Year: **{year}** • Unit: **{unit_suffix.capitalize()}** • Chapter: **{chapter_name}**")
                        
                        # Fetch indicator config & data
                        from dhs_indicator import INDICATORS
                        from app import get_indicator_data
                        
                        cfg = INDICATORS.get(chapter_name, {}).get(ind_name)
                        df = pd.DataFrame()
                        if cfg:
                            old_year = st.session_state.get('selected_year')
                            st.session_state.selected_year = year
                            df = get_indicator_data(cfg, ind_name)
                            if old_year is not None:
                                st.session_state.selected_year = old_year
                            else:
                                st.session_state.selected_year = 2020
                        
                        # 1. Notes Input and Library Loader
                        from dhs_report import load_notes_library, add_to_notes_library
                        notes_lib = load_notes_library()
                        prev_notes = notes_lib.get(ind_name, {}).get(location, [])
                        
                        loaded_text = ""
                        if prev_notes:
                            st.markdown(f"**Previous Library Notes Found for {location}:**")
                            for idx, note in enumerate(prev_notes[::-1]):
                                col_note, col_action = st.columns([5, 1])
                                with col_note:
                                    st.caption(f"Version {len(prev_notes) - idx} ({note['date']}): {note['text'][:100]}...")
                                with col_action:
                                    if st.button("Load", key=f"load_draft_note_{ind_name}_{i}_{idx}"):
                                        loaded_text = note['text']
                                        
                        notes_value = loaded_text if loaded_text else item.get("interpretation", "")
                        st.markdown("**Your Interpretation Notes (Rich Text formatting enabled):**")
                        from dhs_report import rich_text_editor
                        new_notes = rich_text_editor(
                            key=f"edit_draft_notes_{i}",
                            default_value=notes_value
                        )
                        
                        if new_notes != item.get("interpretation"):
                            st.session_state.report_draft[i]["interpretation"] = new_notes
                            save_draft(st.session_state.report_draft)
                            
                        col_save_lib1, col_save_lib2 = st.columns(2)
                        with col_save_lib1:
                            if st.button("💾 Save current note to Library", key=f"save_lib_notes_{ind_name}_{i}", use_container_width=True):
                                if new_notes.strip():
                                    add_to_notes_library(ind_name, location, new_notes)
                                    st.success("Saved to Library!")
                                    st.rerun()
                                else:
                                    st.warning("Note is empty.")
                        
                        # 2. Graph directly inside card
                        if not df.empty:
                            st.markdown("**Visualization:**")
                            struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
                            fig = create_report_chart(df, ind_name, struct, location)
                            if fig:
                                st.plotly_chart(fig, use_container_width=True, key=f"draft_chart_{i}")
                            else:
                                st.caption("No visualization chart available for this indicator/location.")
                                
                            # 3. Table directly inside card
                            st.markdown("**Data Table:**")
                            from dhs_core import PROVINCE_MAP
                            is_province = location and location in PROVINCE_MAP.values()
                            if is_province:
                                table_df = df[(df['Parent'] == location) | (df['Location'] == 'Rwanda')].copy()
                            elif location and location != "All Rwanda":
                                table_df = df[(df['Location'] == location) | (df['Location'] == 'Rwanda')].copy()
                            else:
                                table_df = df.copy()
                                
                            # Pivot & sort logic for clean UI presentation
                            if 'Category' in table_df.columns and table_df['Category'].nunique() > 1:
                                table_df = table_df.pivot(index='Location', columns='Category', values='Value').reset_index()
                                
                                # Sort alphabetically, put Rwanda at the bottom
                                non_rwanda = table_df[table_df['Location'] != 'Rwanda'].sort_values('Location')
                                rwanda_avg = table_df[table_df['Location'] == 'Rwanda']
                                table_df = pd.concat([non_rwanda, rwanda_avg], ignore_index=True)
                            else:
                                # Keep only Location and Value, sort and put Rwanda at the bottom
                                if 'Location' in table_df.columns and 'Value' in table_df.columns:
                                    table_df = table_df[['Location', 'Value']].copy()
                                non_rwanda = table_df[table_df['Location'] != 'Rwanda'].sort_values('Location')
                                rwanda_avg = table_df[table_df['Location'] == 'Rwanda']
                                table_df = pd.concat([non_rwanda, rwanda_avg], ignore_index=True)
                                
                            st.dataframe(table_df, hide_index=True, use_container_width=True)
                        else:
                            st.info("No data available to display chart or table.")
                            
                        # Controls
                        st.markdown("---")
                        col_up, col_down, col_del = st.columns(3)
                        with col_up:
                            can_move_up = False
                            if i > 0:
                                if i > 1 or st.session_state.report_draft[0].get("type") != "executive_summary":
                                    can_move_up = True
                            if st.button("▲ Move Section Up", key=f"move_up_{i}", disabled=not can_move_up, use_container_width=True):
                                st.session_state.report_draft[i], st.session_state.report_draft[i-1] = st.session_state.report_draft[i-1], st.session_state.report_draft[i]
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                        with col_down:
                            can_move_down = i < len(st.session_state.report_draft) - 1
                            if st.button("▼ Move Section Down", key=f"move_down_{i}", disabled=not can_move_down, use_container_width=True):
                                st.session_state.report_draft[i], st.session_state.report_draft[i+1] = st.session_state.report_draft[i+1], st.session_state.report_draft[i]
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                        with col_del:
                            if st.button("❌ Remove Section", key=f"del_ind_{i}", use_container_width=True):
                                st.session_state.report_draft.pop(i)
                                save_draft(st.session_state.report_draft)
                                st.rerun()
                                
                    st.divider()
                
    with tab_prev:
        if not st.session_state.report_draft:
            st.info("Add sections to your draft report in the Editor tab to see a preview.")
        else:
            st.markdown("### Report Preview")
            with st.spinner("Compiling live preview..."):
                try:
                    html_content = generate_custom_draft_report_html(st.session_state.report_draft)
                    st.components.v1.html(html_content, height=650, scrolling=True)
                except Exception as e:
                    st.error(f"Error rendering preview: {e}")
                    
    with tab_export:
        if not st.session_state.report_draft:
            st.info("Add sections to your draft report in the Editor tab to export.")
        else:
            st.markdown("### Compile and Download Report")
            export_format = st.radio("Choose Output Format:", ["HTML Document", "PDF Document"], horizontal=True, key="custom_export_format")
            
            if st.button("🚀 Compile and Export Report", type="primary", use_container_width=True):
                with st.spinner("Compiling document..."):
                    try:
                        html_content = generate_custom_draft_report_html(st.session_state.report_draft)
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        
                        if "HTML" in export_format:
                            filename = f"RDHS_Custom_Report_{timestamp}.html"
                            report_path = REPORTS_DIR / filename
                            
                            with open(report_path, 'w', encoding='utf-8') as f:
                                f.write(html_content)
                                
                            metadata = {
                                "id": f"custom_{timestamp}",
                                "title": "Rwanda Demographic and Health Survey - Custom Report",
                                "location": "Custom Selection",
                                "chapters": list(set(item.get("chapter_name", "") for item in st.session_state.report_draft if item.get("chapter_name"))),
                                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                "format": "HTML",
                                "file_path": filename
                            }
                            save_report_metadata(metadata)
                            
                            st.download_button(
                                "📥 Download Compiled HTML Report",
                                html_content.encode('utf-8'),
                                filename,
                                "text/html"
                            )
                            st.success("✅ Custom HTML Report Compiled Successfully!")
                        else:
                            if not WEASYPRINT_AVAILABLE:
                                st.error("PDF generation requires WeasyPrint. Please install it first or download as HTML.")
                            else:
                                filename = f"RDHS_Custom_Report_{timestamp}.pdf"
                                report_path = REPORTS_DIR / filename
                                
                                pdf_bytes = HTML(string=html_content).write_pdf()
                                with open(report_path, 'wb') as f:
                                    f.write(pdf_bytes)
                                    
                                metadata = {
                                    "id": f"custom_{timestamp}",
                                    "title": "Rwanda Demographic and Health Survey - Custom Report",
                                    "location": "Custom Selection",
                                    "chapters": list(set(item.get("chapter_name", "") for item in st.session_state.report_draft if item.get("chapter_name"))),
                                    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                    "format": "PDF",
                                    "file_path": filename
                                }
                                save_report_metadata(metadata)
                                
                                st.download_button(
                                    "📥 Download Compiled PDF Report",
                                    pdf_bytes,
                                    filename,
                                    "application/pdf"
                                )
                                st.success("✅ Custom PDF Report Compiled Successfully!")
                    except Exception as e:
                        st.error(f"Compilation error: {e}")
                        import traceback
                        st.code(traceback.format_exc())

    with tab_history:
        st.subheader("📚 Report History / Library")
        render_report_viewer()
        
        st.divider()
        st.subheader("📦 Indicator Cache Management")
        try:
            from dhs_cache import get_cache_stats
            stats = get_cache_stats()
            st.success(f"✅ Cached: {stats['total_indicators']} indicators (Data: {stats['data_files']}, Charts: {stats['chart_files']})")
            
            c_col1, c_col2 = st.columns(2)
            with c_col1:
                if st.button("🔄 Pre-cache All Indicators", key="btn_pre_cache_hist"):
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    try:
                        from dhs_indicator import INDICATORS
                        total = sum(len(indicators) for indicators in INDICATORS.values())
                        
                        cached = []
                        errors = []
                        done_chapters = []
                        
                        for chapter_name, indicators in INDICATORS.items():
                            for ind_name in indicators:
                                try:
                                    struct = REPORT_STRUCTURE.get(chapter_name, {}).get(ind_name, {})
                                    if not struct:
                                        continue
                                    
                                    cfg = INDICATORS[chapter_name][ind_name]
                                    df = get_indicator_data_direct(cfg, ind_name, st.session_state.datasets)
                                    
                                    if not df.empty:
                                        from dhs_cache import save_indicator_data, save_chart
                                        save_indicator_data(df, ind_name)
                                        
                                        try:
                                            fig = create_report_chart(df, ind_name, struct, "All Rwanda")
                                            if fig:
                                                save_chart(fig, ind_name)
                                        except:
                                            pass
                                        
                                        cached.append(ind_name)
                                        progress = len(cached) / total
                                        progress_bar.progress(progress)
                                        status_text.text(f"Processing: {ind_name} ({len(cached)}/{total})")
                                except Exception as e:
                                    errors.append(f"{ind_name}: {str(e)}")
                            done_chapters.append(chapter_name)
                            
                        progress_bar.empty()
                        status_text.empty()
                        st.balloons()
                        st.success(f"🎉 Pre-caching Complete! Cached {len(cached)} indicators!")
                    except Exception as cache_error:
                        st.error(f"Cache error: {cache_error}")
            
            with c_col2:
                if st.button("🗑️ Clear Cache", key="btn_clear_cache_hist"):
                    import shutil
                    from dhs_cache import CACHE_DIR
                    try:
                        if CACHE_DIR.exists():
                            shutil.rmtree(CACHE_DIR)
                            CACHE_DIR.mkdir(exist_ok=True)
                            (CACHE_DIR / "data").mkdir(exist_ok=True)
                            (CACHE_DIR / "charts").mkdir(exist_ok=True)
                        st.success("Cache cleared!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error clearing cache: {e}")
        except Exception as e:
            st.warning(f"Cache not available: {e}")


# Standalone test
if __name__ == "__main__":
    print("DHS Report Generation Module")
    print("Available chapters:", list(REPORT_STRUCTURE.keys()))
    print("\nWeasyPrint available:", WEASYPRINT_AVAILABLE)