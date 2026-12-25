import streamlit as st
import requests
import pandas as pd
import numpy as np
import FinanceDataReader as fdr
import yfinance as yf
from scanner_v8 import calc_indicators_v8, get_us_universe_v8

def analyze_rs_b_with_v8_tags(df_stock, df_bench, bench_label, window_days=30):
    common_idx = df_stock.index.intersection(df_bench.index)
    if len(common_idx) < window_days:
        return None

    df_s_aligned = df_stock.loc[common_idx]
    df_b_aligned = df_bench.loc[common_idx]

    df_s_slice = df_s_aligned.iloc[-window_days:]
    s_close = df_s_slice['Close'].values
    b_close = df_b_aligned['Close'].iloc[-window_days:].values

    if np.isnan(s_close).any() or np.isnan(b_close).any() or (b_close == 0).any():
        return None

    # 조건 ①: 추격주 원천 소거
    if s_close[-1] >= np.max(s_close[:-1]):
        return None

    half = window_days // 2

    # 조건 ② (B안 순수 부등호): 상대강도 RS 비율
    rs = s_close / b_close
    rs_improving = np.mean(rs[half:]) > np.mean(rs[:half])
    rs_holding_today = rs[-1] > np.mean(rs[:half])

    if not (rs_improving and rs_holding_today):
        return None

    curr_atr = df_s_aligned['ATR14'].iloc[-1]
    if pd.isna(curr_atr) or s_close[-1] == 0:
        return None

    # 보조 결합: v8.0 4대 신호 판별 (순수 부등호 원형)
    rsi = df_s_slice['RSI'].values
    cmf = df_s_slice['CMF'].values
    nvi = df_s_slice['NVI'].values
    vroc = df_s_slice['VROC'].values

    signals = []
    if not (np.isnan(rsi).any() or np.isnan(cmf).any() or np.isnan(nvi).any() or np.isnan(vroc).any()):
        price_pressed = np.mean(s_close[half:]) <= np.mean(s_close[:half])
        if price_pressed and np.mean(rsi[half:]) > np.mean(rsi[:half]):
            signals.append('RSI다이버')
        if price_pressed and np.mean(cmf[half:]) > np.mean(cmf[:half]):
            signals.append('CMF유입')
        if price_pressed and np.mean(nvi[half:]) > np.mean(nvi[:half]):
            signals.append('NVI유입')
        peak_idx = np.argmax(vroc)
        if peak_idx < len(vroc) - 1 and vroc[-1] < vroc[peak_idx] and vroc[peak_idx] > np.mean(vroc):
            signals.append('VROC흔적')

    bench_weak = np.mean(b_close[half:]) < np.mean(b_close[:half])
    regime_tag = "약세" if bench_weak else "강세"

    if signals:
        sort_order = 1
        tag_str = f"[{bench_label}·{regime_tag}] {' + '.join(signals)}"
    else:
        sort_order = 2
        tag_str = f"[{bench_label}·{regime_tag}] 단독RS버팀"

    atr_pct = (curr_atr / s_close[-1]) * 100

    return {
        'sort_order': sort_order,
        'signal_cnt': len(signals),
        '분류': tag_str,
        '손절폭(%)': f"{atr_pct:.1f}%",
        '현재가': s_close[-1]
    }


def get_krx_universe_with_market(kospi_n=180, kosdaq_n=170):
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
                    items.append({'Code': code, 'Name': name, 'Market': market_type})
                    collected += 1
                    if collected >= target_n:
                        break
            except Exception:
                break
            page += 1
    return pd.DataFrame(items).drop_duplicates(subset=['Code'])

@st.cache_data(ttl=1800, show_spinner=False)
def run_rs_scanner_cached(market='KRX', window_days=30):
    results = []
    start_date = (pd.Timestamp.today() - pd.Timedelta(days=190)).strftime('%Y-%m-%d')

    if market == 'KRX':
        try:
            df_kp = fdr.DataReader('069500', start=start_date)
            df_kq = fdr.DataReader('229200', start=start_date)
        except Exception:
            df_kp, df_kq = pd.DataFrame(), pd.DataFrame()

        bench_status = {
            'KODEX 200': not (df_kp is None or df_kp.empty),
            'KODEX 코스닥150': not (df_kq is None or df_kq.empty)
        }

        universe = get_krx_universe_with_market(180, 170)
        req_cnt, success_cnt = len(universe), 0

        for _, row in universe.iterrows():
            code, name, mkt = row['Code'], row['Name'], row['Market']
            df_bench = df_kp if mkt == 'KOSPI' else df_kq
            bench_label = '코스피' if mkt == 'KOSPI' else '코스닥'

            if df_bench is None or df_bench.empty:
                continue
            try:
                df_price = fdr.DataReader(code, start=start_date)
                if df_price is None or df_price.empty:
                    continue
                success_cnt += 1
                df_ind = calc_indicators_v8(df_price)
                res = analyze_rs_b_with_v8_tags(df_ind, df_bench, bench_label, window_days=window_days)
                if res:
                    results.append({
                        'sort_order': res['sort_order'],
                        'signal_cnt': res['signal_cnt'],
                        'code': code,
                        '종목명(코드)': f"{name} ({code})",
                        '분류': res['분류'],
                        '손절폭(%)': res['손절폭(%)'],
                        '현재가': f"{res['현재가']:,.0f}"
                    })
            except Exception:
                continue
        return pd.DataFrame(results), req_cnt, success_cnt, bench_status

    else:
        tickers_list = get_us_universe_v8()
        req_cnt, success_cnt = len(tickers_list), 0
        all_symbols = list(dict.fromkeys(tickers_list + ['QQQ', 'SPY']))

        raw_data = yf.download(all_symbols, period='6mo', group_by='ticker', progress=False, auto_adjust=True)
        is_multi = isinstance(raw_data.columns, pd.MultiIndex)
        avail_tickers = set(raw_data.columns.get_level_values(0)) if is_multi else set()

        df_qqq = raw_data['QQQ'].dropna(how='all') if (is_multi and 'QQQ' in avail_tickers) else pd.DataFrame()
        df_spy = raw_data['SPY'].dropna(how='all') if (is_multi and 'SPY' in avail_tickers) else pd.DataFrame()

        bench_status = {
            'QQQ': not df_qqq.empty,
            'SPY': not df_spy.empty
        }

        for idx, symbol in enumerate(tickers_list):
            is_nasdaq_group = idx < 110
            df_bench = df_qqq if is_nasdaq_group else df_spy
            bench_label = 'QQQ' if is_nasdaq_group else 'SPY'

            if df_bench.empty or not is_multi or symbol not in avail_tickers:
                continue
            try:
                df_price = raw_data[symbol].dropna(how='all')
                if df_price.empty:
                    continue
                success_cnt += 1
                df_ind = calc_indicators_v8(df_price)
                res = analyze_rs_b_with_v8_tags(df_ind, df_bench, bench_label, window_days=window_days)
                if res:
                    results.append({
                        'sort_order': res['sort_order'],
                        'signal_cnt': res['signal_cnt'],
                        'code': symbol,
                        '종목명(코드)': symbol,
                        '분류': res['분류'],
                        '손절폭(%)': res['손절폭(%)'],
                        '현재가': f"{res['현재가']:,.2f}"
                    })
            except Exception:
                continue
        return pd.DataFrame(results), req_cnt, success_cnt, bench_status

def render_rs_scanner_tab():
    rs_market_ui = st.radio(
        "지수 대비 비교 시장",
        ["🇰🇷 국내주식 (코스피180+코스닥170)", "🇺🇸 미국주식 (S&P500+나스닥 220)"],
        horizontal=True,
        key="rs_market_radio"
    )
    rs_mkt_code = "KRX" if "국내" in rs_market_ui else "US"

    if st.button("🛡️ 지수 대비 버팀목 스캔 실행", use_container_width=True, key="btn_run_rs"):
        st.session_state["run_rs_mkt"] = rs_mkt_code

    if st.session_state.get("run_rs_mkt") == rs_mkt_code:
        with st.spinner(f"[{rs_mkt_code}] 상대강도(RS) + 세력신호 결합 스캔 중..."):
            raw_res, req_cnt, succ_cnt, bench_status = run_rs_scanner_cached(market=rs_mkt_code, window_days=30)

        bench_msg = " / ".join([f"{k}: {'정상' if v else '실패'}" for k, v in bench_status.items()])
        st.caption(f"📡 수신 검증: 요청 **{req_cnt}개** 중 **{succ_cnt}개** 정상 수신 | 기준지수({bench_msg})")

        if raw_res.empty:
            st.warning("현재 지수 대비 상대강도(RS) 버팀목 조건을 충족하는 후보 종목이 없습니다.")
        else:
            sorted_res = raw_res.sort_values(by=['sort_order', 'signal_cnt'], ascending=[True, False]).reset_index(drop=True)
            st.success(f"✅ 총 **{len(sorted_res)}개** 버팀목 후보 선별 완료 (v8.0 신호 겹침 우선)")
            st.dataframe(sorted_res[['종목명(코드)', '분류', '손절폭(%)', '현재가']], use_container_width=True, hide_index=True)

            st.markdown("---")
            pick_label = st.selectbox(
                "👉 81종 정밀 판독(탭 3)으로 넘길 후보 선택",
                sorted_res['종목명(코드)'].tolist(),
                key="rs_pick_select"
            )
            if st.button("📌 선택한 종목을 [3️⃣ 81종 정밀 판독]에 자동 세팅", use_container_width=True, key="btn_link_rs"):
                picked_row = sorted_res[sorted_res['종목명(코드)'] == pick_label].iloc[0]
                st.session_state["linked_market"] = "KR" if rs_mkt_code == "KRX" else "US"
                st.session_state["linked_code"] = picked_row['code']
                st.info(f"✅ **{pick_label}** 세팅 완료! 상단의 **[3️⃣ 81종 정밀 판독]** 탭을 눌러 바로 확인하세요.")
