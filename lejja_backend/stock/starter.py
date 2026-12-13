"""
Products a new shop can pick with one tap on the first screen, grouped the way shops in
Tanzania sell. Each one is added with its unit and no price; the owner fills in prices
and stock in Stock. Names are in English and Kiswahili; the product is saved in the
language the person uses.
"""
import uuid

# (English, Kiswahili, kind, unit, pack name, pack size)
GROUPS = [
    ("Food", "Vyakula", [
        ("Rice", "Mchele", "weight", "kg", "", 1),
        ("Sugar", "Sukari", "weight", "kg", "", 1),
        ("Maize flour", "Unga wa sembe", "weight", "kg", "", 1),
        ("Wheat flour", "Unga wa ngano", "weight", "kg", "", 1),
        ("Beans", "Maharage", "weight", "kg", "", 1),
        ("Cooking oil", "Mafuta ya kupikia", "weight", "litre", "", 1),
        ("Salt", "Chumvi", "pack", "packet", "bale", 20),
        ("Tea leaves", "Majani ya chai", "piece", "packet", "", 1),
        ("Bread", "Mkate", "piece", "loaf", "", 1),
        ("Eggs", "Mayai", "pack", "egg", "tray", 30),
    ]),
    ("Drinks", "Vinywaji", [
        ("Soda 500ml", "Soda 500ml", "pack", "bottle", "crate", 24),
        ("Water 500ml", "Maji 500ml", "pack", "bottle", "carton", 24),
        ("Water 1.5L", "Maji lita 1.5", "pack", "bottle", "carton", 12),
        ("Juice", "Juisi", "pack", "bottle", "carton", 12),
        ("Milk", "Maziwa", "piece", "packet", "", 1),
        ("Energy drink", "Kinywaji cha nguvu", "pack", "can", "carton", 24),
    ]),
    ("Clothing", "Nguo", [
        ("Shirts", "Mashati", "piece", "piece", "", 1),
        ("T-shirts", "Fulana", "piece", "piece", "", 1),
        ("Trousers", "Suruali", "piece", "piece", "", 1),
        ("Jeans", "Jinzi", "piece", "piece", "", 1),
        ("Dresses", "Magauni", "piece", "piece", "", 1),
        ("Skirts", "Sketi", "piece", "piece", "", 1),
        ("Kanga", "Kanga", "piece", "pair", "", 1),
        ("Kitenge", "Kitenge", "piece", "piece", "", 1),
        ("Shoes", "Viatu", "piece", "pair", "", 1),
        ("Sandals", "Sandali", "piece", "pair", "", 1),
        ("Socks", "Soksi", "piece", "pair", "", 1),
        ("Underwear", "Nguo za ndani", "piece", "piece", "", 1),
        ("Caps", "Kofia", "piece", "piece", "", 1),
        ("School uniform", "Sare za shule", "piece", "piece", "", 1),
        ("Children's clothes", "Nguo za watoto", "piece", "piece", "", 1),
    ]),
    ("Household", "Mahitaji ya nyumbani", [
        ("Bar soap", "Sabuni ya kipande", "pack", "bar", "carton", 24),
        ("Washing powder", "Sabuni ya unga", "piece", "packet", "", 1),
        ("Toothpaste", "Dawa ya meno", "piece", "piece", "", 1),
        ("Toilet paper", "Karatasi ya chooni", "pack", "roll", "pack", 10),
        ("Matches", "Kiberiti", "pack", "box", "packet", 10),
        ("Candles", "Mishumaa", "piece", "piece", "", 1),
        ("Charcoal", "Mkaa", "piece", "bag", "", 1),
        ("Kerosene", "Mafuta ya taa", "weight", "litre", "", 1),
    ]),
    ("Beauty", "Urembo", [
        ("Body lotion", "Losheni", "piece", "bottle", "", 1),
        ("Petroleum jelly", "Mafuta ya mgando", "piece", "tin", "", 1),
        ("Hair oil", "Mafuta ya nywele", "piece", "bottle", "", 1),
        ("Body spray", "Marashi", "piece", "can", "", 1),
        ("Sanitary pads", "Taulo za kike", "piece", "packet", "", 1),
        ("Razor blades", "Viwembe", "pack", "blade", "packet", 10),
    ]),
    ("Phones and electrical", "Simu na umeme", [
        ("Phone chargers", "Chaja za simu", "piece", "piece", "", 1),
        ("Earphones", "Hedifoni", "piece", "piece", "", 1),
        ("Memory cards", "Memori kadi", "piece", "piece", "", 1),
        ("Batteries", "Betri", "pack", "piece", "packet", 4),
        ("Bulbs", "Balbu", "piece", "piece", "", 1),
        ("Extension cables", "Waya za kuongezea", "piece", "piece", "", 1),
    ]),
    ("Hardware", "Vifaa vya ujenzi", [
        ("Cement", "Saruji", "piece", "bag", "", 1),
        ("Nails", "Misumari", "weight", "kg", "", 1),
        ("Paint", "Rangi", "weight", "litre", "", 1),
        ("Iron sheets", "Mabati", "piece", "sheet", "", 1),
        ("Padlocks", "Kufuli", "piece", "piece", "", 1),
    ]),
    ("Stationery", "Vifaa vya shule", [
        ("Exercise books", "Madaftari", "pack", "book", "dozen", 12),
        ("Pens", "Kalamu", "pack", "pen", "box", 50),
        ("Pencils", "Penseli", "pack", "pencil", "box", 12),
    ]),
]


def groups(lang="en"):
    """The groups for a screen: each item has a key the screen sends back."""
    out = []
    for g_en, g_sw, items in GROUPS:
        out.append({"name": g_sw if lang == "sw" else g_en,
                    "items": [{"key": en, "name": sw if lang == "sw" else en} for en, sw, *_ in items]})
    return out


_BY_KEY = {en: (en, sw, kind, unit, pack, size, g_en, g_sw) for g_en, g_sw, items in GROUPS for en, sw, kind, unit, pack, size in items}


def product_records(keys, lang="en"):
    """Product records for the picked keys, ready for the product op. Unknown keys are skipped."""
    records = []
    for key in list(dict.fromkeys(keys))[:80]:
        found = _BY_KEY.get(str(key))
        if not found:
            continue
        en, sw, kind, unit, pack, size, g_en, g_sw = found
        records.append({"id": str(uuid.uuid4()), "name": sw if lang == "sw" else en, "category": g_sw if lang == "sw" else g_en, "kind": kind, "unit_name": unit,
                        "pack_name": pack, "pack_size": str(size), "buy_price": 0, "retail_price": 0, "wholesale_price": 0})
    return records
