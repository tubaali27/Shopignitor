"""
Roman Urdu and colloquial product lexicon.

WHY THIS EXISTS

The product catalog is entirely in English ("Leather Shoes", "Cookware"), but
Pakistani sellers describe their business like this:

    "hum joota banate hain saddar me"
    "bachon k kapre bechta hoon thok me"
    "bartan aur crockery ka kaam hai"

The model had never seen the word "joota" during training, so it guessed from
generic Roman Urdu signal such as "banate hain" and picked the wrong category.
This was the single largest source of error on the organic eval set: adding
this lexicon moved organic accuracy from 76% to 90.7%.

The entries below are words that cannot come from the catalog, because the
catalog holds English SKU names, but which users type every day. It also covers
British/American spelling splits and casual English synonyms ("tees", "specs",
"jewellery").

This lexicon is used for TRAINING ONLY. The test set is built from held-out
catalog product types, so the holdout remains intact.
"""

URDU_LEXICON = {

"Clothing": [
    "kapre", "kapray", "kapda", "kapray bachon ke", "ladies suits", "gents kapre",
    "shalwar kameez", "kurta", "kurti", "abaya", "abayas", "hijab", "scarf",
    "dupatta", "unstitched", "stitched suits", "lawn ka suit", "sherwani",
    "lehenga", "saree", "frock", "sweater", "jacket", "sardi ke kapre",
    "garam kapre", "banyan", "tees", "t shirts", "shirtein", "pant shirt",
    "jeans pant", "maternity wear", "modest wear", "streetwear", "linen basics",
    "boutique ka saman", "bridal wear", "party wear", "casual wear",
    "korean fashion", "school uniform", "uniform",
],

"Footwear": [
    "joota", "joote", "jooti", "jutay", "jooty", "chappal", "chappalain",
    "sandal", "sandlein", "khussa", "peshawari chappal", "sports shoes",
    "school ke joote", "heels wale joote", "bachon ki jooti", "boot",
    "boots sardi ke", "slipper", "hawai chappal", "kheri", "pumpy",
    "flats", "loafer", "sneaker", "canvas shoes", "leather shoes",
],

"Bags & Accessories": [
    "bag", "bags", "basta", "school basta", "purse", "purse ladies",
    "handbag", "batwa", "wallet", "belt", "peti", "ghadi", "ghari",
    "wrist watch", "watch", "jewellery", "jewelry", "zewar", "artificial jewellery",
    "chandbali", "jhumka", "jhumkay", "locket", "chain", "kangan", "churiyan",
    "chashma", "chashmay", "sunglasses", "specs", "suitcase", "trolley bag",
    "safar ka bag", "luggage", "clutch", "pouch",
],

"Beauty": [
    "cosmetics", "makeup ka saman", "singhar ka saman", "kareem", "cream",
    "face wash", "sabun", "soap", "shampoo", "tel", "baalon ka tel",
    "hair oil", "mehndi", "henna", "surma", "kajal", "lipstick",
    "nail polish", "nail paint", "perfume", "itar", "attar", "sent",
    "body spray", "deodorant", "ubtan", "face pack", "skincare ka saman",
    "beauty products", "salon ka saman", "hair color", "khusbu",
],

"Electronics": [
    "mobile ka saman", "mobile accessories", "charger", "data cable",
    "hands free", "earphone", "headphone", "speaker", "laptop",
    "computer ka saman", "cctv camera", "camera", "led", "tv",
    "smart watch", "power bank", "mobile cover", "screen protector",
    "gaming ka saman", "printer", "usb", "memory card", "router",
    "electronics ka saman", "gadgets", "networking equipment", "drone",
    # displays: a seller of TVs or monitors had nowhere to land before
    "lcd", "lcds", "led tv", "lcd tv", "television", "tv", "tv screen",
    "smart tv", "monitor", "monitors", "computer screen", "projector",
    "display", "displays", "screen", "screens", "tv wall mount",
    # absorbed from the former Home & Kitchen category: anything powered
    "pressure cooker", "blender", "juicer", "kettle", "toaster", "microwave",
    "istri", "iron", "pankha", "fan", "cooler", "vacuum cleaner",
    "water dispenser", "air fryer", "ghar ke appliances",
],

"Furniture & Interior": [
    "furniture", "sofa", "sofa set", "palang", "bed", "almari", "wardrobe",
    "mez", "table", "kursi", "kursiyan", "chair", "dressing table",
    "showcase", "shelf", "rack", "lakri ka furniture", "office furniture",
    "study table", "bunk bed", "gadda", "mattress", "aaina", "mirror",
    "wall art", "photo frame", "lamp", "chandelier", "interior ka saman",
    "decoration pieces", "curtain rod",
    # absorbed from the former Home & Kitchen category
    "bartan", "bartan crockery", "kitchen ka saman", "ghar ka saman",
    "pateeli", "degchi", "karahi", "tawa", "chamach", "chamchay",
    "plate", "plates", "glass", "cup", "chai ka set", "crockery",
    "cutlery", "chaadar", "bed sheet", "razai", "kambal", "takiya",
    "tolia", "towel", "parda", "curtains",
],

"Health": [
    "dawai", "dawaiyan", "supplement", "supplements", "vitamins", "goliyan",
    "protein powder", "whey protein", "gym supplements", "herbal dawai",
    "desi ilaj", "hakeem ka nuskha", "sehat ka saman", "medical saman",
    "thermometer", "bp machine", "sugar machine", "first aid",
    "bachon ki dawai", "baby care", "mother care", "wheel chair",
    "mask", "sanitizer", "wellness products", "hearing aid", "brace",
],

"Sports": [
    "khel ka saman", "sports ka saman", "cricket ka saman", "bat", "ball",
    "football", "gym ka saman", "gym equipment", "dumbbell", "wazan",
    "treadmill", "cycle", "bicycle", "cycling ka saman", "badminton",
    "racket", "hockey", "volleyball", "swimming ka saman", "yoga mat",
    "camping ka saman", "hiking ka saman", "tent", "boxing gloves",
    "jersey", "kit",
],

"Grocery": [
    "kirana", "kiryana", "grocery ka saman", "rashan", "atta", "chawal",
    "chaval", "daal", "dalein", "cheeni", "namak", "tel", "ghee",
    "desi ghee", "masala", "masalay", "achar", "chai", "chaye",
    "coffee", "biscuit", "namkeen", "dry fruits", "khajoor", "shehad",
    "honey", "doodh", "dahi", "makhan", "anda", "sabzi", "phal",
    "bakery ka saman", "cake", "roti", "double roti", "frozen saman",
    "juice", "sharbat", "khane ka saman",
],

"Books": [
    "kitab", "kitabain", "kitaben", "books", "novel", "urdu novel",
    "digest", "risala", "course ki kitaben", "school ki kitaben",
    "copiyan", "copy", "register", "stationery", "stationary",
    "qalam", "pen", "pencil", "rubber", "sharpener", "notebook",
    "diary", "guide", "past papers", "islamic kitaben", "quran",
    "bachon ki kahani", "story books", "art ka saman", "colors",
    "paint brush", "sketch book", "office ka saman",
],

"Pet Supplies": [
    "janwaron ka saman", "pet ka saman", "kuttay ka khana", "dog food",
    "billi ka khana", "cat food", "kuttay ka saman", "billi ka saman",
    "parinday", "birds ka saman", "kabutar", "pigeon ka daana",
    "tota", "parrot ka khana", "pinjra", "cage", "machli", "fish",
    "aquarium", "fish tank", "chara", "daana", "pet shampoo",
    "collar", "leash", "pet toys", "janwaron ki dawai",
],

"Toys & Games": [
    "khilona", "khilonay", "khilone", "toys", "bachon ke khilonay",
    "gudiya", "doll", "teddy bear", "cars", "remote control car",
    "puzzle", "blocks", "lego", "board game", "ludo", "carrom",
    "carrom board", "chess", "shatranj", "taash", "cards",
    "bachon ki cycle", "scooter", "jhoola", "cricket set bachon ka",
    "educational toys", "stem kit", "baby toys", "rattle",
],


"Other": [
    "gift", "gifts", "tohfa", "gift hamper", "gift box", "shadi ka saman",
    "decoration ka saman", "party ka saman", "ghubaray", "balloons",
    "general store", "karyana store", "sab kuch", "mix saman",
    "gaari ka saman", "car ka saman", "seat cover", "auzaar", "tools",
    "hardware", "taala", "lock", "torch", "battery", "extension",
    "souvenir", "keychain", "novelty items", "trending items",
    "miscellaneous", "assorted", "variety store",
    # absorbed from the former Home & Kitchen category: cleaning supplies
    "safai ka saman", "detergent", "surf", "jhaaru", "pocha",
    "cleaning ka saman", "sponge", "phenyl",
],
}


def lexicon_keywords(category: str):
    return URDU_LEXICON.get(category, [])


def all_lexicon_words():
    out = set()
    for v in URDU_LEXICON.values():
        out |= set(v)
    return out


if __name__ == "__main__":
    total = sum(len(v) for v in URDU_LEXICON.values())
    print(f"{total} lexicon entries across {len(URDU_LEXICON)} categories")
    for k, v in URDU_LEXICON.items():
        print(f"  {k:<22} {len(v)}")
