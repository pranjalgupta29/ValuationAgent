"""ValuationAgent — local stock valuation dashboard with Zerodha Kite integration."""

import json
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Optional

import streamlit as st

st.set_page_config(
    page_title="ValuationAgent",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

from checkpoints import all_checkpoints, delete_checkpoint, get_checkpoint, set_checkpoint
from data_fetcher import fetch_stock_data, invalidate_cache
from kite_auth import (
    build_kite_from_token,
    exchange_token,
    get_authenticated_kite,
    get_login_url,
    logout,
    open_login_browser,
)
from symbol_mapper import normalize_manual_ticker, to_yfinance_ticker
from valuation import score_stock

MANUAL_FILE = Path("manual_tickers.json")

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown(
    """
<style>
    html, body, [data-testid="stAppViewContainer"] { background:#0d1117; }
    [data-testid="stSidebar"] { background:#0d1117; border-right:1px solid #30363d; }
    [data-testid="stSidebar"] * { color:#c9d1d9; }
    h1, h2, h3 { color:#e6edf3 !important; }

    .card {
        background:#161b22;
        border:1px solid #30363d;
        border-radius:10px;
        padding:18px 20px;
        margin-bottom:14px;
    }
    .card-header {
        display:flex;
        justify-content:space-between;
        align-items:flex-start;
        margin-bottom:14px;
    }
    .ticker { font-size:20px; font-weight:700; color:#e6edf3; }
    .company { color:#8b949e; font-size:13px; margin-left:8px; }
    .sector  { color:#6e7681; font-size:11px; margin-left:6px; }

    .badge {
        display:inline-block;
        padding:4px 12px;
        border-radius:5px;
        font-size:12px;
        font-weight:700;
        color:#0d1117;
    }
    .metric-grid {
        display:grid;
        gap:10px;
        margin-bottom:12px;
    }
    .g4 { grid-template-columns:repeat(4,1fr); }
    .g5 { grid-template-columns:repeat(5,1fr); }
    .g3 { grid-template-columns:repeat(3,1fr); }
    .lbl { color:#8b949e; font-size:10px; text-transform:uppercase; letter-spacing:.5px; }
    .val { color:#e6edf3; font-size:15px; font-weight:600; margin-top:2px; }
    .val-green { color:#00d395; }
    .val-red   { color:#ff6b6b; }
    .divider   { border-top:1px solid #30363d; margin:12px 0; }
    .cp-row    { color:#8b949e; font-size:12px; }
    .cp-note   { color:#6e7681; font-size:11px; font-style:italic; }
</style>
""",
    unsafe_allow_html=True,
)

# ── Helpers ───────────────────────────────────────────────────────────────────


def _html(s: str) -> None:
    """Render HTML safely: strips per-line indentation so Markdown never treats it as a code block."""
    clean = "\n".join(line.lstrip() for line in textwrap.dedent(s).splitlines() if line.strip())
    st.markdown(clean, unsafe_allow_html=True)


def load_manual() -> list[str]:
    if MANUAL_FILE.exists():
        try:
            return json.loads(MANUAL_FILE.read_text())
        except Exception:
            pass
    return []


def save_manual(tickers: list[str]) -> None:
    MANUAL_FILE.write_text(json.dumps(tickers))


def fmt_price(v: Optional[float]) -> str:
    return f"₹{v:,.2f}" if v is not None else "N/A"


def fmt_mcap(v: Optional[float]) -> str:
    if v is None:
        return "N/A"
    if v >= 1e12:
        return f"₹{v/1e12:.2f}T"
    if v >= 1e9:
        return f"₹{v/1e9:.2f}B"
    if v >= 1e7:
        return f"₹{v/1e7:.1f}Cr"
    return f"₹{v/1e5:.1f}L"


def fmt_pct(v: Optional[float], decimals: int = 2) -> str:
    return f"{v:.{decimals}f}%" if v is not None else "N/A"


def _week52_bar(pos: float, low: float, high: float, cur: float) -> str:
    pct = max(0, min(100, int(pos * 100)))
    return f"""
    <div style="margin-top:10px">
      <div style="display:flex;justify-content:space-between;color:#8b949e;font-size:10px;margin-bottom:4px">
        <span>52W LOW {fmt_price(low)}</span>
        <span style="color:#58a6ff;font-weight:600">{fmt_price(cur)} &nbsp;({pct}%)</span>
        <span>52W HIGH {fmt_price(high)}</span>
      </div>
      <div style="background:#30363d;border-radius:3px;height:6px;position:relative;overflow:visible">
        <div style="background:linear-gradient(90deg,#1f6feb,#58a6ff);height:6px;
                    width:{pct}%;border-radius:3px 0 0 3px;"></div>
        <div style="position:absolute;top:-4px;left:{pct}%;transform:translateX(-50%);
                    width:14px;height:14px;background:#58a6ff;border-radius:50%;
                    border:2px solid #0d1117;"></div>
      </div>
    </div>"""


def _factor_pills(factors: list) -> str:
    pills = []
    for metric, val, delta, label in factors:
        if delta > 0:
            bg, fg = "#0d4a1f", "#56d364"
        elif delta < 0:
            bg, fg = "#4a0d0d", "#ff6b6b"
        else:
            bg, fg = "#1c2128", "#8b949e"
        pills.append(
            f'<span style="background:{bg};color:{fg};padding:2px 8px;border-radius:4px;'
            f'font-size:11px;margin-right:4px;display:inline-block;margin-bottom:3px">'
            f'<b>{metric}</b> {val} — {label}</span>'
        )
    return "".join(pills)


def render_card(holding: dict, yf: dict, v: dict) -> None:
    symbol     = holding["tradingsymbol"]
    company    = yf.get("company_name", symbol)
    sector     = yf.get("sector", "Unknown")
    cur        = holding.get("last_price") or yf.get("current_price") or 0
    avg        = holding.get("average_price", 0)
    qty        = holding.get("quantity", 0)
    pnl        = holding.get("pnl", 0)
    is_manual  = holding.get("_is_manual", False)
    pnl_pct    = ((cur - avg) / avg * 100) if avg else 0

    verdict      = v["verdict"]
    vcolor       = v["verdict_color"]
    pe           = yf.get("pe_ratio")
    pb           = yf.get("pb_ratio")
    peg          = yf.get("peg_ratio")
    ev           = yf.get("ev_ebitda")
    div          = yf.get("dividend_yield")
    mcap         = yf.get("market_cap")
    w52h         = yf.get("week52_high")
    w52l         = yf.get("week52_low")
    w52p         = v.get("week52_position")
    sector_pe    = v.get("sector_avg_pe")

    def _v(x, d=2):
        return f"{x:.{d}f}" if x is not None else "N/A"

    pnl_color = "#00d395" if pnl >= 0 else "#ff6b6b"
    pnl_sign  = "+" if pnl >= 0 else ""

    # ── Checkpoint row ─────────────────────────────────────────────
    cp = get_checkpoint(symbol)
    cp_html = ""
    if cp:
        rec = ((cur - cp["price"]) / cp["price"] * 100) if cp["price"] else 0
        rc  = "#00d395" if rec >= 0 else "#ff6b6b"
        rs  = "+" if rec >= 0 else ""
        cp_html = f"""
        <div class="divider"></div>
        <div class="cp-row">
          <span style="color:#8b949e">📌 Checkpoint</span>&nbsp;
          <span style="color:#e6edf3">₹{cp['price']:,.2f}</span>&nbsp;
          <span style="color:#6e7681">on {cp['date']}</span>&nbsp;
          <span style="color:{rc};font-weight:600">{rs}{rec:.2f}% recovery</span>
          {'&nbsp;<span class="cp-note">' + cp["note"] + '</span>' if cp.get("note") else ""}
        </div>"""

    # ── 52W bar ────────────────────────────────────────────────────
    bar_html = _week52_bar(w52p, w52l, w52h, cur) if (w52h and w52l and w52p is not None) else ""

    # ── Holdings vs watchlist-only rows ──────────────────────────
    price_row = ""
    if not is_manual:
        price_row = f"""
        <div class="metric-grid g4">
          <div><div class="lbl">Current Price</div><div class="val">{fmt_price(cur)}</div></div>
          <div><div class="lbl">Avg Buy Price</div><div class="val">{fmt_price(avg)}</div></div>
          <div><div class="lbl">Quantity</div><div class="val">{qty:,}</div></div>
          <div>
            <div class="lbl">Unrealized P&L</div>
            <div class="val" style="color:{pnl_color}">
              {pnl_sign}₹{abs(pnl):,.2f}<br>
              <span style="font-size:12px">{pnl_sign}{pnl_pct:.2f}%</span>
            </div>
          </div>
        </div>"""
    else:
        price_row = f"""
        <div class="metric-grid g3">
          <div><div class="lbl">Current Price</div><div class="val">{fmt_price(cur)}</div></div>
          <div><div class="lbl">52W High</div><div class="val">{fmt_price(w52h)}</div></div>
          <div><div class="lbl">52W Low</div><div class="val">{fmt_price(w52l)}</div></div>
        </div>"""

    html = f"""
    <div class="card">
      <div class="card-header">
        <div>
          <span class="ticker">{symbol}</span>
          <span class="company">{company}</span>
          <span class="sector">{sector}</span>
        </div>
        <span class="badge" style="background:{vcolor}">{verdict}</span>
      </div>

      {price_row}

      <div class="metric-grid g5">
        <div>
          <div class="lbl">P/E (TTM)</div>
          <div class="val">{_v(pe)}</div>
          <div style="color:#6e7681;font-size:10px">Sector avg: {_v(sector_pe, 0)}</div>
        </div>
        <div><div class="lbl">P/B</div><div class="val">{_v(pb)}</div></div>
        <div><div class="lbl">PEG</div><div class="val">{_v(peg)}</div></div>
        <div><div class="lbl">EV/EBITDA</div><div class="val">{_v(ev, 1)}</div></div>
        <div>
          <div class="lbl">Div Yield</div>
          <div class="val">{_v(div*100) + '%' if div else 'N/A'}</div>
        </div>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;
                  color:#6e7681;font-size:11px;margin-top:4px">
        <span>Market Cap: {fmt_mcap(mcap)}</span>
        <span>Valuation Score: <b style="color:#e6edf3">{v['score']:+d}</b>
              &nbsp;({v['metrics_scored']} metrics)</span>
      </div>

      {bar_html}
      {cp_html}
    </div>"""

    _html(html)

    # ── Factor breakdown expander ──────────────────────────────────
    if v.get("factors"):
        with st.expander("Valuation breakdown", expanded=False):
            _html(_factor_pills(v["factors"]))

    # ── Checkpoint buttons ─────────────────────────────────────────
    c1, c2 = st.columns([1, 4])
    with c1:
        if cp:
            if st.button("Remove checkpoint", key=f"rm_{symbol}"):
                delete_checkpoint(symbol)
                st.rerun()
        else:
            if st.button("📌 Set checkpoint", key=f"cp_{symbol}"):
                st.session_state[f"cpform_{symbol}"] = True

    if st.session_state.get(f"cpform_{symbol}"):
        with st.form(key=f"form_{symbol}"):
            note_in = st.text_input("Note (optional)", placeholder="e.g. Post-earnings dip")
            if st.form_submit_button("Save"):
                set_checkpoint(symbol, cur, note_in)
                st.session_state[f"cpform_{symbol}"] = False
                st.rerun()
            if st.form_submit_button("Cancel"):
                st.session_state[f"cpform_{symbol}"] = False
                st.rerun()


# ── Sidebar ───────────────────────────────────────────────────────────────────


def sidebar():
    with st.sidebar:
        _html("<h2 style='margin-bottom:0;color:#e6edf3'>📈 ValuationAgent</h2>")
        st.caption("Local stock valuation tracker")
        st.divider()

        # ── Auth ──────────────────────────────────────────────────
        if st.session_state.get("kite") is None:
            st.subheader("Zerodha Kite")

            step = st.session_state.get("auth_step", "idle")

            if step == "idle":
                st.info("Connect your Kite account to import holdings automatically.")
                if st.button("🔑  Login with Kite", type="primary", use_container_width=True):
                    try:
                        url = open_login_browser()
                        st.session_state["auth_step"] = "waiting"
                        st.session_state["login_url"] = url
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not build login URL: {e}")

            elif step == "waiting":
                url = st.session_state.get("login_url", "")
                st.markdown(
                    f"""**Steps:**
1. Complete Kite login in the browser
   _(browser should have opened — if not, [click here]({url}))_
2. After login you'll land on `http://127.0.0.1`
   (browser may say "can't connect" — that's fine)
3. Copy the `request_token=` value from the URL bar
4. Paste it below and click **Authenticate**""",
                    unsafe_allow_html=True,
                )
                rt = st.text_input("request_token", placeholder="abcdef123456...")
                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button("Authenticate", type="primary"):
                        if rt.strip():
                            with st.spinner("Exchanging token…"):
                                try:
                                    token = exchange_token(rt)
                                    kite = build_kite_from_token(token)
                                    st.session_state["kite"] = kite
                                    st.session_state["auth_step"] = "done"
                                    st.success("Connected!")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Auth failed: {e}")
                        else:
                            st.warning("Paste the request_token first.")
                with col_b:
                    if st.button("Cancel"):
                        st.session_state["auth_step"] = "idle"
                        st.rerun()

        else:
            kite = st.session_state["kite"]
            try:
                profile = kite.profile()
                st.success(f"✓ {profile.get('user_name', 'Connected')}")
                st.caption(f"UID: {profile.get('user_id', '')}")
            except Exception:
                st.warning("⚠ Session may have expired — re-login.")

            if st.button("🔄  Refresh All", type="primary", use_container_width=True):
                st.session_state["holdings"] = None
                invalidate_cache()
                st.rerun()

            if st.button("Logout", use_container_width=True):
                logout()
                st.session_state["kite"] = None
                st.session_state["holdings"] = None
                st.session_state["auth_step"] = "idle"
                st.rerun()

        st.divider()

        # ── Manual tickers ────────────────────────────────────────
        st.subheader("Watchlist")
        st.caption("Track any ticker without Kite holdings")
        ticker_input = st.text_input("NSE symbol", placeholder="e.g. TCS or TCS.NS")
        if st.button("Add", use_container_width=True):
            if ticker_input.strip():
                t = normalize_manual_ticker(ticker_input)
                lst = load_manual()
                if t not in lst:
                    lst.append(t)
                    save_manual(lst)
                    st.success(f"Added {t}")
                    st.rerun()
                else:
                    st.info(f"{t} already in watchlist.")

        manual = load_manual()
        if manual:
            st.markdown("---")
            for t in manual:
                ca, cb = st.columns([4, 1])
                ca.markdown(t)
                if cb.button("✕", key=f"del_{t}"):
                    manual.remove(t)
                    save_manual(manual)
                    st.rerun()


# ── Main ──────────────────────────────────────────────────────────────────────


def main():
    # Restore Kite session on first load
    if "kite" not in st.session_state:
        st.session_state["kite"] = get_authenticated_kite()
    if "holdings" not in st.session_state:
        st.session_state["holdings"] = None

    sidebar()

    _html("<h1 style='color:#e6edf3;margin-bottom:4px'>Stock Valuation Dashboard</h1>")

    # ── Collect stocks ────────────────────────────────────────────
    kite     = st.session_state.get("kite")
    holdings = st.session_state.get("holdings")

    if kite and holdings is None:
        with st.spinner("Fetching holdings from Kite…"):
            try:
                raw = kite.holdings()
                holdings = [h for h in raw if h.get("quantity", 0) > 0]
                st.session_state["holdings"] = holdings
            except Exception as e:
                st.error(f"Failed to fetch holdings: {e}. Try re-logging in.")
                st.session_state["kite"] = None
                holdings = []

    holdings = holdings or []

    # Build a unified list: (holding_dict, yf_ticker)
    stocks: list[tuple[dict, str]] = []
    seen_symbols: set[str] = set()

    for h in holdings:
        yf_t = to_yfinance_ticker(h["tradingsymbol"], h.get("exchange", "NSE"))
        h["_yf_ticker"] = yf_t
        h["_is_manual"] = False
        stocks.append((h, yf_t))
        seen_symbols.add(h["tradingsymbol"])

    for t in load_manual():
        base = t.replace(".NS", "").replace(".BO", "")
        if base not in seen_symbols:
            fake = {
                "tradingsymbol": base,
                "exchange":      "NSE" if t.endswith(".NS") else "BSE",
                "quantity":      0,
                "average_price": 0,
                "last_price":    0,
                "pnl":           0,
                "_yf_ticker":    t,
                "_is_manual":    True,
            }
            stocks.append((fake, t))

    if not stocks:
        if kite:
            st.info("No holdings found in your Kite account. Add tickers via the Watchlist in the sidebar.")
        else:
            st.info(
                "Connect your Kite account in the sidebar to import holdings, "
                "or add tickers manually to the Watchlist."
            )
        return

    # ── Filter bar ────────────────────────────────────────────────
    col_f1, col_f2, _ = st.columns([2, 2, 4])
    with col_f1:
        verdict_filter = st.selectbox(
            "Filter verdict",
            ["All", "Undervalued", "Possibly Undervalued", "Fair Value",
             "Possibly Overvalued", "Overvalued", "Insufficient Data"],
        )
    with col_f2:
        sort_by = st.selectbox("Sort by", ["Score ↓", "Score ↑", "P&L ↓", "Name"])

    st.caption(
        f"**{len(stocks)} stocks** | Last refreshed: {datetime.now().strftime('%d %b %Y %H:%M:%S')}"
    )

    # ── Fetch valuation data ───────────────────────────────────────
    with st.spinner("Fetching valuation data…"):
        enriched: list[tuple[dict, dict, dict]] = []
        for holding, yf_t in stocks:
            yf_data = fetch_stock_data(yf_t)
            val     = score_stock(yf_data)
            # Sync current price back to holding if not from Kite
            if holding.get("_is_manual") and yf_data.get("current_price"):
                holding["last_price"] = yf_data["current_price"]
            enriched.append((holding, yf_data, val))

    # ── Apply filter / sort ───────────────────────────────────────
    if verdict_filter != "All":
        enriched = [(h, d, v) for h, d, v in enriched if v["verdict"] == verdict_filter]

    if sort_by == "Score ↓":
        enriched.sort(key=lambda x: x[2]["score"], reverse=True)
    elif sort_by == "Score ↑":
        enriched.sort(key=lambda x: x[2]["score"])
    elif sort_by == "P&L ↓":
        enriched.sort(key=lambda x: x[0].get("pnl", 0), reverse=True)
    elif sort_by == "Name":
        enriched.sort(key=lambda x: x[0]["tradingsymbol"])

    if not enriched:
        st.info("No stocks match the current filter.")
        return

    # ── Render cards in 2-column grid ─────────────────────────────
    for i in range(0, len(enriched), 2):
        cols = st.columns(2, gap="medium")
        for j, (holding, yf_data, val) in enumerate(enriched[i : i + 2]):
            with cols[j]:
                render_card(holding, yf_data, val)


if __name__ == "__main__":
    main()
