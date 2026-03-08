"""
Strava OAuth 2.0 authentication.

Run this script once to authorize your app and save tokens to .tokens.json.
Tokens are automatically refreshed when expired.

Usage:
    python auth.py
"""

import json
import os
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("STRAVA_CLIENT_ID")
CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET")
REDIRECT_URI = "http://localhost:8080/callback"
TOKENS_FILE = ".tokens.json"
SCOPES = "read,activity:read_all,profile:read_all"

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"


def save_tokens(tokens: dict):
    with open(TOKENS_FILE, "w") as f:
        json.dump(tokens, f, indent=2)
    print(f"Tokens saved to {TOKENS_FILE}")


def load_tokens() -> dict | None:
    if not os.path.exists(TOKENS_FILE):
        return None
    with open(TOKENS_FILE) as f:
        return json.load(f)


def refresh_tokens(tokens: dict) -> dict:
    print("Access token expired — refreshing...")
    resp = requests.post(TOKEN_URL, data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
    })
    resp.raise_for_status()
    new_tokens = resp.json()
    save_tokens(new_tokens)
    return new_tokens


def get_valid_tokens() -> dict:
    """Load tokens, refreshing if expired. Runs full OAuth flow if no tokens exist."""
    tokens = load_tokens()
    if tokens is None:
        print("No tokens found. Starting OAuth flow...")
        return run_oauth_flow()
    if tokens.get("expires_at", 0) < time.time():
        return refresh_tokens(tokens)
    return tokens


def get_access_token() -> str:
    return get_valid_tokens()["access_token"]


# --- OAuth flow ---

_auth_code: str | None = None


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _auth_code
        parsed = urlparse(self.path)
        if parsed.path == "/callback":
            params = parse_qs(parsed.query)
            if "code" in params:
                _auth_code = params["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h2>Authorization successful! You can close this tab.</h2>")
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"<h2>Authorization failed - no code received.</h2>")

    def log_message(self, format, *args):
        pass  # suppress request logs


def run_oauth_flow() -> dict:
    if not CLIENT_ID or not CLIENT_SECRET:
        raise ValueError(
            "STRAVA_CLIENT_ID and STRAVA_CLIENT_SECRET must be set in your .env file.\n"
            "Copy .env.example to .env and fill in your credentials."
        )

    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": SCOPES,
    }
    auth_url = f"{AUTHORIZE_URL}?{urlencode(params)}"

    server = HTTPServer(("localhost", 8080), _CallbackHandler)
    server_thread = threading.Thread(target=server.handle_request)
    server_thread.daemon = True
    server_thread.start()

    print(f"\nOpening browser for Strava authorization...")
    print(f"If it doesn't open automatically, visit:\n  {auth_url}\n")
    webbrowser.open(auth_url)

    server_thread.join(timeout=120)

    if _auth_code is None:
        raise TimeoutError("Authorization timed out — no code received within 120 seconds.")

    print("Authorization code received. Exchanging for tokens...")
    resp = requests.post(TOKEN_URL, data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": _auth_code,
        "grant_type": "authorization_code",
    })
    resp.raise_for_status()
    tokens = resp.json()
    save_tokens(tokens)
    return tokens


if __name__ == "__main__":
    tokens = run_oauth_flow()
    athlete = tokens.get("athlete", {})
    print(f"\nAuthorized as: {athlete.get('firstname')} {athlete.get('lastname')}")
