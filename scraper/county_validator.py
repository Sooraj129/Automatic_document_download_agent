"""
county_validator.py — Feature 11: County Website Discovery

Loads county configurations and validates each site for public accessibility.
Marks each county as FREE / LIMITED / BLOCKED / UNKNOWN.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import requests

CONFIG_PATH = Path(__file__).parent / "config" / "counties_extended.json"


@dataclass
class CountyValidation:
    name: str
    base_url: str
    status: str           # FREE | LIMITED | BLOCKED | UNKNOWN
    http_code: Optional[int]
    requires_login: bool
    has_antibot: bool
    checked_at: str


def load_county_configs() -> List[dict]:
    """Load all county configs from counties_extended.json."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)["counties"]


def validate_county(county: dict) -> CountyValidation:
    """
    Probe the county base_url and classify its accessibility:
    - FREE:    Publicly accessible, no login wall
    - LIMITED: Login required or redirect to auth page
    - BLOCKED: 403/429 response or anti-bot protection detected
    - UNKNOWN: Timeout, connection error, or unexpected response
    """
    url = county["base_url"]
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    status = "UNKNOWN"
    http_code: Optional[int] = None
    has_antibot = False

    try:
        resp = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
        http_code = resp.status_code

        # Anti-bot heuristics
        has_antibot = (
            "cf-ray" in resp.headers
            or "challenge" in resp.text.lower()
            or "captcha" in resp.text.lower()
            or resp.status_code == 429
        )

        if resp.status_code in (403, 429):
            status = "BLOCKED"
        elif has_antibot:
            status = "LIMITED"
        elif resp.status_code == 200:
            # Check for login wall indicators in the page body
            body_lower = resp.text.lower()
            login_indicators = ["<input", "login", "sign in", "username", "password"]
            requires_login_flag = county.get("requires_login", False)
            if requires_login_flag or (
                any(k in body_lower for k in ["login", "sign in", "username"])
                and "password" in body_lower
            ):
                status = "LIMITED"
            else:
                status = "FREE"
        elif resp.status_code in (301, 302, 307, 308):
            # Redirect could be to login — mark LIMITED
            status = "LIMITED"
        else:
            status = "LIMITED"

    except requests.exceptions.Timeout:
        status = "BLOCKED"
    except requests.exceptions.ConnectionError:
        status = "UNKNOWN"
    except Exception:
        status = "UNKNOWN"

    return CountyValidation(
        name=county["name"],
        base_url=url,
        status=status,
        http_code=http_code,
        requires_login=county.get("requires_login", False),
        has_antibot=has_antibot,
        checked_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )


def validate_all() -> List[CountyValidation]:
    """Validate every county in the config and return results."""
    counties = load_county_configs()
    return [validate_county(c) for c in counties]


if __name__ == "__main__":
    print("Validating county sites...\n")
    results = validate_all()
    for r in results:
        print(
            f"  {r.name:<12} {r.status:<8}  HTTP={r.http_code}  "
            f"antibot={r.has_antibot}  login={r.requires_login}"
        )
