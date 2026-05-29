"""Zerodha Kite OAuth helpers.

Flow:
  1. get_login_url()       → open in browser
  2. user logs in, gets redirected to http://127.0.0.1?request_token=XXX
  3. exchange_token(token) → saves access_token to kite_session.json
  4. get_authenticated_kite() → returns a live KiteConnect instance
"""

import json
import os
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

SESSION_FILE = Path("kite_session.json")


def _api_key() -> str:
    key = os.getenv("KITE_API_KEY", "").strip()
    if not key:
        raise ValueError("KITE_API_KEY is not set in your .env file.")
    return key


def _api_secret() -> str:
    secret = os.getenv("KITE_API_SECRET", "").strip()
    if not secret:
        raise ValueError("KITE_API_SECRET is not set in your .env file.")
    return secret


def get_login_url() -> str:
    from kiteconnect import KiteConnect
    return KiteConnect(api_key=_api_key()).login_url()


def open_login_browser() -> str:
    url = get_login_url()
    webbrowser.open(url)
    return url


def exchange_token(request_token: str) -> str:
    """Exchange a one-time request_token for a persistent access_token."""
    from kiteconnect import KiteConnect
    kite = KiteConnect(api_key=_api_key())
    data = kite.generate_session(request_token.strip(), api_secret=_api_secret())
    access_token = data["access_token"]
    SESSION_FILE.write_text(json.dumps({"access_token": access_token}))
    return access_token


def _saved_token() -> str | None:
    if SESSION_FILE.exists():
        try:
            return json.loads(SESSION_FILE.read_text()).get("access_token")
        except Exception:
            pass
    return None


def get_authenticated_kite():
    """Return a validated KiteConnect instance, or None if no valid session."""
    from kiteconnect import KiteConnect
    token = _saved_token()
    if not token:
        return None
    try:
        kite = KiteConnect(api_key=_api_key())
        kite.set_access_token(token)
        kite.profile()          # raises if token is expired/invalid
        return kite
    except Exception:
        SESSION_FILE.unlink(missing_ok=True)
        return None


def build_kite_from_token(access_token: str):
    from kiteconnect import KiteConnect
    kite = KiteConnect(api_key=_api_key())
    kite.set_access_token(access_token)
    return kite


def logout() -> None:
    SESSION_FILE.unlink(missing_ok=True)
