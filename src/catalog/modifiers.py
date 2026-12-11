"""
Variant modifiers.

Each category has its own set of "axes". An axis value controls three things:
  1. product_name     -> whether the modifier appears in the product name
  2. image_query      -> only VISUALLY meaningful modifiers reach the query
                         ("embroidered" yes, "pack of 3" no)
  3. price multiplier -> a premium material costs more

Keeping these three concerns separate is the main job of this module.
"""

# Tier applies to every category. It never appears in the name -- it only
# affects price and copy tone.
TIERS = [
    # (tier_name, price_multiplier, tone)
    ("Budget",   0.72, "value"),
    ("Standard", 1.00, "everyday"),
    ("Premium",  1.55, "premium"),
]

# Neutral colours usable across every category, each with its tone code.
COLOR_POOL = [
    ("Black", "D"), ("White", "L"), ("Navy", "D"), ("Beige", "L"),
    ("Charcoal", "D"), ("Olive", "M"), ("Maroon", "D"), ("Grey", "M"),
    ("Ivory", "L"), ("Teal", "M"), ("Mustard", "C"), ("Blush Pink", "L"),
]

# ---------------------------------------------------------------- axes
# format: axis_name -> list of (value, in_name, in_query, price_mult)
CATEGORY_AXES = {

"Clothing": {
    "fabric": [
        ("Cotton", True, True, 1.00), ("Linen", True, True, 1.35),
        ("Lawn", True, True, 1.05), ("Chiffon", True, True, 1.20),
        ("Denim", True, True, 1.15), ("Silk", True, True, 1.75),
        ("Georgette", True, True, 1.18), ("Khaddar", True, True, 1.10),
        ("Jersey", True, True, 0.92), ("Viscose", True, True, 1.08),
    ],
    "style": [
        ("Embroidered", True, True, 1.30), ("Printed", True, True, 1.00),
        ("Solid", True, False, 0.95), ("Striped", True, True, 1.02),
        ("Floral", True, True, 1.08), ("Color-Block", True, True, 1.05),
        ("Pleated", True, True, 1.12), ("Ruffled", True, True, 1.10),
    ],
},

"Footwear": {
    "material": [
        ("Leather", True, True, 1.45), ("Suede", True, True, 1.35),
        ("Canvas", True, True, 0.85), ("Mesh", True, True, 0.95),
        ("Synthetic", True, False, 0.80), ("Nubuck", True, True, 1.40),
    ],
    "style": [
        ("Lace-Up", True, True, 1.00), ("Slip-On", True, True, 0.95),
        ("Platform", True, True, 1.10), ("Flat", True, True, 0.92),
        ("Cushioned", True, False, 1.08), ("Water-Resistant", True, False, 1.15),
    ],
},

"Bags & Accessories": {
    "material": [
        ("Leather", True, True, 1.50), ("Faux Leather", True, True, 0.90),
        ("Canvas", True, True, 0.85), ("Nylon", True, True, 0.88),
        ("Suede", True, True, 1.35), ("Jute", True, True, 0.82),
    ],
    "style": [
        ("Minimalist", True, True, 1.05), ("Quilted", True, True, 1.20),
        ("Woven", True, True, 1.12), ("Structured", True, False, 1.15),
        ("Vintage", True, True, 1.10), ("Textured", True, True, 1.08),
    ],
},

"Beauty": {
    "concern": [
        ("Hydrating", True, False, 1.05), ("Brightening", True, False, 1.15),
        ("Anti-Aging", True, False, 1.35), ("Oil-Control", True, False, 1.05),
        ("Soothing", True, False, 1.02), ("Repairing", True, False, 1.20),
    ],
    "formulation": [
        ("Vitamin C", True, False, 1.20), ("Hyaluronic Acid", True, False, 1.25),
        ("Niacinamide", True, False, 1.18), ("Retinol", True, False, 1.40),
        ("Aloe Vera", True, False, 0.95), ("Charcoal", True, True, 1.05),
        ("Shea Butter", True, False, 1.10), ("Argan Oil", True, False, 1.22),
    ],
},

"Electronics": {
    "feature": [
        ("Wireless", True, True, 1.25), ("Fast-Charging", True, False, 1.20),
        ("Noise-Cancelling", True, False, 1.45), ("Waterproof", True, False, 1.18),
        ("RGB", True, True, 1.15), ("Compact", True, False, 0.92),
        ("Pro", True, False, 1.50), ("Bluetooth 5.3", True, False, 1.12),
    ],
    "build": [
        ("Aluminium Body", True, True, 1.30), ("Matte Finish", True, True, 1.05),
        ("Foldable", True, True, 1.20), ("Braided", True, True, 1.10),
        ("Slim", True, False, 1.02), ("Heavy-Duty", True, False, 1.15),
    ],
},

"Furniture & Interior": {
    "material": [
        ("Solid Wood", True, True, 1.55), ("Engineered Wood", True, False, 0.88),
        ("Rattan", True, True, 1.25), ("Metal Frame", True, True, 1.10),
        ("Velvet", True, True, 1.35), ("Marble Top", True, True, 1.60),
        ("Glass Top", True, True, 1.20), ("Bamboo", True, True, 1.05),
    ],
    "style": [
        ("Modern", True, True, 1.05), ("Scandinavian", True, True, 1.20),
        ("Industrial", True, True, 1.12), ("Minimalist", True, True, 1.08),
        ("Rustic", True, True, 1.10), ("Mid-Century", True, True, 1.28),
    ],
},

"Health": {
    "form": [
        ("Capsules", True, False, 1.00), ("Tablets", True, False, 0.95),
        ("Powder", True, True, 1.05), ("Softgel", True, False, 1.10),
        ("Liquid", True, True, 1.02), ("Gummies", True, True, 1.15),
    ],
    "claim": [
        ("High Strength", True, False, 1.30), ("Sugar-Free", True, False, 1.05),
        ("Vegan", True, False, 1.12), ("Clinically Tested", True, False, 1.25),
        ("Halal Certified", True, False, 1.02), ("Non-GMO", True, False, 1.10),
    ],
},

"Sports": {
    "material": [
        ("Rubber", True, True, 1.00), ("Neoprene", True, True, 1.20),
        ("Cast Iron", True, True, 1.30), ("Carbon Fiber", True, True, 1.75),
        ("Aluminium", True, True, 1.25), ("Nylon", True, True, 0.92),
    ],
    "usage": [
        ("Professional", True, False, 1.55), ("Training", True, False, 1.00),
        ("Beginner", True, False, 0.78), ("Heavy-Duty", True, False, 1.30),
        ("Portable", True, True, 1.05), ("Non-Slip", True, True, 1.10),
    ],
},

"Grocery": {
    "grade": [
        ("Premium", True, False, 1.40), ("Organic", True, True, 1.55),
        ("Everyday", True, False, 0.85), ("Imported", True, False, 1.60),
        ("Local", True, False, 0.90), ("Artisan", True, True, 1.45),
    ],
    "pack": [
        ("500g Pack", True, False, 1.00), ("1kg Pack", True, False, 1.85),
        ("2kg Pack", True, False, 3.40), ("250g Pack", True, False, 0.58),
        ("Family Pack", True, False, 2.40), ("Value Pack", True, False, 1.70),
    ],
},

"Books": {
    "format": [
        ("Paperback", True, True, 1.00), ("Hardcover", True, True, 1.65),
        ("Illustrated Edition", True, True, 1.45), ("Pocket Edition", True, False, 0.72),
        ("Deluxe Edition", True, True, 1.90), ("Boxed Set", True, True, 2.60),
    ],
    "audience": [
        ("for Beginners", True, False, 0.92), ("for Students", True, False, 0.95),
        ("for Professionals", True, False, 1.30), ("for Kids", True, True, 0.88),
        ("Annotated", True, False, 1.25), ("Bestselling", True, False, 1.15),
    ],
},

"Pet Supplies": {
    "size": [
        ("Small Breed", True, False, 0.80), ("Medium Breed", True, False, 1.00),
        ("Large Breed", True, False, 1.35), ("Adjustable", True, False, 1.08),
        ("XL", True, False, 1.45), ("Compact", True, False, 0.85),
    ],
    "material": [
        ("Nylon", True, True, 0.92), ("Leather", True, True, 1.50),
        ("Padded", True, True, 1.18), ("Reflective", True, True, 1.15),
        ("Washable", True, False, 1.05), ("Stainless Steel", True, True, 1.30),
    ],
},

"Toys & Games": {
    "age": [
        ("Ages 1-3", True, False, 0.85), ("Ages 3-6", True, False, 1.00),
        ("Ages 6-9", True, False, 1.10), ("Ages 9-12", True, False, 1.20),
        ("Teens", True, False, 1.25), ("Family", True, False, 1.15),
    ],
    "material": [
        ("Wooden", True, True, 1.35), ("Plastic", True, False, 0.85),
        ("Plush", True, True, 1.10), ("Magnetic", True, True, 1.30),
        ("Eco-Friendly", True, False, 1.28), ("Rechargeable", True, False, 1.40),
    ],
},

}

# ------------------------------------------------------- copy templates
# These produce the seed copy stored in the catalog. At runtime the content
# service rewrites them in the store's own tone, so they act as a baseline and
# as a fallback when generation fails.
SHORT_DESC = [
    "{name}, built for {benefit1} and {benefit2} in everyday use.",
    "{name} is a dependable pick in {sub}, with {benefit1}.",
    "{name} delivers {benefit1} without pushing up the price.",
    "An everyday {sub} essential, offering {benefit2} where it counts.",
    "{name}: {benefit1}, {benefit2}, and a finish that holds up.",
    "A practical {name} for anyone who values {benefit1}.",
]

LONG_DESC = [
    "{name} is made for people who want {benefit1} without trading away "
    "quality. {material_line} {use_line} {care_line}",
    "If you are looking for something dependable in {sub}, {name} is a solid "
    "choice. {material_line} {use_line} {care_line}",
    "{name} has been selected with regular, everyday use in mind. "
    "{material_line} {use_line} {care_line}",
    "Simple, useful and well made: that is {name}. {material_line} {use_line} "
    "{care_line}",
]

BENEFITS = {
    "Clothing": ["comfortable fit", "breathable fabric", "easy care", "all-day comfort", "modern cut"],
    "Footwear": ["all-day comfort", "reliable grip", "durable sole", "lightweight feel", "good arch support"],
    "Bags & Accessories": ["roomy compartments", "everyday durability", "clean design", "secure zips", "light carrying weight"],
    "Beauty": ["visible results", "gentle formula", "quick absorption", "skin-friendly ingredients", "non-greasy finish"],
    "Electronics": ["stable connectivity", "long battery life", "fast performance", "compact build", "plug-and-play setup"],
    "Furniture & Interior": ["sturdy build", "space-smart proportions", "easy assembly", "clean finish", "long-lasting frame"],
    "Health": ["daily wellness support", "easy routine", "trusted formulation", "consistent dosage", "no artificial fillers"],
    "Sports": ["strong grip", "durable build", "stable balance", "sweat resistance", "easy storage"],
    "Grocery": ["fresh quality", "careful sourcing", "no added preservatives", "sealed packaging", "good value"],
    "Books": ["clear printing", "quality binding", "easy readability", "well-structured content", "handy size"],
    "Pet Supplies": ["pet-safe materials", "easy cleaning", "comfortable fit", "durable stitching", "secure hold"],
    "Toys & Games": ["safe materials", "skill building", "hours of play", "sturdy pieces", "easy storage"],
    "Home & Kitchen": ["even heat spread", "easy cleaning", "space-saving design", "sturdy handles", "everyday durability"],
}

MATERIAL_LINE = [
    "The material and finish were both chosen with practical use in mind.",
    "Build quality is the kind that handles regular use without complaint.",
    "The finishing is neat and it feels solid in the hand.",
]
USE_LINE = [
    "It works equally well at home, in the office or as a gift.",
    "It slots into a daily routine without any fuss.",
    "Suitable for beginners and regular users alike.",
]
CARE_LINE = [
    "Care instructions are simple, with no real maintenance overhead.",
    "Both cleaning and storage are straightforward.",
    "With a little care it will last a good long while.",
]

# Negative terms appended to every image query.
BASE_NEGATIVES = "cartoon, illustration, drawing, sketch, text overlay, watermark, collage"

CATEGORY_NEGATIVES = {
    "Clothing": "mannequin only, flat lay clutter, blurry face",
    "Footwear": "feet closeup, dirty shoes, single shoe",
    "Beauty": "medical, hospital, laboratory",
    "Electronics": "circuit board, disassembled parts, cables clutter",
    "Grocery": "raw farm field, supermarket aisle crowd",
    "Health": "pills spilled, syringe, hospital bed",
    "Books": "library shelf far shot, open pages text closeup",
    "Furniture & Interior": "empty room wide shot, construction site",
    "Sports": "crowd stadium, athlete face closeup",
    "Pet Supplies": "veterinary clinic, sick animal",
    "Toys & Games": "child face closeup, messy playroom",
    "Bags & Accessories": "airport crowd, luggage belt",
}


# ---------------------------------------------------- subcategory overrides
# Category-level axes do not fit every subcategory. Left unchecked they produce
# nonsense such as "Aluminium Yoga Strap" or "Large Breed Bird Seed Mix".
# Only subcategories whose default axes produce bad output are listed here.
SUBCATEGORY_AXES = {

("Sports", "Yoga"): {
    "material": [("Cork", True, True, 1.25), ("TPE", True, False, 1.10),
                 ("Foam", True, True, 0.90), ("Cotton", True, True, 1.05),
                 ("Natural Rubber", True, True, 1.30), ("Microfiber", True, True, 1.15)],
    "usage": [("Non-Slip", True, True, 1.10), ("Extra Thick", True, True, 1.20),
              ("Travel", True, False, 0.95), ("Eco-Friendly", True, False, 1.22),
              ("Beginner", True, False, 0.80), ("Studio", True, False, 1.15)],
},
("Sports", "Water Sports"): {
    "material": [("Silicone", True, True, 1.05), ("Neoprene", True, True, 1.20),
                 ("Anti-Fog", True, False, 1.15), ("Polyester", True, True, 0.92),
                 ("PVC", True, False, 0.85), ("Tempered Lens", True, False, 1.25)],
    "usage": [("Professional", True, False, 1.50), ("Training", True, False, 1.00),
              ("Beginner", True, False, 0.80), ("Junior", True, False, 0.82),
              ("Quick-Dry", True, False, 1.10), ("UV-Protective", True, False, 1.18)],
},

("Books", "Stationery"): {
    "format": [("Spiral-Bound", True, True, 1.10), ("Hardbound", True, True, 1.40),
               ("A5", True, False, 0.90), ("A4", True, False, 1.15),
               ("Ruled", True, False, 1.00), ("Dotted", True, False, 1.05)],
    "audience": [("for Students", True, False, 0.95), ("for Office", True, False, 1.15),
                 ("for Artists", True, False, 1.25), ("Pack of 3", True, False, 2.30),
                 ("Pack of 5", True, False, 3.60), ("Gift Edition", True, False, 1.50)],
},
("Books", "Office Supplies"): {
    "format": [("Metal", True, True, 1.35), ("Plastic", True, False, 0.85),
               ("Heavy-Duty", True, False, 1.30), ("Compact", True, False, 0.88),
               ("Magnetic", True, True, 1.20), ("Transparent", True, True, 0.95)],
    "audience": [("for Office", True, False, 1.10), ("for Home Desk", True, False, 0.95),
                 ("Pack of 2", True, False, 1.80), ("Pack of 10", True, False, 5.50),
                 ("Refillable", True, False, 1.15), ("Wall-Mounted", True, True, 1.25)],
},
("Books", "Art Supplies"): {
    "format": [("Professional Grade", True, False, 1.60), ("Student Grade", True, False, 0.82),
               ("Wooden Case", True, True, 1.45), ("Tin Box", True, True, 1.20),
               ("Travel Size", True, False, 0.78), ("Studio Size", True, False, 1.40)],
    "audience": [("Set of 12", True, False, 1.00), ("Set of 24", True, False, 1.75),
                 ("Set of 36", True, False, 2.50), ("for Beginners", True, False, 0.88),
                 ("for Professionals", True, False, 1.50), ("for Kids", True, True, 0.80)],
},

("Pet Supplies", "Pet Food"): {
    "size": [("Small Breed", True, False, 0.85), ("Adult", True, False, 1.00),
             ("Senior", True, False, 1.10), ("Puppy", True, False, 1.05),
             ("All Life Stages", True, False, 1.02), ("Indoor", True, False, 1.05)],
    "material": [("Chicken Flavour", True, False, 1.00), ("Salmon Flavour", True, False, 1.25),
                 ("Grain-Free", True, False, 1.40), ("High-Protein", True, False, 1.30),
                 ("1kg Pack", True, False, 1.00), ("5kg Pack", True, False, 4.20)],
},
("Pet Supplies", "Aquarium"): {
    "size": [("Nano", True, False, 0.75), ("20L", True, False, 1.00),
             ("50L", True, False, 1.70), ("100L", True, False, 2.80),
             ("Compact", True, False, 0.88), ("Wide", True, False, 1.25)],
    "material": [("Glass", True, True, 1.20), ("Acrylic", True, True, 1.35),
                 ("Submersible", True, False, 1.15), ("Low-Noise", True, False, 1.12),
                 ("Adjustable", True, False, 1.08), ("Energy-Saving", True, False, 1.18)],
},
("Pet Supplies", "Pet Toys"): {
    "size": [("Small Breed", True, False, 0.85), ("Medium Breed", True, False, 1.00),
             ("Large Breed", True, False, 1.30), ("For Puppies", True, False, 0.88),
             ("For Kittens", True, False, 0.86), ("Multi-Pack", True, False, 2.20)],
    "material": [("Rubber", True, True, 1.00), ("Rope", True, True, 0.90),
                 ("Plush", True, True, 1.10), ("Squeaky", True, False, 1.05),
                 ("Non-Toxic", True, False, 1.15), ("Durable", True, False, 1.20)],
},

("Other", "Cleaning"): {
    "material": [("Microfiber", True, True, 1.15), ("Antibacterial", True, False, 1.25),
                 ("Lemon Scent", True, False, 1.05), ("Fragrance-Free", True, False, 1.02),
                 ("Concentrated", True, False, 1.30), ("Eco-Friendly", True, False, 1.28)],
    "feature": [("Refill Pack", True, False, 0.85), ("Pack of 3", True, False, 2.10),
                ("Heavy-Duty", True, False, 1.20), ("Compact", True, False, 0.92),
                ("Cordless", True, False, 1.45), ("Multi-Surface", True, False, 1.12)],
},
("Furniture & Interior", "Bedding & Bath"): {
    "material": [("Cotton", True, True, 1.00), ("Egyptian Cotton", True, True, 1.70),
                 ("Microfiber", True, True, 0.88), ("Bamboo", True, True, 1.35),
                 ("Linen", True, True, 1.45), ("Fleece", True, True, 1.10)],
    "feature": [("King Size", True, False, 1.50), ("Queen Size", True, False, 1.20),
                ("Single", True, False, 0.80), ("Quick-Dry", True, False, 1.10),
                ("Hypoallergenic", True, False, 1.25), ("Set of 2", True, False, 1.85)],
},
("Electronics", "Small Appliances"): {
    "material": [("Stainless Steel", True, True, 1.35), ("Plastic Body", True, False, 0.85),
                 ("Ceramic Plate", True, True, 1.25), ("Copper Coil", True, False, 1.30),
                 ("Glass Panel", True, True, 1.20), ("Matte Finish", True, True, 1.08)],
    "feature": [("Energy-Saving", True, False, 1.18), ("Remote Control", True, False, 1.25),
                ("Auto Shut-Off", True, False, 1.15), ("Compact", True, False, 0.90),
                ("Multi-Speed", True, False, 1.12), ("Portable", True, True, 1.05)],
},
("__dropped__", "Home Organization"): {
    "material": [("Plastic", True, False, 0.85), ("Bamboo", True, True, 1.30),
                 ("Fabric", True, True, 0.95), ("Metal Wire", True, True, 1.20),
                 ("Acrylic", True, True, 1.25), ("Woven", True, True, 1.15)],
    "feature": [("Stackable", True, False, 1.08), ("Foldable", True, True, 1.05),
                ("Set of 4", True, False, 2.60), ("Wall-Mounted", True, True, 1.20),
                ("Transparent", True, True, 1.02), ("Adjustable", True, False, 1.12)],
},

("Health", "Medical Devices"): {
    "form": [("Digital", True, True, 1.20), ("Automatic", True, False, 1.35),
             ("Portable", True, True, 1.10), ("Rechargeable", True, False, 1.28),
             ("Wrist Type", True, False, 0.90), ("Upper Arm Type", True, False, 1.15)],
    "claim": [("Clinically Validated", True, False, 1.30), ("Large Display", True, False, 1.08),
              ("Memory Function", True, False, 1.15), ("Bluetooth Sync", True, False, 1.40),
              ("Fast Reading", True, False, 1.12), ("CE Certified", True, False, 1.10)],
},
("Health", "Personal Care"): {
    "form": [("Electric", True, True, 1.35), ("Manual", True, False, 0.80),
             ("Rechargeable", True, False, 1.30), ("Cordless", True, False, 1.25),
             ("Travel Size", True, False, 0.85), ("Pack of 2", True, False, 1.80)],
    "claim": [("Soft Bristle", True, False, 1.05), ("Deep Clean", True, False, 1.15),
              ("Gentle", True, False, 1.02), ("Waterproof", True, False, 1.18),
              ("Multi-Mode", True, False, 1.28), ("Dermatologist Tested", True, False, 1.20)],
},
("Health", "First Aid"): {
    "form": [("Sterile", True, False, 1.10), ("Waterproof", True, False, 1.18),
             ("Latex-Free", True, False, 1.12), ("Compact", True, False, 0.88),
             ("Travel Kit", True, False, 1.05), ("Family Size", True, False, 1.60)],
    "claim": [("Pack of 10", True, False, 1.00), ("Pack of 25", True, False, 2.10),
              ("Pack of 50", True, False, 3.80), ("Hypoallergenic", True, False, 1.15),
              ("Quick-Heal", True, False, 1.20), ("Fabric", True, True, 1.08)],
},

("Electronics", "Cameras"): {
    "feature": [("4K", True, False, 1.45), ("Waterproof", True, False, 1.25),
                ("Stabilized", True, False, 1.35), ("Wide-Angle", True, True, 1.20),
                ("Compact", True, False, 0.90), ("Pro", True, False, 1.55)],
    "build": [("Aluminium Body", True, True, 1.30), ("Carbon Fiber", True, True, 1.60),
              ("Foldable", True, True, 1.18), ("Matte Finish", True, True, 1.05),
              ("Heavy-Duty", True, False, 1.20), ("Lightweight", True, False, 1.02)],
},

("Grocery", "Bakery"): {
    "grade": [("Fresh Baked", True, True, 1.10), ("Artisan", True, True, 1.45),
              ("Whole Wheat", True, True, 1.15), ("Sugar-Free", True, False, 1.20),
              ("Eggless", True, False, 1.08), ("Premium", True, False, 1.40)],
    "pack": [("Box of 4", True, False, 1.00), ("Box of 6", True, False, 1.45),
             ("Box of 12", True, False, 2.70), ("Single", True, False, 0.40),
             ("Party Size", True, False, 3.20), ("Mini Pack", True, False, 0.65)],
},
("Grocery", "Dairy & Frozen"): {
    "grade": [("Full Cream", True, False, 1.10), ("Low Fat", True, False, 1.05),
              ("Organic", True, True, 1.55), ("Premium", True, False, 1.40),
              ("Everyday", True, False, 0.85), ("Imported", True, False, 1.60)],
    "pack": [("500ml", True, False, 1.00), ("1L", True, False, 1.85),
             ("250g", True, False, 0.58), ("Family Pack", True, False, 2.40),
             ("Pack of 6", True, False, 3.10), ("Value Pack", True, False, 1.70)],
},
}


# ------------------------------------------------------------ "Other" axes
# Kept deliberately generic: items in "Other" have little in common, so any
# narrow material or feature axis would misfire across the subcategories.
CATEGORY_AXES["Other"] = {
    "material": [
        ("Wooden", True, True, 1.30), ("Metal", True, True, 1.25),
        ("Acrylic", True, True, 1.15), ("Fabric", True, True, 0.95),
        ("Silicone", True, True, 0.90), ("Glass", True, True, 1.20),
    ],
    "feature": [
        ("Personalized", True, False, 1.35), ("Reusable", True, False, 1.10),
        ("Portable", True, True, 1.05), ("Set of 2", True, False, 1.80),
        ("Pack of 6", True, False, 3.20), ("Rechargeable", True, False, 1.40),
    ],
}
BENEFITS["Other"] = [
    "handy everyday use", "makes a good gift", "compact and portable",
    "sturdy build", "easy to store",
]
CATEGORY_NEGATIVES["Other"] = "crowded market stall, cluttered shelf, blurry background"

# Preserved from the former Home & Kitchen category. Cookware, tableware and
# kitchen appliances need material/feature axes; the Furniture and Electronics
# defaults would produce "Velvet Rustic Dinner Plate Set" or "Fast-Charging Blender".
_KITCHEN_AXES = {
    "material": [
        ("Stainless Steel", True, True, 1.35), ("Ceramic", True, True, 1.20),
        ("Cast Iron", True, True, 1.45), ("Glass", True, True, 1.10),
        ("Bamboo", True, True, 1.15), ("Non-Stick Coated", True, True, 1.05),
        ("Silicone", True, True, 0.90), ("Copper", True, True, 1.60),
    ],
    "feature": [
        ("Dishwasher-Safe", True, False, 1.08), ("Heat-Resistant", True, False, 1.10),
        ("Stackable", True, False, 1.05), ("Multi-Purpose", True, False, 1.12),
        ("Compact", True, False, 0.92), ("Set of 3", True, False, 2.10),
    ],
}

SUBCATEGORY_AXES[("Furniture & Interior", "Cookware")] = _KITCHEN_AXES
SUBCATEGORY_AXES[("Furniture & Interior", "Tableware")] = _KITCHEN_AXES
SUBCATEGORY_AXES[("Electronics", "Kitchen Appliances")] = _KITCHEN_AXES
