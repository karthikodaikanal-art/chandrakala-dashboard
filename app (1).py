import datetime
import secrets
from urllib.parse import parse_qs, urlsplit
import pytz
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

try:
    from fyers_apiv3 import fyersModel
    FYERS_AVAILABLE = True
except ImportError:
    FYERS_AVAILABLE = False

# --- Page Config ---
st.set_page_config(
    page_title="Chandrakala Karthikeyan - Pro Intraday Dashboard",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = pytz.timezone("Asia/Kolkata")

# --- Strategy Constants ---
CAPITAL = 50000.0
MAX_RISK_PER_TRADE = 1000.0
LEVERAGE = 5.0
RR_RATIO = 2.0
MAX_SL_PCT = 0.006          # 0.60% Max Candle SL Cap
MAX_DIST_20SMA_PCT = 0.30   # 20 SMA-விலிருந்து அதிகபட்சம் 0.30% தூரத்திற்குள் மட்டுமே READY சிக்னல்
S1_BUFFER_PCT = 0.0005      # S1 / R1 Guard-க்கு 0.05% சிறிய buffer
NARROW_CPR_LIMIT = 0.35
WATCHLIST =[ 
    ("NSE:HDFCBANK-EQ", "HDFCBANK", "BANK", "NSE:HDFCBANK"),
    ("NSE:ICICIBANK-EQ", "ICICIBANK", "BANK", "NSE:ICICIBANK"),
    ("NSE:SBIN-EQ", "SBIN", "BANK", "NSE:SBIN"),
    ("NSE:AXISBANK-EQ", "AXISBANK", "BANK", "NSE:AXISBANK"),
    ("NSE:KOTAKBANK-EQ", "KOTAKBANK", "BANK", "NSE:KOTAKBANK"),
    ("NSE:INDUSINDBK-EQ", "INDUSINDBK", "BANK", "NSE:INDUSINDBK"),
    ("NSE:RELIANCE-EQ", "RELIANCE", "ENERGY", "NSE:RELIANCE"),
    ("NSE:NTPC-EQ", "NTPC", "ENERGY", "NSE:NTPC"),
    ("NSE:POWERGRID-EQ", "POWERGRID", "ENERGY", "NSE:POWERGRID"),
    ("NSE:ONGC-EQ", "ONGC", "ENERGY", "NSE:ONGC"),
    ("NSE:COALINDIA-EQ", "COALINDIA", "ENERGY", "NSE:COALINDIA"),
    ("NSE:INFY-EQ", "INFY", "IT", "NSE:INFY"),
    ("NSE:TCS-EQ", "TCS", "IT", "NSE:TCS"),
    ("NSE:HCLTECH-EQ", "HCLTECH", "IT", "NSE:HCLTECH"),
    ("NSE:WIPRO-EQ", "WIPRO", "IT", "NSE:WIPRO"),
    ("NSE:TECHM-EQ", "TECHM", "IT", "NSE:TECHM"),
    ("NSE:M&M-EQ", "M&M", "AUTO", "NSE:M&M"),
    ("NSE:MARUTI-EQ", "MARUTI", "AUTO", "NSE:MARUTI"),
    ("NSE:TATAMOTORS-EQ", "TATAMOTORS", "AUTO", "NSE:TATAMOTORS"),
    ("NSE:SUNPHARMA-EQ", "SUNPHARMA", "PHARMA", "NSE:SUNPHARMA"),
    ("NSE:CIPLA-EQ", "CIPLA", "PHARMA", "NSE:CIPLA"),
    ("NSE:DIVISLAB-EQ", "DIVISLAB", "PHARMA", "NSE:DIVISLAB"),
    ("NSE:LT-EQ", "LT", "INFRA", "NSE:LT"),
    ("NSE:ADANIPORTS-EQ", "ADANIPORTS", "INFRA", "NSE:ADANIPORTS"),
    ("NSE:ADANIENT-EQ", "ADANIENT", "METALS", "NSE:ADANIENT"),
    ("NSE:TATASTEEL-EQ", "TATASTEEL", "METALS", "NSE:TATASTEEL"),
    ("NSE:JSWSTEEL-EQ", "JSWSTEEL", "METALS", "NSE:JSWSTEEL"),
    ("NSE:HINDALCO-EQ", "HINDALCO", "METALS", "NSE:HINDALCO"),
    ("NSE:BAJFINANCE-EQ", "BAJFINANCE", "FINANCE", "NSE:BAJFINANCE"),
    ("NSE:TITAN-EQ", "TITAN", "CONSUMER", "NSE:TITAN"),
    ("NSE:ASIANPAINT-EQ", "ASIANPAINT", "CONSUMER", "NSE:ASIANPAINT"),
    ("NSE:HINDUNILVR-EQ", "HINDUNILVR", "FMCG", "NSE:HINDUNILVR"),
    ("NSE:ITC-EQ", "ITC", "FMCG", "NSE:ITC"),
    ("NSE:ULTRACEMCO-EQ", "ULTRACEMCO", "CEMENT", "NSE:ULTRACEMCO"),
    ("NSE:BHARTIARTL-EQ", "BHARTIARTL", "TELECOM", "NSE:BHARTIARTL"),]

SECTOR_INDICES = {
    "NIFTY 50": "NSE:NIFTY50-INDEX",
    "BANK": "NSE:NIFTYBANK-INDEX",
    "IT": "NSE:NIFTYIT-INDEX",
    "AUTO": "NSE:NIFTYAUTO-INDEX",
    "PHARMA": "NSE:NIFTYPHARMA-INDEX",}
def connect_fyers(client_id, access_token):
    if not FYERS_AVAILABLE:
        st.error("FYERS SDK ஏற்றப்படவில்லை. requirements.txt dependencies-ஐ install செய்யுங்கள்.")
        return False
    if not client_id or not access_token:
        st.error("FYERS App ID மற்றும் Access Token இரண்டையும் உள்ளிடுங்கள்.")
        return False

    try:
        client = fyersModel.FyersModel(
            client_id=client_id, is_async=False, token=access_token, log_level="CRITICAL"
        )
        response = client.quotes(data={"symbols": SECTOR_INDICES["NIFTY 50"]})
        quote_ok = response.get("s") == "ok" and any(
            quote.get("s") == "ok" for quote in response.get("d", [])
        )
    except Exception:
        st.error("FYERS API பதிலைப் பெற முடியவில்லை. மீண்டும் Connect அழுத்துங்கள்.")
        return False
    if not quote_ok:
        code = response.get("code")
        suffix = f" (FYERS code {code})" if isinstance(code, int) else ""
        st.error(
            "NIFTY quote கிடைக்கவில்லை. App ID, Access Token மற்றும் Market Data permission சரிபார்க்கவும்."
            + suffix
        )
        return False
    st.session_state.fyers_connection = (client, secrets.token_hex(16))
    return True


def render_fyers_connection():
    with st.sidebar:
        st.header("FYERS இணைப்பு")
        if not FYERS_AVAILABLE:
            st.error("FYERS SDK ஏற்றப்படவில்லை. requirements.txt dependencies-ஐ install செய்யுங்கள்.")
            return None, ""
        if "fyers_connection" in st.session_state:
            st.success("FYERS இணைக்கப்பட்டது")
            if st.button("Disconnect"):
                st.session_state.pop("fyers_connection")
                st.rerun()
            return st.session_state.fyers_connection

        mode = st.radio("இணைப்பு முறை", ("Access Token", "Generate Access Token"))
        if mode == "Access Token":
            st.session_state.pop("pending_fyers_auth", None)
            with st.form("token_login", clear_on_submit=True):
                client_id = st.text_input("FYERS App ID")
                token = st.text_input("Access Token", type="password")
                submitted = st.form_submit_button("Connect")
            if submitted and connect_fyers(client_id.strip(), token.strip()):
                st.rerun()
        else:
            st.caption("FYERS App-ல் பதிவு செய்த Redirect URI-யை அப்படியே பயன்படுத்துங்கள்.")
            with st.form("auth_start", clear_on_submit=True):
                client_id = st.text_input("FYERS App ID")
                app_secret = st.text_input("App Secret", type="password")
                redirect_uri = st.text_input("Registered Redirect URI")
                submitted = st.form_submit_button("Prepare FYERS login")
            if submitted:
                st.session_state.pop("pending_fyers_auth", None)
                client_id, app_secret, redirect_uri = (
                    client_id.strip(), app_secret.strip(), redirect_uri.strip()
                )
                try:
                    uri = urlsplit(redirect_uri)
                    redirect_ok = bool(uri.hostname) and not (uri.username or uri.password or uri.fragment) and (
                        uri.scheme == "https" or (uri.scheme == "http" and uri.hostname in ("localhost", "127.0.0.1"))
                    )
                except ValueError:
                    redirect_ok = False
                if client_id and app_secret and redirect_ok:
                    state = secrets.token_urlsafe(24)
                    auth = fyersModel.SessionModel(
                        client_id=client_id, secret_key=app_secret, redirect_uri=redirect_uri,
                        response_type="code", grant_type="authorization_code", state=state,
                    )
                    st.session_state.pending_fyers_auth = (client_id, state, auth)
                else:
                    st.error("App ID, App Secret மற்றும் பதிவு செய்த Redirect URI தேவை.")

            pending = st.session_state.get("pending_fyers_auth")
            if pending:
                client_id, expected_state, auth = pending
                st.link_button("Open FYERS login", auth.generate_authcode())
                with st.form("auth_finish", clear_on_submit=True):
                    redirect = st.text_input("FYERS login முடிந்த பின் வந்த முழு Redirect URL", type="password")
                    submitted = st.form_submit_button("Generate token & connect")
                if submitted:
                    try:
                        params = parse_qs(urlsplit(redirect.strip()).query)
                        returned_state = params.get("state", [""])[0]
                        code = params.get("auth_code", [""])[0]
                    except ValueError:
                        returned_state, code = "", ""
                    if not code or not secrets.compare_digest(returned_state.encode(), expected_state.encode()):
                        st.error("இந்த login-க்கு உரிய Redirect URL தேவை. FYERS login முடிந்த பின் வந்த URL-ஐப் பயன்படுத்துங்கள்.")
                    else:
                        st.session_state.pop("pending_fyers_auth", None)
                        try:
                            auth.set_token(code)
                            result = auth.generate_token()
                            token = result.get("access_token", "")
                        except Exception:
                            token = ""
                        if not token:
                            st.error("Token உருவாகவில்லை. Prepare FYERS login மூலம் மறுபடியும் தொடங்குங்கள்.")
                        elif connect_fyers(client_id, token):
                            st.rerun()
                if st.button("Cancel token setup"):
                    st.session_state.pop("pending_fyers_auth", None)
                    st.rerun()
        return None, ""


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.mask((avg_gain > 0) & (avg_loss == 0), 100)


def compute_kgs_cpr(prev_high: float, prev_low: float, prev_close: float):
    pivot = (prev_high + prev_low + prev_close) / 3.0
    bc = (prev_high + prev_low) / 2.0
    tc = (pivot - bc) + pivot
    cpr_top = max(tc, bc)
    cpr_bot = min(tc, bc)
    cpr_width_pct = ((cpr_top - cpr_bot) / pivot) * 100.0 if pivot > 0 else 0.0
    return pivot, cpr_top, cpr_bot, round(cpr_width_pct, 2)


def compute_camarilla_levels(prev_high: float, prev_low: float, prev_close: float):
    rng = prev_high - prev_low
    r1 = prev_close + rng * (1.1 / 12.0)
    s1 = prev_close - rng * (1.1 / 12.0)
    s2 = prev_close - rng * (1.1 / 6.0)
    s3 = prev_close - rng * (1.1 / 4.0)
    return round(r1, 2), round(s1, 2), round(s2, 2), round(s3, 2)


def compute_first_hit_sl(
    side: str,
    entry_price: float,
    sma20_val: float,
    r1_val: float,
    s1_val: float,
):
    """
    First-Hit Strict SL:
    S1/R1 Guard, 20 SMA, மற்றும் 0.60% Max Cap ஆகியவற்றில்
    எது முதலில் (closest / first-hit) வருகிறதோ அந்த SL-ஐத் தேர்ந்தெடுக்கும்.
    """
    cap_pct = MAX_SL_PCT
    if side == "SELL":
        cap_sl = entry_price * (1.0 + cap_pct)
        s1_guard = s1_val * (1.0 + S1_BUFFER_PCT) if s1_val > entry_price else cap_sl
        candidates = {
            "20 SMA": sma20_val if sma20_val > entry_price else cap_sl,
            "S1 Guard": s1_guard,
            "0.60% Cap": cap_sl,
        }
        chosen_rule = min(candidates, key=lambda k: candidates[k])
        sl_price = round(candidates[chosen_rule], 2)
        risk_pts = max(0.05, sl_price - entry_price)
        return sl_price, risk_pts, chosen_rule

    cap_sl = entry_price * (1.0 - cap_pct)
    r1_guard = r1_val * (1.0 - S1_BUFFER_PCT) if r1_val < entry_price else cap_sl
    candidates = {
        "20 SMA": sma20_val if sma20_val < entry_price else cap_sl,
        "R1 Guard": r1_guard,
        "0.60% Cap": cap_sl,
    }
    chosen_rule = max(candidates, key=lambda k: candidates[k])
    sl_price = round(candidates[chosen_rule], 2)
    risk_pts = max(0.05, entry_price - sl_price)
    return sl_price, risk_pts, chosen_rule


def fetch_history_df(fyers, symbol: str, resolution: str, days_back: int) -> pd.DataFrame:
    if fyers is None:
        return pd.DataFrame()
    now_ist = datetime.datetime.now(IST)
    range_to = now_ist.strftime("%Y-%m-%d")
    range_from = (now_ist - datetime.timedelta(days=days_back)).strftime("%Y-%m-%d")
    payload = {
        "symbol": symbol,
        "resolution": resolution,
        "date_format": "1",
        "range_from": range_from,
        "range_to": range_to,
        "cont_flag": "1",
    }
    try:
        resp = fyers.history(data=payload)
        candles = resp.get("candles", [])
        if not candles:
            return pd.DataFrame()
        df = pd.DataFrame(candles, columns=["ts", "open", "high", "low", "close", "volume"])
        df["dt"] = pd.to_datetime(df["ts"], unit="s", utc=True).dt.tz_convert(IST)
        return df
    except Exception:
        return pd.DataFrame()


def classify_oi_signal(price_chg_pct: float, oi_chg_pct: float) -> str:
    if price_chg_pct > 0 and oi_chg_pct > 0:
        return "Long Buildup"
    if price_chg_pct > 0 and oi_chg_pct < 0:
        return "Short Covering"
    if price_chg_pct < 0 and oi_chg_pct > 0:
        return "Short Buildup"
    if price_chg_pct < 0 and oi_chg_pct < 0:
        return "Long Unwinding"
    return "Neutral"


def classify_tf_trend(df: pd.DataFrame) -> str:
    if df.empty or len(df) < 20:
        return "N/A"
    close = df["close"]
    last_c = float(close.iloc[-1])
    sma20 = float(close.rolling(20).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(df) >= 50 else sma20
    if last_c > sma20 and sma20 >= sma50:
        return "Bullish"
    if last_c < sma20 and sma20 <= sma50:
        return "Bearish"
    return "Sideways"


@st.cache_data(ttl=45, max_entries=64, show_spinner=False)
def get_sector_snapshot(_fyers, connection_key):
    results = {}
    if _fyers is None:
        return {k: None for k in SECTOR_INDICES}
    try:
        symbols = ",".join(SECTOR_INDICES.values())
        resp = _fyers.quotes(data={"symbols": symbols})
        quote_map = {}
        for item in resp.get("d", []):
            v = item.get("v", {})
            if item.get("s") == "ok" and v.get("chp") is not None:
                quote_map[item.get("n")] = round(float(v["chp"]), 2)
        for name, sym in SECTOR_INDICES.items():
            results[name] = quote_map.get(sym)
    except Exception:
        for name in SECTOR_INDICES:
            results[name] = None
    return results


@st.cache_data(ttl=55, max_entries=64, show_spinner=False)
def scan_all_stocks(_fyers, connection_key, futures_month):
    rows = []
    if _fyers is None:
        return pd.DataFrame()

    eq_symbols = [item[0] for item in WATCHLIST]
    quote_data = {}

    try:
        resp = _fyers.quotes(data={"symbols": ",".join(eq_symbols)})
        for item in resp.get("d", []):
            if item.get("s") == "ok":
                quote_data[item.get("n")] = item.get("v", {})
    except Exception:
        pass

    now_ist = datetime.datetime.now(IST)
    for eq_sym, short_name, sector, fut_sym in WATCHLIST:
        df_5m = fetch_history_df(_fyers, eq_sym, "5", 10)
        if df_5m.empty:
            continue
        df_5m = df_5m.loc[
            df_5m["dt"] + pd.Timedelta(minutes=5) <= now_ist
        ].sort_values("dt").drop_duplicates("dt").copy()
        if len(df_5m) < 205:
            continue

        df_5m["sma20"] = df_5m["close"].rolling(20).mean()
        df_5m["sma50"] = df_5m["close"].rolling(50).mean()
        df_5m["sma200"] = df_5m["close"].rolling(200).mean()
        df_5m["rsi"] = compute_rsi(df_5m["close"], 14)

        df_5m["date_only"] = df_5m["dt"].dt.date
        unique_dates = sorted(df_5m["date_only"].unique())
        if len(unique_dates) < 2:
            continue

        prev_day = unique_dates[-2]
        today_day = unique_dates[-1]
        prev_df = df_5m[df_5m["date_only"] == prev_day]
        today_df = df_5m[df_5m["date_only"] == today_day]
        if prev_df.empty or today_df.empty:
            continue

        prev_hi = float(prev_df["high"].max())
        prev_lo = float(prev_df["low"].min())
        prev_cl = float(prev_df["close"].iloc[-1])
        pivot, cpr_top, cpr_bot, cpr_pct = compute_kgs_cpr(prev_hi, prev_lo, prev_cl)
        cpr_tag = "Narrow" if cpr_pct <= NARROW_CPR_LIMIT else "Wide"
        r1_val, s1_val, s2_val, s3_val = compute_camarilla_levels(prev_hi, prev_lo, prev_cl)

        last_row = today_df.iloc[-1]
        close_5m = float(last_row["close"])
        candle_time = (last_row["dt"] + pd.Timedelta(minutes=5)).strftime("%H:%M")
        sma20_val = float(last_row["sma20"])
        sma50_val = float(last_row["sma50"])
        sma200_val = float(last_row["sma200"])
        rsi_val = round(float(last_row["rsi"]), 1)

        sma200_pos = "Above 200 SMA" if close_5m > sma200_val else "Below 200 SMA"
        dist_20sma_pct = abs(close_5m - sma20_val) / sma20_val * 100.0 if sma20_val > 0 else 99.0
        near_20sma = dist_20sma_pct <= MAX_DIST_20SMA_PCT

        q_eq = quote_data.get(eq_sym, {})
        day_pct = round(float(q_eq.get("chp", ((close_5m - prev_cl) / prev_cl) * 100.0)), 2)

        close_time = last_row["dt"] + pd.Timedelta(minutes=5)
        active = (
            close_time.date() == now_ist.date()
            and datetime.time(9, 15) <= now_ist.time() < datetime.time(15, 6)
            and datetime.time(9, 15) <= close_time.time() <= datetime.time(15, 5)
        )
        bullish_setup = (
            close_5m > max(sma20_val, sma50_val, sma200_val, cpr_top, prev_hi)
            and rsi_val >= 55
        )
        bearish_setup = (
            close_5m < min(sma20_val, sma50_val, sma200_val, cpr_bot, prev_lo)
            and rsi_val <= 45
        )
        day_oi_pct, oi_sig = None, "N/A"
        if active and cpr_tag == "Narrow" and (bullish_setup or bearish_setup):
            fut_sym = fut_sym + futures_month + "FUT"
            try:
                response = _fyers.depth(data={"symbol": fut_sym, "ohlcv_flag": 1})
                depth = response.get("d", {}).get(fut_sym, {})
                oi_now, oi_prev = float(depth["oi"]), float(depth["pdoi"])
                futures_change = float(depth["chp"])
                if response.get("s") == "ok" and depth.get("oiflag") and oi_now > 0 and oi_prev > 0:
                    oi_change = (oi_now - oi_prev) / oi_prev * 100
                    day_oi_pct = round(oi_change, 2)
                    oi_sig = classify_oi_signal(futures_change, oi_change)
            except (KeyError, AttributeError, TypeError, ValueError, OSError):
                pass

        bullish_align = bullish_setup and oi_sig in ("Long Buildup", "Short Covering")
        bearish_align = bearish_setup and oi_sig in ("Short Buildup", "Long Unwinding")

        if bullish_align:
            trend = "Aligned Bullish"
            sl_price, risk_pts, sl_rule = compute_first_hit_sl(
                "BUY", close_5m, sma20_val, r1_val, s1_val
            )
            target_price = round(close_5m + (risk_pts * RR_RATIO), 2)
            signal = "BUY READY" if near_20sma else "BUY EXTENDED"
        elif bearish_align:
            trend = "Aligned Bearish"
            sl_price, risk_pts, sl_rule = compute_first_hit_sl(
                "SELL", close_5m, sma20_val, r1_val, s1_val
            )
            target_price = round(close_5m - (risk_pts * RR_RATIO), 2)
            signal = "SELL READY" if near_20sma else "SELL EXTENDED"
        else:
            trend = "Neutral / Wait"
            sl_price = round(sma20_val, 2)
            risk_pts = max(0.05, abs(close_5m - sl_price))
            target_price = close_5m
            sl_rule = "20 SMA"
            signal = "WATCH"

        qty_by_risk = int(MAX_RISK_PER_TRADE // risk_pts)
        qty_by_margin = int((CAPITAL * LEVERAGE) // close_5m)
        qty = min(qty_by_risk, qty_by_margin) if signal != "WATCH" else 0

        move_status = (
            f"Near 20 SMA ({dist_20sma_pct:.2f}%)"
            if near_20sma
            else f"Away 20 SMA ({dist_20sma_pct:.2f}%)"
        )

        rows.append({
            "Symbol": eq_sym,
            "Stock": short_name,
            "Sector": sector,
            "5m Close": round(close_5m, 2),
            "Candle": candle_time,
            "Day %": day_pct,
            "Futures OI Signal": oi_sig,
            "Day OI %": day_oi_pct,
            "CPR %": cpr_pct,
            "CPR": cpr_tag,
            "Prev Hi": round(prev_hi, 2),
            "Prev Lo": round(prev_lo, 2),
            "S1": s1_val,
            "200 SMA": sma200_pos,
            "Trend": trend,
            "5m RSI": rsi_val,
            "Entry": round(close_5m, 2),
            "SL": sl_price,
            "SL Rule": sl_rule,
            "Target": target_price,
            "Qty": qty,
            "Move Status": move_status,
            "Signal": signal,
        })

    return pd.DataFrame(rows)


@st.cache_data(ttl=120, max_entries=128, show_spinner=False)
def get_selected_stock_mtf(_fyers, eq_sym: str, connection_key):
    """தேர்ந்தெடுக்கப்பட்ட அந்த ஒரு ஸ்டாக்குக்கு மட்டும் Monthly, Weekly, Daily, Hourly, 15m நிலை & சார்ட் எடுக்கும்."""
    df_day = fetch_history_df(_fyers, eq_sym, "D", 450)
    df_60m = fetch_history_df(_fyers, eq_sym, "60", 60)
    df_15m = fetch_history_df(_fyers, eq_sym, "15", 20)

    daily_trend = classify_tf_trend(df_day)
    hourly_trend = classify_tf_trend(df_60m)
    m15_trend = classify_tf_trend(df_15m)

    if not df_day.empty:
        df_w = df_day.set_index("dt").resample("W-FRI").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
        ).dropna().reset_index()
        df_m = df_day.set_index("dt").resample("ME").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
        ).dropna().reset_index()
        weekly_trend = classify_tf_trend(df_w)
        monthly_trend = classify_tf_trend(df_m)
    else:
        weekly_trend = "N/A"
        monthly_trend = "N/A"

    mtf_summary = {
        "Monthly": monthly_trend,
        "Weekly": weekly_trend,
        "Daily": daily_trend,
        "Hourly": hourly_trend,
        "15m": m15_trend,
    }
    return mtf_summary, df_15m


# ================= HEADER UI =================
st.caption("ராவண கார்த்திக் | Live Intraday Scanner & MTF Confirmation")
st.markdown(
    "<h1 style='color:#10b981; margin-bottom:0;'>சந்திரகலா கார்த்திகேயன் - Live Intraday Master Dashboard</h1>",
    unsafe_allow_html=True,
)
st.markdown(
    "**Rules:** KGS Narrow CPR (`<= 0.35%`) + Prev Day High/Low | **Confirmed 5m Close + Near 20 SMA (`<= 0.30%`) + 20/50/200 SMA & RSI** | "
    "**First-Hit Strict SL (S1/R1 Guard, 20 SMA, 0.60% Cap) + 1:2 RR** | `ACTIVE (09:15 - 15:05 IST)`"
)

fyers, connection_key = render_fyers_connection()
if fyers is None:
    st.info("FYERS-ஐ இணைக்க இடதுபுற sidebar-ஐத் திறந்து Connect அழுத்துங்கள்.")
    st.stop()

if st.button("Refresh Live Market Data"):
    _, connection_key = st.session_state.fyers_connection = (fyers, secrets.token_hex(16))

now_ist = datetime.datetime.now(IST)
current_month = now_ist.date().replace(day=1)
next_month = (current_month + datetime.timedelta(days=32)).replace(day=1)
futures_month = st.sidebar.selectbox("Futures contract", (current_month, next_month), format_func=lambda d: d.strftime("%b %Y"))
futures_month = futures_month.strftime("%y%b").upper()
st.caption("Futures OI என்பது முந்தைய நாள் OI-க்கு எதிரான மாற்றம். OI உறுதிப்படுத்தப்பட்ட stocks-க்கு மட்டுமே READY / EXTENDED.")

# --- Sector Strip ---
sectors = get_sector_snapshot(fyers, connection_key)
s_cols = st.columns(5)
for idx, (sec_name, chg) in enumerate(sectors.items()):
    with s_cols[idx]:
        st.metric(label=sec_name, value=f"{chg:+.2f}%" if chg is not None else "N/A")

st.divider()

# --- Scanner Table ---
df_scan = scan_all_stocks(fyers, connection_key, futures_month)

total_scanned = len(df_scan)
narrow_count = int((df_scan["CPR"] == "Narrow").sum()) if not df_scan.empty else 0
ready_count = (
    int(df_scan["Signal"].isin(["BUY READY", "SELL READY"]).sum())
    if not df_scan.empty
    else 0
)

m1, m2, m3 = st.columns(3)
m1.metric("Scanned (35 F&O)", total_scanned)
m2.metric("Narrow CPR", narrow_count)
m3.metric("Actionable Signals (Near 20 SMA)", ready_count)

f1, f2, f3 = st.columns(3)
with f1:
    only_narrow = st.checkbox("Only Narrow CPR", value=True)
with f2:
    only_ready = st.checkbox("Only BUY / SELL READY (Near 20 SMA)", value=True)
with f3:
    include_extended = st.checkbox("Include Extended Moves", value=False)

if not df_scan.empty:
    filtered = df_scan.copy()
    if only_narrow:
        filtered = filtered[filtered["CPR"] == "Narrow"]
    if only_ready and not include_extended:
        filtered = filtered[filtered["Signal"].isin(["BUY READY", "SELL READY"])]
    elif only_ready and include_extended:
        filtered = filtered[
            filtered["Signal"].isin(["BUY READY", "SELL READY", "BUY EXTENDED", "SELL EXTENDED"])
        ]

    display_cols = [
        "Stock", "Sector", "5m Close", "Candle", "Day %", "Futures OI Signal",
        "Day OI %", "CPR %", "CPR", "Prev Hi", "Prev Lo",
        "S1", "200 SMA", "Trend", "5m RSI", "Entry", "SL", "SL Rule",
        "Target", "Qty", "Move Status", "Signal",
    ]
    st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)

    # --- Tap to Copy Stock Name ---
    st.subheader("Tap to Copy Stock Name (for Fyers Chart):")
    copy_df = filtered if not filtered.empty else df_scan.head(6)
    copy_cols = st.columns(min(4, max(1, len(copy_df))))
    for i, (_, r) in enumerate(copy_df.head(8).iterrows()):
        with copy_cols[i % len(copy_cols)]:
            st.caption(f"{r['Signal']} | SL: {r['SL Rule']}")
            st.code(r["Stock"], language=None)
else:
    st.info("தற்போது காட்ட சிக்னல்கள் இல்லை அல்லது சந்தை தரவு ஏற்றப்படுகிறது.")

st.divider()

# ================= SELECTED STOCK HIGHER TIMEFRAME & 15M CHART =================
st.subheader("Selected Stock: Higher Timeframe நிலை (Monthly / Weekly / Daily / Hourly) & 15m Chart")

stock_options = [item[1] for item in WATCHLIST]
default_idx = 0
if not df_scan.empty:
    ready_rows = df_scan[df_scan["Signal"].isin(["BUY READY", "SELL READY"])]
    if not ready_rows.empty:
        first_ready = ready_rows.iloc[0]["Stock"]
        if first_ready in stock_options:
            default_idx = stock_options.index(first_ready)

selected_short = st.selectbox("Select Stock for MTF & 15m Chart", stock_options, index=default_idx)
selected_eq_sym = next(item[0] for item in WATCHLIST if item[1] == selected_short)

if fyers is not None:
    mtf_info, df_15m = get_selected_stock_mtf(fyers, selected_eq_sym, connection_key)

    tf_cols = st.columns(5)
    for idx, (tf_label, tf_state) in enumerate(mtf_info.items()):
        with tf_cols[idx]:
            st.metric(label=tf_label, value=tf_state)

    if not df_15m.empty:
        df_15m = df_15m.copy()
        df_15m["SMA20"] = df_15m["close"].rolling(20).mean()
        df_15m["SMA50"] = df_15m["close"].rolling(50).mean()
        df_15m["SMA200"] = df_15m["close"].rolling(200).mean()

        plot_df = df_15m.tail(80)
        fig = go.Figure()
        fig.add_trace(
            go.Candlestick(
                x=plot_df["dt"],
                open=plot_df["open"],
                high=plot_df["high"],
                low=plot_df["low"],
                close=plot_df["close"],
                name="15m Price",
            )
        )
        fig.add_trace(go.Scatter(x=plot_df["dt"], y=plot_df["SMA20"], mode="lines", name="20 SMA"))
        fig.add_trace(go.Scatter(x=plot_df["dt"], y=plot_df["SMA50"], mode="lines", name="50 SMA"))
        fig.add_trace(go.Scatter(x=plot_df["dt"], y=plot_df["SMA200"], mode="lines", name="200 SMA"))

        fig.update_layout(
            title=f"{selected_short} - 15-Minute Intraday Chart (20 / 50 / 200 SMA)",
            xaxis_rangeslider_visible=False,
            height=450,
            margin=dict(l=10, r=10, t=40, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)
