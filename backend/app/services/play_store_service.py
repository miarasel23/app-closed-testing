"""Google Play Store URL validation and public metadata retrieval."""

from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
import httpx


def validate_play_store_url(url: Optional[str], expected_package: str) -> Dict[str, Any]:
    """
    Validate Play Store URL format and package query parameter.
    Does not assume access to private closed testing tracks.
    """
    if not url:
        return {"valid": False, "reason": "No Play Store URL provided."}

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        return {"valid": False, "reason": "URL must use http or https."}

    if parsed.netloc not in {"play.google.com", "www.play.google.com"}:
        return {"valid": False, "reason": "Host must be play.google.com."}

    if parsed.path not in {"/store/apps/details", "/apps/testing/" + expected_package}:
        if not parsed.path.startswith("/store/apps/details") and not parsed.path.startswith("/apps/testing/"):
            return {"valid": False, "reason": "Unrecognized Google Play Store app path."}

    if parsed.path.startswith("/store/apps/details"):
        params = parse_qs(parsed.query)
        url_pkg = (params.get("id") or [None])[0]
        if url_pkg != expected_package:
            return {
                "valid": False,
                "reason": f"URL package '{url_pkg}' does not match '{expected_package}'.",
            }

    return {"valid": True, "reason": "Valid Google Play URL format."}


async def fetch_public_play_store_metadata(
    url: Optional[str], expected_package: str
) -> Dict[str, Any]:
    """
    Attempt to retrieve publicly available Play Store metadata where permitted.
    Private closed testing tracks are not publicly accessible and will return
    an explicit status without bypassing any Google Play access controls.
    """
    validation = validate_play_store_url(url, expected_package)
    if not validation["valid"] or not url:
        return {"url_valid": False, "reason": validation["reason"], "public_metadata": None}

    if "/apps/testing/" in url:
        return {
            "url_valid": True,
            "reason": "Closed testing URL format is valid; private opt-in tracks require authorized Google Play tester accounts.",
            "public_metadata": None,
        }

    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "AppTestHub-MetadataCheck/1.0"})
            if resp.status_code != 200:
                return {
                    "url_valid": True,
                    "reason": f"Play Store returned HTTP {resp.status_code}; app may be unpublished or in closed testing.",
                    "public_metadata": None,
                }
            soup = BeautifulSoup(resp.text, "html.parser")
            title_tag = soup.find("meta", property="og:title")
            desc_tag = soup.find("meta", property="og:description")
            image_tag = soup.find("meta", property="og:image")
            return {
                "url_valid": True,
                "reason": "Public Play Store listing retrieved.",
                "public_metadata": {
                    "title": title_tag["content"] if title_tag and title_tag.get("content") else None,
                    "description": desc_tag["content"] if desc_tag and desc_tag.get("content") else None,
                    "icon_url": image_tag["content"] if image_tag and image_tag.get("content") else None,
                },
            }
    except Exception as exc:
        return {
            "url_valid": True,
            "reason": f"Play Store URL format valid; public fetch unavailable ({exc}).",
            "public_metadata": None,
        }
