"""
Pexels adapter: full photo records, not just URLs.

WHY THIS EXISTS

The existing ImageService.fetch_image_pool() returns a list of URL strings:

    urls.append(src.get("large"))

Everything else in the Pexels response is discarded -- including avg_color,
which is the single field the colour gate depends on. Without it there is no way
to tell that a white product photo will vanish on a white background, short of
downloading and decoding every image.

This adapter keeps the whole photo record. It reuses the same authenticated
session, retry behaviour and cache TTL as the existing service, so nothing about
the HTTP layer changes.

QUOTA

The free Pexels tier allows 200 requests/hour and 20,000/month. One query per
product means ten requests per store, which caps store creation near 20/hour.
Three things stretch that:

  1. Query-level caching. Many archetypes share a query ("cotton kurti"
     appears across several variants), so the cache hit rate is high in
     practice.
  2. per_page=80, the Pexels maximum, in a single request. Fetching 80 results
     once and filtering locally beats paging.
  3. A per-store budget. Once exhausted, remaining products draw from photos
     already fetched rather than issuing more calls.

For volume beyond that, pre-build an offline image bank keyed by product_type.
Store creation then costs zero API calls.
"""

import os
import time
from typing import Optional

import requests
from requests.adapters import HTTPAdapter

PEXELS_API_URL = "https://api.pexels.com/v1/search"
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "")

CACHE_TTL_SECONDS = 24 * 3600      # Pexels asks that results are cached
PER_PAGE = 80                      # the API maximum
DEFAULT_STORE_BUDGET = int(os.environ.get("PEXELS_STORE_BUDGET", "12"))

# Shared across instances so two concurrent builds do not re-fetch the same query.
_query_cache: dict = {}


class PexelsAdapter:
    """
    Callable that matches ImageSelector's fetch_fn signature.

        fetch_fn(query: str, per_page: int) -> list[dict]

    Each dict is a raw Pexels photo record, so avg_color, alt and every src
    variant survive intact.
    """

    def __init__(self, api_key: Optional[str] = None,
                 store_budget: int = DEFAULT_STORE_BUDGET):
        self.api_key = api_key or PEXELS_API_KEY
        if not self.api_key:
            raise RuntimeError(
                "PEXELS_API_KEY is not set. Add it to .env or pass api_key=."
            )

        self.session = requests.Session()
        adapter = HTTPAdapter(pool_connections=10, pool_maxsize=10)
        self.session.mount("https://", adapter)
        self.session.headers.update({"Authorization": self.api_key})

        self.store_budget = store_budget
        self.calls_made = 0
        self.cache_hits = 0
        self.seen_photos: list = []     # fallback pool once the budget is spent

    def reset_budget(self):
        """Call at the start of each store build."""
        self.calls_made = 0
        self.cache_hits = 0
        self.seen_photos = []

    def __call__(self, query: str, per_page: int = PER_PAGE) -> list:
        key = query.lower().strip()

        cached = _query_cache.get(key)
        if cached and time.time() - cached[1] < CACHE_TTL_SECONDS:
            self.cache_hits += 1
            self._remember(cached[0])
            return cached[0]

        # Budget exhausted: reuse photos already fetched for this store rather
        # than failing. A slightly less specific image beats no image at all,
        # and beats a 429 from Pexels.
        if self.calls_made >= self.store_budget:
            return list(self.seen_photos)

        params = {"query": query, "per_page": min(per_page, PER_PAGE), "page": 1}

        try:
            response = self.session.get(PEXELS_API_URL, params=params, timeout=30)
            self.calls_made += 1

            if response.status_code == 429:
                # Rate limited. Degrade to whatever is already in hand instead
                # of raising: a store with reused images still ships.
                print("[pexels] rate limited (429), falling back to fetched photos")
                return list(self.seen_photos)

            response.raise_for_status()
            photos = (response.json() or {}).get("photos", []) or []
        except requests.RequestException as exc:
            print(f"[pexels] request failed for {query!r}: {exc}")
            return list(self.seen_photos)

        _query_cache[key] = (photos, time.time())
        self._remember(photos)
        return photos

    def _remember(self, photos):
        """Keep a modest fallback pool without growing without bound."""
        for photo in photos:
            if len(self.seen_photos) >= 200:
                break
            self.seen_photos.append(photo)

    def stats(self) -> dict:
        return {
            "api_calls": self.calls_made,
            "cache_hits": self.cache_hits,
            "budget": self.store_budget,
            "cached_queries": len(_query_cache),
        }


def sized_url(photo: dict, size: Optional[str]) -> str:
    """
    Apply a demo's crop dimensions to a photo URL.

    size comes from templates.json, e.g. "450x630". Matches the existing
    ImageService.format_image_url behaviour so cropping stays consistent.
    """
    url = (photo.get("src") or {}).get("large", "")
    if not url or not size:
        return url
    try:
        width, height = size.split("x")
    except (ValueError, AttributeError):
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}auto=compress&cs=tinysrgb&h={height}&w={width}&fit=crop"


if __name__ == "__main__":
    if not PEXELS_API_KEY:
        print("PEXELS_API_KEY not set. Export it and re-run to test live fetching.")
        raise SystemExit(0)

    adapter = PexelsAdapter()
    for query in ["embroidered cotton kurti", "leather wallet men",
                  "embroidered cotton kurti"]:      # third is a cache hit
        photos = adapter(query)
        print(f"{query:<32} {len(photos):>3} photos", end="")
        if photos:
            print(f"   avg_color of first: {photos[0].get('avg_color')}"
                  f"   alt: {(photos[0].get('alt') or '')[:40]}")
        else:
            print()
    print("\nstats:", adapter.stats())
