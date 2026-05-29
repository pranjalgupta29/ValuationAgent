"""Fetches stock metrics from yfinance with a 1-hour file-based cache."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import yfinance as yf

CACHE_FILE = Path("valuation_cache.json")
CACHE_TTL = timedelta(hours=1)

# Approximate sector P/E benchmarks for Indian markets
SECTOR_AVG_PE: dict[str, float] = {
    "Technology":            28.0,
    "Consumer Cyclical":     32.0,
    "Healthcare":            35.0,
    "Financial Services":    14.0,
    "Communication Services":22.0,
    "Industrials":           26.0,
    "Consumer Defensive":    45.0,
    "Energy":                12.0,
    "Basic Materials":       14.0,
    "Real Estate":           28.0,
    "Utilities":             18.0,
    "Unknown":               22.0,
}


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_cache(cache: dict) -> None:
    CACHE_FILE.write_text(json.dumps(cache, indent=2, default=str))


def fetch_stock_data(ticker: str, force: bool = False) -> dict:
    cache = _load_cache()
    now = datetime.now()

    if not force and ticker in cache:
        try:
            fetched_at = datetime.fromisoformat(cache[ticker]["fetched_at"])
            if now - fetched_at < CACHE_TTL:
                return cache[ticker]["data"]
        except Exception:
            pass

    try:
        info = yf.Ticker(ticker).info
        data = {
            "ticker":        ticker,
            "company_name":  info.get("longName") or info.get("shortName", ticker),
            "current_price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "pe_ratio":      info.get("trailingPE"),
            "forward_pe":    info.get("forwardPE"),
            "pb_ratio":      info.get("priceToBook"),
            "peg_ratio":     info.get("pegRatio"),
            "ev_ebitda":     info.get("enterpriseToEbitda"),
            "week52_high":   info.get("fiftyTwoWeekHigh"),
            "week52_low":    info.get("fiftyTwoWeekLow"),
            "market_cap":    info.get("marketCap"),
            "dividend_yield":info.get("dividendYield"),
            "sector":        info.get("sector", "Unknown"),
            "error":         None,
        }
    except Exception as exc:
        data = {
            "ticker": ticker, "company_name": ticker, "error": str(exc),
            "current_price": None, "pe_ratio": None, "forward_pe": None,
            "pb_ratio": None, "peg_ratio": None, "ev_ebitda": None,
            "week52_high": None, "week52_low": None, "market_cap": None,
            "dividend_yield": None, "sector": "Unknown",
        }

    cache[ticker] = {"data": data, "fetched_at": now.isoformat()}
    _save_cache(cache)
    return data


def get_sector_avg_pe(sector: str) -> float:
    return SECTOR_AVG_PE.get(sector, SECTOR_AVG_PE["Unknown"])


def invalidate_cache(ticker: Optional[str] = None) -> None:
    if ticker is None:
        CACHE_FILE.unlink(missing_ok=True)
    else:
        cache = _load_cache()
        cache.pop(ticker, None)
        _save_cache(cache)
