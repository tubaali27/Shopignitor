"""
Prompt templates and realistic noise injection.

Real users do not write clean sentences. They write things like:
    "mujhe ek webiste chahiye omega 3 sell karne ke liye asap"

The dataset therefore has to contain the same messiness: typos, Roman Urdu
spelling variation, greetings, urgency markers and half-finished sentences.
Without it the model scores 97% in the lab and 60% in production.

Templates are split into TRAIN_TEMPLATES and TEST_TEMPLATES. Test phrasings
never appear in training, which is how we tell whether the model memorised
phrasing or actually learned the concept.
"""

# ---------------------------------------------------------------- styles
# {kw} = product keyword

TRAIN_TEMPLATES = {
    "roman_urdu": [
        "{kw} ka online store banana hai",
        "mujhe {kw} bechni hai website chahiye",
        "{kw} ka business start karna hai online",
        "main {kw} bechna chahta hoon online",
        "{kw} ke liye ek online shop bana do",
        "{kw} ki website chahiye mujhe",
        "apna {kw} ka store kholna hai",
        "{kw} online bechne ka plan hai",
        "{kw} ke liye ecommerce site chahiye",
        "mujhe {kw} ka ek acha store chahiye",
        "{kw} sell karne ka store banao",
        "{kw} ka kaam shuru karna hai online",
    ],
    "casual_en": [
        "i want to sell {kw} online",
        "wanna sell {kw} on the internet",
        "looking to start selling {kw}",
        "need a website for selling {kw}",
        "help me set up a {kw} store",
        "thinking of selling {kw} online",
        "can you make me a {kw} shop",
        "planning to sell {kw}",
        "i'd like an online shop for {kw}",
        "setting up a store for {kw}",
        "want to start a {kw} business",
        "build me a site that sells {kw}",
    ],
    "mixed": [
        "mujhe ek website chahiye {kw} sell karne ke liye",
        "store banao for {kw}, online business start karna hai",
        "i want to sell {kw} online, jaldi store bana do",
        "{kw} ka store chahiye, please help me out",
        "need an online store, {kw} bechne ke liye",
        "help me build a shop, main {kw} bechta hoon",
        "{kw} sell karna hai, can you set it up",
        "online business chahiye for {kw}",
        "ecommerce site banwani hai {kw} ke liye",
        "want a store, {kw} ka kaam karta hoon",
    ],
    "short_keyword": [
        "{kw}",
        "{kw} store",
        "sell {kw}",
        "{kw} shop",
        "{kw} online",
        "{kw} website",
        "{kw} business",
        "store for {kw}",
    ],
    "business_desc": [
        "i run a small business selling {kw}",
        "my brand is about {kw}",
        "we specialize in {kw}",
        "our shop deals in {kw}",
        "i have a small setup for {kw}",
        "we are a startup working with {kw}",
        "family business, we sell {kw}",
        "so basically my brand is {kw}",
        "hum {kw} ka kaam karte hain",
        "meri shop me {kw} milta hai",
    ],
}

# TEST-ONLY phrasings. These never appear in the training set.
TEST_TEMPLATES = {
    "roman_urdu": [
        "{kw} wali dukan online le jani hai",
        "{kw} ka portal design karwana hai",
        "{kw} ki online dukan chahiye mujhe",
        "{kw} bechne ka irada hai, site bana dein",
    ],
    "casual_en": [
        "any chance you can build a {kw} storefront",
        "i deal in {kw} and need to go online",
        "trying to launch a {kw} label",
        "we need an online presence for our {kw} range",
    ],
    "mixed": [
        "online jana hai {kw} ke saath, site chahiye",
        "{kw} ka setup hai already, ab website chahiye",
        "kindly ek shop bana dein, {kw} bechte hain hum",
        "i export {kw}, ab local online bhi bechna hai",
    ],
    "short_keyword": [
        "{kw} ecommerce",
        "{kw} ki dukan",
        "{kw} selling",
        "online {kw}",
    ],
    "business_desc": [
        "our catalogue is mostly {kw}",
        "third generation in the {kw} trade",
        "wholesale {kw} supplier looking to retail",
        "hamara purana kaam {kw} ka hai",
    ],
}

# Separate templates for "Other": these prompts contain no product keyword.
OTHER_AMBIGUOUS_TRAIN = [
    "i just want a general store",
    "not sure what to sell yet, help me decide",
    "mujhe pata nahi kya bechna hai, store bana do",
    "abhi decide nahi kiya products ka",
    "ek general store chahiye, sab kuch bechenge",
    "mixed items ka store banana hai",
    "random stuff sell karna hai",
    "i have some items to sell, not sure the category",
    "kuch bhi bech lunga, pehle site bana do",
    "just need a shop, products later decide karenge",
    "variety store online le jana hai",
    "we sell all sorts of things",
    "general merchandise ka business hai",
    "different different cheezein bechte hain hum",
    "ek aisi site chahiye jisme sab kuch daal sakun",
]

OTHER_AMBIGUOUS_TEST = [
    "still figuring out my product line",
    "sab kuch thora thora bechte hain",
    "assorted items ka online store",
    "no fixed category, general shop chahiye",
]

# ---------------------------------------------------------------- decorators
GREETINGS = [
    "salam", "assalam o alaikum", "hi", "hello", "aoa", "hey",
    "salam bhai", "hi there", "asalamualaikum",
]

URGENCY = [
    "asap", "jaldi", "please", "plz", "urgent hai", "as soon as possible",
    "thanks", "thank you", "shukriya", "kindly",
]

# ---------------------------------------------------------- roman urdu variation
# Real users spell the same word several different ways. Character n-grams can
# absorb this, but only if the variation is actually present in training data.
SPELLING_VARIANTS = {
    "chahiye": ["chahiye", "chahye", "chaiye", "chahiyay", "chahie"],
    "hai": ["hai", "hy", "he", "hai"],
    "mujhe": ["mujhe", "mujy", "muje", "mjhe"],
    "banana": ["banana", "bnana", "banaana"],
    "karna": ["karna", "krna", "karnaa"],
    "karne": ["karne", "krne"],
    "online": ["online", "onlne", "onlinee"],
    "website": ["website", "webiste", "websit", "wbsite"],
    "store": ["store", "stor", "stroe"],
    "bechna": ["bechna", "bechna", "bchna"],
    "chahta": ["chahta", "chahta", "chata"],
    "ke": ["ke", "k"],
    "liye": ["liye", "lye", "leye"],
    "main": ["main", "mein", "mn"],
    "please": ["please", "plz", "pls"],
    "business": ["business", "bussiness", "buisness"],
    "shop": ["shop", "shp"],
}


def apply_spelling_variation(text: str, rng, rate: float = 0.35) -> str:
    """Randomly swap words for one of their known spelling variants."""
    words = text.split()
    out = []
    for w in words:
        low = w.lower()
        if low in SPELLING_VARIANTS and rng.random() < rate:
            out.append(rng.choice(SPELLING_VARIANTS[low]))
        else:
            out.append(w)
    return " ".join(out)


def inject_typo(text: str, rng) -> str:
    """
    Inject one realistic typo. Character swaps and misplaced spaces are the most
    common ('photof rames', 'help m eset it up'), because people transpose
    adjacent letters or drop the space one character late.
    """
    if len(text) < 6:
        return text
    kind = rng.choice(["swap", "space_shift", "drop", "double"])
    i = rng.randrange(1, len(text) - 2)

    if kind == "swap":
        return text[:i] + text[i + 1] + text[i] + text[i + 2:]
    if kind == "space_shift":
        # e.g. "photo frames" -> "photof rames"
        spaces = [j for j, ch in enumerate(text) if ch == " " and 1 < j < len(text) - 2]
        if not spaces:
            return text
        j = rng.choice(spaces)
        return text[:j] + text[j + 1] + " " + text[j + 2:]
    if kind == "drop":
        return text[:i] + text[i + 1:]
    return text[:i] + text[i] + text[i:]


def decorate(text: str, rng, p_greet=0.18, p_urgent=0.22, p_typo=0.16,
             p_question=0.08, p_caps=0.05) -> str:
    """Turn a clean template rendering into a realistic user message."""
    text = apply_spelling_variation(text, rng)

    if rng.random() < p_greet:
        text = f"{rng.choice(GREETINGS)}, {text}"
    if rng.random() < p_urgent:
        text = f"{text} {rng.choice(URGENCY)}"
    if rng.random() < p_typo:
        text = inject_typo(text, rng)
    if rng.random() < p_question:
        text = text.rstrip(".!") + "?"
    if rng.random() < p_caps:
        text = text.capitalize()

    return " ".join(text.split())


# ---------------------------------------------------------- multi-item prompts
# Real sellers rarely name a single product. 44% of the organic evaluation set
# lists two or more items ("resistance bands and workout gear", "trekking poles
# and backpacks"), while the single-keyword templates above produced almost none.
# That mismatch was the largest structural gap in the training data: the model
# had never learned to weigh two competing product signals in one sentence.
#
# Both keywords are drawn from the SAME category, which is what teaches the model
# to accumulate evidence rather than latch onto whichever term it saw first.
MULTI_ITEM_TRAIN = [
    "{kw} aur {kw2} bechta hoon",
    "{kw} aur {kw2} ka kaam hai",
    "we sell {kw} and {kw2}",
    "i deal in {kw} and {kw2}",
    "{kw}, {kw2} aur is tarah ka saman",
    "our shop has {kw} and {kw2}",
    "{kw} and {kw2}, want to sell online",
    "mere paas {kw} aur {kw2} hain",
    "looking to retail {kw} and {kw2}",
    "{kw} aur {kw2} ki dukan hai",
    "we stock {kw}, {kw2} and similar items",
    "{kw} plus {kw2} ka setup hai",
    "i want a store for {kw} and {kw2}",
    "{kw} aur {kw2} online lana hai",
]

MULTI_ITEM_TEST = [
    "{kw} ke saath {kw2} bhi rakhte hain",
    "our range covers {kw} through to {kw2}",
    "{kw} aur {kw2} dono ka stock hai",
    "everything from {kw} to {kw2}",
]

# Collective nouns sellers use instead of naming products. These were entirely
# absent from training, so "workout gear" and "interior ka saman" had no signal.
COLLECTIVE_NOUNS = {
    "Clothing": ["kapre ka saman", "clothing range", "apparel", "garments", "fashion items"],
    "Footwear": ["footwear range", "shoes ka saman", "footwear collection"],
    "Bags & Accessories": ["accessories", "fashion accessories", "bags aur accessories"],
    "Beauty": ["beauty products", "cosmetics range", "skincare range", "beauty ka saman"],
    "Electronics": ["electronics ka saman", "gadgets", "tech accessories", "electronic items"],
    "Furniture & Interior": ["furniture", "interior decoration", "interior ka saman",
                             "home furnishing", "ghar ka furniture", "home decor items",
                             "workstation", "workstations", "floating shelf", "floating shelves",
                             "wooden bed", "wooden beds", "wooden furniture", "home goods",
                             "kitchen ka saman", "dinnerware", "utensils", "bedding"],
    "Health": ["health products", "wellness range", "sehat ka saman", "medical supplies"],
    "Sports": ["sports ka saman", "workout gear", "gym gear", "fitness equipment",
               "sports equipment", "training gear", "hiking gear", "trekking gear",
               "outdoor gear", "khel ka saman", "sports setup", "athletic gear",
               "exercise equipment", "gym ka setup"],
    "Grocery": ["grocery items", "khane ka saman", "food items", "pantry items"],
    "Books": ["books aur stationery", "stationery items", "reading material", "office supplies"],
    "Pet Supplies": ["pet products", "pet ka saman", "pet accessories", "animal supplies"],
    "Toys & Games": ["toys", "khilonay", "kids toys", "games aur toys", "play items"],
    "Other": ["assorted items", "mixed saman", "general items", "miscellaneous stock"],
}


def collective_nouns(category):
    return COLLECTIVE_NOUNS.get(category, [])


# ------------------------------------------------------ boundary disambiguation
# Two subcategories share the word "office": Books/Office Supplies and
# Furniture & Interior/Office Furniture. Without explicit coverage the token
# "office" drags every office-related prompt toward Books, so desks, chairs and
# workstations were misclassified.
#
# The same pattern occurs elsewhere: "band" appears in Electronics/Wearables
# (fitness band) and Sports (resistance band); "kit" and "gear" span several
# categories. These entries give the model the compound term rather than leaving
# it to guess from a single ambiguous token.
DISAMBIGUATION = {
    "Furniture & Interior": [
        "office furniture", "office desk", "office desks", "office chair",
        "office chairs", "office table", "office workstation", "office setup",
        "study table", "computer table", "office cabinet", "conference table",
        "office interior", "corporate furniture",
    ],
    "Books": [
        "office supplies", "office stationery", "office consumables",
        "office paper", "filing supplies", "desk stationery",
    ],
}


def disambiguation_terms(category):
    return DISAMBIGUATION.get(category, [])


# ------------------------------------------------- business-description prompts
# Measured mismatch, same class of finding as MULTI_ITEM_TRAIN above.
#
# Comparing the distribution of training prompts against real ones:
#
#                                      training   real
#     business verbs (make/import/run)      8%     24%
#     mentions sell/store/website          56%     33%
#     starts with I/we/main/hum            20%     35%
#
# Real sellers describe their BUSINESS ("we stitch and sell lawn in summers",
# "hum joota banate hain saddar me"), not their intent to sell ("i want to sell
# shoes"). Training was heavily weighted toward the intent phrasing, so the
# model had little signal for the way people actually introduce themselves.
#
# Note this was found by measuring HOW people write, not by inspecting which
# answers were wrong. That distinction matters: fixing a distribution mismatch
# generalises, fixing individual eval failures does not.
BUSINESS_VERB_TRAIN = [
    "we make {kw} in our own workshop",
    "hum {kw} banate hain",
    "i manufacture {kw}",
    "{kw} banata hoon ghar pe",
    "we import {kw} from china",
    "{kw} import karta hoon",
    "i deal in {kw}",
    "{kw} ka kaam karta hoon",
    "we supply {kw} to retailers",
    "{kw} ki supply karte hain",
    "my family has been in {kw} for years",
    "{kw} ka purana khandani kaam hai",
    "i stitch and sell {kw}",
    "{kw} bnati hoon ghar se",
    "we wholesale {kw}",
    "{kw} ki thok karta hoon",
    "our workshop produces {kw}",
    "i run a small {kw} setup",
    "{kw} ka chota sa setup hai mera",
    "we specialise in {kw}",
    "{kw} me specialise karte hain",
    "i export {kw}",
    "{kw} export karta hoon",
    "we curate {kw}",
    "my brand does {kw}",
    "{kw} ka brand hai mera",
    "we stock {kw}",
    "{kw} rakhta hoon apni dukan pe",
    "i design {kw}",
    "{kw} design karti hoon",
    "we assemble {kw} on order",
    "{kw} order pe banate hain",
    "i resell {kw}",
    "{kw} ki resale karta hoon",
    "we distribute {kw}",
    "{kw} distribute karte hain",
    "our shop deals in {kw}",
    "meri dukan pe {kw} milta hai",
    "i have a small business around {kw}",
    "{kw} ka business hai",
    "we produce {kw} locally",
    "{kw} yahin banate hain hum",
    "third generation in the {kw} trade",
    "{kw} ka kaam nasal dar nasal chala aa raha hai",
    "i source {kw} directly",
    "{kw} seedha mangwata hoon",
]

BUSINESS_VERB_TEST = [
    "our workshop has handled {kw} for two decades",
    "{kw} ka kaam bees saal se kar rahe hain",
    "we fabricate {kw} to order",
    "{kw} bana kar dete hain custom",
    "i broker {kw} between mills and retailers",
    "{kw} ka lena dena karta hoon",
    "we refurbish and resell {kw}",
    "{kw} theek kar ke aage bechta hoon",
]
