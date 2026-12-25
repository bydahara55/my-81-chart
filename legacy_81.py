import streamlit as st
import requests
import pandas as pd
import numpy as np
import os

st.set_page_config(page_title="81종 차트 판독 엔진", layout="wide")

st.markdown("""
<style>
    .report-box { background-color: #f8f9fa; border-left: 6px solid #2b5876; padding: 18px 22px; border-radius: 8px; margin-bottom: 16px; line-height: 1.65; }
    .anom-box-danger { background-color: #fff5f5; border-left: 6px solid #e53e3e; padding: 18px 22px; border-radius: 8px; margin-bottom: 16px; line-height: 1.65; }
    .anom-box-chance { background-color: #f0fff4; border-left: 6px solid #38a169; padding: 18px 22px; border-radius: 8px; margin-bottom: 16px; line-height: 1.65; }
    .anom-box-warn { background-color: #fffff0; border-left: 6px solid #d69e2e; padding: 18px 22px; border-radius: 8px; margin-bottom: 16px; line-height: 1.65; }
    .section-title { font-size: 1.05rem; font-weight: 700; color: #1a202c; margin-bottom: 6px; }
    .verify-text { color: #4a5568; font-size: 0.95rem; margin-bottom: 8px; }
    .action-text { font-size: 1.08rem; font-weight: 700; color: #111827; }
</style>
""", unsafe_allow_html=True)

TABLE_81 = {
    "1-1": ("TRIN ↓ / VROC ↑ + 🟥 양봉 (상방으로만 쏠림)", (("[추세 폭발 / 신고가 랠리]", "(CMF +급등, PVI 상승, ADX 상향)", "🟢 즉시 추격·불타기 (10일선 이탈 전 홀딩)"), ("[박스권 상단 돌파 / 추세 시작]", "(CMF +급등, PVI 상승, ADX 바닥 턴)", "🟢 즉시 돌파 매수 (상승장 전략 전환)"), ("[베어마켓 랠리 / 10일선 돌파]", "(CMF 0선 돌파, PVI 반등, ADX 전환)", "🟢 추세 반전 매수 (10일선 안착 시 홀딩)"))),
    "1-2": ("TRIN ↓ / VROC ↑ + 🟦 음봉 (상방으로만 쏠림)", (("[초강력 눌림목 매집]", "(CMF 음봉에도 +강세, NVI 유지)", "🟢 최상급 눌림목 적극 매수"), ("[박스 하단 투매 흡수 / 진바닥]", "(CMF +유지/급반등, NVI 바닥 다지기)", "🟢 최상급 박스 하단 매수 (상단 목표)"), ("[진바닥 투매 흡수(Capitulation)]", "(CMF 쌍바닥/+반등, ADX 고점 꺾임)", "🟢 최상급 반등 스윙 진입 (1차 목표 10일선)"))),
    "1-3": ("TRIN ↓ / VROC ↑ + ➕ 도지 (상방으로만 쏠림)", (("[공중 매물 소화 / 2차 랠리 직전]", "(CMF +유지, PVI 동반 상승)", "🟢 1차 선취매 + 고점 돌파 추가매수"), ("[박스 하단 변곡 완료 / 반등 직전]", "(CMF 0선 돌파 시도, ADX 고개 듦)", "🟢 1차 선취매 + 양봉 출발 추가매수"), ("[투매 소진 / 급반등 변곡점]", "(CMF 상승 다이버전스, ADX 둔화)", "🟢 1차 정찰병 진입 + 고점 돌파 추가"))),
    "2-1": ("TRIN ↓ / VROC → + 🟥 양봉 (하방·보합)", (("[정석적 추세 랠리 진행]", "(NVI 꾸준한 우상향, CMF +유지)", "🟢 핵심 물량 홀딩 및 눌림 추가매수"), ("[박스 하단 탈출 / 정석 반등]", "(NVI 완만 상승, CMF +안정 유지)", "🟢 스윙 반등 매수 (박스 상단 분할 익절)"), ("[실질 수급 유입 반등 랠리]", "(NVI 우상향 전환, CMF 0선 돌파)", "🟢 정석 스윙 반등 매수 (10·20일선 목표)"))),
    "2-2": ("TRIN ↓ / VROC → + 🟦 음봉 (하방·보합)", (("[건전한 10일선 눌림목]", "(NVI 가격 하락에도 상승, CMF +유지)", "🟢 10일선 지지 확인 즉시 매수"), ("[박스 내 건강한 눌림 / 개미 털기]", "(NVI 하락에도 유지/상승, CMF +방어)", "🟢 박스 하단 지지선 분할 매수"), ("[반등 직전 마지막 개미 털기]", "(NVI 바닥 방어, CMF 상승 다이버전스)", "🟢 선취매 진입 (직전 저점 짧은 손절)"))),
    "2-3": ("TRIN ↓ / VROC → + ➕ 도지 (하방·보합)", (("[눌림목 조정 종료 / 재상승 출발]", "(NVI 우상향 지속, CMF +지지 반등)", "🟢 반등 초입 선취매 (10일선 손절)"), ("[박스 하방 지지선 구축 완료]", "(NVI 보합 이상, CMF 0선 위 안착)", "🟢 반등 초입 선취매 (하단 이탈 손절)"), ("[하방 경직성 확보 / 반등 대기]", "(NVI 수평 유지, CMF 0선 근접, ADX 꺾임)", "🟢 반등 초입 선취매 (손익비 최고 구간)"))),
    "3-1": ("TRIN ↓ / VROC ↓ + 🟥 양봉 (양쪽으로 수축)", (("[매물 잠김 속 가벼운 랠리]", "(NVI 가파른 우상향, PVI 보합/하락)", "🟢 끝까지 홀딩 (10일선 이탈 전 보유)"), ("[스마트 머니 조용한 박스 매집]", "(NVI 뚜렷한 우상향, PVI 지속 하락)", "🟡 분할 매수 후 VROC 폭발 대기"), ("[스마트 머니 저점 매집 반등]", "(NVI 우상향 다이버전스, PVI 침체)", "🟡 분할 선취매 (10일선 부근까지 보유)"))),
    "3-2": ("TRIN ↓ / VROC ↓ + 🟦 음봉 (양쪽으로 수축)", (("[거래량 말린 흔들기 / 저점 매집]", "(NVI 음봉에도 우상향, CMF +유지)", "🟢 10일선 부근 저점 분할 매수"), ("[허매도 하락 / 박스 하단 매집]", "(NVI 음봉에도 우상향, CMF 0선 지지)", "🟡 박스 하단 저점 분할 매집"), ("[허매도 하락 / 반등 에너지 응축]", "(NVI 우상향 지속, CMF 저점 상승)", "🟡 바닥권 분할 선취매 (이격 과다 시)"))),
    "3-3": ("TRIN ↓ / VROC ↓ + ➕ 도지 (양쪽으로 수축)", (("[상승 중 에너지 응축 휴식]", "(NVI 견고한 우상향, ADX 응축)", "🟡 1차 선취매 후 VROC 폭발 불타기"), ("[진공 상태 바닥 / 트리거 대기]", "(NVI 견고한 횡보, ADX 최저 수렴)", "🟡 정찰병 소액 진입 후 VROC 대기"), ("[진공 상태 극단적 바닥 확인]", "(NVI 바닥 횡보, PVI 침체, ADX 응축)", "🟡 정찰병 진입 (VROC 튀면 가볍게 반등)"))),
    "4-1": ("TRIN → / VROC ↑ + 🟥 양봉 (보합·상방)", (("[고점 손바뀜 / 오버슈팅 랠리]", "(CMF 직전 고점 돌파 여부 핵심)", "🟡 단기 랠리 동참 (CMF 꺾이면 익절)"), ("[박스권 내 손바뀜 반등 파동]", "(CMF 0선 위 안착 여부 핵심)", "🟡 단기 스윙 반등 (CMF(-)면 상단 익절)"), ("[단기 낙폭 과대 손바뀜 반등]", "(CMF 0선 돌파 여부가 랠리 기준)", "🟡 단기 반등 유효 (CMF(-)면 10일선 익절)"))),
    "4-2": ("TRIN → / VROC ↑ + 🟦 음봉 (보합·상방)", (("[고점 차익실현 압력 증가]", "(CMF 0선 방향 급락, PVI 과열 꺾임)", "🔴 비중 50~70% 즉시 익절"), ("[박스 상단 저항 맞고 물량 출회]", "(CMF 0선 하향 이탈, PVI 과열 꺾임)", "🔴 보유 물량 즉시 익절 및 축소"), ("[반등 시도 실패 / 재투매 출회]", "(CMF 0선 저항 후 (-) 급락, ADX 가속)", "🔴 진입 절대 금지 (보유자 손절)"))),
    "4-3": ("TRIN → / VROC ↑ + ➕ 도지 (보합·상방)", (("[상승 추세 변곡점(유성·십자형)]", "(CMF 다이버전스, ADX 40 이상 과열)", "🔴 비중 대폭 축소 (저점 이탈 전량 청산)"), ("[박스권 내 대규모 물량 충돌]", "(CMF 0선 격렬 진동, ADX 변동성 준비)", "🟡 다음 봉 시가 방향 확인 후 단타"), ("[하락 중 대규모 물량 충돌]", "(CMF (-) 권역 진동, 높은 변동성)", "⚪ 철저한 관망 (다음 봉 양봉 시 단타)"))),
    "5-1": ("TRIN → / VROC → + 🟥 양봉 (아래위 다 보합)", (("[관성에 의한 단기 추세 연장]", "(NVI·PVI 완만 상승, CMF +유지)", "🟡 보유자 영역 (직전 고점 분할 익절)"), ("[박스 하단→상단 기계적 왕복 반등]", "(NVI·PVI 횡보, CMF 0선 정체)", "🟡 하단 출발 시 단타 (상단 80% 익절)"), ("[이격 과대에 따른 자율 기술 반등]", "(NVI·PVI 횡보, CMF -유지, ADX 하락)", "🟡 초단기 스캘핑만 유효 (10일선 전 익절)"))),
    "5-2": ("TRIN → / VROC → + 🟦 음봉 (아래위 다 보합)", (("[10일선 이격 좁히기 정상 조정]", "(NVI 훼손 없음, CMF +소폭 조정)", "⚪ 10일선 터치 시 반등 매수 대기"), ("[박스 상단→하단 일상적 가격 조정]", "(NVI 훼손 없음, CMF 0선 유지)", "⚪ 관망 (박스 하단 지지선 도달 대기)"), ("[하락 관성에 의한 일상적 밀림]", "(NVI 완만 하락, CMF -정체, ADX 유지)", "⚪ 관망 (성급한 물타기 금지)"))),
    "5-3": ("TRIN → / VROC → + ➕ 도지 (아래위 다 보합)", (("[상승 중 10일선 지지 테스트]", "(모든 검증 지표 기존 방향 수평 유지)", "🟡 10일선 손절 조건 단기 반등 노림"), ("[박스 중앙부 10일선 수렴 소강]", "(모든 검증 지표 수평 횡보 및 수렴)", "⚪ 철저한 관망 (상·하단 도달 대기)"), ("[하락 중 일시적 숨고르기]", "(모든 검증 지표 하락 추세 내 정체)", "⚪ 관망 (익일 TRIN ↓+양봉 시 반등 진입)"))),
    "6-1": ("TRIN → / VROC ↓ + 🟥 양봉 (보합·하방)", (("[관성적 끝자락 마무리 반등]", "(CMF 하락 다이버전스, ADX 꺾임)", "🟡 단타로 짧게 끊어 먹고 전량 익절"), ("[매도 공백 이용 박스 내 약한 반등]", "(PVI 하락 지속, CMF 0선 아래 머무름)", "🟡 초단기 데이트레이딩 (상단 저항 익절)"), ("[매도 공백 이용 약한 기술적 반등]", "(PVI 지속 하락, CMF -깊은 곳 정체)", "🟡 초단기 스캘핑 (익일 오전 즉시 청산)"))),
    "6-2": ("TRIN → / VROC ↓ + 🟦 음봉 (보합·하방)", (("[매수세 둔화에 의한 10일선 눌림]", "(NVI 횡보 전환, CMF 0선 부근 후퇴)", "⚪ 10일선 지지 반등(양봉) 확인 후 단타"), ("[조정 에너지 소진 / 박스 하단 접근]", "(NVI 하락 멈춤, CMF -폭 축소)", "⚪ 관심종목 편입 (하단 양봉 출현 대기)"), ("[매도 압력 둔화 / 단기 반등 준비]", "(NVI 하락 둔화, CMF -축소, ADX 꺾임)", "⚪ 관심종목 편입 (익일 양봉 반등 대기)"))),
    "6-3": ("TRIN → / VROC ↓ + ➕ 도지 (보합·하방)", (("[상승 모멘텀 소진 / 방향 탐색]", "(ADX 고점 꺾임, CMF 0선 수렴)", "⚪ 비중 축소 후 다음 봉 방향 확인"), ("[박스 하단 에너지 완전 고갈]", "(ADX 최저점 수렴, CMF 0선 수렴)", "🟡 박스 하단 위치 시 초소액 선취매"), ("[투매 종료 및 단기 하락 멈춤]", "(ADX 하락 강도 약화, CMF -바닥 다지기)", "🟡 직전 저점 손절 조건 초소액 반등 노림"))),
    "7-1": ("TRIN ↑ / VROC ↑ + 🟥 양봉 (양쪽으로 팽창)", (("[최악의 상투 설거지(Buying Climax)]", "(CMF 양봉인데도 -급락, NVI 이탈)", "🔴 전량 시장가 매도 (즉각 탈출)"), ("[박스 상단 가짜 돌파(불트랩)]", "(CMF 양봉인데도 -급락, PVI 꺾임)", "🔴 즉시 전량 매도 / 진입 절대 금지"), ("[전형적 데드캣 바운스 반등 함정]", "(CMF 양봉인데도 -급락, NVI 이탈)", "🔴 절대 매수 금지 / 기존 물량 전량 익절"))),
    "7-2": ("TRIN ↑ / VROC ↑ + 🟦 음봉 (양쪽으로 팽창)", (("[고점 붕괴 / 추세 반전 확정]", "(CMF -수직 낙하, ADX 하방 폭발)", "🔴 무조건 전량 손절·익절 (하락장 전환)"), ("[박스 하방 이탈 확정 / 투매 폭발]", "(CMF -급락, ADX 하방 강도 급상승)", "🔴 무조건 전량 손절 및 매매 중단"), ("[패닉 셀링 / 폭포수 투매 가속]", "(CMF -수직 낙하, ADX 40 이상 급등)", "🔴 매수 절대 금지 (익일 1-2번 대기)"))),
    "7-3": ("TRIN ↑ / VROC ↑ + ➕ 도지 (양쪽으로 팽창)", (("[비석형(Gravestone) 고점 경고]", "(CMF -급락, PVI 거래량 폭발)", "🔴 종가 동시호가 전량 익절·청산"), ("[박스 하단 붕괴 테스트 / 투매 출회]", "(CMF -지속, NVI 지지 여부 테스트)", "🔴 확인 전 진입 금지 (익일 양봉 확인)"), ("[공포 투매와 저가 매수 격렬 충돌]", "(CMF -지속, PVI 손절 물량 폭발)", "🔴 확인 전 진입 금지 (TRIN ↓ 전환 필수)"))),
    "8-1": ("TRIN ↑ / VROC → + 🟥 양봉 (상방·보합)", (("[데드캣 바운스 / 마지막 고점 반등]", "(NVI 상승과 반대로 지속 하락, CMF -)", "🔴 반등을 이용한 전량 매도 기회"), ("[박스 내 약한 반발 매수 함정]", "(NVI 완만 하락, CMF -권역 벗어나지 못함)", "🔴 반등 매매 금지 (보유 물량 탈출 기회)"), ("[낙폭 과대 기계적 반발 매수 양봉]", "(NVI 지속 우하향, CMF -유지, ADX 견고)", "🔴 반등 매매 금지 (보유자 탈출 기회)"))),
    "8-2": ("TRIN ↑ / VROC → + 🟦 음봉 (상방·보합)", (("[본격적인 차익실현 하락 전환]", "(NVI 우하향, CMF -안착, ADX 하락전환)", "🔴 10일선 이탈 시 미련 없이 전량 매도"), ("[박스 하단 압박 / 계단식 물량 출회]", "(NVI 우하향, CMF -유지, ADX 하방 강화)", "🔴 박스 하단 이탈 시 전량 손절"), ("[지속적인 기관·세력 물량 출회]", "(NVI 우하향, CMF -깊이 안착, ADX 견고)", "🔴 절대 진입 금지 (반등 없는 계단 하락)"))),
    "8-3": ("TRIN ↑ / VROC → + ➕ 도지 (상방·보합)", (("[고점 방어선 붕괴 직전]", "(NVI 하락 압력, CMF -약세 전환)", "🔴 선제적 전량 청산 (붕괴 전 탈출)"), ("[박스 하단 방어선 붕괴 임박]", "(NVI 하락 압력, CMF -약세, ADX 하방)", "🔴 선제적 비중 축소 (반등 기대 금지)"), ("[하락 중 일시적 숨고르기(지속형)]", "(NVI 하락 지속, CMF -약세, ADX 견고)", "🔴 관망 및 회피 (추가 하락 전 휴식)"))),
    "9-1": ("TRIN ↑ / VROC ↓ + 🟥 양봉 (하방으로만 쏠림)", (("[매수세 고갈 속 억지 고점 반등]", "(PVI 하락, CMF -약세, NVI 하락 유지)", "🔴 전량 매도 (신규 진입 절대 금지)"), ("[호가 공백 이용 빈껍데기 양봉]", "(PVI 지속 하락, CMF -약세, ADX 상실)", "🔴 진입 금지 (마지막 탈출구 활용)"), ("[호가 공백 이용 빈껍데기 양봉]", "(PVI 지속 하락, CMF -약세, NVI 하락)", "🔴 진입 금지 (5일선도 넘기 힘든 약세)"))),
    "9-2": ("TRIN ↑ / VROC ↓ + 🟦 음봉 (하방으로만 쏠림)", (("[매수 실종에 의한 고점 붕괴]", "(NVI·PVI 동반 이탈, CMF -침체)", "🔴 즉시 매도 (눌림목 매수 절대 금지)"), ("[매수 실종에 의한 박스 하단 침하]", "(NVI·PVI 동반 하락, CMF -침체)", "🔴 철저한 관망 (반등 에너지 0)"), ("[매수세 완전 실종 / 무관심 침하]", "(NVI·PVI 동반 하락, CMF -권역 침체)", "🔴 철저한 관망 (가장 지루한 하락 구간)"))),
    "9-3": ("TRIN ↑ / VROC ↓ + ➕ 도지 (하방으로만 쏠림)", (("[상승 추세 종료 및 냉각기 진입]", "(CMF -지속, ADX 최저점 방향 급락)", "🔴 포지션 정리 후 관망 전환"), ("[하락 압력 진정 및 방향 탐색]", "(CMF -둔화, ADX 추세 소멸 진입)", "⚪ 관망 (익일 TRIN ↓ 전환 시 박스 반등)"), ("[하락 에너지 소진 막바지]", "(CMF -둔화, ADX 정점 후 완만히 꺾임)", "⚪ 관망 (매도 소진 완료, TRIN ↓ 대기)")))
}
NH_BASE_URL = "https://api." + "nhplug.com:8443"

@st.cache_data(ttl=86400)
def get_kr_stock_master():
    master = {}
    headers = {"User-Agent": "Mozilla/5.0"}
    base_naver = "https://m.stock." + "naver" + ".com/api/stocks/marketValue/"
    for sosok, m_name in [(0, "코스피"), (1, "코스닥")]:
        m_code = "KOSPI" if sosok == 0 else "KOSDAQ"
        for page in range(1, 45):
            url = f"{base_naver}{m_code}?page={page}&pageSize=60"
            try:
                res = requests.get(url, headers=headers, timeout=5)
                if res.status_code != 200:
                    break
                stocks = res.json().get("stocks", [])
                if not stocks:
                    break
                for s in stocks:
                    code = str(s.get("itemCode", "")).strip()
                    name = str(s.get("stockName", "")).strip()
                    if code and name and len(code) == 6 and code.isdigit():
                        master[f"{name} ({code} | {m_name})"] = code
            except Exception:
                break
    if not master:
        master = {"삼성전자 (005930 | 코스피)": "005930", "SK하이닉스 (000660 | 코스피)": "000660"}
    return master

@st.cache_data(ttl=86400)
def get_us_stock_master():
    kr_alias = {
        "NVDA": "엔비디아", "TSLA": "테슬라", "AAPL": "애플", "MSFT": "마이크로소프트",
        "AMZN": "아마존", "GOOGL": "구글 알파벳A", "GOOG": "구글 알파벳C", "META": "메타",
        "AVGO": "브로드컴", "AMD": "AMD", "PLTR": "팔란티어", "MU": "마이크론",
        "IONQ": "아이온큐", "TSM": "TSMC", "INTC": "인텔", "QCOM": "퀄컴",
        "NFLX": "넷플릭스", "ARM": "ARM", "SMCI": "슈퍼마이크로", "COIN": "코인베이스",
        "MSTR": "마이크로스트래티지", "RKLB": "로켓랩", "OKLO": "오클로", "SMR": "뉴스케일파워"
    }
    etf_list = {
        "나스닥100 ETF (QQQ | NAS)": ("QQQ", "NAS"),
        "S&P500 ETF (SPY | AMS)": ("SPY", "AMS"),
        "반도체 3배 레버리지 (SOXL | AMS)": ("SOXL", "AMS"),
        "나스닥 3배 레버리지 (TQQQ | NAS)": ("TQQQ", "NAS"),
        "테슬라 2배 레버리지 (TSLL | NAS)": ("TSLL", "NAS"),
        "엔비디아 2배 레버리지 (NVDL | NAS)": ("NVDL", "NAS"),
    }
    master = dict(etf_list)
    try:
        sec_url = "https://www." + "sec" + ".gov/files/company_tickers_exchange.json"
        res = requests.get(sec_url, headers={"User-Agent": "PersonalStockDashboard contact@example.com"}, timeout=10)
        if res.status_code == 200:
            data = res.json().get("data", [])
            ex_map = {"Nasdaq": "NAS", "NYSE": "NYS", "NYSE American": "AMS", "CBOE": "AMS"}
            for row in data:
                ticker = str(row[2]).strip().upper()
                title = str(row[1]).strip()
                ex_raw = str(row[3]).strip()
                excd = ex_map.get(ex_raw, "NAS")
                ko = f"{kr_alias[ticker]} - " if ticker in kr_alias else ""
                label = f"{ko}{title} ({ticker} | {excd})"
                master[label] = (ticker, excd)
    except Exception:
        for t, ko in kr_alias.items():
            master[f"{ko} ({t} | NAS)"] = (t, "NAS")
    return master

@st.cache_data(ttl=3600)
def get_nh_token(appkey: str, appsecretkey: str):
    res = requests.post(
        f"{NH_BASE_URL}/oauth2/token",
        headers={"content-type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials", "appkey": appkey, "appsecretkey": appsecretkey, "scope": "oob"},
        timeout=10
    )
    if res.status_code != 200:
        raise RuntimeError(f"NH 토큰 발급 실패 ({res.status_code}): {res.text}")
    return res.json().get("access_token")

@st.cache_data(ttl=300)
def fetch_nh_ohlcv(ticker: str, appkey: str, appsecretkey: str, market_type: str, excd: str = "NAS"):
    token = get_nh_token(appkey, appsecretkey)
    headers = {
        "content-type": "application/json;charset=utf-8",
        "Authorization": f"Bearer {token}",
        "appkey": appkey, "appsecretkey": appsecretkey, "cts_flag": "N"
    }
    if market_type == "KR":
        url = f"{NH_BASE_URL}/krstock/quote/v1/period"
        body = {"Input_0": {"market_cd": "KRX", "gubun": "1", "array_cnt": "250", "view_main_yn": "Y", "iem_cd": ticker.strip()}}
    else:
        url = f"{NH_BASE_URL}/gbstock/quote/v1/period"
        body = {"Input_0": {"gubun": "3", "xtick": "0001", "count": "250", "today_cls": "1", "market_cls": "1", "excd": excd, "iem_cd": ticker.strip().upper()}}

    res = requests.post(url, headers=headers, json=body, timeout=10)
    if res.status_code != 200:
        raise RuntimeError(f"NH 시세 조회 실패 ({res.status_code}): {res.text}")

    res_json = res.json()
    if res_json.get("rsp_cd") != "00000":
        raise RuntimeError(f"NH 응답 오류 ({res_json.get('rsp_cd')}): {res_json.get('rsp_msg')}")

    raw_list = res_json.get("Output_1", list())
    if not raw_list:
        return None

    records = list()
    for item in raw_list:
        if market_type == "KR":
            dt = item.get("bsop_date")
            op, hi, lo, cl, vo = item.get("stck_oprc"), item.get("stck_hgpr"), item.get("stck_lwpr"), item.get("stck_prpr"), item.get("vol")
        else:
            dt = item.get("trade_date") or item.get("bsop_date")
            op, hi, lo, cl, vo = item.get("open_prc"), item.get("high"), item.get("low"), item.get("close_prc"), item.get("movolume")

        if dt and cl is not None:
            records.append({"Date": str(dt).replace("-", "").replace("/", ""), "Open": float(op), "High": float(hi), "Low": float(lo), "Close": float(cl), "Volume": float(vo or 0)})

    df = pd.DataFrame(records)
    df["Date"] = pd.to_datetime(df["Date"], format="%Y%m%d")
    return df.sort_values("Date").drop_duplicates("Date").set_index("Date")

def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["MA10"] = df["Close"].rolling(10).mean()
    df["MA10_Slope"] = df["MA10"].pct_change(3) * 100
    df["Disparity10"] = ((df["Close"] - df["MA10"]) / df["MA10"]) * 100
    body_pct = (df["Close"] - df["Open"]).abs() / df["Open"] * 100
    df["캔들"] = np.where(body_pct <= 0.25, "도지", np.where(df["Close"] > df["Open"], "양봉", "음봉"))

    df["TRIN"] = (df["Close"].pct_change().abs() * 100) / df["Volume"].replace(0, np.nan)
    df["TRIN_Prev"] = df["TRIN"].shift(1)
    df["TRIN_Ratio"] = (df["TRIN"] - df["TRIN_Prev"]) / df["TRIN_Prev"].replace(0, np.nan) * 100

    df["VROC"] = ((df["Volume"] - df["Volume"].shift(12)) / df["Volume"].shift(12).replace(0, np.nan)) * 100
    df["VROC_Diff"] = df["VROC"] - df["VROC"].shift(1)

    delta = df["Close"].diff()
    avg_gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    avg_loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    df["RSI"] = 100 - (100 / (1 + (avg_gain / avg_loss.replace(0, np.nan))))
    df["RSI_Sig9"] = df["RSI"].rolling(9).mean()

    mf_mult = ((df["Close"] - df["Low"]) - (df["High"] - df["Close"])) / (df["High"] - df["Low"]).replace(0, np.nan)
    df["CMF"] = (mf_mult * df["Volume"]).rolling(21).sum() / df["Volume"].rolling(21).sum()

    pct_chg = df["Close"].pct_change().fillna(0)
    vol_prev = df["Volume"].shift(1)
    nvi, pvi = list((1000.0,)), list((1000.0,))
    for i in range(1, len(df)):
        if df["Volume"].iloc[i] < vol_prev.iloc[i]:
            nvi.append(nvi[-1] * (1 + pct_chg.iloc[i])); pvi.append(pvi[-1])
        elif df["Volume"].iloc[i] > vol_prev.iloc[i]:
            nvi.append(nvi[-1]); pvi.append(pvi[-1] * (1 + pct_chg.iloc[i]))
        else:
            nvi.append(nvi[-1]); pvi.append(pvi[-1])
    df["NVI"], df["PVI"] = nvi, pvi

    high_diff, low_diff = df["High"].diff(), -df["Low"].diff()
    plus_dm = pd.Series(np.where((high_diff > low_diff) & (high_diff > 0), high_diff, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((low_diff > high_diff) & (low_diff > 0), low_diff, 0.0), index=df.index)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - df["Close"].shift(1)).abs(), (df["Low"] - df["Close"].shift(1)).abs()], axis=1).max(axis=1)
    atr14 = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1/14, adjust=False, min_periods=14).mean() / atr14.replace(0, np.nan))
    minus_di = 100 * (minus_dm.ewm(alpha=1/14, adjust=False, min_periods=14).mean() / atr14.replace(0, np.nan))
    df["Plus_DI"], df["Minus_DI"] = plus_di, minus_di
    df["ADX"] = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    return df
def evaluate_anomaly(row, prev, prev3, pat_code, row_num, reg_idx, vroc_col):
    if pat_code in ("1-1", "2-1", "3-1") and (row["CMF"] < -0.05 or row["NVI"] < prev3["NVI"]):
        return ("danger", "🔴 [유형 B-4] 장중 분산 경고 (아침 고점 설거지)", "TRIN ↓ + 양봉(1-1, 2-1, 3-1)인데 CMF(21) 마이너스(-) 또는 NVI 하락", "시장 분위기에 편승해 아침 시가를 띄웠으나, 장중 내내 고점에서 물량을 쏟아부음", "추격 매수 즉시 취소 ➔ 분할 익절 (10일선 이탈 시 전량 청산)")
    elif ((row["Close"] > prev["Close"]) or (row["Close"] > prev3["Close"])) and row["캔들"] == "양봉" and (row["CMF"] < prev["CMF"] and row["CMF"] < prev3["CMF"]):
        return ("danger", "🔴 [유형 B-5] 고점 분산 경고 (탄력 고갈 다이버전스)", "양봉으로 주가는 고점을 높이는데 CMF(21)가 연속 하락하며 고점 낮춤", "겉은 상승세지만 장중 고점마다 차익 물량이 출회되며 내부 매수 에너지가 무너지는 중", "신규 진입 금지 ➔ 익절 및 청산 대비")
    elif pat_code in ("7-1", "8-1") and row["CMF"] > 0.1 and row["NVI"] > prev3["NVI"]:
        return ("chance", "🟢 [유형 A-1] 주도주 반전 (지수 왜곡 돌파)", "TRIN ↑ + 양봉(7-1, 8-1)인데 CMF(21) 0선 위 급등 + NVI 상승", "시장(대형주)은 하락해 TRIN이 높지만, 내 종목은 세력이 매물을 싹쓸이하며 고가 마감", "표준 매도 무시 ➔ 즉시 돌파 매수 (시장 약세 속 탄생하는 진짜 대장주)")
    elif ((row["Close"] < prev["Close"]) or (row["Close"] < prev3["Close"])) and row["캔들"] == "음봉" and ((row["CMF"] > prev["CMF"]) or (row["CMF"] > prev3["CMF"])):
        return ("chance", "🟢 [유형 A-2] 저가매집 반전 (언더슈팅 다이버전스)", "음봉으로 주가가 내리는데 CMF(21)가 전일(또는 3일 전)보다 상승", "개인 손절을 유도하려고 종가를 눌렀으나, 장중 저가 매수로 실질 자금 저점이 높아짐", "매도·관망 취소 ➔ 저점 반등 선취매 (익일 시가 지지 확인 시 비중 확대)")
    elif reg_idx == 3 and row["Disparity10"] <= -3.0 and vroc_col == 3 and row["ADX"] < prev["ADX"]:
        return ("chance", "🟢 [유형 A-3] 극점 수축 반전 (임계치 스프링 압축)", "하락장 깊은 저점(MA10 이격 과다) + TRIN·VROC 극단 수축 + ADX 둔화", "과정이 아닌 극점 도달 상태. 팔 사람조차 다 떠난 진공 상태라 지표(-)가 정상", "매수 금지 해제 ➔ 10일선 회귀 선취매 (단, 하락 진행 과정 중에는 적용 금지)")
    elif row["ADX"] < 20 and row_num in (1, 4, 7):
        return ("warn", "🟡 [유형 C-7] 초저변동성 함정 (ADX 20 이하)", "강한 코어 신호(1-1, 7-2번 등)가 떴는데 ADX(14)가 20 이하 바닥에 누워있음", "단발성 재료로 하루 거래량만 튀었을 뿐 추세를 끌고 갈 연속 자금이 없는 상태", "추세 홀딩 금지 ➔ 당일~익일 초단타만")
    elif row["Disparity10"] > 12.0 and row_num in (1, 2, 3):
        return ("warn", "🟡 [유형 C-8] 이격 과다 함정 (평균 회귀 압력)", f"MA10 대비 이격이 과도({row['Disparity10']:+.1f}%)한데 정석 매수 신호(1·2·3번 행) 출현", "수급은 좋으나 이격 한계치에 달해 세력도 추가 매수를 멈추고 10일선 회귀를 기다림", "불타기 중단 ➔ 일부 익절 후 눌림 대기 (10일선 부근 2-2, 2-3번에서 재진입)")
    return None

st.title("🏆 81종 마스터 & 8대 변칙 판독 대시보드")

for k in ["NH_APPKEY", "NH_SECRET"]:
    if k in st.secrets:
        os.environ[k] = st.secrets[k]

nh_appkey = os.environ.get("NH_APPKEY", "").strip()
nh_secret = os.environ.get("NH_SECRET", "").strip()

market_choice = st.radio("🌐 시장 구분 선택", ["🇰🇷 국내주식 (코스피·코스닥)", "🇺🇸 미국주식 (나스닥·뉴욕·ETF)"], horizontal=True)
is_kr = "국내" in market_choice
market_type = "KR" if is_kr else "US"

col1, col2 = st.columns([2, 1])
with col1:
    if is_kr:
        kr_master = get_kr_stock_master()
        kr_labels = list(kr_master.keys())
        default_idx = next((i for i, k in enumerate(kr_labels) if "005930" in k), 0)
        sel_kr = st.selectbox(f"🔍 국내 전종목 검색 ({len(kr_labels):,}개 상장종목 — 한글명/코드 타이핑)", kr_labels, index=default_idx)
        ticker = kr_master[sel_kr]
        display_name = sel_kr
        excd = "KRX"
    else:
        us_master = get_us_stock_master()
        us_labels = list(us_master.keys())
        default_idx = next((i for i, k in enumerate(us_labels) if "(NVDA" in k), 0)
        sel_us = st.selectbox(f"🔍 미국 전종목 검색 ({len(us_labels):,}개 종목 — 한글명/영문명/티커 타이핑)", us_labels, index=default_idx)
        ticker, excd = us_master[sel_us]
        display_name = sel_us

if not nh_appkey or not nh_secret:
    st.error("NH API 키가 설정되지 않았습니다.")
    st.stop()

try:
    raw_df = fetch_nh_ohlcv(ticker, nh_appkey, nh_secret, market_type, excd)
    if raw_df is None or len(raw_df) < 30:
        st.error(f"[{display_name}] 시세 데이터를 불러오지 못했습니다. 종목이나 거래소를 확인해 주세요.")
        st.stop()

    df = compute_indicators(raw_df)

    with col2:
        valid_dates = df.index.strftime("%Y-%m-%d").tolist()[25:]
        sel_date = st.selectbox("📅 판독 기준일 선택", options=list(reversed(valid_dates)))

    t_col1, t_col2 = st.columns([1, 2])
    with t_col1:
        trin_mode = st.radio("🧭 TRIN 판정 방식", ["자동 (유추 계산식)", "수동 선택 (MTS 확인)"], horizontal=True)
    with t_col2:
        if "수동" in trin_mode:
            manual_trin_dir = st.radio("MTS TRIN 선 방향 직접 선택", ["↓ 하방 (1·2·3행)", "→ 보합 (4·5·6행)", "↑ 상방 (7·8·9행)"], index=1, horizontal=True)
        else:
            manual_trin_dir = "→ 보합"

    idx = df.index.strftime("%Y-%m-%d").tolist().index(sel_date)
    row, prev, prev3 = df.iloc[idx], df.iloc[idx - 1], df.iloc[idx - 3]

    if row["Close"] > row["MA10"] and row["MA10_Slope"] > 0.3: regime, reg_idx = "📈 상승 추세장 (10일선 위 우상향)", 0
    elif row["Close"] < row["MA10"] and row["MA10_Slope"] < -0.3: regime, reg_idx = "📉 하락 추세장 (10일선 아래 우하향)", 2
    else: regime, reg_idx = "📦 횡보장 (10일선 수렴 박스권)", 1

    if "수동" in trin_mode:
        trin_row = 0 if "↓" in manual_trin_dir else (2 if "↑" in manual_trin_dir else 1)
        trin_arrow = manual_trin_dir.split(" (")[0]
        trin_caption = f"TRIN {trin_arrow} [수동 선택]"
    else:
        trin_row = 2 if row["TRIN_Ratio"] > 20.0 else (0 if row["TRIN_Ratio"] < -20.0 else 1)
        trin_arrow = "↑ 상방" if trin_row == 2 else ("↓ 하방" if trin_row == 0 else "→ 보합")
        trin_caption = f"TRIN {trin_arrow} [자동 유추식: {row['TRIN']:.6f}, 전일대비 {row['TRIN_Ratio']:+.1f}%]"

    vroc_col = 1 if row["VROC_Diff"] > 2.0 else (3 if row["VROC_Diff"] < -2.0 else 2)
    vroc_arrow = "↑ 상방" if vroc_col == 1 else ("↓ 하방" if vroc_col == 3 else "→ 보합")

    c_num = {"양봉": 1, "음봉": 2, "도지": 3}[row["캔들"]]
    row_num = trin_row * 3 + vroc_col
    pat_code = f"{row_num}-{c_num}"

    core_title, regime_cells = TABLE_81[pat_code]
    inner_meaning, verify_core, std_action = regime_cells[reg_idx]
    anomaly_result = evaluate_anomaly(row, prev, prev3, pat_code, row_num, reg_idx + 1, vroc_col)

    st.divider()
    st.subheader(f"📋 [{display_name}] {sel_date} 실전 판독 리포트")
    st.caption(f"🧭 지표 곡선 판독: **{trin_caption}** | **VROC(12) {vroc_arrow} ({row['VROC']:+.1f}%, 전일대비 {row['VROC_Diff']:+.1f}%p)**")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("종가 (10일선 이격)", f"{row['Close']:,.2f}", f"{row['Disparity10']:+.2f}%")
    m2.metric("시장 국면", regime.split(" (")[0])
    m3.metric("코어 패턴 코드", f"{pat_code}번", f"일봉: {row['캔들']}")
    m4.metric("주요 수치 대조", f"CMF {row['CMF']:.3f}", f"RSI {row['RSI']:.1f} / ADX {row['ADX']:.1f}")

    st.markdown("#### 1️⃣ 표준 패턴 판독")
    st.markdown(f'<div class="report-box"><div class="section-title">📌 패턴 {pat_code}번 : {core_title}</div><div class="verify-text">• <b>적용 국면:</b> {regime}</div><div class="verify-text">• <b>내막 해석:</b> {inner_meaning}</div><div class="verify-text">• <b>검증 지표 핵심:</b> {verify_core}</div><div class="action-text">👉 실전 대응 전략: {std_action}</div></div>', unsafe_allow_html=True)

    st.markdown("#### 2️⃣ 변칙 · 속임수 판독 결과")
    if anomaly_result:
        box_type, a_title, a_cond, a_why, a_act = anomaly_result
        st.markdown(f'<div class="anom-box-{box_type}"><div class="section-title">{a_title}</div><div class="verify-text">• <b>포착 조건:</b> {a_cond}</div><div class="verify-text">• <b>내막 해석:</b> {a_why}</div><div class="action-text">👉 즉시 실행 대응: {a_act}</div></div>', unsafe_allow_html=True)
    else:
        st.success("✅ **변칙 신호 없음:** 표준 패턴 판독의 원천 해석과 검증 지표 방향이 일치합니다.")

    with st.expander("🔍 내 MTS 차트 수치와 1:1 대조하기 (상세 수치표)", expanded=False):
        detail_df = pd.DataFrame({
            "지표": ["종가", "10일 이평선", "10일선 이격도", "TRIN (MTS 표시)", "TRIN (실제값)", "TRIN 전일대비", "RSI(14)", "RSI 시그널(9)", "VROC(12)", "VROC 전일대비", "CMF(21)", "NVI", "PVI", "ADX(14)", "+DI", "-DI"],
            "당일 수치": [f"{row['Close']:,.2f}", f"{row['MA10']:,.2f}", f"{row['Disparity10']:+.2f}%", f"{row['TRIN']:.2f}", f"{row['TRIN']:.6f}", f"{row['TRIN_Ratio']:+.1f}%", f"{row['RSI']:.2f}", f"{row['RSI_Sig9']:.2f}", f"{row['VROC']:+.2f}%", f"{row['VROC_Diff']:+.2f}%p", f"{row['CMF']:.4f}", f"{row['NVI']:,.2f}", f"{row['PVI']:,.2f}", f"{row['ADX']:.2f}", f"{row['Plus_DI']:.2f}", f"{row['Minus_DI']:.2f}"]
        })
        st.table(detail_df)
except Exception as e:
    st.error(f"실행 중 오류가 발생했습니다: {e}")
