# ValuationAgent

A local stock valuation dashboard with Zerodha Kite integration.

## Features

- **Auto-import holdings** from Zerodha Kite with one click
- **Valuation scoring** across P/E (vs sector avg), P/B, PEG, EV/EBITDA, and 52-week position
- **Checkpoints** — mark any stock with a note and track recovery % from that price
- **Manual watchlist** — add any NSE ticker without needing Kite holdings
- **Dark financial terminal UI** built with Streamlit

## Setup

### 1. Clone & install

```bash
cd ValuationAgent
pip install -r requirements.txt
```

### 2. Create a Kite Connect app

1. Go to [developers.kite.trade](https://developers.kite.trade/) and log in
2. Create a new app
3. Set **Redirect URL** to `http://127.0.0.1`
4. Note your **API Key** and **API Secret**

### 3. Configure credentials

```bash
cp .env.example .env
```

Edit `.env`:

```
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here
```

> Your API key is already set to `c0qzcts0k5awybo5` if you want to pre-fill it.

### 4. Run the app

```bash
streamlit run app.py
```

The dashboard opens at `http://localhost:8501`.

## Kite OAuth flow

1. Click **Login with Kite** in the sidebar — your browser opens the Kite login page
2. Log in with your Zerodha credentials + TOTP
3. After login, Kite redirects to `http://127.0.0.1?request_token=XXXX&...`  
   (the browser will show a connection error — that's expected)
4. Copy the `request_token` value from the browser URL bar
5. Paste it into the sidebar and click **Authenticate**

Your session is saved to `kite_session.json` and reused on next launch (valid until midnight).

## Valuation scoring

| Metric | Undervalued | Overvalued |
|--------|-------------|------------|
| P/E vs sector avg | < 0.7× | > 1.3× |
| P/B | < 1 | > 4 |
| PEG | < 1 | > 2 |
| EV/EBITDA | < 8 | > 25 |
| 52W position | Bottom 25% | Top 25% |

**Verdicts:** Undervalued → Possibly Undervalued → Fair Value → Possibly Overvalued → Overvalued

## Data persistence

| File | Contents |
|------|----------|
| `kite_session.json` | Kite access token (auto-refreshed each login) |
| `checkpoints.db` | SQLite — checkpoint prices + notes |
| `manual_tickers.json` | Your watchlist |
| `valuation_cache.json` | yfinance cache (1-hour TTL) |

## Notes

- Valuation data comes from Yahoo Finance (yfinance). Not all Indian stocks have complete data — N/A is shown where unavailable.
- If fewer than 2 metrics are available, the verdict shows **Insufficient Data** rather than a potentially misleading score.
- The Kite session token expires at midnight IST. Re-authenticate the next day.
