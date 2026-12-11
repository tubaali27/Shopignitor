"""
Per-product image selection with relevance scoring and a colour gate.

WHAT THIS REPLACES

The existing image_service.py does this:

    LLM extracts ONE keyword for the whole store   ->  "kurti"
    fetch_image_pool("kurti", max_images=200)      ->  200 URLs
    get_unique_image()  ->  random.choice(available)

Every product in the store draws at random from the same pool. There is no
per-product query, no relevance check and no colour check anywhere. A "Cotton
Kurti" and a "Palazzo Trousers" both receive a random photo from the same
search. That is the direct cause of images not matching content.

WHAT THIS DOES INSTEAD

1. Queries per product, using image_query_primary from the catalog. That column
   is deliberately different from product_name: searching "Frames" returns
   eyeglasses, while "picture photo frame wall" returns frames.

2. Rejects results matching the product's negative_terms (cartoon,
   illustration, text overlay, watermark) using the alt text Pexels supplies.

3. Colour gate. Pexels returns avg_color for every photo. Comparing it to the
   demo's background with CIEDE2000 catches the white-product-on-white-background
   case before the image is ever used. Plain RGB distance is not good enough
   here -- it disagrees with human perception badly in the light region, which
   is exactly where this problem lives.

4. Deduplicates within a store, so ten products do not all show near-identical
   photos.

DEGRADATION

CLIP scoring is optional and off by default. When sentence-transformers and a
CLIP model are available, set enable_clip=True for semantic relevance scoring.
Without it the selector still runs on query targeting, negative terms and the
colour gate, which is the bulk of the improvement. It never raises because CLIP
is missing.

NOT YET RUN AGAINST THE LIVE PEXELS API. The colour maths and gating logic are
unit-tested below with synthetic photo records, but the HTTP path needs a real
API key to exercise.
"""

import math
import os
import re
from typing import Optional

# ---------------------------------------------------------------------------
# Colour maths
# ---------------------------------------------------------------------------


def hex_to_rgb(value: str):
    value = (value or "#000000").lstrip("#")
    if len(value) != 6:
        return (0, 0, 0)
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def rgb_to_lab(rgb):
    """sRGB to CIE L*a*b* under D65. Needed because CIEDE2000 works in Lab."""
    r, g, b = [c / 255.0 for c in rgb]
    r, g, b = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
               for c in (r, g, b)]

    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722) / 1.00000
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t) + (16 / 116)

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy) - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e_2000(hex_a: str, hex_b: str) -> float:
    """
    CIEDE2000 colour difference.

    Rough interpretation:
        < 2    imperceptible
        2-10   noticeable on inspection
        10-20  clearly different
        > 20   obviously different colours

    The gate rejects below DELTA_E_MIN, meaning the product would blend into the
    background.
    """
    l1, a1, b1 = rgb_to_lab(hex_to_rgb(hex_a))
    l2, a2, b2 = rgb_to_lab(hex_to_rgb(hex_b))

    avg_l = (l1 + l2) / 2
    c1 = math.sqrt(a1 ** 2 + b1 ** 2)
    c2 = math.sqrt(a2 ** 2 + b2 ** 2)
    avg_c = (c1 + c2) / 2

    g = 0.5 * (1 - math.sqrt(avg_c ** 7 / (avg_c ** 7 + 25 ** 7))) if avg_c > 0 else 0
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p = math.sqrt(a1p ** 2 + b1 ** 2)
    c2p = math.sqrt(a2p ** 2 + b2 ** 2)
    avg_cp = (c1p + c2p) / 2

    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360

    dlp = l2 - l1
    dcp = c2p - c1p

    if c1p * c2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dhp = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dhp) / 2)

    if c1p * c2p == 0:
        avg_hp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        avg_hp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        avg_hp = (h1p + h2p + 360) / 2
    else:
        avg_hp = (h1p + h2p - 360) / 2

    t = (1 - 0.17 * math.cos(math.radians(avg_hp - 30))
         + 0.24 * math.cos(math.radians(2 * avg_hp))
         + 0.32 * math.cos(math.radians(3 * avg_hp + 6))
         - 0.20 * math.cos(math.radians(4 * avg_hp - 63)))

    sl = 1 + (0.015 * (avg_l - 50) ** 2) / math.sqrt(20 + (avg_l - 50) ** 2)
    sc = 1 + 0.045 * avg_cp
    sh = 1 + 0.015 * avg_cp * t
    rt = (-2 * math.sqrt(avg_cp ** 7 / (avg_cp ** 7 + 25 ** 7))
          * math.sin(math.radians(60 * math.exp(-(((avg_hp - 275) / 25) ** 2)))))

    return math.sqrt((dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp / sh) ** 2
                     + rt * (dcp / sc) * (dhp / sh))


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------

DELTA_E_MIN = 15.0        # below this the product blends into the background
CLIP_MIN = 0.22           # only applied when CLIP is enabled
IMAGES_PER_PRODUCT = 3


class ImageSelector:
    """
    Chooses images per product rather than at random from a store-wide pool.

    fetch_fn: callable(query: str, per_page: int) -> list[dict]
        Each dict is a Pexels photo record. Required keys: id, avg_color, src,
        alt. Injected rather than imported so this class can be unit-tested
        without an API key, and so the existing ImageService session and retry
        logic can be reused unchanged.
    """

    def __init__(self, fetch_fn, background_hex: str = "#FFFFFF",
                 enable_clip: bool = False):
        self.fetch_fn = fetch_fn
        self.background_hex = background_hex
        self.enable_clip = enable_clip
        self.used_ids: set = set()
        self._clip = None

        if enable_clip:
            try:
                from sentence_transformers import SentenceTransformer
                self._clip = SentenceTransformer("clip-ViT-B-32")
            except Exception as exc:  # noqa: BLE001
                # Deliberately non-fatal. Query targeting and the colour gate
                # deliver most of the benefit; losing CLIP should degrade
                # relevance, not break store creation.
                print(f"[image_selector] CLIP unavailable, continuing without "
                      f"semantic scoring: {exc}")
                self.enable_clip = False

    # -- filters ------------------------------------------------------------

    @staticmethod
    def _matches_negative(photo: dict, negative_terms: str) -> bool:
        """Reject on Pexels alt text. Cheap, and catches most junk results."""
        if not negative_terms:
            return False
        alt = (photo.get("alt") or "").lower()
        if not alt:
            return False
        for term in negative_terms.split(","):
            term = term.strip().lower()
            if term and term in alt:
                return True
        return False

    def colour_score(self, photo: dict) -> tuple:
        """
        Returns (passes_gate, delta_e).

        Pexels supplies avg_color per photo, which is why this check costs
        nothing extra. A photo whose average colour sits within DELTA_E_MIN of
        the page background will visually merge with it.
        """
        avg = photo.get("avg_color") or "#808080"
        delta = delta_e_2000(avg, self.background_hex)
        return delta >= DELTA_E_MIN, delta

    def clip_score(self, photo: dict, text: str) -> Optional[float]:
        """Semantic similarity between the photo's alt text and the product."""
        if not self.enable_clip or self._clip is None:
            return None
        alt = photo.get("alt") or ""
        if not alt:
            return None
        try:
            emb = self._clip.encode([alt, text], normalize_embeddings=True)
            return float(emb[0] @ emb[1])
        except Exception:  # noqa: BLE001
            return None

    # -- main ---------------------------------------------------------------

    def select_for_product(self, archetype: dict,
                           count: int = IMAGES_PER_PRODUCT) -> dict:
        """
        Pick images for one product archetype.

        Returns {"images": [...], "rejected": {...}, "query_used": str}.
        The rejection counts are worth logging: if colour rejections dominate,
        the demo background and the catalog's bg_compat pre-filter disagree,
        and retrieval should be filtering harder upstream.
        """
        queries = [archetype.get("image_query_primary"),
                   archetype.get("image_query_alt1"),
                   archetype.get("image_query_alt2")]
        queries = [q for q in queries if q and str(q).strip()]
        negative_terms = archetype.get("negative_terms", "")
        product_text = f"{archetype.get('product_name','')} {archetype.get('short_desc','')}"

        rejected = {"duplicate": 0, "negative": 0, "colour": 0, "clip": 0}
        scored = []
        query_used = queries[0] if queries else ""

        for query in queries:
            try:
                photos = self.fetch_fn(query, 40)
            except Exception as exc:  # noqa: BLE001
                print(f"[image_selector] fetch failed for {query!r}: {exc}")
                continue

            for photo in photos:
                pid = str(photo.get("id"))
                if pid in self.used_ids:
                    rejected["duplicate"] += 1
                    continue
                if self._matches_negative(photo, negative_terms):
                    rejected["negative"] += 1
                    continue

                passes, delta = self.colour_score(photo)
                if not passes:
                    rejected["colour"] += 1
                    continue

                clip = self.clip_score(photo, product_text)
                if clip is not None and clip < CLIP_MIN:
                    rejected["clip"] += 1
                    continue

                # Colour contribution saturates: once a photo clearly stands out
                # from the background, being even more different adds nothing.
                colour_fit = min(delta / 40.0, 1.0)
                relevance = clip if clip is not None else 0.5
                scored.append((0.5 * relevance + 0.5 * colour_fit, photo, delta))

            if len(scored) >= count * 2:
                break
            if len(scored) < count and query != queries[-1]:
                query_used = queries[queries.index(query) + 1]

        scored.sort(key=lambda x: -x[0])

        images = []
        for score, photo, delta in scored[:count]:
            self.used_ids.add(str(photo.get("id")))
            images.append({
                "url": (photo.get("src") or {}).get("large", ""),
                "pexels_id": photo.get("id"),
                "avg_color": photo.get("avg_color"),
                "delta_e": round(delta, 1),
                "score": round(score, 3),
                "alt": photo.get("alt", ""),
            })

        return {"images": images, "rejected": rejected, "query_used": query_used}


# ---------------------------------------------------------------------------
# Self-test with synthetic photos. Runs without an API key.
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Colour gate behaviour (background #FFFFFF):\n")
    for name, colour in [("white product", "#FAFAFA"), ("cream", "#F2EDE4"),
                         ("light grey", "#D8D8D8"), ("mid grey", "#8A8A8A"),
                         ("navy", "#1B2A4A"), ("black", "#111111")]:
        d = delta_e_2000(colour, "#FFFFFF")
        print(f"  {name:<16}{colour}  deltaE={d:6.1f}  "
              f"{'PASS' if d >= DELTA_E_MIN else 'REJECT (blends in)'}")

    print("\nColour gate behaviour (background #1D1D1D):\n")
    for name, colour in [("black product", "#151515"), ("charcoal", "#333333"),
                         ("mid grey", "#8A8A8A"), ("white", "#FAFAFA")]:
        d = delta_e_2000(colour, "#1D1D1D")
        print(f"  {name:<16}{colour}  deltaE={d:6.1f}  "
              f"{'PASS' if d >= DELTA_E_MIN else 'REJECT (blends in)'}")

    fake_photos = [
        {"id": 1, "avg_color": "#FAFAFA", "alt": "white kurti on white background",
         "src": {"large": "u1"}},
        {"id": 2, "avg_color": "#8A6A4A", "alt": "embroidered cotton kurti",
         "src": {"large": "u2"}},
        {"id": 3, "avg_color": "#2B3A55", "alt": "navy blue kurti hanging",
         "src": {"large": "u3"}},
        {"id": 4, "avg_color": "#5A4A3A", "alt": "cartoon illustration of a dress",
         "src": {"large": "u4"}},
        {"id": 5, "avg_color": "#3A5A4A", "alt": "green printed kurti detail",
         "src": {"large": "u5"}},
    ]

    archetype = {
        "product_name": "Embroidered Cotton Kurti",
        "short_desc": "A comfortable everyday kurti.",
        "image_query_primary": "embroidered cotton kurti",
        "image_query_alt1": "cotton kurti",
        "image_query_alt2": "kurti product photography",
        "negative_terms": "cartoon, illustration, text overlay, watermark",
    }

    print("\nSelection against a white background:\n")
    selector = ImageSelector(lambda q, n: fake_photos, background_hex="#FFFFFF")
    result = selector.select_for_product(archetype, count=3)
    for img in result["images"]:
        print(f"  id={img['pexels_id']}  deltaE={img['delta_e']:>5}  "
              f"score={img['score']}  {img['alt']}")
    print(f"  rejected: {result['rejected']}")
    print("\n  Photo 1 (white on white) rejected by the colour gate.")
    print("  Photo 4 (cartoon) rejected by negative terms.")
