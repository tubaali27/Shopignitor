"""
Single source of truth for the 14 categories.

Used in three places:
  1. Prompt dataset generation (as labels)
  2. The constrained prompt sent to the LLM fallback
  3. Validation of the LLM's response

BOUNDARY_RULES is the most important part of this file. Without it, two people
(or two LLM calls) will label the same product differently and the classifier
receives contradictory signal. Every ambiguous case is decided here, in code,
rather than left to individual judgement.
"""

CATEGORIES = [
    {
        "name": "Clothing",
        "description": "Apparel worn on the body — men's, women's, kids', ethnic, winter, activewear, innerwear.",
        "includes": "kurti, shirt, jeans, shalwar kameez, sherwani, saree, jacket, hoodie, pajamas, leggings",
        "excludes": "shoes (Footwear), bags/watches/jewelry (Bags & Accessories)",
    },
    {
        "name": "Footwear",
        "description": "Anything worn on the feet.",
        "includes": "shoes, sneakers, sandals, heels, boots, slippers, chappal, school shoes",
        "excludes": "socks (Clothing), shoe racks (Furniture & Interior)",
    },
    {
        "name": "Bags & Accessories",
        "description": "Carried or worn accessories — bags, wallets, belts, watches, jewelry, sunglasses, luggage.",
        "includes": "handbag, backpack, wallet, belt, wrist watch, earrings, sunglasses, suitcase",
        "excludes": "smartwatch (Electronics), school bags are Bags & Accessories not Books",
    },
    {
        "name": "Beauty",
        "description": "Cosmetics and personal appearance products — skincare, makeup, haircare, fragrance, grooming.",
        "includes": "serum, lipstick, shampoo, perfume, beard oil, makeup brushes, hair dryer",
        "excludes": "supplements and medical items (Health), soap/detergent for cleaning (Home & Kitchen)",
    },
    {
        "name": "Electronics",
        "description": "Consumer electronics and gadgets — phones, audio, computers, cameras, gaming, wearables.",
        "includes": "earbuds, power bank, laptop stand, smartwatch, security camera, blender, kettle, air fryer, iron, fan, vacuum cleaner",
        "excludes": "cookware and tableware, which are not powered (Furniture & Interior)",
    },
    {
        "name": "Furniture & Interior",
        "description": "Furniture, home furnishings and non-powered household goods.",
        "includes": "sofa, bed, wardrobe, desk, bookshelf, lamp, kitchen cabinet, cookware, pots and pans, dinner sets, cutlery, bedsheets, towels",
        "excludes": "powered appliances (Electronics), food itself (Grocery), cleaning supplies (Other)",
    },
    {
        "name": "Health",
        "description": "Health, wellness, supplements and medical essentials.",
        "includes": "omega 3, multivitamin, whey protein, BP monitor, first aid kit, baby care, herbal remedies",
        "excludes": "cosmetics (Beauty), regular food and beverages (Grocery)",
    },
    {
        "name": "Sports",
        "description": "Sports and fitness equipment for physical activity.",
        "includes": "dumbbells, football, cricket bat, yoga mat, camping tent, adult bicycle, gym gear",
        "excludes": "board games and chess (Toys & Games), kids bicycles/scooters (Toys & Games), protein powder (Health)",
    },
    {
        "name": "Grocery",
        "description": "Food, beverages and edible daily essentials.",
        "includes": "rice, flour, tea, coffee, snacks, dairy, spices, bakery items, organic foods",
        "excludes": "supplements (Health), pet food (Pet Supplies), cookware (Home & Kitchen)",
    },
    {
        "name": "Books",
        "description": "Printed reading material, stationery, office and art supplies.",
        "includes": "novels, textbooks, children's story books, coloring books, notebooks, pens, paint sets",
        "excludes": "puzzles and board games (Toys & Games), e-readers (Electronics)",
    },
    {
        "name": "Pet Supplies",
        "description": "Anything for animals — food, accessories, grooming, toys FOR PETS.",
        "includes": "dog collar, cat litter, pet food, aquarium, bird cage, chew toy, pet shampoo",
        "excludes": "children's toys (Toys & Games) — pet toys always belong here, not Toys & Games",
    },
    {
        "name": "Toys & Games",
        "description": "Items for children's play and recreational games.",
        "includes": "building blocks, dolls, action figures, board games, chess, puzzles, kids bicycle, baby rattle",
        "excludes": "pet toys (Pet Supplies), children's BOOKS (Books), adult sports equipment (Sports)",
    },
    {
        "name": "Other",
        "description": "General stores and items that do not fit a single category — gifts, seasonal, novelty, car accessories, party supplies, or an undecided seller.",
        "includes": "gift hampers, party decorations, car accessories, travel adapters, tools, cleaning supplies and detergents, 'general store', 'not sure yet'",
        "excludes": "anything clearly belonging to one of the 13 categories above",
    },
]

ALLOWED_CATEGORY_NAMES = [c["name"] for c in CATEGORIES]

# ---------------------------------------------------------------------------
# BOUNDARY RULES: the definitive resolution for ambiguous cases.
# Both data labelling and the LLM fallback follow these same rules.
# ---------------------------------------------------------------------------
BOUNDARY_RULES = [
    "If an item is meant to be played with -> Toys & Games. If it is meant to be "
    "read -> Books. (Colouring and activity books are printed material -> Books. "
    "Jigsaw and brain-teaser puzzles -> Toys & Games.)",

    "Anything intended for an animal -> Pet Supplies, including pet toys. "
    "Toys & Games covers products for humans (children) only.",

    "Chess, carrom, ludo and board games -> Toys & Games (recreation), not Sports. "
    "Sports covers equipment for physical activity only.",

    "Children's bicycles, scooters and trampolines -> Toys & Games. Adult bicycles "
    "and cycling gear -> Sports.",

    "If it plugs in or runs on a battery -> Electronics. This covers kitchen and "
    "household appliances (blender, kettle, air fryer, iron, fan, vacuum) as well "
    "as personal gadgets (phone, earbuds, laptop, camera).",

    "Non-powered household goods -> Furniture & Interior. This covers furniture "
    "itself (sofa, bed, cabinet) plus cookware, tableware, bedsheets and towels.",

    "Edible items -> Grocery. Supplements, medicines and medical devices -> Health.",

    "Applied to skin or hair -> Beauty. Taken internally -> Health.",

    "Smartwatch -> Electronics. Conventional wrist watch -> Bags & Accessories.",

    "School bags -> Bags & Accessories. School books and notebooks -> Books.",

    "Soap and shampoo for personal use -> Beauty. Detergents, mops and cleaning "
    "supplies -> Other.",

    "If the seller has not decided, or describes a 'general store' or 'mixed "
    "items' -> Other.",
]


def build_category_block() -> str:
    """Formatted category list for inclusion in the LLM prompt."""
    lines = []
    for c in CATEGORIES:
        lines.append(
            f'- "{c["name"]}": {c["description"]}\n'
            f'    includes: {c["includes"]}\n'
            f'    NOT this category: {c["excludes"]}'
        )
    return "\n".join(lines)


def build_rules_block() -> str:
    return "\n".join(f"{i+1}. {r}" for i, r in enumerate(BOUNDARY_RULES))


if __name__ == "__main__":
    print(f"{len(CATEGORIES)} categories\n")
    print(build_category_block())
    print("\nBOUNDARY RULES\n")
    print(build_rules_block())
