"""Maps Kite NSE/BSE tradingsymbols to Yahoo Finance tickers."""

# Stocks whose YF symbol differs from NSE symbol
_OVERRIDES: dict[str, str] = {
    "M&M":     "M&M.NS",
    "M&MFIN":  "M&MFIN.NS",
    "L&TFH":   "L&TFH.NS",
    "NIFTY 50": "^NSEI",
    "SENSEX":   "^BSESN",
}


def to_yfinance_ticker(tradingsymbol: str, exchange: str = "NSE") -> str:
    if tradingsymbol in _OVERRIDES:
        return _OVERRIDES[tradingsymbol]
    suffix = ".NS" if exchange.upper() != "BSE" else ".BO"
    return f"{tradingsymbol}{suffix}"


def normalize_manual_ticker(ticker: str) -> str:
    """Add .NS suffix when user enters a bare NSE symbol."""
    ticker = ticker.strip().upper()
    if "." not in ticker and not ticker.startswith("^"):
        return f"{ticker}.NS"
    return ticker
