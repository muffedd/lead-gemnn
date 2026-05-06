#!/usr/bin/env python3
"""
Simple Google Maps lead extractor using SerpApi.

Set your API key first:
  PowerShell: $env:SERPAPI_KEY="your_key_here"
  macOS/Linux: export SERPAPI_KEY="your_key_here"

Example:
  python "lead gen.py" --query "dentists in Chennai" --max-results 60 --output dentists.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen


SERPAPI_ENDPOINT = "https://serpapi.com/search.json"
RESULTS_PER_PAGE = 20
MAX_RECOMMENDED_OFFSET = 100
DEFAULT_TIMEOUT = 15

SOCIAL_DOMAINS = {
    "facebook": ("facebook.com", "fb.com"),
    "instagram": ("instagram.com",),
    "linkedin": ("linkedin.com",),
    "twitter_x": ("twitter.com", "x.com"),
    "youtube": ("youtube.com", "youtu.be"),
    "tiktok": ("tiktok.com",),
    "whatsapp": ("wa.me", "api.whatsapp.com", "web.whatsapp.com"),
}

CSV_COLUMNS = [
    "name",
    "phone",
    "website",
    "emails",
    "facebook",
    "instagram",
    "linkedin",
    "twitter_x",
    "youtube",
    "tiktok",
    "whatsapp",
    "other_socials",
    "address",
    "search_location",
    "category",
    "categories",
    "rating",
    "reviews",
    "price",
    "open_state",
    "hours",
    "description",
    "latitude",
    "longitude",
    "google_place_id",
    "data_id",
    "data_cid",
    "reviews_link",
    "photos_link",
    "thumbnail",
    "source_query",
    "source_position",
    "scraped_at_utc",
]


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.links.append(value.strip())


def clean_url(raw_url: str) -> str:
    raw_url = raw_url.strip()
    parsed = urlparse(raw_url)

    if parsed.scheme not in {"http", "https"}:
        return raw_url

    parsed = parsed._replace(fragment="")
    query = parse_qs(parsed.query, keep_blank_values=False)
    filtered_query = {
        key: value
        for key, value in query.items()
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"}
    }
    parsed = parsed._replace(query=urlencode(filtered_query, doseq=True))
    return urlunparse(parsed)


def join_values(values: list[Any] | tuple[Any, ...] | set[Any]) -> str:
    cleaned = []
    seen = set()
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text and text not in seen:
            seen.add(text)
            cleaned.append(text)
    return " | ".join(cleaned)


def flatten_extensions(extensions: Any) -> str:
    if not isinstance(extensions, list):
        return ""

    parts: list[str] = []
    for item in extensions:
        if isinstance(item, dict):
            for key, value in item.items():
                if isinstance(value, list):
                    parts.append(f"{key}: {join_values(value)}")
                else:
                    parts.append(f"{key}: {value}")
        elif item:
            parts.append(str(item))
    return join_values(parts)


def fetch_json(url: str, params: dict[str, Any], timeout: int) -> dict[str, Any]:
    full_url = f"{url}?{urlencode(params)}"
    request = Request(full_url, headers={"User-Agent": "lead-gen/1.0"})

    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"SerpApi HTTP {exc.code}: {body[:500]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not connect to SerpApi: {exc.reason}") from exc

    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise RuntimeError("SerpApi returned invalid JSON.") from exc

    if "error" in data:
        raise RuntimeError(f"SerpApi error: {data['error']}")

    return data


def search_google_maps(
    *,
    api_key: str,
    query: str,
    location: str | None,
    ll: str | None,
    max_results: int,
    language: str,
    country: str | None,
    timeout: int,
    pause: float,
) -> list[dict[str, Any]]:
    leads: list[dict[str, Any]] = []
    seen: set[str] = set()

    for start in range(0, max_results, RESULTS_PER_PAGE):
        if start > MAX_RECOMMENDED_OFFSET:
            print(
                "Warning: SerpApi recommends offsets up to 100 for Google Maps; later results may repeat.",
                file=sys.stderr,
            )

        params: dict[str, Any] = {
            "engine": "google_maps",
            "type": "search",
            "q": query,
            "start": start,
            "hl": language,
            "api_key": api_key,
        }
        if location:
            params["location"] = location
        if ll:
            params["ll"] = ll
        if country:
            params["gl"] = country

        data = fetch_json(SERPAPI_ENDPOINT, params, timeout)
        results = data.get("local_results") or []
        if not results:
            break

        for result in results:
            key = str(
                result.get("data_id")
                or result.get("place_id")
                or result.get("data_cid")
                or f"{result.get('title', '')}|{result.get('address', '')}"
            )
            if key in seen:
                continue
            seen.add(key)
            leads.append(result)
            if len(leads) >= max_results:
                return leads

        time.sleep(pause)

    return leads


def fetch_homepage(url: str, timeout: int) -> tuple[str, str]:
    if not url:
        return "", ""

    parsed = urlparse(url)
    if not parsed.scheme:
        url = f"https://{url}"

    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; LeadGenBot/1.0; +https://serpapi.com/)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                return "", response.geturl()
            raw = response.read(1_000_000)
            charset = response.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace"), response.geturl()
    except Exception:
        return "", url


def extract_emails(html: str) -> list[str]:
    emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", html))
    blocked_endings = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
    return sorted(email for email in emails if not email.lower().endswith(blocked_endings))


def extract_social_links(website: str, timeout: int) -> dict[str, str]:
    html, final_url = fetch_homepage(website, timeout)
    found: dict[str, list[str]] = {key: [] for key in SOCIAL_DOMAINS}
    other_socials: list[str] = []

    if not html:
        found["emails"] = []  # type: ignore[index]
        found["other_socials"] = other_socials  # type: ignore[index]
        return {key: join_values(value) for key, value in found.items()}

    parser = LinkParser()
    try:
        parser.feed(html)
    except Exception:
        pass

    for href in parser.links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue

        absolute = clean_url(urljoin(final_url or website, href))
        parsed = urlparse(absolute)
        host = parsed.netloc.lower().removeprefix("www.")
        if not host:
            continue

        matched = False
        for platform, domains in SOCIAL_DOMAINS.items():
            if any(host == domain or host.endswith(f".{domain}") for domain in domains):
                found[platform].append(absolute)
                matched = True
                break

        if not matched and any(
            token in host
            for token in ("pinterest.", "snapchat.", "threads.net", "medium.com")
        ):
            other_socials.append(absolute)

    emails = extract_emails(html)
    output = {key: join_values(value) for key, value in found.items()}
    output["emails"] = join_values(emails)
    output["other_socials"] = join_values(other_socials)
    return output


def lead_to_row(
    lead: dict[str, Any],
    *,
    query: str,
    search_location: str,
    social_info: dict[str, str],
    scraped_at: str,
) -> dict[str, str]:
    gps = lead.get("gps_coordinates") if isinstance(lead.get("gps_coordinates"), dict) else {}
    categories = lead.get("types") or lead.get("type") or []
    if isinstance(categories, str):
        categories = [categories]

    return {
        "name": str(lead.get("title") or ""),
        "phone": str(lead.get("phone") or ""),
        "website": str(lead.get("website") or ""),
        "emails": social_info.get("emails", ""),
        "facebook": social_info.get("facebook", ""),
        "instagram": social_info.get("instagram", ""),
        "linkedin": social_info.get("linkedin", ""),
        "twitter_x": social_info.get("twitter_x", ""),
        "youtube": social_info.get("youtube", ""),
        "tiktok": social_info.get("tiktok", ""),
        "whatsapp": social_info.get("whatsapp", ""),
        "other_socials": social_info.get("other_socials", ""),
        "address": str(lead.get("address") or ""),
        "search_location": search_location,
        "category": str(lead.get("type") if isinstance(lead.get("type"), str) else join_values(categories[:1])),
        "categories": join_values(categories),
        "rating": str(lead.get("rating") or ""),
        "reviews": str(lead.get("reviews") or ""),
        "price": str(lead.get("price") or ""),
        "open_state": str(lead.get("open_state") or ""),
        "hours": str(lead.get("hours") or ""),
        "description": str(lead.get("description") or flatten_extensions(lead.get("extensions"))),
        "latitude": str(gps.get("latitude") or ""),
        "longitude": str(gps.get("longitude") or ""),
        "google_place_id": str(lead.get("place_id") or ""),
        "data_id": str(lead.get("data_id") or ""),
        "data_cid": str(lead.get("data_cid") or ""),
        "reviews_link": str(lead.get("reviews_link") or ""),
        "photos_link": str(lead.get("photos_link") or ""),
        "thumbnail": str(lead.get("serpapi_thumbnail") or lead.get("thumbnail") or ""),
        "source_query": query,
        "source_position": str(lead.get("position") or ""),
        "scraped_at_utc": scraped_at,
    }


def write_csv(path: str, rows: list[dict[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract Google Maps leads through SerpApi and save them to CSV."
    )
    parser.add_argument("--query", "-q", required=True, help='Search query, e.g. "dentists in Chennai".')
    parser.add_argument("--location", "-l", help='Optional SerpApi location, e.g. "Chennai, Tamil Nadu, India".')
    parser.add_argument("--latitude", type=float, help="Optional center latitude for radius-based search.")
    parser.add_argument("--longitude", type=float, help="Optional center longitude for radius-based search.")
    parser.add_argument(
        "--radius-km",
        type=float,
        choices=[1, 2, 5, 10, 25, 50],
        help="Optional radius hint. Converted to a Google Maps zoom level.",
    )
    parser.add_argument("--country", "--gl", dest="country", help='Optional Google country code, e.g. "in" or "us".')
    parser.add_argument("--language", "--hl", default="en", help='Google language code. Default: "en".')
    parser.add_argument("--max-results", "-n", type=int, default=40, help="Maximum leads to export. Default: 40.")
    parser.add_argument("--output", "-o", default="leads.csv", help='Output CSV path. Default: "leads.csv".')
    parser.add_argument("--api-key", help="SerpApi key. Prefer SERPAPI_KEY environment variable instead.")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Request timeout in seconds. Default: 15.")
    parser.add_argument("--pause", type=float, default=0.7, help="Pause between SerpApi pages. Default: 0.7 seconds.")
    parser.add_argument(
        "--no-social-scan",
        action="store_true",
        help="Do not visit business websites to look for public social links and emails.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    api_key = args.api_key or os.getenv("SERPAPI_KEY") or os.getenv("SERP_API_KEY")

    if not api_key:
        print(
            "Missing SerpApi key. Set SERPAPI_KEY or pass --api-key.",
            file=sys.stderr,
        )
        return 2

    if args.max_results < 1:
        print("--max-results must be at least 1.", file=sys.stderr)
        return 2

    ll = None
    if args.latitude is not None or args.longitude is not None or args.radius_km is not None:
        if args.latitude is None or args.longitude is None or args.radius_km is None:
            print("--latitude, --longitude, and --radius-km must be used together.", file=sys.stderr)
            return 2
        radius_zoom = {1: 15, 2: 15, 5: 14, 10: 13, 25: 12, 50: 11}
        zoom = radius_zoom[int(args.radius_km)]
        ll = f"@{args.latitude},{args.longitude},{zoom}z"

    print(f"Searching Google Maps for: {args.query}")
    leads = search_google_maps(
        api_key=api_key,
        query=args.query,
        location=args.location,
        ll=ll,
        max_results=args.max_results,
        language=args.language,
        country=args.country,
        timeout=args.timeout,
        pause=args.pause,
    )

    scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows: list[dict[str, str]] = []

    for index, lead in enumerate(leads, start=1):
        name = lead.get("title") or "Unknown"
        print(f"[{index}/{len(leads)}] Processing {name}")

        social_info: dict[str, str] = {}
        website = str(lead.get("website") or "")
        if website and not args.no_social_scan:
            social_info = extract_social_links(website, args.timeout)

        rows.append(
            lead_to_row(
                lead,
                query=args.query,
                search_location=args.location or "",
                social_info=social_info,
                scraped_at=scraped_at,
            )
        )

    write_csv(args.output, rows)
    print(f"Saved {len(rows)} leads to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
