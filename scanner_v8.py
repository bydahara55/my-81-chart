import streamlit as st
import requests
import pandas as pd
import numpy as np
import FinanceDataReader as fdr
import yfinance as yf

def calc_indicators_v8(df):
    df = df.copy()
    close = df['Close']
    high = df['High']
    low = df['Low']
    vol = df['Volume'].replace(0, np.nan).ffill()

    # 1. RSI (14)
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df['RSI'] = 100 - (100 / (1 + rs))

    # 2. VROC (14)
    df['VROC'] = ((vol - vol.shift(14)) / vol.shift(14)) * 100

    # 3. CMF (21)
    mfm = ((close - low) - (high - close)) / (high - low).replace(0, np.nan)
    mfv = mfm.fillna(0) * vol
    df['CMF'] = mfv.rolling(21).sum() / vol.rolling(21).sum()

    # 4. NVI
    nvi = [1000.0]
    pct_change = close.pct_change().fillna(0)
    for i in range(1, len(df)):
        if vol.iloc[i] < vol.iloc[i-1]:
            nvi.append(nvi[-1] * (1 + pct_change.iloc[i]))
        else:
            nvi.append(nvi[-1])
    df['NVI'] = nvi

    # 5. 손절폭 산출용 ATR (14)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['ATR14'] = tr.ewm(alpha=1/14, adjust=False).mean()

    return df

def analyze_v8_engine(df, window_days=30):
    if len(df) < 60:
        return None

    df_slice = df.iloc[-window_days:]
    close = df_slice['Close'].values
    rsi = df_slice['RSI'].values
    cmf = df_slice['CMF'].values
    nvi = df_slice['NVI'].values
    vroc = df_slice['VROC'].values
    curr_atr = df['ATR14'].iloc[-1]

    if np.isnan(rsi).any() or np.isnan(cmf).any() or np.isnan(nvi).any() or np.isnan(vroc).any() or pd.isna(curr_atr):
        return None

    # [공통 소거] 관찰 구간의 최고가를 오늘 종가가 이미 돌파한 대세상승 진행주 제외
    if close[-1] >= np.max(close[:-1]):
        return None

    half = len(df_slice) // 2
    signals = []
    price_pressed = np.mean(close[half:]) <= np.mean(close[:half])

    # ① RSI 다이버전스 (순수 부등호)
    if price_pressed and np.mean(rsi[half:]) > np.mean(rsi[:half]):
        signals.append('RSI다이버')

    # ② CMF 자금 유입 (순수 부등호)
    if price_pressed and np.mean(cmf[half:]) > np.mean(cmf[:half]):
        signals.append('CMF유입')

    # ③ NVI 스마트머니 (순수 부등호)
    if price_pressed and np.mean(nvi[half:]) > np.mean(nvi[:half]):
        signals.append('NVI유입')

    # ④ VROC 세력 흔적 (순수 부등호)
    peak_idx = np.argmax(vroc)
    if peak_idx < len(vroc) - 1 and vroc[-1] < vroc[peak_idx] and vroc[peak_idx] > np.mean(vroc):
        signals.append('VROC흔적')

    # 목록 표시 전용 순위
    has_rsi = 'RSI다이버' in signals
    has_vroc = 'VROC흔적' in signals
    money_count = ('CMF유입' in signals) + ('NVI유입' in signals)
    other_than_rsi = has_vroc + money_count

    if has_rsi and other_than_rsi >= 2:
        display_order, rank_tag = 1, '[1순위]'
    elif has_rsi and other_than_rsi == 1:
        display_order, rank_tag = 2, '[2순위]'
    elif (not has_rsi) and has_vroc and money_count >= 1:
        display_order, rank_tag = 3, '[3순위]'
    else:
        return None

    signal_str = " + ".join(signals)
    atr_pct = (curr_atr / close[-1]) * 100

    return {
        'display_order': display_order,
        'signal_str': signal_str,
        '분류': f"{rank_tag} {signal_str}",
        '손절폭(%)': f"{atr_pct:.1f}%",
        '현재가': close[-1]
    }
def get_krx_universe_v8(kospi_n=180, kosdaq_n=170):
    items = []
    ep = bytes.fromhex('68747470733a2f2f6d2e73746f636b2e6e617665722e636f6d2f6170692f73746f636b732f6d61726b657456616c75652f').decode()
    ref = bytes.fromhex('68747470733a2f2f6d2e73746f636b2e6e617665722e636f6d2f').decode()
    headers = {'User-Agent': 'Mozilla/5.0', 'Referer': ref}
    etf_prefixes = (
        'KODEX ', 'TIGER ', 'ACE ', 'RISE ', 'KBSTAR ', 'SOL ', 'PLUS ', 'HANARO ',
        'ARIRANG ', 'KOSEF ', 'TIMEFOLIO ', 'WOORI ', 'HERO ', '히어로즈 ', '원큐 ',
        '마이티 ', '파워 ', 'TRUE ', 'QV ', 'N2 ', '하나 ', '대신 ', '메리츠 ', '삼성 ', '신한 ', '미래에셋 ', '한국투자 '
    )
    for market_type, target_n in [("KOSPI", kospi_n), ("KOSDAQ", kosdaq_n)]:
        collected, page = 0, 1
        while collected < target_n and page <= 12:
            try:
                res = requests.get(f"{ep}{market_type}?page={page}&pageSize=50", headers=headers, timeout=10)
                stocks = res.json().get('stocks', [])
                if not stocks:
                    break
                for s in stocks:
                    code = str(s.get('itemCode', ''))
                    name = str(s.get('stockName', '')).strip()
                    if not code.endswith('0'):
                        continue
                    if name.startswith(etf_prefixes) or any(k in name for k in ['스팩', 'ETN', 'ETF', '리츠', '인프라']):
                        continue
                    items.append({'Code': code, 'Name': name})
                    collected += 1
                    if collected >= target_n:
                        break
            except Exception:
                break
            page += 1
    return pd.DataFrame(items).drop_duplicates(subset=['Code'])

def get_us_universe_v8():
    us_tickers = [
        "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "COST", "NFLX",
        "AMD", "ADBE", "QCOM", "PEP", "LIN", "TMUS", "CSCO", "INTU", "TXN", "AMGN",
        "AMAT", "ISRG", "CMCSA", "HON", "BKNG", "VRTX", "SBUX", "PANW", "MU", "ADI",
        "LRCX", "GILD", "KLAC", "MELI", "REGN", "SNPS", "CDNS", "CRWD", "PYPL", "MAR",
        "MDLZ", "ORLY", "CSX", "CTAS", "ASML", "ADSK", "NXPI", "WDAY", "PCAR", "MNST",
        "ROP", "CPRT", "FTNT", "MRVL", "AEP", "CHTR", "PAYX", "ODFL", "ROST", "FAST",
        "KDP", "DDOG", "EA", "VRSK", "EXC", "GEHC", "XEL", "BKR", "CSGP", "IDXX",
        "CCEP", "FANG", "TEAM", "ZS", "ANSS", "DXCM", "TTWO", "ON", "BIIB", "CDW",
        "GFS", "ILMN", "MDB", "WBD", "MRNA", "DLTR", "ALGN", "ENPH", "SIRI", "LCID",
        "RIVN", "PLTR", "COIN", "HOOD", "SOFI", "DKNG", "ROKU", "SNOW", "NET", "U",
        "PATH", "AFRM", "UPST", "AI", "IONQ", "RKLB", "SMCI", "ARM", "MSTR", "CEG",
        "BRK-B", "LLY", "JPM", "UNH", "V", "XOM", "MA", "JNJ", "PG", "HD",
        "MRK", "ABBV", "CVX", "CRM", "BAC", "WMT", "KO", "TMO", "ACN", "MCD",
        "ABT", "DHR", "DIS", "WFC", "GE", "CAT", "IBM", "VZ", "PM", "NOW",
        "NEE", "UBER", "SPGI", "GS", "PFE", "UNP", "RTX", "LOW", "AXP", "MS",
        "SYK", "ELV", "BLK", "SCHW", "TJX", "BMY", "LMT", "DE", "C", "BA",
        "CB", "MMC", "AMT", "MDT", "ADP", "PLD", "BSX", "CI", "SO", "DUK",
        "CL", "SLB", "EOG", "ZTS", "ITW", "BDX", "NOC", "PGR", "FI", "SHW",
        "CME", "ICE", "WM", "USB", "PNC", "FCX", "EMR", "GD", "TGT", "NSC",
        "MCK", "APH", "ECL", "PSA", "MPC", "PSX", "VLO", "OXY", "HAL", "DVN",
        "F", "GM", "DAL", "UAL", "LUV", "CCL", "RCL", "NCLH", "WYNN", "LVS"
    ]
    return list(dict.fromkeys(us_tickers))

@st.cache_data(ttl=1800, show_spinner=False)
def run_scanner_cached(market='KRX', window_days=30):
    results = []
    start_date = (pd.Timestamp.today() - pd.Timedelta(days=190)).strftime('%Y-%m-%d')

    if market == 'KRX':
        universe = get_krx_universe_v8(180, 170)
        req_cnt, success_cnt = len(universe), 0
        for _, row in universe.iterrows():
            code, name = row['Code'], row['Name']
            try:
                df_price = fdr.DataReader(code, start=start_date)
                if df_price is None or df_price.empty:
                    continue
                success_cnt += 1
                res = analyze_v8_engine(calc_indicators_v8(df_price), window_days=window_days)
                if res:
                    results.append({
                        'display_order': res['display_order'], 'signal_str': res['signal_str'],
                        'code': code, '종목명(코드)': f"{name} ({code})",
                        '분류': res['분류'], '손절폭(%)': res['손절폭(%)'], '현재가': f"{res['현재가']:,.0f}"
                    })
            except Exception:
                continue
        return pd.DataFrame(results), req_cnt, success_cnt
    else:
        tickers_list = get_us_universe_v8()
        req_cnt, success_cnt = len(tickers_list), 0
        raw_data = yf.download(tickers_list, period='6mo', group_by='ticker', progress=False, auto_adjust=True)
        is_multi = isinstance(raw_data.columns, pd.MultiIndex)
        avail_tickers = set(raw_data.columns.get_level_values(0)) if is_multi else set()

        for symbol in tickers_list:
            try:
                if is_multi:
                    if symbol not in avail_tickers:
                        continue
                    df_price = raw_data[symbol].dropna(how='all')
                else:
                    df_price = raw_data.dropna(how='all') if len(tickers_list) == 1 else pd.DataFrame()
                if df_price.empty:
                    continue
                success_cnt += 1
                res = analyze_v8_engine(calc_indicators_v8(df_price), window_days=window_days)
                if res:
                    results.append({
                        'display_order': res['display_order'], 'signal_str': res['signal_str'],
                        'code': symbol, '종목명(코드)': symbol,
                        '분류': res['분류'], '손절폭(%)': res['손절폭(%)'], '현재가': f"{res['현재가']:,.2f}"
                    })
            except Exception:
                continue
        return pd.DataFrame(results), req_cnt, success_cnt

def render_scanner_tab():
    scan_market_ui = st.radio("스캔 대상 시장", ["🇰🇷 국내주식 (코스피180+코스닥170)", "🇺🇸 미국주식 (S&P500+나스닥 220)"], horizontal=True)
    scan_mkt_code = "KRX" if "국내" in scan_market_ui else "US"

    if st.button("🚀 1차 원석 후보군 스캔 실행", use_container_width=True):
        st.session_state["run_scan_mkt"] = scan_mkt_code

    if st.session_state.get("run_scan_mkt") == scan_mkt_code:
        with st.spinner(f"[{scan_mkt_code}] 순수 부등호 다이버전스 스캔 중..."):
            raw_res, req_cnt, succ_cnt = run_scanner_cached(market=scan_mkt_code, window_days=30)

        st.caption(f"📡 수신 검증: 요청 **{req_cnt}개** 중 **{succ_cnt}개** 정상 수신 완료")

        if raw_res.empty:
            st.warning("현재 1~3순위 조건을 충족하는 후보 종목이 없습니다.")
        else:
            sorted_res = raw_res.sort_values(by=['display_order', 'signal_str'], ascending=[True, True]).reset_index(drop=True)
            st.success(f"✅ 총 **{len(sorted_res)}개** 후보 선별 완료 (1·2·3순위 순)")
            st.dataframe(sorted_res[['종목명(코드)', '분류', '손절폭(%)', '현재가']], use_container_width=True, hide_index=True)

            st.markdown("---")
            pick_label = st.selectbox("👉 81종 정밀 판독(탭 2)으로 넘길 후보 선택", sorted_res['종목명(코드)'].tolist())
            if st.button("📌 선택한 종목을 [2️⃣ 81종 정밀 판독]에 자동 세팅", use_container_width=True):
                picked_row = sorted_res[sorted_res['종목명(코드)'] == pick_label].iloc[0]
                st.session_state["linked_market"] = "KR" if scan_mkt_code == "KRX" else "US"
                st.session_state["linked_code"] = picked_row['code']
                st.info(f"✅ **{pick_label}** 세팅 완료! 상단의 **[2️⃣ 81종 정밀 판독]** 탭을 눌러 바로 확인하세요.")
