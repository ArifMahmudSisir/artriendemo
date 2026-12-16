"""Seed data for the catalog. Read once by app/seed.py at startup to populate PostgreSQL;
not the live state — once seeded, the database (not this module) is authoritative."""

CATEGORIES = [
    {
        "id": "sport_jacket",
        "name": "Sport Jacket",
        "tagline": "A tailored jacket worn with trousers or jeans",
        "base_price_cents": 69500,
        "pieces": ["Jacket"],
    },
    {
        "id": "two_piece",
        "name": "Two-Piece Suit",
        "tagline": "Jacket and matching trousers in one cloth",
        "base_price_cents": 119500,
        "pieces": ["Jacket", "Trousers"],
    },
    {
        "id": "three_piece",
        "name": "Three-Piece Suit",
        "tagline": "Jacket, waistcoat and trousers, cut as a set",
        "base_price_cents": 149500,
        "pieces": ["Jacket", "Waistcoat", "Trousers"],
    },
]

FABRICS = [
    {"id": "f1", "name": "Midnight Navy", "mill": "Vitale Barberis Canonico", "composition": "Super 120s wool", "weight": "260 g", "color": "#1f2a44", "pattern": "solid", "premium_cents": 0, "available": True},
    {"id": "f2", "name": "Charcoal Chalkstripe", "mill": "Holland & Sherry", "composition": "Super 130s wool", "weight": "280 g", "color": "#3a3d42", "pattern": "chalkstripe", "premium_cents": 18000, "available": True},
    {"id": "f3", "name": "Prince of Wales", "mill": "Loro Piana", "composition": "Wool & silk", "weight": "250 g", "color": "#8a8678", "pattern": "glencheck", "premium_cents": 32000, "available": True},
    {"id": "f4", "name": "Tobacco Herringbone", "mill": "Harris Tweed", "composition": "Pure new wool", "weight": "420 g", "color": "#7a5a3a", "pattern": "herringbone", "premium_cents": 14000, "available": True},
    {"id": "f5", "name": "Sky Windowpane", "mill": "Dormeuil", "composition": "Super 110s wool", "weight": "270 g", "color": "#6f86a3", "pattern": "windowpane", "premium_cents": 21000, "available": True},
    {"id": "f6", "name": "Bottle Green Birdseye", "mill": "Reda", "composition": "Super 120s wool", "weight": "260 g", "color": "#2f4a3c", "pattern": "birdseye", "premium_cents": 9000, "available": True},
    {"id": "f7", "name": "Ivory Linen", "mill": "Solbiati", "composition": "100% linen", "weight": "230 g", "color": "#e6dcc6", "pattern": "solid", "premium_cents": 6000, "available": True},
    {"id": "f8", "name": "Navy Pinstripe", "mill": "Scabal", "composition": "Super 150s wool", "weight": "250 g", "color": "#1c2436", "pattern": "pinstripe", "premium_cents": 26000, "available": True},
    {"id": "f9", "name": "Burgundy Velvet", "mill": "Fratelli Tallia", "composition": "Cotton velvet", "weight": "350 g", "color": "#5a1f2b", "pattern": "solid", "premium_cents": 24000, "available": True},
]

OPTIONS = {
    "lapel": [
        {"id": "notch", "name": "Notch", "note": "Versatile, everyday business", "enabled": True},
        {"id": "peak", "name": "Peak", "note": "Formal, broadens the shoulder", "enabled": True},
        {"id": "shawl", "name": "Shawl", "note": "Evening and dinner wear", "enabled": True},
    ],
    "buttons": [
        {"id": "sb1", "name": "Single-breasted, 1 button", "note": "Clean, modern line", "enabled": True},
        {"id": "sb2", "name": "Single-breasted, 2 buttons", "note": "The classic", "enabled": True},
        {"id": "sb3", "name": "Single-breasted, 3 buttons", "note": "Traditional, higher stance", "enabled": True},
        {"id": "db6", "name": "Double-breasted, 6x2", "note": "Strong, architectural", "enabled": True},
    ],
    "button_finish": [
        {"id": "horn", "name": "Dark horn", "color": "#2b1d14", "enabled": True},
        {"id": "corozo", "name": "Tan corozo", "color": "#9a7148", "enabled": True},
        {"id": "brass", "name": "Polished brass", "color": "#c9a45a", "enabled": True},
        {"id": "pearl", "name": "Mother of pearl", "color": "#ece6dc", "enabled": True},
    ],
    "trousers": [
        {"id": "jeans_indigo", "name": "Indigo jeans", "color": "#2c3e5c", "kind": "jeans", "enabled": True},
        {"id": "jeans_black", "name": "Black jeans", "color": "#22252a", "kind": "jeans", "enabled": True},
        {"id": "chino_stone", "name": "Stone chinos", "color": "#c8b99a", "kind": "trouser", "enabled": True},
        {"id": "flannel_grey", "name": "Grey flannel trousers", "color": "#7d8088", "kind": "trouser", "enabled": True},
        {"id": "charcoal", "name": "Charcoal trousers", "color": "#34373c", "kind": "trouser", "enabled": True},
    ],
}

PROMPT_TEMPLATES = {
    "sport_jacket": (
        "Photorealistic full-length fashion photograph of the person in the reference photo wearing a "
        "tailored {buttons} sport jacket with {lapel} lapels in {fabric_name} ({fabric_pattern}, {fabric_composition}), "
        "{button_finish} buttons, paired with {trousers}. {setting}. Premium menswear editorial, soft natural light, "
        "accurate fabric texture, keep the person's face and body proportions."
    ),
    "two_piece": (
        "Photorealistic full-length fashion photograph of the person in the reference photo wearing a "
        "bespoke two-piece suit: {buttons} jacket with {lapel} lapels and matching trousers, cut from "
        "{fabric_name} ({fabric_pattern}, {fabric_composition}), {button_finish} buttons. {setting}. "
        "Premium menswear editorial, accurate fabric texture, keep the person's face and body proportions."
    ),
    "three_piece": (
        "Photorealistic full-length fashion photograph of the person in the reference photo wearing a "
        "bespoke three-piece suit: {buttons} jacket with {lapel} lapels, matching waistcoat and trousers, "
        "cut from {fabric_name} ({fabric_pattern}, {fabric_composition}), {button_finish} buttons. {setting}. "
        "Premium menswear editorial, accurate fabric texture, keep the person's face and body proportions."
    ),
}

# Each AI variation changes the scene and styling around the same garment.
VARIATION_SCENES = [
    {"setting": "Neutral grey studio backdrop", "backdrop": "#d9d6d0", "shirt": "#f4f4f2", "tie": "#5b2333", "square": True},
    {"setting": "Milan street at golden hour", "backdrop": "#c9a27a", "shirt": "#dfe8f2", "tie": "#1f3350", "square": False},
    {"setting": "Evening gala, warm interior lighting", "backdrop": "#2b2522", "shirt": "#ffffff", "tie": "#111111", "square": True},
    {"setting": "Garden wedding, soft daylight", "backdrop": "#a9b79a", "shirt": "#f7f3ea", "tie": None, "square": True},
]

SETTINGS = {
    "generation_price_cents": 100,
    "credit_on_purchase": True,
    "variations_per_generation": 4,
    "ai_provider": "mock",  # "openai" in production
    "openai_model": "gpt-image-1",
}
