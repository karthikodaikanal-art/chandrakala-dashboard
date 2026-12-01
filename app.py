import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import plotly.graph_objects as go
import requests, hashlib, urllib.parse, json, time
from datetime import datetime, timedelta
from pathlib import Path

st.set_page_config(page_title='Chandrakala Karthikeyan - Pro Intraday Dashboard', layout='wide')
st.markdown('<h1 style="color:#00E676;">சந்திரகலா கார்த்திகேயன் - Live Intraday Master Dashboard</h1>', unsafe_allow_html=True)

# IST Current Time Helper (UTC + 5:30)
def get_ist_now():
    return datetime.utcnow() + timedelta(hours=5, minutes=30)

ist_now = get_ist_now()
now_t = ist_now.time()
td = ist_now.strftime('%Y-%m-%d')

BASE_DIR = Path(__file__).parent
TF = BASE_DIR / 'fyers_token.json'
LOG_FILE = BASE_DIR / 'signal_history.csv'
sd = json.loads(TF.read_text()) if TF.exists() else {}

st.sidebar.header('Fyers API v3 Connection')
cid = st.sidebar.text_input('App ID', value=sd.get('client_id', '46Y6E00NNV-100'))
skey = st.sidebar.text_input('Secret Key', type='password', value=sd.get('secret_key', ''))
ruri = st.sidebar.text_input('Redirect URI', value='https://trade.fyers.in/api-login/redirect-uri/index.html')

if sd.get('access_token') and sd.get('date') == td:
    st.session_state['access_token'] = sd['access_token']

if cid and skey:
    lurl = f"https://api-t1.fyers.in/api/v3/generate-authcode?client_id={cid}&redirect_uri={urllib.parse.quote(ruri, safe='')}&response_type=code&state=ck"
    st.sidebar.markdown(f"**[1. Fyers Login Link]({lurl})**")
    ac = st.sidebar.text_input('2. Paste Auth Code', type='password')
    if st.sidebar.button('Generate Access Token'):
        ah = hashlib.sha256(f"{cid.strip()}:{skey.strip()}".encode()).hexdigest()
        res = requests.post('https://api-t1.fyers.in/api/v3/validate-authcode', json={'grant_type':'authorization_code','appIdHash':ah,'code':ac.strip()}).json()
        if 'access_token' in res:
            st.session_state['access_token'] = res['access_token']
            TF.write_text(json.dumps({'client_id':cid.strip(),'secret_key':skey.strip(),'access_token':res['access_token'],'date':td}))
            st.sidebar.success('Connected & Auto-Saved!')
        else:
            st.sidebar.error(str(res))

st.sidebar.markdown('---')
st.sidebar.subheader('Capital & Risk Settings')
capital_amt = st.sidebar.number_input('Trading Capital (Rs.)', 5000, 500000, 20000, 1000)
lev_mult = st.sidebar.number_input('Intraday Leverage (x)', 1, 10, 5, 1)
risk = st.sidebar.number_input('Max Risk / Trade (Rs.)', 100, 100000, 1000, 100)
max_cap_pct = st.sidebar.slider('Max Candle SL Cap (%)', 0.20, 1.50, 0.60, 0.05)
next_cpr_max_pct = st.sidebar.slider('Next Day Narrow CPR Max Width (%)', 0.05, 0.30, 0.10, 0.01)

st.sidebar.markdown('---')
fut_exp = st.sidebar.text_input('Futures Expiry', value='26DECFUT')
start_hhmm = st.sidebar.selectbox('Signal Start Time', ['09:20', '09:15', '09:30'], index=0)
end_hhmm = st.sidebar.selectbox('Signal End Time', ['15:05', '14:30', '15:00', '15:15'], index=0)
req_sec = st.sidebar.checkbox('Strict Nifty & Sector Filter', value=True)
snd_on = st.sidebar.checkbox('Sound Alert on Signal', value=True)
test_mode = st.sidebar.checkbox('Test Mode (Anytime Signal Preview)', value=False)

refresh_opt = st.sidebar.selectbox(
    'Refresh Interval',
    ['Off (Manual)', '1 Minute (60s)', '3 Minutes (180s)', '5 Minutes (300s)'],
    index=0
)

t_start = datetime.strptime(start_hhmm, '%H:%M').time()
t_end = datetime.strptime(end_hhmm, '%H:%M').time()
in_win = (now_t >= t_start) and (now_t <= t_end)
win_txt = f"ACTIVE ({start_hhmm} - {end_hhmm} IST)" if in_win else f"CLOSED (Signal Window: {start_hhmm} - {end_hhmm} IST)"
st.markdown(f"**Rules:** KGS Narrow CPR + Prev Day High/Low | **Confirmed 5m Close** + 20/50/200 SMA & RSI | **20 SMA Close Exit + {max_cap_pct:.2f}% Cap** | **1:2 RR** | `{win_txt}`")

SECTORS = {
    'NIFTY 50': 'NSE:NIFTY50-INDEX', 'BANK': 'NSE:NIFTYBANK-INDEX',
    'IT': 'NSE:NIFTYIT-INDEX', 'AUTO': 'NSE:NIFTYAUTO-INDEX',
    'PHARMA': 'NSE:NIFTYPHARMA-INDEX', 'METAL': 'NSE:NIFTYMETAL-INDEX',
    'ENERGY': 'NSE:NIFTYENERGY-INDEX', 'FMCG': 'NSE:NIFTYFMCG-INDEX',
    'FINANCE': 'NSE:FINNIFTY-INDEX', 'INFRA': 'NSE:NIFTYINFRA-INDEX'
}

WL = [
    ('RELIANCE','ENERGY'), ('ONGC','ENERGY'), ('NTPC','ENERGY'), ('POWERGRID','ENERGY'),
    ('HDFCBANK','BANK'), ('ICICIBANK','BANK'), ('SBIN','BANK'), ('AXISBANK','BANK'), ('KOTAKBANK','BANK'), ('INDUSINDBK','BANK'),
    ('INFY','IT'), ('TCS','IT'), ('HCLTECH','IT'), ('WIPRO','IT'), ('TECHM','IT'),
    ('TATAMOTORS','AUTO'), ('M&M','AUTO'), ('MARUTI','AUTO'), ('BAJAJ-AUTO','AUTO'),
    ('SUNPHARMA','PHARMA'), ('CIPLA','PHARMA'), ('DRREDDY','PHARMA'),
    ('TATASTEEL','METAL'), ('HINDALCO','METAL'), ('JINDALSTEL','METAL'),
    ('LT','INFRA'), ('HAL','INFRA'), ('BEL','INFRA'), ('BHEL','INFRA'), ('DLF','INFRA'),
    ('BAJFINANCE','FINANCE'), ('BAJAJFINSV','FINANCE'), ('ITC','FMCG'), ('HINDUNILVR','FMCG'), ('BHARTIARTL','NIFTY 50')
]

def clr(v):
    s = str(v)
    if s in ['BUY READY', 'Long Buildup', 'Short Covering', 'Aligned Bullish', 'WIN']:
        return 'background-color:#1B5E20;color:#FFF;font-weight:bold'
    if s in ['SELL READY', 'Short Buildup', 'Long Unwinding', 'Aligned Bearish', 'FAIL']:
        return 'background-color:#B71C1C;color:#FFF;font-weight:bold'
    if s == 'Narrow' or s.startswith('Extended'):
        return 'background-color:#F57F17;color:#000;font-weight:bold'
    if s.startswith('Near Entry'):
        return 'background-color:#1B5E20;color:#FFF;font-weight:bold'
    return ''

def calc_charges(entry_px, exit_px, qty):
    if qty <= 0:
        return 0.0
    turnover = (entry_px + exit_px) * qty
    est_chg = 40.0 + (turnover * 0.00028)
    return round(est_chg, 2)

def evaluate_trade_detail(row, day_candles_df):
    en, tg, sig = float(row['entry']), float(row['target']), row['signal']
    qty = int(row.get('qty', 0))
    cap_limit_px = max_cap_pct / 100.0

    if day_candles_df is None or day_candles_df.empty or qty <= 0:
        return {'status': 'OPEN', 'exit_price': en, 'exit_time': row['time'], 'reason': 'Active', 'gross_pnl': 0.0, 'charges': 0.0, 'net_pnl': 0.0}

    try:
        sig_dt = datetime.strptime(f"{row['date']} {row['time']}", '%Y-%m-%d %H:%M')
    except Exception:
        return {'status': 'OPEN', 'exit_price': en, 'exit_time': row['time'], 'reason': 'Active', 'gross_pnl': 0.0, 'charges': 0.0, 'net_pnl': 0.0}

    sub = day_candles_df[day_candles_df['dt'] >= sig_dt]
    if sub.empty:
        return {'status': 'OPEN', 'exit_price': en, 'exit_time': row['time'], 'reason': 'Active', 'gross_pnl': 0.0, 'charges': 0.0, 'net_pnl': 0.0}

    for _, c in sub.iterrows():
        hi, lo, cl = float(c['h']), float(c['l']), float(c['c'])
        s20_v = float(c['s20']) if pd.notna(c.get('s20')) else None
        t_str = c['dt'].strftime('%H:%M')

        if sig == 'BUY READY':
            cap_sl_px = round(en * (1.0 - cap_limit_px), 2)
            if lo <= cap_sl_px:
                gross = (cap_sl_px - en) * qty
                chg = calc_charges(en, cap_sl_px, qty)
                return {'status': 'FAIL', 'exit_price': cap_sl_px, 'exit_time': t_str, 'reason': f'Max Cap ({max_cap_pct:.2f}%)', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}
            if hi >= tg:
                gross = (tg - en) * qty
                chg = calc_charges(en, tg, qty)
                return {'status': 'WIN', 'exit_price': tg, 'exit_time': t_str, 'reason': '1:2 Target Hit', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}
            if s20_v is not None and cl < s20_v:
                ex_px = max(round(cl, 2), cap_sl_px)
                gross = (ex_px - en) * qty
                chg = calc_charges(en, ex_px, qty)
                st_lbl = 'WIN' if gross > 0 else 'FAIL'
                return {'status': st_lbl, 'exit_price': ex_px, 'exit_time': t_str, 'reason': '20 SMA Close Exit', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}

        elif sig == 'SELL READY':
            cap_sl_px = round(en * (1.0 + cap_limit_px), 2)
            if hi >= cap_sl_px:
                gross = (en - cap_sl_px) * qty
                chg = calc_charges(en, cap_sl_px, qty)
                return {'status': 'FAIL', 'exit_price': cap_sl_px, 'exit_time': t_str, 'reason': f'Max Cap ({max_cap_pct:.2f}%)', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}
            if lo <= tg:
                gross = (en - tg) * qty
                chg = calc_charges(en, tg, qty)
                return {'status': 'WIN', 'exit_price': tg, 'exit_time': t_str, 'reason': '1:2 Target Hit', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}
            if s20_v is not None and cl > s20_v:
                ex_px = min(round(cl, 2), cap_sl_px)
                gross = (en - ex_px) * qty
                chg = calc_charges(en, ex_px, qty)
                st_lbl = 'WIN' if gross > 0 else 'FAIL'
                return {'status': st_lbl, 'exit_price': ex_px, 'exit_time': t_str, 'reason': '20 SMA Close Exit', 'gross_pnl': round(gross, 2), 'charges': chg, 'net_pnl': round(gross - chg, 2)}

    return {'status': 'OPEN', 'exit_price': en, 'exit_time': row['time'], 'reason': 'Open Trade', 'gross_pnl': 0.0, 'charges': 0.0, 'net_pnl': 0.0}

def load_history(day_str):
    if LOG_FILE.exists():
        try:
            hdf = pd.read_csv(LOG_FILE)
            return hdf[hdf['date'] == day_str].copy()
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()

def load_all_history():
    if LOG_FILE.exists():
        try:
            return pd.read_csv(LOG_FILE)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()

def clear_today_history(day_str):
    if LOG_FILE.exists():
        try:
            old_df = pd.read_csv(LOG_FILE)
            kept = old_df[old_df['date'] != day_str]
            kept.to_csv(LOG_FILE, index=False)
        except Exception:
            pass
    st.session_state['cleared_today'] = True

def save_signal_row(rec):
    new_df = pd.DataFrame([rec])
    if LOG_FILE.exists():
        try:
            old_df = pd.read_csv(LOG_FILE)
            key_cols = ['date', 'time', 'stock', 'signal', 'entry']
            combined = pd.concat([old_df, new_df], ignore_index=True).drop_duplicates(subset=key_cols, keep='last')
            combined.to_csv(LOG_FILE, index=False)
            return
        except Exception:
            pass
    new_df.to_csv(LOG_FILE, index=False)

@st.cache_data(ttl=120, show_spinner=False)
def fetch_market_snapshot(auth_header, fut_expiry_str, day_str, bucket_ts):
    qr_idx = requests.get('https://api-t1.fyers.in/data/quotes', headers={'Authorization': auth_header}, params={'symbols':','.join(SECTORS.values())}, timeout=10).json()
    idx_map = {i['n']: i['v'].get('chp', 0.0) for i in qr_idx.get('d', [])} if qr_idx.get('s')=='ok' else {}

    qr_eq = requests.get('https://api-t1.fyers.in/data/quotes', headers={'Authorization': auth_header}, params={'symbols':','.join([f"NSE:{s}-EQ" for s,_ in WL])}, timeout=10).json()
    eq_map = {i['n']: i['v'] for i in qr_eq.get('d', [])} if qr_eq.get('s')=='ok' else {}

    qr_fut = requests.get('https://api-t1.fyers.in/data/quotes', headers={'Authorization': auth_header}, params={'symbols':','.join([f"NSE:{s}{fut_expiry_str.strip()}" for s,_ in WL])}, timeout=10).json()
    fut_map = {i['n']: i['v'] for i in qr_fut.get('d', [])} if qr_fut.get('s')=='ok' else {}

    now_ist_local = datetime.utcnow() + timedelta(hours=5, minutes=30)
    t_local = now_ist_local.time()
    mkt_open_live_local = (t_local >= datetime.strptime('09:15', '%H:%M').time()) and (t_local <= datetime.strptime('15:35', '%H:%M').time())

    raw_items = []
    for sb, sec in WL:
        eq_s, fut_s = f"NSE:{sb}-EQ", f"NSE:{sb}{fut_expiry_str.strip()}"
        try:
            rd = requests.get('https://api-t1.fyers.in/data/history', headers={'Authorization': auth_header}, params={'symbol':eq_s,'resolution':'D','date_format':'1','range_from':(now_ist_local-timedelta(days=10)).strftime('%Y-%m-%d'),'range_to':day_str,'cont_flag':'1'}, timeout=10).json()
            r5 = requests.get('https://api-t1.fyers.in/data/history', headers={'Authorization': auth_header}, params={'symbol':eq_s,'resolution':'5','date_format':'1','range_from':(now_ist_local-timedelta(days=7)).strftime('%Y-%m-%d'),'range_to':day_str,'cont_flag':'1'}, timeout=10).json()
            r15 = requests.get('https://api-t1.fyers.in/data/history', headers={'Authorization': auth_header}, params={'symbol':eq_s,'resolution':'15','date_format':'1','range_from':(now_ist_local-timedelta(days=10)).strftime('%Y-%m-%d'),'range_to':day_str,'cont_flag':'1'}, timeout=10).json()
            rfut = requests.get('https://api-t1.fyers.in/data/history', headers={'Authorization': auth_header}, params={'symbol':fut_s,'resolution':'5','date_format':'1','range_from':(now_ist_local-timedelta(days=3)).strftime('%Y-%m-%d'),'range_to':day_str,'cont_flag':'1','oi_flag':'1'}, timeout=10).json()
        except Exception:
            continue
        time.sleep(0.08)

        if rd.get('s')=='ok' and len(rd.get('candles',[]))>=2 and r5.get('s')=='ok' and len(r5.get('candles',[]))>=202:
            d_candles = pd.DataFrame(rd['candles'], columns=['e','o','h','l','c','v'])
            pv = d_candles.iloc[-2]
            prev_hi, prev_lo = round(float(pv['h']), 2), round(float(pv['l']), 2)
            piv = (pv['h']+pv['l']+pv['c'])/3
            bc = (pv['h']+pv['l'])/2
            tc = (piv-bc)+piv
            ctop, cbot = max(tc,bc), min(tc,bc)
            cw = (abs(tc-bc)/piv)*100
            ct = 'Narrow' if cw<=0.35 else ('Normal' if cw<=0.60 else 'Wide')

            ld_bar = d_candles.iloc[-1]
            n_piv = (ld_bar['h'] + ld_bar['l'] + ld_bar['c']) / 3
            n_bc = (ld_bar['h'] + ld_bar['l']) / 2
            n_tc = (n_piv - n_bc) + n_piv
            n_top, n_bot = max(n_tc, n_bc), min(n_tc, n_bc)
            n_rng = round(ld_bar['h'] - ld_bar['l'], 2)
            n_w_pct = round((abs(n_tc - n_bc) / n_piv) * 100, 2) if n_piv else 99.0

            df = pd.DataFrame(r5['candles'],columns=['e','o','h','l','c','v'])
            df['dt'] = pd.to_datetime(df['e'], unit='s') + pd.Timedelta(hours=5, minutes=30)
            df['s20'] = df['c'].rolling(20).mean()
            df['s50'] = df['c'].rolling(50).mean()
            df['s200'] = df['c'].rolling(200).mean()

            latest_day = df['dt'].dt.date.max()
            day_df = df[df['dt'].dt.date == latest_day].copy()

            c_idx = -2 if mkt_open_live_local else -1
            cc = float(df.iloc[c_idx]['c'])
            closed_time_str = df.iloc[c_idx]['dt'].strftime('%H:%M')
            s20, s50, s200 = float(df['s20'].iloc[c_idx]), float(df['s50'].iloc[c_idx]), float(df['s200'].iloc[c_idx])

            m15_b, m15_s = True, True
            if r15.get('s')=='ok' and len(r15.get('candles',[]))>=50:
                df15 = pd.DataFrame(r15['candles'],columns=['e','o','h','l','c','v'])
                m15_b = (cc > df15['c'].rolling(20).mean().iloc[-1]) and (cc > df15['c'].rolling(50).mean().iloc[-1])
                m15_s = (cc < df15['c'].rolling(20).mean().iloc[-1]) and (cc < df15['c'].rolling(50).mean().iloc[-1])

            if cc > s20 and cc > s50 and cc > ctop and m15_b:
                tr = 'Aligned Bullish'
            elif cc < s20 and cc < s50 and cc < cbot and m15_s:
                tr = 'Aligned Bearish'
            else:
                tr = 'Mixed / Inside'

            dl = df['c'].diff()
            gn, ls = dl.where(dl>0,0).rolling(14).mean().iloc[c_idx], (-dl.where(dl<0,0)).rolling(14).mean().iloc[c_idx]
            rsi = round(100-(100/(1+(gn/ls))),1) if ls!=0 else 50.0

            chp = eq_map.get(eq_s, {}).get('chp', 0.0)
            fq = fut_map.get(fut_s, {})
            foi, fpdoi = fq.get('oi', 0), fq.get('prev_day_oi', 0)
            day_oi_pct = round(((foi - fpdoi) / fpdoi) * 100, 1) if fpdoi else 0.0

            oi_15m_pct, oi_15m_sig = 0.0, 'Neutral'
            if rfut.get('s')=='ok' and len(rfut.get('candles',[]))>=5 and len(rfut['candles'][-1])>=7:
                fc = rfut['candles']
                f_end = -2 if mkt_open_live_local else -1
                p_now, p_15m = float(fc[f_end][4]), float(fc[f_end - 3][4])
                oi_now, oi_15m = float(fc[f_end][6]), float(fc[f_end - 3][6])
                if oi_15m > 0:
                    oi_15m_pct = round(((oi_now - oi_15m) / oi_15m) * 100, 2)
                    p_diff, oi_diff = p_now - p_15m, oi_now - oi_15m
                    if abs(oi_15m_pct) < 0.02 and abs(p_diff) < 0.05:
                        oi_15m_sig = 'Neutral'
                    elif p_diff > 0 and oi_diff > 0:
                        oi_15m_sig = 'Long Buildup'
                    elif p_diff > 0 and oi_diff < 0:
                        oi_15m_sig = 'Short Covering'
                    elif p_diff < 0 and oi_diff > 0:
                        oi_15m_sig = 'Short Buildup'
                    elif p_diff < 0 and oi_diff < 0:
                        oi_15m_sig = 'Long Unwinding'

            raw_items.append({
                'sb': sb, 'sec': sec, 'cc': cc, 'closed_time_str': closed_time_str,
                'chp': chp, 'oi_15m_sig': oi_15m_sig, 'oi_15m_pct': oi_15m_pct,
                'day_oi_pct': day_oi_pct, 'cw': cw, 'ct': ct,
                'prev_hi': prev_hi, 'prev_lo': prev_lo, 'ctop': ctop, 'cbot': cbot,
                'tr': tr, 's20': s20, 'rsi': rsi, 'day_df': day_df,
                'n_ltp': round(float(ld_bar['c']), 2), 'n_rng': n_rng,
                'n_top': round(n_top, 2), 'n_piv': round(n_piv, 2),
                'n_bot': round(n_bot, 2), 'n_w_pct': n_w_pct,
                'mkt_open_live': mkt_open_live_local,
                'now_ist_hhmm': now_ist_local.strftime('%H:%M')
            })
    return idx_map, raw_items

if 'access_token' in st.session_state and cid:
    st.sidebar.success('Fyers Connected (Auto-Saved)!')

    top_b1, top_b2 = st.columns([2, 6])
    if top_b1.button('Refresh Live Market Data'):
        fetch_market_snapshot.clear()
        st.session_state['cleared_today'] = False
        st.rerun()

    auth_hdr = f"{cid.strip()}:{st.session_state['access_token']}"
    bucket_sec = {'Off (Manual)': 999999, '1 Minute (60s)': 60, '3 Minutes (180s)': 180, '5 Minutes (300s)': 300}.get(refresh_opt, 999999)
    bucket_id = int(time.time() // bucket_sec) if bucket_sec < 999999 else 0

    idx_map, raw_items = fetch_market_snapshot(auth_hdr, fut_exp, td, bucket_id)

    scols = st.columns(5)
    for idx_i, (sname, ssym) in enumerate(list(SECTORS.items())[:5]):
        val = idx_map.get(ssym, 0.0)
        scols[idx_i].metric(sname, f"{val:+.2f}%", delta=f"{val:+.2f}%")

    nifty_chp = idx_map.get('NSE:NIFTY50-INDEX', 0.0)
    rows, next_cpr_rows, chart_cache = [], [], {}
    max_buying_power = capital_amt * lev_mult
    cap_frac = max_cap_pct / 100.0

    for item in raw_items:
        sb, sec = item['sb'], item['sec']
        cc, closed_time_str = item['cc'], item['closed_time_str']
        chp = item['chp']
        ctop, cbot, prev_hi, prev_lo = item['ctop'], item['cbot'], item['prev_hi'], item['prev_lo']
        ct, cw, tr, s20_cur, rsi = item['ct'], item['cw'], item['tr'], item['s20'], item['rsi']
        oi_15m_sig, oi_15m_pct, day_oi_pct = item['oi_15m_sig'], item['oi_15m_pct'], item['day_oi_pct']
        day_df = item['day_df']

        chart_cache[sb] = {'df': day_df, 'ctop': ctop, 'cbot': cbot, 'prev_hi': prev_hi, 'prev_lo': prev_lo, 'day_str': str(day_df['dt'].dt.date.max())}

        sec_chp = idx_map.get(SECTORS.get(sec, 'NSE:NIFTY50-INDEX'), 0.0)
        bull_m = (nifty_chp > 0 and sec_chp > 0) if req_sec else True
        bear_m = (nifty_chp < 0 and sec_chp < 0) if req_sec else True

        bull_oi_ok = oi_15m_sig in ['Long Buildup', 'Short Covering']
        bear_oi_ok = oi_15m_sig in ['Short Buildup', 'Long Unwinding']

        if test_mode:
            if ct == 'Narrow' and tr == 'Aligned Bullish' and bull_oi_ok:
                sig = 'BUY READY'
            elif ct == 'Narrow' and tr == 'Aligned Bearish' and bear_oi_ok:
                sig = 'SELL READY'
            else:
                sig = 'WATCH'
        else:
            if ct == 'Narrow' and tr == 'Aligned Bullish' and rsi > 55 and chp > 0 and bull_m and bull_oi_ok:
                sig = 'BUY READY'
            elif ct == 'Narrow' and tr == 'Aligned Bearish' and rsi < 45 and chp < 0 and bear_m and bear_oi_ok:
                sig = 'SELL READY'
            else:
                sig = 'WATCH'

        if sig == 'BUY READY':
            cpr_break_en = round(ctop * 1.001, 2)
            en = round(cc, 2) if (cc > prev_hi or cc > cpr_break_en * 1.0025) else cpr_break_en
            sl_candidates = [round(cbot * 0.999, 2), round(s20_cur * 0.999, 2), round(en * (1.0 - cap_frac), 2)]
            sl = max([x for x in sl_candidates if x < en] or [round(en * (1.0 - cap_frac), 2)])
            rk = max(en - sl, 0.5)
            tg = round(en + 2 * rk, 2)
            qty_risk = int(risk // rk)
            qty_cap = int(max_buying_power // max(en, 1.0))
            qt = max(min(qty_risk, qty_cap), 1)
        elif sig == 'SELL READY':
            cpr_break_en = round(cbot * 0.999, 2)
            en = round(cc, 2) if (cc < prev_lo or cc < cpr_break_en * 0.9975) else cpr_break_en
            sl_candidates = [round(ctop * 1.001, 2), round(s20_cur * 1.001, 2), round(en * (1.0 + cap_frac), 2)]
            sl = min([x for x in sl_candidates if x > en] or [round(en * (1.0 + cap_frac), 2)])
            rk = max(sl - en, 0.5)
            tg = round(en - 2 * rk, 2)
            qty_risk = int(risk // rk)
            qty_cap = int(max_buying_power // max(en, 1.0))
            qt = max(min(qty_risk, qty_cap), 1)
        else:
            en, sl, tg, qt = 0.0, 0.0, 0.0, 0

        if sig in ['BUY READY', 'SELL READY'] and en > 0:
            move_gap_pct = abs(cc - en) / en * 100.0
            is_extended = (sig == 'BUY READY' and cc > en * 1.005) or (sig == 'SELL READY' and cc < en * 0.995)
            move_tag = f"Extended ({move_gap_pct:.2f}%)" if is_extended else f"Near Entry ({move_gap_pct:.2f}%)"
        else:
            move_tag = '-'

        sig_time_str = closed_time_str if item['mkt_open_live'] else item['now_ist_hhmm']

        if sig in ['BUY READY', 'SELL READY'] and (in_win or test_mode) and not st.session_state.get('cleared_today', False):
            cur_hist = load_history(td)
            has_open = False
            if not cur_hist.empty:
                for _, hr in cur_hist[cur_hist['stock'] == sb].iterrows():
                    ev = evaluate_trade_detail(hr, day_df)
                    if ev['status'] == 'OPEN':
                        has_open = True
                        break
            if not has_open:
                save_signal_row({
                    'date': td,
                    'time': sig_time_str,
                    'stock': sb,
                    'signal': sig,
                    'entry': en,
                    'sl': sl,
                    'target': tg,
                    'qty': qt
                })

        rows.append({'Stock':sb,'Sector':sec,'5m Close':round(cc,2),'Candle':closed_time_str,'Day %':round(chp,2),'15m OI Signal':oi_15m_sig,'15m OI %':oi_15m_pct,'Day OI %':day_oi_pct,'CPR %':round(cw,2),'CPR':ct,'Prev Hi':prev_hi,'Prev Lo':prev_lo,'Trend':tr,'5m RSI':rsi,'Entry':en,'SL':sl,'Target':tg,'Qty':qt,'Move Status':move_tag,'Signal':sig})
        next_cpr_rows.append({'Stock':sb,'LTP':item['n_ltp'],'Range':item['n_rng'],'TC':item['n_top'],'Pivot':item['n_piv'],'BC':item['n_bot'],'Width %':item['n_w_pct']})

    if rows:
        df = pd.DataFrame(rows)
        act_cnt = len(df[df['Signal'].isin(['BUY READY','SELL READY'])])
        c1, c2, c3 = st.columns(3)
        c1.metric('Scanned (35 F&O)', len(df))
        c2.metric('Narrow CPR', len(df[df['CPR']=='Narrow']))
        c3.metric('Actionable Signals', act_cnt)

        if act_cnt > 0 and snd_on and in_win:
            components.html("<script>const ctx=new(window.AudioContext||window.webkitAudioContext)();const o=ctx.createOscillator();o.type='sine';o.frequency.setValueAtTime(880,ctx.currentTime);o.connect(ctx.destination);o.start();o.stop(ctx.currentTime+0.35);</script>", height=0)

        fcol1, fcol2 = st.columns(2)
        only_cpr = fcol1.checkbox('Only Narrow CPR', True)
        only_ready = fcol2.checkbox('Only BUY / SELL READY', False)

        if only_cpr:
            df = df[df['CPR']=='Narrow']
        if only_ready:
            df = df[df['Signal'].isin(['BUY READY','SELL READY'])]

        fmt = {'5m Close':'{:.2f}','Day %':'{:+.2f}','15m OI %':'{:+.2f}%','Day OI %':'{:+.1f}%','CPR %':'{:.2f}','Prev Hi':'{:.2f}','Prev Lo':'{:.2f}','5m RSI':'{:.1f}','Entry':'{:.2f}','SL':'{:.2f}','Target':'{:.2f}'}
        st.dataframe(df.style.format(fmt).map(clr, subset=['Signal','15m OI Signal','CPR','Trend','Move Status']), width='stretch', hide_index=True)

        ready_df = pd.DataFrame(rows)
        ready_df = ready_df[ready_df['Signal'].isin(['BUY READY', 'SELL READY'])]
        if not ready_df.empty:
            st.markdown('**Tap to Copy Stock Name (for Fyers Chart):**')
            q_cols = st.columns(min(len(ready_df), 4))
            for idx_q, (_, r_item) in enumerate(ready_df.iterrows()):
                with q_cols[idx_q % len(q_cols)]:
                    st.caption(f"{r_item['Signal']} | {r_item['Move Status']}")
                    st.code(r_item['Stock'], language=None)

        st.markdown('---')
        st.subheader('5-Minute Intraday Chart (KGS CPR + Prev High/Low + 20/50/200 SMA)')
        sel_stk = st.selectbox('Select Stock for 5m Chart', list(chart_cache.keys()))
        if sel_stk in chart_cache:
            cd = chart_cache[sel_stk]
            cdf = cd['df']
            fig = go.Figure(data=[go.Candlestick(x=cdf['dt'], open=cdf['o'], high=cdf['h'], low=cdf['l'], close=cdf['c'], name=sel_stk)])
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s20'], line=dict(color='#00E676', width=1.4), name='20 SMA'))
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s50'], line=dict(color='#29B6F6', width=1.4), name='50 SMA'))
            fig.add_trace(go.Scatter(x=cdf['dt'], y=cdf['s200'], line=dict(color='#FF5252', width=1.6), name='200 SMA'))
            fig.add_hline(y=cd['ctop'], line_dash='dash', line_color='#FFD600', annotation_text='CPR Top')
            fig.add_hline(y=cd['cbot'], line_dash='dash', line_color='#FFD600', annotation_text='CPR Bot')
            fig.add_hline(y=cd['prev_hi'], line_dash='dot', line_color='#00E5FF', annotation_text='Prev High')
            fig.add_hline(y=cd['prev_lo'], line_dash='dot', line_color='#FF6E40', annotation_text='Prev Low')
            fig.update_layout(title=f"{sel_stk} - 5m Intraday ({cd['day_str']})", height=500, template='plotly_dark', xaxis_rangeslider_visible=False, margin=dict(l=10,r=10,t=40,b=10))
            st.plotly_chart(fig, use_container_width=True)

        @st.fragment(run_every=bucket_sec if bucket_sec < 999999 else None)
        def render_performance_section():
            hist_df = load_history(td)
            st.markdown('---')
            lh_col1, lh_col2 = st.columns([4, 1])
            lh_col1.subheader(f'Signal Performance & Win / Fail Summary (Capital: Rs.{capital_amt:,.0f} | {lev_mult}x MIS)')
            if lh_col2.button('Clear Today Log', key='instant_clear_today_log'):
                clear_today_history(td)
                st.rerun(scope='fragment')

            if not hist_df.empty:
                details = []
                for _, r in hist_df.iterrows():
                    sc_df = chart_cache.get(r['stock'], {}).get('df')
                    details.append(evaluate_trade_detail(r, sc_df))

                det_df = pd.DataFrame(details)
                hist_df['Result'] = det_df['status']
                hist_df['Exit_Price'] = det_df['exit_price']
                hist_df['Exit_Time'] = det_df['exit_time']
                hist_df['Exit_Reason'] = det_df['reason']
                hist_df['Gross_PnL'] = det_df['gross_pnl']
                hist_df['Charges'] = det_df['charges']
                hist_df['Net_PnL'] = det_df['net_pnl']

                w_cnt = int((hist_df['Result'] == 'WIN').sum())
                f_cnt = int((hist_df['Result'] == 'FAIL').sum())
                closed_cnt = w_cnt + f_cnt
                win_pct = round((w_cnt / closed_cnt) * 100, 1) if closed_cnt > 0 else 0.0

                tot_gross = round(float(hist_df['Gross_PnL'].sum()), 2)
                tot_chg = round(float(hist_df['Charges'].sum()), 2)
                tot_net = round(float(hist_df['Net_PnL'].sum()), 2)

                m1, m2, m3, m4 = st.columns(4)
                m1.metric('Total Logged', len(hist_df))
                m2.metric('WIN (Target / 20 SMA)', w_cnt)
                m3.metric('FAIL (20 SMA / Cap)', f_cnt)
                m4.metric('Win Percentage', f"{win_pct:.1f}%")

                p1, p2, p3 = st.columns(3)
                p1.metric('Gross P&L (Rs.)', f"{tot_gross:+.2f}")
                p2.metric('Est. Brokerage & Taxes', f"-Rs.{tot_chg:.2f}")
                p3.metric('Est. Net P&L (Rs.)', f"{tot_net:+.2f}", delta=f"{(tot_net/capital_amt)*100:+.2f}% on Cap")

                stk_grp = hist_df.groupby('stock').agg(
                    Signals=('Result', 'count'),
                    WIN=('Result', lambda x: int((x == 'WIN').sum())),
                    FAIL=('Result', lambda x: int((x == 'FAIL').sum())),
                    OPEN=('Result', lambda x: int((x == 'OPEN').sum())),
                    Net_PnL=('Net_PnL', lambda x: round(float(x.sum()), 2))
                ).reset_index()
                stk_grp['Win %'] = stk_grp.apply(
                    lambda x: round((x['WIN'] / (x['WIN'] + x['FAIL'])) * 100, 1) if (x['WIN'] + x['FAIL']) > 0 else 0.0,
                    axis=1
                )
                st.dataframe(stk_grp.style.format({'Win %': '{:.1f}%', 'Net_PnL': '{:+.2f}'}), width='stretch', hide_index=True)

                closed_df = hist_df[hist_df['Result'].isin(['WIN', 'FAIL'])]
                with st.expander(f"Today's Closed Trades ({len(closed_df)})"):
                    if not closed_df.empty:
                        st.dataframe(
                            closed_df[['time', 'stock', 'signal', 'entry', 'Exit_Price', 'Exit_Time', 'Exit_Reason', 'qty', 'Net_PnL', 'Result']].style.format({'Net_PnL': '{:+.2f}'}).map(clr, subset=['Result']),
                            width='stretch',
                            hide_index=True
                        )
                    else:
                        st.info("No closed trades (WIN/FAIL) yet for today.")

                for _, r in hist_df.iloc[::-1].iterrows():
                    line_txt = f"{r['time']} | {r['stock']} | {r['signal']} | Entry: {r['entry']} | Exit: {r['Exit_Price']} ({r['Exit_Time']} - {r['Exit_Reason']}) | Qty: {r['qty']} | Net P&L: Rs.{r['Net_PnL']:+.2f} | {r['Result']}"
                    if r['Result'] == 'WIN':
                        st.success(line_txt)
                    elif r['Result'] == 'FAIL':
                        st.error(line_txt)
                    else:
                        st.info(line_txt)

                all_hist_df = load_all_history()
                with st.expander("Signal History & Test Logs"):
                    if not all_hist_df.empty:
                        st.dataframe(all_hist_df.iloc[::-1], width='stretch', hide_index=True)
                        st.download_button(
                            label="Download Signal History CSV",
                            data=all_hist_df.to_csv(index=False).encode('utf-8'),
                            file_name="signal_history.csv",
                            mime="text/csv",
                            key="dl_signal_history_csv"
                        )
                    else:
                        st.info("No saved signal history available yet.")
            else:
                st.info(f'No signals logged yet for today ({start_hhmm} - {end_hhmm} IST).')

        render_performance_section()

        # --- NIFTY FUTURES & ATM OPTION TEST SECTION (ABOVE NEXT DAY CPR SCANNER) ---
        st.markdown('---')
        st.subheader(f'Nifty Futures & ATM Option Test Check (NSE:NIFTY{fut_exp.strip()} - Simulation Only)')
        st.caption('Separate test simulation only (no live order placement). Adjust capital & per-lot amounts anytime using - / +.')

        nf_sym = f"NSE:NIFTY{fut_exp.strip()}"
        nf_cc, nf_ct, nf_cw, nf_oi_sig, nf_test_sig = 0.0, 'N/A', 0.0, 'Neutral', 'NO TEST SIGNAL'
        nf_s20_pos = 'N/A'
        nf_ctop, nf_cbot = 0.0, 0.0

        try:
            nf_d = requests.get(
                'https://api-t1.fyers.in/data/history',
                headers={'Authorization': auth_hdr},
                params={
                    'symbol': nf_sym, 'resolution': 'D', 'date_format': '1',
                    'range_from': (ist_now - timedelta(days=10)).strftime('%Y-%m-%d'),
                    'range_to': td, 'cont_flag': '1'
                },
                timeout=10
            ).json()
            nf_5 = requests.get(
                'https://api-t1.fyers.in/data/history',
                headers={'Authorization': auth_hdr},
                params={
                    'symbol': nf_sym, 'resolution': '5', 'date_format': '1',
                    'range_from': (ist_now - timedelta(days=7)).strftime('%Y-%m-%d'),
                    'range_to': td, 'cont_flag': '1', 'oi_flag': '1'
                },
                timeout=10
            ).json()

            if nf_d.get('s') == 'ok' and len(nf_d.get('candles', [])) >= 2 and nf_5.get('s') == 'ok' and len(nf_5.get('candles', [])) >= 202:
                nf_dc = pd.DataFrame(nf_d['candles'], columns=['e', 'o', 'h', 'l', 'c', 'v'])
                nf_pv = nf_dc.iloc[-2]
                nf_piv = (nf_pv['h'] + nf_pv['l'] + nf_pv['c']) / 3
                nf_bc = (nf_pv['h'] + nf_pv['l']) / 2
                nf_tc = (nf_piv - nf_bc) + nf_piv
                nf_ctop, nf_cbot = round(max(nf_tc, nf_bc), 2), round(min(nf_tc, nf_bc), 2)
                nf_cw = round((abs(nf_tc - nf_bc) / nf_piv) * 100, 2)
                nf_ct = 'Narrow' if nf_cw <= 0.35 else ('Normal' if nf_cw <= 0.60 else 'Wide')

                nf_df = pd.DataFrame(nf_5['candles'], columns=['e', 'o', 'h', 'l', 'c', 'v', 'oi'][:len(nf_5['candles'][0])])
                nf_df['dt'] = pd.to_datetime(nf_df['e'], unit='s') + pd.Timedelta(hours=5, minutes=30)
                nf_df['s20'] = nf_df['c'].rolling(20).mean()
                nf_df['s50'] = nf_df['c'].rolling(50).mean()
                nf_df['s200'] = nf_df['c'].rolling(200).mean()

                c_idx = -2 if in_win else -1
                nf_cc = round(float(nf_df.iloc[c_idx]['c']), 2)
                nf_s20, nf_s50, nf_s200 = float(nf_df['s20'].iloc[c_idx]), float(nf_df['s50'].iloc[c_idx]), float(nf_df['s200'].iloc[c_idx])
                nf_s20_pos = 'Above 20 SMA' if nf_cc > nf_s20 else ('Below 20 SMA' if nf_cc < nf_s20 else 'At 20 SMA')

                if nf_cc > nf_s20 and nf_cc > nf_s50 and nf_cc > nf_s200 and nf_cc > nf_ctop:
                    nf_tr = 'Aligned Bullish'
                elif nf_cc < nf_s20 and nf_cc < nf_s50 and nf_cc < nf_s200 and nf_cc < nf_cbot:
                    nf_tr = 'Aligned Bearish'
                else:
                    nf_tr = 'Mixed / Inside'

                if 'oi' in nf_df.columns and len(nf_df) >= 5:
                    p_now, p_15m = float(nf_df.iloc[c_idx]['c']), float(nf_df.iloc[c_idx - 3]['c'])
                    oi_now, oi_15m = float(nf_df.iloc[c_idx]['oi']), float(nf_df.iloc[c_idx - 3]['oi'])
                    if oi_15m > 0:
                        oi_chg_pct = ((oi_now - oi_15m) / oi_15m) * 100
                        if abs(oi_chg_pct) < 0.02 and abs(p_now - p_15m) < 1.0:
                            nf_oi_sig = 'Neutral'
                        elif (p_now - p_15m) > 0 and (oi_now - oi_15m) > 0:
                            nf_oi_sig = 'Long Buildup'
                        elif (p_now - p_15m) > 0 and (oi_now - oi_15m) < 0:
                            nf_oi_sig = 'Short Covering'
                        elif (p_now - p_15m) < 0 and (oi_now - oi_15m) > 0:
                            nf_oi_sig = 'Short Buildup'
                        elif (p_now - p_15m) < 0 and (oi_now - oi_15m) < 0:
                            nf_oi_sig = 'Long Unwinding'

                nf_test_sig = 'TEST BUY' if (nf_ct == 'Narrow' and nf_tr == 'Aligned Bullish' and nf_oi_sig in ['Long Buildup', 'Short Covering']) else (
                    'TEST SELL' if (nf_ct == 'Narrow' and nf_tr == 'Aligned Bearish' and nf_oi_sig in ['Short Buildup', 'Long Unwinding']) else 'NO TEST SIGNAL'
                )
        except Exception:
            pass

        nf_col1, nf_col2, nf_col3, nf_col4 = st.columns(4)
        nf_col1.metric('Nifty Fut Price', f"{nf_cc:.2f}" if nf_cc else 'N/A')
        nf_col2.metric('CPR Type', f"{nf_ct} ({nf_cw:.2f}%)" if nf_cc else 'N/A')
        nf_col3.metric('15m Futures OI', nf_oi_sig)
        nf_col4.metric('Futures Test Signal', nf_test_sig)

        if nf_cc > 0:
            st.write(f"**20 SMA Status:** {nf_s20_pos} | **CPR Band:** Bot `{nf_cbot:.2f}` – Top `{nf_ctop:.2f}`")

        box_opt, box_fut = st.columns(2)

        with box_opt:
            st.markdown('### ATM Option Test (Separate)')
            opt_cap = st.number_input('Option Capital (Rs.)', min_value=10000, max_value=2000000, value=50000, step=5000, key='opt_test_cap')
            opt_per_lot = st.number_input('Max Amount per ATM Option Lot (Rs.)', min_value=2000, max_value=100000, value=12000, step=1000, key='opt_per_lot')
            atm_strike = int(round(nf_cc / 50.0) * 50) if nf_cc > 0 else 0
            opt_side = 'ATM CE (Test)' if nf_test_sig == 'TEST BUY' else ('ATM PE (Test)' if nf_test_sig == 'TEST SELL' else 'No Test Signal')
            opt_lots = int(opt_cap // max(opt_per_lot, 1))
            ref_sl_pts = round(nf_cc * cap_frac, 1) if nf_cc > 0 else 0.0
            ref_tg_pts = round(ref_sl_pts * 2.0, 1)
            st.info(
                f"ATM Strike: **{atm_strike if atm_strike else 'N/A'}** ({opt_side}) | Possible Lots: **{opt_lots}** (within Rs.{opt_cap:,.0f} @ max Rs.{opt_per_lot:,.0f}/lot)\n\n"
                f"Test Stop-Loss / Target Reference (Spot/Fut basis): **~{ref_sl_pts} pts SL / ~{ref_tg_pts} pts Target (1:2)** (Option premium test reference only)"
            )

        with box_fut:
            st.markdown('### Nifty Futures Test (Separate)')
            fut_cap = st.number_input('Futures Capital (Rs.)', min_value=50000, max_value=5000000, value=200000, step=10000, key='fut_test_cap')
            fut_per_lot = st.number_input('Approx. Margin per Futures Lot (Rs.)', min_value=50000, max_value=1000000, value=180000, step=5000, key='fut_per_lot')
            fut_lots = int(fut_cap // max(fut_per_lot, 1))
            st.info(f"Contract Lot Size: **65** | Possible Futures Lots: **{fut_lots}** (within Rs.{fut_cap:,.0f} @ ~Rs.{fut_per_lot:,.0f}/lot)")

        st.markdown('---')
        st.subheader(f'Next Day Narrow CPR Scanner (Width % <= {next_cpr_max_pct:.2f}%)')
        if next_cpr_rows:
            nc_df = pd.DataFrame(next_cpr_rows)
            nc_narrow = nc_df[nc_df['Width %'] <= next_cpr_max_pct].sort_values('Width %')
            if not nc_narrow.empty:
                st.dataframe(
                    nc_narrow.style.format({'LTP': '{:.2f}', 'Range': '{:.2f}', 'TC': '{:.2f}', 'Pivot': '{:.2f}', 'BC': '{:.2f}', 'Width %': '{:.2f}%'}),
                    width='stretch',
                    hide_index=True
                )
            else:
                st.info(f"No stocks with Next Day CPR Width <= {next_cpr_max_pct:.2f}% right now. Adjust threshold in sidebar if needed.")
