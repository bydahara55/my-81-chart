import streamlit as st
from scanner_v8 import render_scanner_tab
from rs_scanner import render_rs_scanner_tab

st.set_page_config(page_title="사냥 1차 선별 & 81종 판독 엔진", layout="centered")

if "linked_market" not in st.session_state:
    st.session_state["linked_market"] = "KR"
if "linked_code" not in st.session_state:
    st.session_state["linked_code"] = None

tab1, tab2, tab3 = st.tabs([
    "1️⃣ 1차 선별 (v8.0)",
    "2️⃣ 지수대비 버팀목",
    "3️⃣ 81종 정밀 판독"
])

with tab1:
    st.title("🎯 사냥 1차 선별 (v8.0)")
    render_scanner_tab()

with tab2:
    st.title("🛡️ 지수 대비 버팀목 선별")
    render_rs_scanner_tab()

with tab3:
    # 기존 legacy_81.py 실행 (st.set_page_config 중복 호출만 자동 무시 처리)
    _orig_set_page_config = st.set_page_config
    st.set_page_config = lambda *args, **kwargs: None
    with open("legacy_81.py", encoding="utf-8") as f:
        code_text = f.read()
    # 탭1 또는 탭2에서 선택한 종목이 있으면 기본 검색어에 자동 반영되도록 치환
    if st.session_state["linked_code"]:
        code_text = code_text.replace('"005930"', f'"{st.session_state["linked_code"]}"')
        code_text = code_text.replace('"(NVDA"', f'"({st.session_state["linked_code"]}"')
        default_idx_val = 0 if st.session_state["linked_market"] == "KR" else 1
        code_text = code_text.replace(
            'market_choice = st.radio("🌐 시장 구분 선택", ["🇰🇷 국내주식 (코스피·코스닥)", "🇺🇸 미국주식 (나스닥·뉴욕·ETF)"], horizontal=True)',
            f'market_choice = st.radio("🌐 시장 구분 선택", ["🇰🇷 국내주식 (코스피·코스닥)", "🇺🇸 미국주식 (나스닥·뉴욕·ETF)"], index={default_idx_val}, horizontal=True)'
        )
    exec(code_text, globals())
    st.set_page_config = _orig_set_page_config
