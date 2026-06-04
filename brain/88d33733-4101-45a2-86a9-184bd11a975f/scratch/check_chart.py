import pandas as pd
import plotly.express as px
from dhs_indicator import INDICATORS
from dhs_report import create_report_chart, REPORT_STRUCTURE

# Create dummy data
df = pd.DataFrame([
    {"Location": "Rwanda", "Type": "National", "Value": 60.5, "Parent": None},
    {"Location": "Kigali City", "Type": "Province", "Value": 80.2, "Parent": None},
    {"Location": "Gasabo", "Type": "District", "Value": 95.1, "Parent": "Kigali City"},
    {"Location": "Kicukiro", "Type": "District", "Value": 90.0, "Parent": "Kigali City"},
])

# Create report chart
fig = create_report_chart(df, "1.1 Electricity coverage", {}, "Gasabo")
if fig:
    img_bytes = fig.to_image(format="png", width=800, height=400)
    print("PNG image bytes generated successfully. Length:", len(img_bytes))
    with open("test_chart.png", "wb") as f:
        f.write(img_bytes)
    print("test_chart.png saved.")
else:
    print("Failed to create figure.")
