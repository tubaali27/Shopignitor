"""
Seed taxonomy, part C: the "Other" category.

"Other" has to exist in the catalog because sellers genuinely do open general
stores ("I'll sell whatever, haven't decided yet").

But "Other" must not mean "any random product". If it did, retrieval would be
useless -- any of the 20,000 rows could be pulled for an "Other" store.

Instead, "Other" holds items that genuinely do not belong to a single category:
gifts, seasonal goods, novelty items, car accessories, party supplies. This is
real general-store inventory, not a dumping ground.
"""

TAXONOMY_C = {

"Other": {
  "Gift Items": [
    ("Gift Hamper", 2500, 25000, "gift hamper basket", "C"),
    ("Gift Card Holder", 400, 3000, "gift card holder envelope", "C"),
    ("Personalized Mug", 900, 6000, "personalized printed mug", "L"),
    ("Photo Keychain", 350, 2500, "photo keychain gift", "M"),
    ("Gift Wrapping Set", 600, 4500, "gift wrapping paper set", "C"),
    ("Engraved Plaque", 2000, 15000, "engraved wooden plaque", "M"),
    ("Gift Basket", 3000, 22000, "gift basket assorted", "C"),
    ("Greeting Card Pack", 300, 2200, "greeting cards pack", "C"),
    ("Memory Photo Book", 1500, 11000, "photo memory book album", "M"),
    ("Custom Name Necklace", 1800, 14000, "custom name necklace gift", "M"),
  ],
  "Seasonal & Festive": [
    ("Eid Decoration Set", 1200, 10000, "festive decoration set", "C"),
    ("Fairy Light String", 700, 6000, "festive fairy lights", "C"),
    ("Ramadan Lantern", 900, 8000, "decorative lantern festive", "M"),
    ("Winter Gift Set", 2500, 18000, "winter gift set box", "C"),
    ("Festive Table Setting", 2000, 15000, "festive table decor set", "C"),
    ("Party Banner", 400, 3000, "party banner decoration", "C"),
    ("Bunting Flags", 500, 3500, "bunting flags decor", "C"),
    ("Decorative Candle Set", 1200, 9000, "decorative candle set", "L"),
    ("Festive Cushion Cover", 800, 6000, "festive cushion cover", "C"),
    ("Seasonal Wreath", 1500, 12000, "decorative wreath door", "C"),
  ],
  "Novelty & Trending": [
    ("Fidget Toy", 300, 2500, "fidget toy stress", "C"),
    ("Desk Gadget", 800, 6500, "desk gadget novelty", "M"),
    ("LED Neon Sign", 2500, 20000, "led neon sign decor", "C"),
    ("Stress Ball", 250, 1800, "stress relief ball", "C"),
    ("Miniature Figurine", 700, 5500, "miniature figurine collectible", "M"),
    ("Mood Lamp", 1500, 11000, "color changing mood lamp", "C"),
    ("Novelty Bottle Opener", 400, 3200, "novelty bottle opener", "M"),
    ("Magnetic Sculpture Toy", 900, 7000, "magnetic desk sculpture toy", "M"),
    ("Levitating Globe", 4000, 28000, "levitating globe gadget", "M"),
    ("Retro Cassette Speaker", 2500, 18000, "retro style speaker novelty", "M"),
  ],
  "Travel Essentials": [
    ("Neck Pillow", 900, 7000, "travel neck pillow", "C"),
    ("Luggage Tag", 300, 2500, "luggage tag travel", "C"),
    ("Travel Adapter", 1200, 9000, "universal travel adapter", "L"),
    ("Passport Holder", 800, 6500, "passport holder cover", "D"),
    ("Compression Socks", 900, 7000, "compression travel socks", "M"),
    ("Foldable Travel Bag", 1500, 11000, "foldable travel bag", "M"),
    ("Travel Bottle Set", 600, 4500, "travel bottle set toiletry", "L"),
    ("Eye Mask", 400, 3000, "sleep eye mask travel", "D"),
    ("Travel Blanket", 1800, 13000, "travel blanket compact", "C"),
    ("Digital Luggage Scale", 1200, 8500, "digital luggage scale", "D"),
  ],
  "Car Accessories": [
    ("Car Phone Holder", 900, 6500, "car phone holder mount", "D"),
    ("Car Seat Cover", 4000, 28000, "car seat cover set", "D"),
    ("Car Air Freshener", 300, 2500, "car air freshener", "C"),
    ("Steering Wheel Cover", 1200, 9000, "steering wheel cover", "D"),
    ("Car Vacuum Cleaner", 3500, 22000, "portable car vacuum cleaner", "D"),
    ("Dashboard Camera", 6000, 40000, "dash camera car", "D"),
    ("Car Floor Mats", 2500, 18000, "car floor mats set", "D"),
    ("Car Organizer", 1500, 11000, "car boot organizer", "D"),
    ("Car Sunshade", 900, 7000, "car windshield sunshade", "M"),
    ("Tyre Inflator", 4500, 26000, "portable tyre inflator", "D"),
  ],
  "Party Supplies": [
    ("Balloon Pack", 300, 2500, "party balloons pack", "C"),
    ("Paper Plates Set", 400, 3000, "disposable paper plates party", "L"),
    ("Party Hats", 300, 2200, "party hats set", "C"),
    ("Cake Topper", 400, 3200, "cake topper decoration", "C"),
    ("Confetti Poppers", 350, 2600, "confetti popper party", "C"),
    ("Disposable Cups", 300, 2400, "disposable party cups", "L"),
    ("Photo Booth Props", 700, 5000, "photo booth props party", "C"),
    ("Table Cover", 500, 3800, "party table cover", "C"),
    ("Number Foil Balloon", 500, 4000, "number foil balloon", "C"),
    ("Party Favor Bags", 400, 3000, "party favor bags", "C"),
  ],
  "Cleaning": [
    ("Vacuum Cleaner", 12000, 80000, "vacuum cleaner", "D"),
    ("Microfiber Cloth Set", 600, 4500, "microfiber cleaning cloths", "C"),
    ("Mop and Bucket", 2000, 14000, "mop and bucket set", "C"),
    ("Dish Soap", 300, 2500, "dish soap bottle", "C"),
    ("Cleaning Spray", 400, 3500, "cleaning spray bottle", "C"),
    ("Broom Set", 900, 6000, "broom dustpan set", "C"),
    ("Sponge Pack", 250, 2000, "cleaning sponge pack", "C"),
    ("Trash Can", 1500, 12000, "kitchen trash can", "M"),
    ("Laundry Detergent", 700, 6000, "laundry detergent bottle", "C"),
    ("Steam Cleaner", 8000, 45000, "handheld steam cleaner", "M"),
  ],
  "Multi-Purpose Utility": [
    ("Tool Kit", 2500, 20000, "home tool kit set", "D"),
    ("Extension Cord", 900, 7000, "extension cord power strip", "L"),
    ("Torch Flashlight", 800, 6500, "led torch flashlight", "D"),
    ("Measuring Tape", 400, 3000, "measuring tape tool", "C"),
    ("Duct Tape Roll", 300, 2200, "duct tape roll", "M"),
    ("Rechargeable Battery Pack", 1500, 11000, "rechargeable batteries pack", "M"),
    ("Padlock", 600, 4500, "padlock security", "M"),
    ("Utility Knife", 500, 4000, "utility cutter knife", "M"),
    ("Cable Ties Pack", 300, 2200, "cable ties pack", "M"),
    ("Emergency Light", 2000, 14000, "emergency rechargeable light", "L"),
  ],
},

}
