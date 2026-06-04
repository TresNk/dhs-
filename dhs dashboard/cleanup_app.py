import sys

path = 'c:\\Users\\USER\\Downloads\\dhhhs\\DHS_Dashboard\\app.py'

with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Line numbers are 1-indexed, so index is line-1
# 103: st.button("Executive Summary"
# 106: st.button("Compare Districts"
# 107: st.button("Library"

lines[102] = '        if st.button("Executive Summary", use_container_width=True): st.session_state.page = "Executive Summary"\n'
lines[105] = '        if st.button("Compare Districts", use_container_width=True): st.session_state.page = "Compare"\n'
lines[106] = '        if st.button("Library", use_container_width=True): st.session_state.page = "Library"\n'

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print("sidebar cleaned successfully")