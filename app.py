 import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import plotly.graph_objects as go
import requests, hashlib, urllib.parse, json, time
from datetime import datetime, timedelta
from pathlib import Path

st.set_page_config(page_title='சந்திரகலா கார்த்திகேயன் - Live Intraday Dashboard', layout='wide')
st.markdown('<h1 style="color:#00E676;">சந்திரகலா கார்த்திகேயன் - Live Intraday Master Dashboard</h1>', unsafe_allow_html=True)

BASE_DIR = Path(__file__).parent
TF = BASE_DIR / 'fyers_token.json'
LOG_FILE = BASE_DIR / 'signal_history.csv'
sd = json.loads(TF.read_text()) if TF.exists() else {}

st.sidebar.header('Fyers API v3 Connection')
cid = st.sidebar.text_input('App ID', value=sd.get('client_id', '46Y6E00NNV-100'))
skey = st.sidebar.text_input('Secret Key', type='password', value=sd.get('secret_key', ''))
ruri = st.sidebar.text_input('Redirect URI', value='https://trade.fyers.in/api-login/redirect-uri/index.html')

if sd.get('access_token') and sd.get('date') == datetime.now().strftime('%Y-%m-%d'):
    st.session_state['access_token'] = sd['access_token']

if cid and skey:
    lurl = f"https://api-t1.fyers.in/api/v3/generate-authcode?client_id={cid}&redirect_uri={urllib.parse.quote(ruri, safe='')}&response_type=code&state=ck"
    st.sidebar.markdown(f"**[1. Fyers Login Link]({lurl})**")
    ac = st.sidebar.text_input('2. Paste Auth Code', type='password')
    if st.sidebar.button('Generate Access Token'):
        ah = hashlib.sha256(f"{cid.strip()}:{skey.strip()}".encode()).hexdigest()
        res = requests.post('https://api-t1.fyers.in/api/v3/validate-authcode', json={
            'grant_type': 'authorization_code',
            'appIdHash': ah,
            'code': ac.strip()
        }, timeout=10).json()
        if 'access_token' in res:
            st.session_state['access_token'] = res['access_token']
            TF.write_text(json.dumps({
                'client_id': cid.strip(),
                'secret_key': skey.strip(),
                'access_token': res['access_token'],
                'date': datetime.now().strftime('%Y-%m-%d')
            }))
            st.sidebar.success('Connected & Auto-Saved!')
        else:
            st.sidebar.error(str(res))

st.sidebar.markdown('---')
scan_scope = st.sidebar.selectbox('Scan Speed / Scope', ['Fast Top 12 + NIFTY/SENSEX', 'All Symbols + NIFTY/SENSEX'], index=0)
cap_amt = st.sidebar.number_input('Capital Base (Rs.)', 10000, 10000000, 100000, 10000)
risk = st.sidebar.number_input('Max Risk / Trade (Rs.)', 100, 100000, 1000, 100)
rr_mult = st.sidebar.selectbox('Risk-Reward Ratio (1 : X)', [1.2, 1.5, 2.0, 2.5], index=2)
max_sl_pct = st.sidebar.number_input('Max Nearest SL Cap (%)', 0.1, 3.0, 0.75, 0.05)
max_active = st.sidebar.selectbox('Max Active Trades Limit', [1, 2, 3], index=1)
fut_exp = st.sidebar.text_input('Futures Expiry', value='26DECFUT')
cpr_max_w = st.sidebar.number_input('Narrow CPR Max Width (%)', 0.01, 2.0, 0.10, 0.05)
start_hhmm = st.sidebar.selectbox('Signal Start Time', ['09:15', '09:20', '09:30'], index=0)
end_hhmm = st.sidebar.selectbox('Signal End Time', ['14:30', '15:00', '15:30'], index=2)
req_sec = st.sidebar.checkbox('Strict Nifty & Sector Filter', value=True)
snd_on = st.sidebar.checkbox('Sound Alert on Signal', value=True)
test_mode = st.sidebar.checkbox('Test Mode (Anytime Signal Preview)', value=False)
aref = st.sidebar.checkbox('Auto-Refresh (60s)', value=False)

now_t = datetime.now().time()
t_start = datetime.strptime(start_hhmm, '%H:%M').time()
t_end = datetime.strptime(end_hhmm, '%H:%M').time()
in_win = (now_t >= t_start) and (now_t <= t_end)
win_txt = f"ACTIVE ({start_hhmm} - {end_hhmm})" if in_win else f"CLOSED (Signal Window: {start_hhmm} - {end_hhmm})"
risk_pct_disp = round((risk / cap_amt) * 100, 2) if cap_amt else 1.0
st.markdown(f"**Rules:** Open-Anchored Zone Entry (CPR / R1 / S1) + Nearest SL (Cap `{max_sl_pct:.2f}%`) | Narrow CPR `<= {cpr_max_w:.2f}%` | Risk: `Rs.{risk}` (`{risk_pct_disp}%`) | **1:{rr_mult} RR** | Max `{max_active}` Active | `{win_txt}`")

SECTORS = {
    'NIFTY 50': 'NSE:NIFTY50-INDEX', 'BANK': 'NSE:NIFTYBANK-INDEX',
    'IT': 'NSE:NIFTYIT-INDEX', 'AUTO': 'NSE:NIFTYAUTO-INDEX',
    'PHARMA': 'NSE:NIFTYPHARMA-INDEX', 'METAL': 'NSE:NIFTYMETAL-INDEX',
    'ENERGY': 'NSE:NIFTYENERGY-INDEX', 'FMCG': 'NSE:NIFTYFMCG-INDEX',
    'FINANCE': 'NSE:FINNIFTY-INDEX', 'INFRA': 'NSE:NIFTYINFRA-INDEX'
}

FAST_TOP_STOCKS = {'RELIANCE', 'HDFCBANK', 'ICICIBANK', 'SBIN', 'INFY', 'TCS', 'SUNPHARMA', 'CIPLA', 'TATASTEEL', 'LT', 'HAL', 'BEL'}

SCAN_ITEMS_ALL = [
    ('NIFTY 50', 'NIFTY 50', 'NSE:NIFTY50-INDEX', None, True),
    ('SENSEX', 'NIFTY 50', 'BSE:SENSEX-INDEX', None, True),
    ('RELIANCE','ENERGY', None, None, False), ('ONGC','ENERGY', None, None, False), ('NTPC','ENERGY', None, None, False), ('POWERGRID','ENERGY', None, None, False),
    ('HDFCBANK','BANK', None, None, False), ('ICICIBANK','BANK', None, None, False), ('SBIN','BANK', None, None, False), ('AXISBANK','BANK', None, None, False), ('KOTAKBANK','BANK', None, None, False), ('INDUSINDBK','BANK', None, None, False),
    ('INFY','IT', None, None, False), ('TCS','IT', None, None, False), ('HCLTECH','IT', None, None, False), ('WIPRO','IT', None, None, False), ('TECHM','IT', None, None, False),
    ('TATAMOTORS','AUTO', None, None, False), ('M&M','AUTO', None, None, False), ('MARUTI','AUTO', None, None, False), ('BAJAJ-AUTO','AUTO', None, None, False),
    ('SUNPHARMA','PHARMA', None, None, False), ('CIPLA','PHARMA', None, None, False), ('DRREDDY','PHARMA', None, None, False),
    ('TATASTEEL','METAL', None, None, False), ('HINDALCO','METAL', None, None, False), ('JINDALSTEL','METAL', None, None, False),
    ('LT','INFRA', None, None, False), ('HAL','INFRA', None, None, False), ('BEL','INFRA', None, None, False), ('BHEL','INFRA', None, None, False), ('DLF','INFRA', None, None, False),
    ('BAJFINANCE','FINANCE', None, None, False), ('BAJAJFINSV','FINANCE', None, None, False), ('ITC','FMCG', None, None, False), ('HINDUNILVR','FMCG', None, None, False), ('BHARTIARTL','NIFTY 50', None, None, False)
]

SCAN_ITEMS = SCAN_ITEMS_ALL if scan_scope == 'All Symbols + NIFTY/SENSEX' else [x for x in SCAN_ITEMS_ALL if x[4] or (x[0] in FAST_TOP_STOCKS)]

def safe_get_json(url, headers, params, timeout=5):
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=timeout)
        return resp.json()
    except Exception as exc:
        return {'s': 'error', 'message': str(exc)}

def calc_pivots(h_val, l_val, c_val, max_w):
    piv = (h_val + l_val + c_val) / 3
    bc = (h_val + l_val) / 2
    tc = (piv - bc) + piv
    top, bot = max(tc, bc), min(tc, bc)
    r1 = (2 * piv) - l_val
    s1 = (2 * piv) - h_val
    w_pct = (abs(tc - bc) / piv) * 100 if piv != 0 else 999.0
    c_type = 'Narrow' if w_pct <= max_w else ('Normal' if w_pct <= max(max_w + 0.15, 0.25) else 'Wide')
    return top, bot, r1, s1, w_pct, c_type

def clr(v):
    s = str(v)
    if s in ['BUY READY', 'Long Buildup', 'Short Covering', 'Aligned Bullish']:
        return 'background-color:#1B5E20;color:#FFF;font-weight:bold'
    if s in ['SELL READY', 'Short Buildup', 'Long Unwinding', 'Aligned Bearish']:
        return 'background-color:#B71C1C;color:#FFF;font-weight:bold'
    if s == 'Narrow':
        return 'background-color:#F57F17;color:#000;font-weight:bold'
    if 'LOCKED' in s:
        return 'background-color:#4A148C;color:#FFF;font-weight:bold'
    return ''

def load_all_history():
    if LOG_FILE.exists():
        try:
            return pd.read_csv(LOG_FILE)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()

def load_today_history():
    hdf = load_all_history()
    if not hdf.empty and 'date' in hdf.columns:
        return hdf[hdf['date'] == datetime.now().strftime('%Y-%m-%d')].copy()
    return pd.DataFrame()

def clear_today_history():
    hdf = load_all_history()
    if not hdf.empty and 'date' in hdf.columns:
        kept = hdf[hdf['date'] != datetime.now().strftime('%Y-%m-%d')]
        kept.to_csv(LOG_FILE, index=False)

def save_signal_row(rec):
    new_df = pd.DataFrame([rec])
    if LOG_FILE.exists():
        try:
            old_df = pd.read_csv(LOG_FILE)
            today_rows = old_df[old_df['date'] == rec['date']] if 'date' in old_df.columns else pd.DataFrame()
            if not today_rows.empty and rec['stock'] in today_rows['stock'].values:
                return
            combined = pd.concat([old_df, new_df], ignore_index=True)
            combined.to_csv(LOG_FILE, index=False)
            return
        except Exception:
            pass
    new_df.to_csv(LOG_FILE, index=False)

if 'access_token' in st.session_state and cid:
    st.sidebar.success('Fyers Connected (Auto-Saved)!')
    if st.button('Refresh Live Market Data'):
        st.rerun()

    hdr = {'Authorization': f"{cid.strip()}:{st.session_state['access_token']}"}
    td = datetime.now().strftime('%Y-%m-%d')

    qr_idx = safe_get_json('https://api-t1.fyers.in/data/quotes', hdr, {'symbols': ','.join(SECTORS.values())}, timeout=5)
    if qr_idx.get('s') != 'ok':
        st.warning(f"Quotes API response: {qr_idx.get('message', qr_idx)}")
    idx_map = {i['n']: i['v'].get('chp', 0.0) for i in qr_idx.get('d', [])} if qr_idx.get('s') == 'ok' else {}

    scols = st.columns(5)
    for idx_i, (sname, ssym) in enumerate(list(SECTORS.items())[:5]):
        val = idx_map.get(ssym, 0.0)
        scols[idx_i].metric(sname, f"{val:+.2f}%", delta=f"{val:+.2f}%")

    eq_items = [x for x in SCAN_ITEMS if not x[4]]
    qr_eq = safe_get_json('https://api-t1.fyers.in/data/quotes', hdr, {'symbols': ','.join([f"NSE:{s}-EQ" for s, _, _, _, _ in eq_items])}, timeout=5)
    eq_map = {i['n']: i['v'] for i in qr_eq.get('d', [])} if qr_eq.get('s') == 'ok' else {}

    existing_today = load_today_history()
    logged_stocks_today = set(existing_today['stock'].tolist()) if not existing_today.empty else set()
    logged_time_map = dict(zip(existing_today['stock'], existing_today['time'])) if not existing_today.empty else {}

    nifty_chp = idx_map.get('NSE:NIFTY50-INDEX', 0.0)
    rows, idx_rows, chart_cache = [], [], {}
    mkt_open_live = (now_t >= datetime.strptime('09:15', '%H:%M').time()) and (now_t <= datetime.strptime('15:30', '%H:%M').time())
    api_limit_hit = ('limit' in str(qr_idx.get('message', '')).lower())

    if not api_limit_hit:
        prog = st.progress(0)
        status_box = st.empty()
        total_n = len(SCAN_ITEMS)

        for idx_pos, (sb, sec, custom_sym, _, is_idx) in enumerate(SCAN_ITEMS, start=1):
            status_box.caption(f"Scanning {sb} ({idx_pos}/{total_n})...")
            prog.progress(int((idx_pos / total_n) * 100))

            eq_s = custom_sym if is_idx else f"NSE:{sb}-EQ"
            fut_s = f"NSE:{sb}{fut_exp.strip()}"
            rd = safe_get_json('https://api-t1.fyers.in/data/history', hdr, {
                'symbol': eq_s, 'resolution': 'D', 'date_format': '1',
                'range_from': (datetime.now() - timedelta(days=12)).strftime('%Y-%m-%d'),
                'range_to': td, 'cont_flag': '1'
            }, timeout=5)
            r5 = safe_get_json('https://api-t1.fyers.in/data/history', hdr, {
                'symbol': eq_s, 'resolution': '5', 'date_format': '1',
                'range_from': (datetime.now() - timedelta(days=10)).strftime('%Y-%m-%d'),
                'range_to': td, 'cont_flag': '1'
            }, timeout=5)

            if rd.get('s') == 'ok' and len(rd.get('candles', [])) >= 2 and r5.get('s') == 'ok' and len(r5.get('candles', [])) >= 25:
                d_df = pd.DataFrame(rd['candles'], columns=['e', 'o', 'h', 'l', 'c', 'v'])
                pv = d_df.iloc[-2]
                last_d = d_df.iloc[-1]

                ctop, cbot, r1_lvl, s1_lvl, cw, ct = calc_pivots(pv['h'], pv['l'], pv['c'], cpr_max_w)
                ntop, nbot, _, _, nw, nt = calc_pivots(last_d['h'], last_d['l'], last_d['c'], cpr_max_w)

                df = pd.DataFrame(r5['candles'], columns=['e', 'o', 'h', 'l', 'c', 'v'])
                df['dt'] = pd.to_datetime(df['e'], unit='s') + pd.Timedelta(hours=5, minutes=30)
                df['s20'] = df['c'].rolling(20, min_periods=1).mean()
                df['s50'] = df['c'].rolling(50, min_periods=1).mean()
                df['s200'] = df['c'].rolling(200, min_periods=1).mean()

                latest_day = df['dt'].dt.date.max()
                day_df = df[df['dt'].dt.date == latest_day].copy()
                chart_cache[sb] = {'df': day_df, 'ctop': ctop, 'cbot': cbot, 'r1': r1_lvl, 's1': s1_lvl, 'ntop': ntop, 'nbot': nbot, 'day_str': str(latest_day)}

                today_open = float(day_df.iloc[0]['o']) if not day_df.empty else float(last_d['o'])
                first_c_hi = float(day_df.iloc[0]['h']) if not day_df.empty else today_open
                first_c_lo = float(day_df.iloc[0]['l']) if not day_df.empty else today_open

                c_idx = -2 if (mkt_open_live and len(df) >= 2) else -1
                cc = float(df.iloc[c_idx]['c'])
                closed_time_str = df.iloc[c_idx]['dt'].strftime('%H:%M')
                s20, s50, s200 = df['s20'].iloc[c_idx], df['s50'].iloc[c_idx], df['s200'].iloc[c_idx]

                m15_b, m15_s = True, True
                if ct == 'Narrow':
                    r15 = safe_get_json('https://api-t1.fyers.in/data/history', hdr, {
                        'symbol': eq_s, 'resolution': '15', 'date_format': '1',
                        'range_from': (datetime.now() - timedelta(days=10)).strftime('%Y-%m-%d'),
                        'range_to': td, 'cont_flag': '1'
                    }, timeout=5)
                    if r15.get('s') == 'ok' and len(r15.get('candles', [])) >= 20:
                        df15 = pd.DataFrame(r15['candles'], columns=['e', 'o', 'h', 'l', 'c', 'v'])
                        m15_b = (cc > df15['c'].rolling(20, min_periods=1).mean().iloc[-1]) and (cc > df15['c'].rolling(50, min_periods=1).mean().iloc[-1])
                        m15_s = (cc < df15['c'].rolling(20, min_periods=1).mean().iloc[-1]) and (cc < df15['c'].rolling(50, min_periods=1).mean().iloc[-1])

                if cc > s20 and cc > s50 and cc > s200 and cc > ctop and cc > today_open and m15_b:
                    tr = 'Aligned Bullish'
                elif cc < s20 and cc < s50 and cc < s200 and cc < cbot and cc < today_open and m15_s:
                    tr = 'Aligned Bearish'
                else:
                    tr = 'Mixed / Inside'

                dl = df['c'].diff()
                gn = dl.where(dl > 0, 0).rolling(14, min_periods=1).mean().iloc[c_idx]
                ls = (-dl.where(dl < 0, 0)).rolling(14, min_periods=1).mean().iloc[c_idx]
                rsi = round(100 - (100 / (1 + (gn / ls))), 1) if ls != 0 else 50.0

                if is_idx:
                    chp = round(((last_d['c'] - pv['c']) / pv['c']) * 100, 2) if pv['c'] else 0.0
                    oi_15m_pct, oi_15m_sig = 0.0, 'Index'
                    idx_rows.append({
                        'Index': sb, 'Spot': round(cc, 2), 'Day %': round(chp, 2),
                        'CPR %': round(cw, 2), 'CPR': ct, 'CPR Top': round(ctop, 2), 'CPR Bot': round(cbot, 2),
                        'R1': round(r1_lvl, 2), 'S1': round(s1_lvl, 2), 'Trend': tr
                    })
                else:
                    chp = eq_map.get(eq_s, {}).get('chp', 0.0)
                    oi_15m_pct, oi_15m_sig = 0.0, 'Neutral'
                    if ct == 'Narrow':
                        rfut = safe_get_json('https://api-t1.fyers.in/data/history', hdr, {
                            'symbol': fut_s, 'resolution': '5', 'date_format': '1',
                            'range_from': (datetime.now() - timedelta(days=4)).strftime('%Y-%m-%d'),
                            'range_to': td, 'cont_flag': '1', 'oi_flag': '1'
                        }, timeout=5)
                        if rfut.get('s') == 'ok' and len(rfut.get('candles', [])) >= 5 and len(rfut['candles'][-1]) >= 7:
                            fc = rfut['candles']
                            f_end = -2 if (mkt_open_live and len(fc) >= 5) else -1
                            p_now, p_15m = fc[f_end][4], fc[f_end - 3][4]
                            oi_now, oi_15m = fc[f_end][6], fc[f_end - 3][6]
                            if oi_15m > 0:
                                oi_15m_pct = round(((oi_now - oi_15m) / oi_15m) * 100, 2)
                                p_diff, oi_diff = p_now - p_15m, oi_now - oi_15m
                                if p_diff > 0 and oi_diff > 0:
                                    oi_15m_sig = 'Long Buildup'
                                elif p_diff > 0 and oi_diff < 0:
                                    oi_15m_sig = 'Short Covering'
                                elif p_diff < 0 and oi_diff > 0:
                                    oi_15m_sig = 'Short Buildup'
                                elif p_diff < 0 and oi_diff < 0:
                                    oi_15m_sig = 'Long Unwinding'

                sec_chp = idx_map.get(SECTORS.get(sec, 'NSE:NIFTY50-INDEX'), 0.0)
                bull_m = True if is_idx else ((nifty_chp > 0 and sec_chp > 0) if req_sec else True)
                bear_m = True if is_idx else ((nifty_chp < 0 and sec_chp < 0) if req_sec else True)
                oi_ok_b = True if is_idx else (oi_15m_sig in ['Long Buildup', 'Short Covering'])
                oi_ok_s = True if is_idx else (oi_15m_sig in ['Short Buildup', 'Long Unwinding'])

                zone_lbl = '-'
                if tr == 'Aligned Bullish' and oi_ok_b:
                    if today_open >= r1_lvl or cc > r1_lvl:
                        zone_lbl = 'Above R1'
                        base_en = max(r1_lvl * 1.0005, today_open)
                        en = round(max(base_en, min(cc, first_c_hi)), 2)
                        near_sl = round(max(r1_lvl * 0.999, first_c_lo * 0.999), 2)
                    else:
                        zone_lbl = 'Above CPR'
                        en = round(max(ctop * 1.001, today_open), 2)
                        near_sl = round(max(cbot * 0.999, today_open * 0.996), 2)
                    pct_cap_sl = round(en * (1 - (max_sl_pct / 100.0)), 2)
                    sl = max(near_sl, pct_cap_sl)
                    if sl >= en:
                        sl = round(en * 0.996, 2)
                    rk = max(en - sl, 0.5)
                    tg, qt = round(en + rr_mult * rk, 2), int(risk // rk)
                elif tr == 'Aligned Bearish' and oi_ok_s:
                    if today_open <= s1_lvl or cc < s1_lvl:
                        zone_lbl = 'Below S1'
                        base_en = min(s1_lvl * 0.9995, today_open)
                        en = round(min(base_en, max(cc, first_c_lo)), 2)
                        near_sl = round(min(s1_lvl * 1.001, first_c_hi * 1.001), 2)
                    else:
                        zone_lbl = 'Below CPR'
                        en = round(min(cbot * 0.999, today_open), 2)
                        near_sl = round(min(ctop * 1.001, today_open * 1.004), 2)
                    pct_cap_sl = round(en * (1 + (max_sl_pct / 100.0)), 2)
                    sl = min(near_sl, pct_cap_sl)
                    if sl <= en:
                        sl = round(en * 1.004, 2)
                    rk = max(sl - en, 0.5)
                    tg, qt = round(en - rr_mult * rk, 2), int(risk // rk)
                else:
                    en, sl, tg, qt = 0.0, 0.0, 0.0, 0

                if test_mode:
                    if ct == 'Narrow' and tr == 'Aligned Bullish' and oi_ok_b:
                        sig = 'BUY READY'
                    elif ct == 'Narrow' and tr == 'Aligned Bearish' and oi_ok_s:
                        sig = 'SELL READY'
                    else:
                        sig = 'WATCH'
                else:
                    if ct == 'Narrow' and tr == 'Aligned Bullish' and rsi > 55 and chp > 0 and bull_m and oi_ok_b:
                        sig = 'BUY READY'
                    elif ct == 'Narrow' and tr == 'Aligned Bearish' and rsi < 45 and chp < 0 and bear_m and oi_ok_s:
                        sig = 'SELL READY'
                    else:
                        sig = 'WATCH'

                sig_time_disp = logged_time_map.get(sb, closed_time_str) if sig in ['BUY READY', 'SELL READY'] else closed_time_str

                if sig in ['BUY READY', 'SELL READY'] and (in_win or test_mode):
                    if sb not in logged_stocks_today and len(logged_stocks_today) >= max_active:
                        sig = f"LOCKED (Max {max_active})"
                    else:
                        rec_t = closed_time_str
                        save_signal_row({
                            'date': td,
                            'time': rec_t,
                            'stock': sb,
                            'signal': sig,
                            'entry': en,
                            'sl': sl,
                            'target': tg,
                            'qty': qt
                        })
                        logged_stocks_today.add(sb)
                        logged_time_map.setdefault(sb, rec_t)
                        sig_time_disp = logged_time_map[sb]

                tr_rank = 0 if tr in ['Aligned Bullish', 'Aligned Bearish'] else 1
                rows.append({
                    'Time': sig_time_disp, 'Stock': sb, 'Sector': sec, 'Open': round(today_open, 2), '5m Close': round(cc, 2), 'Candle': closed_time_str,
                    'Day %': round(chp, 2), '15m OI Signal': oi_15m_sig, '15m OI %': oi_15m_pct,
                    'CPR %': round(cw, 2), 'CPR': ct, 'Next CPR %': round(nw, 2), 'Next CPR': nt,
                    'Zone': zone_lbl, 'Trend': tr, '_tr_rank': tr_rank, '5m RSI': rsi,
                    'Entry': en, 'SL': sl, 'Target': tg, 'Qty': qt, 'Signal': sig
                })

        status_box.empty()
        prog.empty()

    if idx_rows:
        st.caption('NIFTY 50 & SENSEX Levels')
        idf = pd.DataFrame(idx_rows)
        st.dataframe(idf.style.format({'Spot': '{:.2f}', 'Day %': '{:+.2f}', 'CPR %': '{:.2f}', 'CPR Top': '{:.2f}', 'CPR Bot': '{:.2f}', 'R1': '{:.2f}', 'S1': '{:.2f}'}).map(clr, subset=['CPR', 'Trend']), width='stretch', hide_index=True)

    if rows:
        df = pd.DataFrame(rows).sort_values(by=['CPR %', '_tr_rank', '5m RSI'], ascending=[True, True, False]).drop(columns=['_tr_rank'])
        act_cnt = len(df[df['Signal'].isin(['BUY READY', 'SELL READY'])])
        c1, c2, c3 = st.columns(3)
        c1.metric(f'Scanned ({scan_scope})', len(df))
        c2.metric('Narrow CPR', len(df[df['CPR'] == 'Narrow']))
        c3.metric('Actionable Signals', act_cnt)

        if act_cnt > 0 and snd_on and in_win:
            components.html("<script>const ctx=new(window.AudioContext||window.webkitAudioContext)();const o=ctx.createOscillator();o.type='sine';o.frequency.setValueAtTime(880,ctx.currentTime);o.connect(ctx.destination);o.start();o.stop(ctx.currentTime+0.35);</script>", height=0)

        fcol1, fcol2, fcol3, fcol4 = st.columns(4)
        only_cpr = fcol1.checkbox('Only Narrow CPR', True)
        only_next_cpr = fcol2.checkbox('Only Next CPR Narrow', False)
        only_ready = fcol3.checkbox('Only BUY / SELL READY', False)
        show_next_zone = fcol4.checkbox('Show Next CPR & Zone', False)

        if only_cpr:
            df = df[df['CPR'] == 'Narrow']
        if only_next_cpr:
            df = df[df['Next CPR'] == 'Narrow']
        if only_ready:
            df = df[df['Signal'].isin(['BUY READY', 'SELL READY'])]

        base_cols = ['Time', 'Stock', '5m Close', 'Day %', '15m OI Signal', '15m OI %', 'CPR %', 'CPR', 'Trend', '5m RSI', 'Entry', 'SL', 'Target', 'Qty', 'Signal']
        if show_next_zone:
            disp_cols = ['Time', 'Stock', 'Sector', 'Open', '5m Close', 'Candle', 'Day %', '15m OI Signal', '15m OI %', 'CPR %', 'CPR', 'Next CPR %', 'Next CPR', 'Zone', 'Trend', '5m RSI', 'Entry', 'SL', 'Target', 'Qty', 'Signal']
        else:
            disp_cols = base_cols

        disp_df = df[disp_cols].copy()
        fmt = {'Open': '{:.2f}', '5m Close': '{:.2f}', 'Day %': '{:+.2f}', '15m OI %': '{:+.2f}%', 'CPR %': '{:.2f}', 'Next CPR %': '{:.2f}', '5m RSI': '{:.1f}', 'Entry': '{:.2f}', 'SL': '{:.2f}', 'Target': '{:.2f}'}
        active_fmt = {k: v for k, v in fmt.items() if k in disp_df.columns}
        clr_cols = [c for c in ['Signal', '15m OI Signal', 'CPR', 'Next CPR', 'Trend'] if c in disp_df.columns]
        st.dataframe(disp_df.style.format(active_fmt).map(clr, subset=clr_cols), width='stretch', hide_index=True)

        st.markdown('---')
        st.subheader('5-Minute Intraday Chart (Daily CPR, R1/S1, Next-Day CPR & 20/50/200 SMA)')
        sel_stk = st.selectbox('Select Symbol / Stock for 5m Chart', list(chart_cache.keys()))
        if sel_stk in chart_cache:
            cd = chart_cache[sel_stk]
            cdf = cd['df']
            fig = go.Figure(data=[go.Candlestick(x=cdf['dt'], open=cdf['o'], high=cdf['h'], low=cdf['l'], close=cdf['c'], name=sel_stk)])
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s20'], line=dict(color='#00E676', width=1.4), name='20 SMA'))
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s50'], line=dict(color='#29B6F6', width=1.4), name='50 SMA'))
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s200'], line=dict(color='#FF5252', width=1.6), name='200 SMA'))
            fig.add_hline(y=cd['r1'], line_dash='dashdot', line_color='#00E5FF', annotation_text='R1')
            fig.add_hline(y=cd['ctop'], line_dash='dash', line_color='#FFD600', annotation_text='Daily CPR Top')
            fig.add_hline(y=cd['cbot'], line_dash='dash', line_color='#FFD600', annotation_text='Daily CPR Bot')
            fig.add_hline(y=cd['s1'], line_dash='dashdot', line_color='#FF4081', annotation_text='S1')
            fig.add_hline(y=cd['ntop'], line_dash='dot', line_color='#FF9800', annotation_text='Next CPR Top')
            fig.add_hline(y=cd['nbot'], line_dash='dot', line_color='#FF9800', annotation_text='Next CPR Bot')
            fig.update_layout(title=f"{sel_stk} - 5m Intraday ({cd['day_str']})", height=500, template='plotly_dark', xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, use_container_width=True)

    st.markdown('---')
    lh_col1, lh_col2, lh_col3 = st.columns([3, 1, 1])
    lh_col1.subheader('Saved Signal Memory Log (Time & Levels for Chart Review)')
    view_scope = lh_col2.selectbox('Log View', ['Today Only', 'All Saved Days'], index=0)
    if lh_col3.button('Clear Today Log'):
        clear_today_history()
        st.rerun()

    hist_df = load_today_history() if view_scope == 'Today Only' else load_all_history()
    if not hist_df.empty:
        st.dataframe(hist_df.iloc[::-1], width='stretch', hide_index=True)
        for _, r in hist_df.iloc[::-1].iterrows():
            d_lbl = f"{r.get('date', '')} | " if view_scope == 'All Saved Days' else ''
            line_txt = f"{d_lbl}{r['time']} | {r['stock']} | {r['signal']} | Entry: {r['entry']} | SL: {r['sl']} | Target: {r['target']} | Qty: {r['qty']}"
            if r['signal'] == 'BUY READY':
                st.success(line_txt)
            elif r['signal'] == 'SELL READY':
                st.error(line_txt)
            else:
                st.info(line_txt)
    else:
        st.info('No saved signal memory entries yet.')

    if aref:
        time.sleep(60)
        st.rerun()
