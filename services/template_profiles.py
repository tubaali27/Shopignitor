"""
Build a colour profile for every demo.

WHY

The colour gate needs to know each demo's background colour. Without it there is
no way to detect that a white product photo will vanish on a white background --
which is the specific complaint that started this work.

That data already exists in the repo, but not where you would first look.

The Elementor global-kit files declare Primary / Secondary / Text / Accent and
never name a background, so picking "the lightest neutral" from the kit just
returns #FFFFFF for every demo -- white appears in almost every palette. That
heuristic was tried and discarded.

The real backgrounds live in templates/homes/template-{id}.json, where each
section carries its own background_color. The most frequent value across
sections is the effective page background. The kit is still used for the accent
colour, which it does declare reliably.

Run once, and again whenever demos change:
    python ml/services/template_profiles.py
"""

import colorsys
import json
import os
import re
import sys

BACKEND_ROOT = os.environ.get("SHOPIGNITOR_ROOT", os.getcwd())
TEMPLATES_JSON = os.path.join(BACKEND_ROOT, "templates.json")
GLOBAL_KIT_DIR = os.path.join(BACKEND_ROOT, "templates", "global-kit")
OUT_PATH = os.path.join(BACKEND_ROOT, "template_profiles.json")


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(hex_color):
    """WCAG relative luminance. 0 = black, 1 = white."""
    r, g, b = [c / 255 for c in hex_to_rgb(hex_color)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
               for c in (r, g, b)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def saturation(hex_color):
    r, g, b = [c / 255 for c in hex_to_rgb(hex_color)]
    return colorsys.rgb_to_hls(r, g, b)[2]


def classify_background(hex_color):
    """
    Decide which product tones will read against this background.

    bg_compat in product_catalog.csv describes what a product NEEDS, so the
    mapping is the inverse of what it first looks like:

        bg_compat "light_bg_only"  -> the product is DARK, needs a light background
        bg_compat "dark_bg_only"   -> the product is LIGHT, needs a dark background
        bg_compat "any_bg"         -> works either way

    So a light background accepts light_bg_only products, not dark_bg_only ones.
    """
    lum = luminance(hex_color)
    if lum > 0.72:
        return "light", ["light_bg_only", "any_bg"]
    if lum < 0.28:
        return "dark", ["dark_bg_only", "any_bg"]
    return "mid", ["light_bg_only", "dark_bg_only", "any_bg"]


def extract_background(home_path):
    """
    Find the effective page background from a home template.

    Each Elementor section carries its own background_color. The most frequent
    value across sections is the page background in practice. Returns
    (background_hex, all_section_backgrounds) or None.
    """
    try:
        with open(home_path, encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        return None

    found = re.findall(r'"background_color"\s*:\s*"(#[0-9a-fA-F]{6})"', raw)
    if not found:
        return None

    counts = {}
    for c in found:
        counts[c.upper()] = counts.get(c.upper(), 0) + 1
    dominant = max(counts, key=counts.get)
    return dominant, sorted(counts, key=counts.get, reverse=True)


def extract_palette(kit_path):
    """
    Pull system colours out of an Elementor global-kit file.

    Elementor stores them under settings.system_colors as
    [{_id, title, color}, ...]. Older kits vary, so fall back to scraping any
    hex codes found in the file.
    """
    try:
        with open(kit_path, encoding="utf-8") as f:
            kit = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None

    colors = {}
    settings = kit.get("settings", {}) or {}

    for group in ("system_colors", "custom_colors"):
        for entry in settings.get(group, []) or []:
            title = str(entry.get("title") or entry.get("_id") or "").lower()
            value = entry.get("color")
            if value and re.match(r"^#[0-9a-fA-F]{6}$", value):
                colors[title] = value.upper()

    if not colors:
        found = re.findall(r"#[0-9a-fA-F]{6}", json.dumps(kit))
        if not found:
            return None
        # Most frequent colours first: in a theme kit these are the ones that
        # actually dominate the page.
        ranked = sorted(set(found), key=lambda c: -found.count(c))
        colors = {f"color_{i}": c.upper() for i, c in enumerate(ranked[:6])}

    values = list(dict.fromkeys(colors.values()))

    # Background: Elementor does not label it reliably, so take the lightest
    # low-saturation colour. Themes overwhelmingly use a near-neutral page
    # background, and this picks it correctly far more often than guessing by key.
    neutral = [c for c in values if saturation(c) < 0.25] or values
    background = max(neutral, key=luminance)

    # Text: the darkest colour present.
    text = min(values, key=luminance)

    # Accent: the most saturated colour that is neither of the above.
    rest = [c for c in values if c not in (background, text)]
    accent = max(rest, key=saturation) if rest else text

    return {"background": background, "text": text, "accent": accent, "all": values}


def build_profiles():
    if not os.path.exists(TEMPLATES_JSON):
        sys.exit(f"templates.json not found at {TEMPLATES_JSON}\n"
                 f"Set SHOPIGNITOR_ROOT to the backend folder.")

    with open(TEMPLATES_JSON, encoding="utf-8") as f:
        demos = json.load(f)["demo-content"]

    profiles, missing = {}, []
    for demo in demos:
        demo_id = str(demo.get("id"))
        kit_id = str(demo.get("global-kit") or demo_id)
        kit_path = os.path.join(GLOBAL_KIT_DIR, f"global-kit-{kit_id}.json")

        palette = extract_palette(kit_path) if os.path.exists(kit_path) else None
        if palette is None:
            palette = {"background": "#FFFFFF", "text": "#1D1D1D",
                       "accent": "#1D1D1D", "all": ["#FFFFFF", "#1D1D1D"]}

        # The kit gives the accent; the home template gives the real background.
        home_path = os.path.join(BACKEND_ROOT, "templates", "homes",
                                 f"template-{demo_id}.json")
        bg_result = extract_background(home_path)
        if bg_result:
            background, section_backgrounds = bg_result
            bg_source = "home_template"
        else:
            missing.append(demo_id)
            # White default rather than skipping: a demo with no profile would
            # otherwise bypass the colour gate entirely.
            background, section_backgrounds = "#FFFFFF", ["#FFFFFF"]
            bg_source = "default"

        palette["background"] = background
        tone, accepts = classify_background(background)

        profiles[demo_id] = {
            "demo_id": demo_id,
            "title": demo.get("title", ""),
            "global_kit": kit_id,
            "palette": palette,
            "background_source": bg_source,
            "section_backgrounds": section_backgrounds[:6],
            "background_tone": tone,
            "accepts_bg_compat": accepts,
            "product_size": demo.get("products-size"),
            "category_size": demo.get("categories-size"),
        }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "_note": ("Colour profile per demo, extracted from "
                      "templates/global-kit/. accepts_bg_compat lists the "
                      "bg_compat values from product_catalog.csv that are safe "
                      "against this demo's background."),
            "generated_from": "templates/global-kit/*.json",
            "demo_count": len(profiles),
            "profiles": profiles,
        }, f, indent=2)

    print(f"Wrote {len(profiles)} profiles -> {OUT_PATH}")
    if missing:
        print(f"WARNING: no background_color found for demo ids {missing}. "
              f"Defaulted to white.")

    tones = {}
    for p in profiles.values():
        tones[p["background_tone"]] = tones.get(p["background_tone"], 0) + 1
    print("Background tones:", tones)
    return profiles


if __name__ == "__main__":
    build_profiles()
