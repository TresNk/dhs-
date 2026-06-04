"""
AI-Powered DHS Report Text Generation Module
Uses LLM to generate contextual descriptions based on actual data values.
"""

import pandas as pd
import numpy as np
import json
import streamlit as st

# Try to import LLM libraries
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

# ==============================================================================
# FREE LOCAL AI OPTIONS (OLLAMA)
# ==============================================================================

def check_ollama_available():
    """Check if Ollama is running locally."""
    if not REQUESTS_AVAILABLE:
        return False
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        return response.status_code == 200
    except Exception:
        return False

def generate_text_with_ollama(prompt, model="llama3.2", base_url="http://localhost:11434"):
    """Generate text using local Ollama API."""
    if not REQUESTS_AVAILABLE:
        return "Error: requests library not available"
    
    try:
        response = requests.post(
            f"{base_url}/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 500
                }
            },
            timeout=60
        )
        if response.status_code == 200:
            return response.json().get("response", "No response generated")
        else:
            return f"Error: {response.status_code}"
    except Exception as e:
        return f"Error connecting to Ollama: {e}"


def get_ollama_models(base_url="http://localhost:11434"):
    """Get list of available Ollama models."""
    if not REQUESTS_AVAILABLE:
        return []
    try:
        response = requests.get(f"{base_url}/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            return [m.get("name", "").split(":")[0] for m in models if m.get("name")]
        return []
    except Exception:
        return []

def get_ai_client():
    """Get available AI client (Ollama, OpenAI, or Anthropic)."""
    # Priority: Ollama (free, local) > OpenAI > Anthropic
    
    # Check for Ollama first (free local option)
    if check_ollama_available():
        models = get_ollama_models()
        # Prefer phi3 for faster CPU performance, fallback to llama3.2
        default_model = "phi3" if "phi3" in models else ("llama3.2" if "llama3.2" in models else (models[0] if models else "llama3.2"))
        return 'ollama', None, default_model
    
    # Check for OpenAI
    openai_key = st.session_state.get('openai_api_key') or None
    if not openai_key:
        import os
        openai_key = os.environ.get('OPENAI_API_KEY')
    
    if openai_key and OPENAI_AVAILABLE:
        return 'openai', openai.Client(api_key=openai_key), "gpt-4o-mini"
    
    # Check for Anthropic
    anthropic_key = st.session_state.get('anthropic_api_key') or None
    if not anthropic_key:
        import os
        anthropic_key = os.environ.get('ANTHROPIC_API_KEY')
    
    if anthropic_key and ANTHROPIC_AVAILABLE:
        return 'anthropic', anthropic.Anthropic(api_key=anthropic_key), "claude-3-haiku-20240307"
    
    return None, None, None


# ==============================================================================
# LLM CONFIGURATION
# ==============================================================================

def get_llm_client():
    """Get configured LLM client based on available API keys."""
    # Check for OpenAI
    openai_key = st.session_state.get('openai_api_key') or None
    if not openai_key:
        # Try to get from environment
        import os
        openai_key = os.environ.get('OPENAI_API_KEY')
    
    if openai_key and OPENAI_AVAILABLE:
        return 'openai', openai.Client(api_key=openai_key)
    
    # Check for Anthropic
    anthropic_key = st.session_state.get('anthropic_api_key') or None
    if not anthropic_key:
        import os
        anthropic_key = os.environ.get('ANTHROPIC_API_KEY')
    
    if anthropic_key and ANTHROPIC_AVAILABLE:
        return 'anthropic', anthropic.Anthropic(api_key=anthropic_key)
    
    return None, None


def generate_text_with_openai(client, prompt, model="gpt-4o-mini"):
    """Generate text using OpenAI API."""
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are an expert data analyst writing DHS (Demographic and Health Survey) reports. Write clear, professional descriptions of health indicators in Rwanda. Use the exact data values provided."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error generating text: {e}"


def generate_text_with_anthropic(client, prompt, model="claude-3-haiku-20240307"):
    """Generate text using Anthropic API."""
    try:
        response = client.messages.create(
            model=model,
            max_tokens=500,
            system="You are an expert data analyst writing DHS (Demographic and Health Survey) reports. Write clear, professional descriptions of health indicators in Rwanda. Use the exact data values provided.",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text
    except Exception as e:
        return f"Error generating text: {e}"


# ==============================================================================
# DATA PREPARATION FOR LLM
# ==============================================================================

def prepare_indicator_data_for_llm(df, indicator_name, struct, selected_location):
    """Prepare indicator data in a format suitable for LLM input."""
    
    if df.empty:
        return None
    
    # Get all location data
    data_text = []
    
    # Get district data
    dist_df = df[df['Type'] == 'District'].copy()
    if not dist_df.empty:
        data_text.append("District-level data:")
        for _, row in dist_df.sort_values('Value', ascending=False).iterrows():
            fmt = struct.get("format", "percentage")
            if fmt == "percentage":
                data_text.append(f"  - {row['Location']}: {row['Value']:.1f}%")
            elif fmt == "years":
                data_text.append(f"  - {row['Location']}: {row['Value']:.1f} years")
            else:
                data_text.append(f"  - {row['Location']}: {row['Value']:.2f}")
    
    # Get national data
    nat_df = df[df['Type'] == 'National']
    if not nat_df.empty:
        data_text.append("\nNational average:")
        for _, row in nat_df.iterrows():
            fmt = struct.get("format", "percentage")
            if fmt == "percentage":
                data_text.append(f"  - Rwanda: {row['Value']:.1f}%")
            else:
                data_text.append(f"  - Rwanda: {row['Value']:.2f}")
    
    return "\n".join(data_text)


def generate_indicator_prompt(indicator_name, struct, data_text, selected_location):
    """Generate a prompt for the LLM based on indicator and data."""
    
    fmt = struct.get("format", "percentage")
    title = struct.get("title", indicator_name)
    description = struct.get("description", "")
    
    prompt = f"""Write a short paragraph (2-3 sentences) describing the following health indicator for {selected_location} in Rwanda:

Indicator: {title}
Description: {description}
Format: {fmt}

Data:
{data_text}

Write in the style of official DHS reports. Include:
1. The value for {selected_location} compared to national average
2. Mention the highest and lowest performing districts
3. A brief trend comment if the data suggests notable patterns

Keep it concise and professional."""
    
    return prompt


# ==============================================================================
# MAIN GENERATION FUNCTION
# ==============================================================================

def generate_ai_explanation(df, indicator_name, struct, selected_location, use_cache=True):
    """Generate AI-powered explanation for an indicator."""
    
    # Get AI client (priority: Ollama > OpenAI > Anthropic)
    client_type, client, default_model = get_ai_client()
    
    if client_type is None:
        return None, "No AI service available. Install Ollama locally or configure API keys."
    
    # Try to use cached data for faster processing
    data_text = None
    if use_cache:
        try:
            from dhs_cache import get_cached_indicator_for_ai
            data_text = get_cached_indicator_for_ai(indicator_name)
        except Exception:
            pass
    
    # If no cache or cache failed, generate from dataframe
    if not data_text:
        data_text = prepare_indicator_data_for_llm(df, indicator_name, struct, selected_location)
    
    if not data_text:
        return "Data not available", None
    
    # Generate prompt
    prompt = generate_indicator_prompt(indicator_name, struct, data_text, selected_location)
    
    # Generate text based on client type
    if client_type == 'ollama':
        result = generate_text_with_ollama(prompt, model=default_model)
    elif client_type == 'openai':
        result = generate_text_with_openai(client, prompt)
    elif client_type == 'anthropic':
        result = generate_text_with_anthropic(client, prompt)
    else:
        return None, "Unknown client type"
    
    return result, None


# ==============================================================================
# STREAMLIT UI FOR CONFIGURATION
# ==============================================================================

def render_ai_config_ui():
    """Render UI for configuring AI/LLM settings."""
    import streamlit as st
    
    st.markdown("### 🤖 AI Text Generation Settings")
    
    # Check for Ollama first (free local option)
    ollama_available = check_ollama_available()
    if ollama_available:
        models = get_ollama_models()
        st.success(f"✅ Ollama is running locally! Available models: {', '.join(models) if models else 'llama3.2'}")
    else:
        st.info("""
        **� FREE Option: Install Ollama (Local AI)**
        1. Download from [ollama.com](https://ollama.com)
        2. Run: `ollama serve` in terminal
        3. Run: `ollama pull llama3.2`
        4. AI text generation will work for FREE!
        """)
    
    # API Key configuration
    col1, col2 = st.columns(2)
    
    with col1:
        openai_key = st.text_input(
            "OpenAI API Key (optional)",
            type="password",
            help="Enter your OpenAI API key to use GPT models",
            key="openai_key_input"
        )
        if openai_key:
            st.session_state['openai_api_key'] = openai_key
            st.success("OpenAI key saved!")
    
    with col2:
        anthropic_key = st.text_input(
            "Anthropic API Key (optional)",
            type="password",
            help="Enter your Anthropic API key to use Claude models",
            key="anthropic_key_input"
        )
        if anthropic_key:
            st.session_state['anthropic_api_key'] = anthropic_key
            st.success("Anthropic key saved!")
    
    # Show available options
    st.markdown("#### Available AI Services")
    
    if ollama_available:
        st.info("✅ **Ollama (FREE)**: phi3 (faster), llama3.2, mistral (local)")
    
    if st.session_state.get('openai_api_key'):
        st.info("✅ **OpenAI**: gpt-4o-mini, gpt-4o, gpt-3.5-turbo")
    
    if st.session_state.get('anthropic_api_key'):
        st.info("✅ **Anthropic**: claude-3-haiku, claude-3-sonnet, claude-3-opus")
    
    if not ollama_available and not st.session_state.get('openai_api_key') and not st.session_state.get('anthropic_api_key'):
        st.warning("⚠️ No AI service available. Install Ollama or configure API keys.")


# ==============================================================================
# INTEGRATION WITH REPORT MODULE
# ==============================================================================

def generate_ai_chapter_html(chapter_name, indicators, datasets, selected_location=None):
    """Generate chapter HTML with AI-generated explanations."""
    from dhs_indicator import INDICATORS
    from dhs_report import create_report_chart, generate_data_table_html, format_value
    
    html_parts = []
    
    # Chapter intro
    if "intro" in REPORT_STRUCTURE.get(chapter_name, {}):
        html_parts.append(f'<p>{REPORT_STRUCTURE[chapter_name]["intro"]}</p>')
    
    # Process each indicator
    for ind_name, ind_info in indicators.items():
        if ind_name not in REPORT_STRUCTURE.get(chapter_name, {}):
            continue
            
        struct = REPORT_STRUCTURE[chapter_name][ind_name]
        
        # Section heading
        html_parts.append(f'<h3 style="color:#333; margin-top:25px;">{ind_name}. {struct["title"]}</h3>')
        
        # Description paragraph
        desc = struct.get("description", "")
        if desc:
            html_parts.append(f'<p>{desc}</p>')
        
        # Try to get and display data
        try:
            if chapter_name in INDICATORS and ind_name in INDICATORS[chapter_name]:
                cfg = INDICATORS[chapter_name][ind_name]
                from dhs_report import get_indicator_data_direct
                df = get_indicator_data_direct(cfg, ind_name, datasets)
                
                if not df.empty:
                    # Try AI-generated explanation first
                    ai_explanation, error = generate_ai_explanation(df, ind_name, struct, selected_location)
                    
                    if ai_explanation:
                        html_parts.append(f'<p>{ai_explanation}</p>')
                    else:
                        # Fallback to template-based explanation
                        from dhs_report import generate_explanatory_text
                        explanation = generate_explanatory_text(df, ind_name, struct, selected_location)
                        html_parts.append(f'<p>{explanation}</p>')
                    
                    # Generate chart
                    fig = create_report_chart(df, ind_name, struct, selected_location)
                    if fig:
                        try:
                            import base64
                            import tempfile
                            import os
                            # Try with default engine first
                            try:
                                img_bytes = fig.to_image(format="png", width=800, height=400)
                            except Exception:
                                # Fallback: write to temp file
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
                            html_parts.append(f'<p style="font-weight:bold;">Figure: {struct["title"]}</p>')
                            html_parts.append(f'<img src="data:image/png;base64,{chart_img}" style="width:100%;max-width:800px; margin:10px 0;">')
                            html_parts.append(f'<p style="font-size:11px; color:#666;">Source: RDHS, 2019-20</p>')
                        except Exception as e:
                            print(f"Chart error: {e}")
                    
                    # Add data table
                    html_parts.append(generate_data_table_html(df, struct, selected_location))
                else:
                    html_parts.append('<p style="color:#666;">Data not available for this indicator.</p>')
        except Exception as e:
            print(f"Error processing {ind_name}: {e}")
            continue
    
    return '\n'.join(html_parts)


# Import the structure
from dhs_report import REPORT_STRUCTURE


# Test function
if __name__ == "__main__":
    print("AI Report Generation Module")
    print("Available LLM clients:", "OpenAI" if OPENAI_AVAILABLE else "", "Anthropic" if ANTHROPIC_AVAILABLE else "")
