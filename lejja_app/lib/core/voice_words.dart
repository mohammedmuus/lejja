/// Words Lejja listens for in a spoken sale, delivery or expense. Made from
/// the Voice words page in management with `python manage.py voice_words`. The app uses
/// this copy until it downloads the latest words from the server.
/// Only the text from the phone's speech recognition is read; no recording is kept.

const Map<String, dynamic> voiceWords = {
 "actions": {
  "cancel": [
   "futa",
   "hapana",
   "acha",
   "ghairi",
   "cancel",
   "no",
   "stop"
  ],
  "confirm": [
   "sawa",
   "ndiyo",
   "ndio",
   "hifadhi",
   "tayari",
   "ok",
   "okay",
   "yes",
   "save",
   "done"
  ],
  "expense": [
   "matumizi",
   "nimetumia",
   "nimelipa",
   "lipa",
   "gharama",
   "expense",
   "spent",
   "paid"
  ],
  "pay_debt": [
   "amelipa deni",
   "kalipa deni",
   "malipo ya deni",
   "debt paid",
   "paid back"
  ],
  "sell": [
   "uza",
   "nauza",
   "nimeuza",
   "mauzo",
   "nunua",
   "anunua",
   "amenunua",
   "sell",
   "sold",
   "sale"
  ],
  "stock_in": [
   "ingiza",
   "pokea",
   "nimepokea",
   "mzigo",
   "mzigo umeingia",
   "stoo",
   "stock in",
   "received",
   "delivery"
  ]
 },
 "channels": {
  "retail": [
   "rejareja",
   "reja reja",
   "kwa rejareja",
   "retail"
  ],
  "wholesale": [
   "jumla",
   "kwa jumla",
   "bei ya jumla",
   "wholesale"
  ]
 },
 "payments": {
  "bank": [
   "benki",
   "bank",
   "kwa benki",
   "transfer"
  ],
  "cash": [
   "taslimu",
   "keshi",
   "cash",
   "pesa mkononi"
  ],
  "credit": [
   "mkopo",
   "kwa mkopo",
   "deni",
   "kopa",
   "amekopa",
   "credit",
   "on credit"
  ],
  "mpesa": [
   "mpesa",
   "m pesa",
   "tigo pesa",
   "mixx",
   "airtel money",
   "halopesa",
   "pesa ya simu",
   "lipa namba",
   "mobile money"
  ]
 },
 "units": {
  "bag": [
   "mfuko",
   "mifuko",
   "gunia",
   "magunia",
   "bag",
   "bags",
   "sack"
  ],
  "bale": [
   "bando",
   "mabando",
   "bale",
   "bales",
   "bundle"
  ],
  "bar": [
   "mche",
   "miche",
   "bar",
   "bars"
  ],
  "bottle": [
   "chupa",
   "bottle",
   "bottles"
  ],
  "carton": [
   "katoni",
   "makatoni",
   "carton",
   "cartons",
   "box",
   "boksi"
  ],
  "crate": [
   "kreti",
   "makreti",
   "crate",
   "crates"
  ],
  "doti": [
   "doti"
  ],
  "dozen": [
   "dazeni",
   "dozen"
  ],
  "gram": [
   "gramu",
   "gram",
   "grams",
   "g"
  ],
  "jerrycan": [
   "dumu",
   "madumu",
   "ndoo",
   "jerrycan",
   "jerrycans"
  ],
  "kg": [
   "kilo",
   "kilogramu",
   "kg",
   "kgs",
   "kilogram",
   "kilograms"
  ],
  "litre": [
   "lita",
   "lita moja",
   "litre",
   "liter",
   "litres",
   "liters"
  ],
  "metre": [
   "mita",
   "metre",
   "meter",
   "metres",
   "meters"
  ],
  "ml": [
   "mililita",
   "ml",
   "mls"
  ],
  "packet": [
   "pakiti",
   "paketi",
   "packet",
   "packets",
   "pack",
   "packs"
  ],
  "pair": [
   "pea",
   "jozi",
   "pair",
   "pairs"
  ],
  "piece": [
   "kipande",
   "vipande",
   "kimoja",
   "piece",
   "pieces",
   "pcs"
  ],
  "roll": [
   "roli",
   "roll",
   "rolls"
  ],
  "sachet": [
   "kipakiti",
   "vipakiti",
   "sachet",
   "sachets"
  ],
  "tin": [
   "kopo",
   "makopo",
   "tin",
   "tins",
   "can",
   "cans"
  ],
  "tray": [
   "trei",
   "matrei",
   "tray",
   "trays"
  ]
 },
 "numbers": {
  "0": [
   "sifuri",
   "zero"
  ],
  "1": [
   "moja",
   "mmoja",
   "kimoja",
   "mojawapo",
   "one",
   "a",
   "an"
  ],
  "10": [
   "kumi",
   "ten"
  ],
  "100": [
   "mia",
   "mia moja",
   "hundred"
  ],
  "1000": [
   "elfu",
   "elfu moja",
   "thousand"
  ],
  "100000": [
   "laki",
   "laki moja"
  ],
  "1000000": [
   "milioni",
   "million"
  ],
  "2": [
   "mbili",
   "wawili",
   "viwili",
   "two"
  ],
  "20": [
   "ishirini",
   "twenty"
  ],
  "3": [
   "tatu",
   "watatu",
   "vitatu",
   "three"
  ],
  "30": [
   "thelathini",
   "thirty"
  ],
  "4": [
   "nne",
   "wanne",
   "vinne",
   "four"
  ],
  "40": [
   "arobaini",
   "forty"
  ],
  "5": [
   "tano",
   "watano",
   "vitano",
   "five"
  ],
  "50": [
   "hamsini",
   "fifty"
  ],
  "6": [
   "sita",
   "six"
  ],
  "60": [
   "sitini",
   "sixty"
  ],
  "7": [
   "saba",
   "seven"
  ],
  "70": [
   "sabini",
   "seventy"
  ],
  "8": [
   "nane",
   "wanane",
   "vinane",
   "eight"
  ],
  "80": [
   "themanini",
   "eighty"
  ],
  "9": [
   "tisa",
   "nine"
  ],
  "90": [
   "tisini",
   "ninety"
  ]
 },
 "fractions": {
  "0.25": [
   "robo",
   "quarter"
  ],
  "0.5": [
   "nusu",
   "half"
  ],
  "0.75": [
   "robo tatu",
   "three quarters"
  ]
 },
 "expenses": {
  "Other": [
   "mengineyo",
   "mengine",
   "other",
   "miscellaneous"
  ],
  "Packaging": [
   "vifungashio",
   "mifuko",
   "karatasi za kufungia",
   "packaging",
   "bags",
   "wrapping"
  ],
  "Power and generator": [
   "umeme",
   "luku",
   "jenereta",
   "dizeli",
   "mafuta ya jenereta",
   "power",
   "electricity",
   "generator",
   "diesel"
  ],
  "Rent": [
   "kodi",
   "kodi ya pango",
   "pango",
   "rent"
  ],
  "Staff": [
   "mshahara",
   "mishahara",
   "posho",
   "mfanyakazi",
   "wafanyakazi",
   "wages",
   "salary",
   "staff"
  ],
  "Transport": [
   "usafiri",
   "nauli",
   "boda",
   "bodaboda",
   "bajaji",
   "guta",
   "teksi",
   "gari",
   "transport",
   "fare",
   "taxi"
  ]
 },
 "grade_names": {
  "Beans": [
   "soya",
   "njano",
   "meupe",
   "mekundu",
   "rosekoko",
   "kablanketi",
   "mbeya",
   "wa kawaida"
  ],
  "Cooking oil": [
   "alizeti",
   "mawese",
   "nazi",
   "korie"
  ],
  "Maize flour": [
   "sembe",
   "dona",
   "lishe",
   "wa kawaida"
  ],
  "Rice": [
   "kyela",
   "mbeya",
   "morogoro",
   "shinyanga",
   "kahama",
   "super",
   "supa",
   "basmati",
   "pishori",
   "mapembe",
   "kapunga",
   "wa kawaida"
  ],
  "Sugar": [
   "nyeupe",
   "brown",
   "kahawia"
  ]
 },
 "grade_words": [
  "wa",
  "ya",
  "la",
  "za",
  "grade",
  "daraja"
 ],
 "clothing_grades": [
  "ndogo",
  "kati",
  "kubwa",
  "kubwa sana",
  "small",
  "medium",
  "large",
  "extra large",
  "xl",
  "xxl",
  "mtoto",
  "watoto",
  "kids",
  "mtu mzima",
  "adult",
  "original",
  "orijino",
  "mtumba",
  "used",
  "new",
  "mpya"
 ],
 "joiners": [
  "na",
  "and"
 ],
 "products": [
  {
   "category": "Baby",
   "en": "Baby formula",
   "sw": "Maziwa ya mtoto",
   "say": [
    "maziwa ya mtoto",
    "baby formula",
    "formula"
   ],
   "units": [
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Baby",
   "en": "Baby oil",
   "sw": "Mafuta ya mtoto",
   "say": [
    "mafuta ya mtoto",
    "baby oil"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Baby",
   "en": "Baby wipes",
   "sw": "Wipes za mtoto",
   "say": [
    "wipes za mtoto",
    "wipes",
    "baby wipes"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Baby",
   "en": "Diapers",
   "sw": "Nepi",
   "say": [
    "nepi",
    "pampers",
    "diapers",
    "diaper"
   ],
   "units": [
    "packet",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Beans",
   "sw": "Maharage",
   "say": [
    "maharage",
    "maharagwe",
    "beans"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": true
  },
  {
   "category": "Beans and nuts",
   "en": "Cashew nuts",
   "sw": "Korosho",
   "say": [
    "korosho",
    "cashew",
    "cashew nuts"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Cowpeas",
   "sw": "Kunde",
   "say": [
    "kunde",
    "cowpeas"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Green grams",
   "sw": "Choroko",
   "say": [
    "choroko",
    "green grams",
    "ndengu"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Green peas",
   "sw": "Njegere",
   "say": [
    "njegere",
    "green peas",
    "peas"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Groundnuts",
   "sw": "Karanga",
   "say": [
    "karanga",
    "groundnuts",
    "peanuts"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Lentils",
   "sw": "Dengu",
   "say": [
    "dengu",
    "lentils"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Pigeon peas",
   "sw": "Mbaazi",
   "say": [
    "mbaazi",
    "pigeon peas"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Sesame",
   "sw": "Ufuta",
   "say": [
    "ufuta",
    "sesame",
    "simsim"
   ],
   "units": [
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Beans and nuts",
   "en": "Soya beans",
   "sw": "Maharage ya soya",
   "say": [
    "soya",
    "maharage ya soya",
    "soya beans",
    "soy beans"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Bedsheet",
   "sw": "Shuka",
   "say": [
    "shuka",
    "mashuka",
    "bedsheet",
    "sheet"
   ],
   "units": [
    "piece",
    "pair"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Blanket",
   "sw": "Blanketi",
   "say": [
    "blanketi",
    "blanket"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Curtain",
   "sw": "Pazia",
   "say": [
    "pazia",
    "mapazia",
    "curtain"
   ],
   "units": [
    "piece",
    "metre"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Fabric",
   "sw": "Kitambaa",
   "say": [
    "kitambaa",
    "vitambaa",
    "fabric",
    "cloth"
   ],
   "units": [
    "metre"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Mattress",
   "sw": "Godoro",
   "say": [
    "godoro",
    "magodoro",
    "mattress"
   ],
   "units": [
    "piece"
   ],
   "graded": true
  },
  {
   "category": "Bedding and textiles",
   "en": "Pillow",
   "sw": "Mto",
   "say": [
    "mto",
    "mito",
    "pillow"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bedding and textiles",
   "en": "Towel",
   "sw": "Taulo",
   "say": [
    "taulo",
    "towel"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Biscuits",
   "sw": "Biskuti",
   "say": [
    "biskuti",
    "biscuits",
    "biscuit"
   ],
   "units": [
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Bread",
   "sw": "Mkate",
   "say": [
    "mkate",
    "mikate",
    "bread",
    "loaf"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Cake",
   "sw": "Keki",
   "say": [
    "keki",
    "cake"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Chapati",
   "sw": "Chapati",
   "say": [
    "chapati",
    "chapatti"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Chewing gum",
   "sw": "Jojo",
   "say": [
    "jojo",
    "big g",
    "chewing gum",
    "gum"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Chocolate",
   "sw": "Chokoleti",
   "say": [
    "chokoleti",
    "chocolate"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Crisps",
   "sw": "Crisps",
   "say": [
    "crisps",
    "chips za pakiti",
    "krisps"
   ],
   "units": [
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Eggs",
   "sw": "Mayai",
   "say": [
    "mayai",
    "yai",
    "eggs",
    "egg"
   ],
   "units": [
    "piece",
    "tray"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Mandazi",
   "sw": "Maandazi",
   "say": [
    "maandazi",
    "andazi",
    "mandazi",
    "buns"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Popcorn",
   "sw": "Bisi",
   "say": [
    "bisi",
    "popcorn"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Roasted groundnuts",
   "sw": "Karanga za kukaanga",
   "say": [
    "karanga za kukaanga",
    "roasted peanuts"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Bread and snacks",
   "en": "Sweets",
   "sw": "Pipi",
   "say": [
    "pipi",
    "sweets",
    "candy"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Belt",
   "sw": "Mkanda",
   "say": [
    "mkanda",
    "mikanda",
    "belt"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Blouse",
   "sw": "Blauzi",
   "say": [
    "blauzi",
    "blouse"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Boots",
   "sw": "Buti",
   "say": [
    "buti",
    "boots",
    "gumboots"
   ],
   "units": [
    "pair"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Bra",
   "sw": "Sidiria",
   "say": [
    "sidiria",
    "bra"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Buibui",
   "sw": "Buibui",
   "say": [
    "buibui",
    "baibui",
    "abaya"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Cap",
   "sw": "Kofia",
   "say": [
    "kofia",
    "cap",
    "hat"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Dress",
   "sw": "Gauni",
   "say": [
    "gauni",
    "magauni",
    "dress"
   ],
   "units": [
    "piece"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Flip flops",
   "sw": "Malapa",
   "say": [
    "malapa",
    "ndala",
    "yeboyebo",
    "flip flops",
    "slippers"
   ],
   "units": [
    "pair"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Handbag",
   "sw": "Mkoba",
   "say": [
    "mkoba",
    "pochi",
    "handbag",
    "bag ya mkono"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Hijab",
   "sw": "Hijabu",
   "say": [
    "hijabu",
    "ushungi",
    "hijab",
    "mtandio"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Jacket",
   "sw": "Jaketi",
   "say": [
    "jaketi",
    "koti",
    "jacket",
    "coat"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Jeans",
   "sw": "Jinzi",
   "say": [
    "jinzi",
    "jeans",
    "suruali ya jinzi"
   ],
   "units": [
    "piece"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Kanga",
   "sw": "Kanga",
   "say": [
    "kanga",
    "khanga",
    "leso"
   ],
   "units": [
    "doti",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Kanzu",
   "sw": "Kanzu",
   "say": [
    "kanzu"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Kikoi",
   "sw": "Kikoi",
   "say": [
    "kikoi",
    "vikoi"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Kitenge",
   "sw": "Kitenge",
   "say": [
    "kitenge",
    "vitenge"
   ],
   "units": [
    "piece",
    "metre"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Sandals",
   "sw": "Sandali",
   "say": [
    "sandali",
    "sandals"
   ],
   "units": [
    "pair"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "School bag",
   "sw": "Begi la shule",
   "say": [
    "begi la shule",
    "begi",
    "school bag",
    "backpack"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "School uniform",
   "sw": "Sare ya shule",
   "say": [
    "sare ya shule",
    "sare",
    "school uniform",
    "uniform"
   ],
   "units": [
    "piece"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Shirt",
   "sw": "Shati",
   "say": [
    "shati",
    "mashati",
    "shirt",
    "shirts"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Shoes",
   "sw": "Viatu",
   "say": [
    "viatu",
    "kiatu",
    "shoes",
    "shoe"
   ],
   "units": [
    "pair"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Shorts",
   "sw": "Kaptula",
   "say": [
    "kaptula",
    "bukta",
    "shorts"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Skirt",
   "sw": "Sketi",
   "say": [
    "sketi",
    "skirt"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Sneakers",
   "sw": "Raba",
   "say": [
    "raba",
    "sneakers",
    "trainers",
    "rubber shoes"
   ],
   "units": [
    "pair"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Socks",
   "sw": "Soksi",
   "say": [
    "soksi",
    "socks"
   ],
   "units": [
    "pair",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Sweater",
   "sw": "Sweta",
   "say": [
    "sweta",
    "sweater",
    "jumper"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "T-shirt",
   "sw": "Tisheti",
   "say": [
    "tisheti",
    "t shirt",
    "tshirt",
    "t-shirt"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Tie",
   "sw": "Tai",
   "say": [
    "tai",
    "tie"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Trousers",
   "sw": "Suruali",
   "say": [
    "suruali",
    "trousers",
    "pants"
   ],
   "units": [
    "piece"
   ],
   "graded": true
  },
  {
   "category": "Clothing",
   "en": "Underwear",
   "sw": "Chupi",
   "say": [
    "chupi",
    "underwear",
    "boxer"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Clothing",
   "en": "Vest",
   "sw": "Fulana",
   "say": [
    "fulana",
    "vest",
    "singlet"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Beer",
   "sw": "Bia",
   "say": [
    "bia",
    "beer"
   ],
   "units": [
    "bottle",
    "crate",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Energy drink",
   "sw": "Energy",
   "say": [
    "energy",
    "energy drink",
    "kinywaji cha nguvu"
   ],
   "units": [
    "bottle",
    "tin",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Juice",
   "sw": "Juisi",
   "say": [
    "juisi",
    "juice",
    "sharubati"
   ],
   "units": [
    "bottle",
    "carton",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Milk",
   "sw": "Maziwa",
   "say": [
    "maziwa",
    "maziwa fresh",
    "milk"
   ],
   "units": [
    "packet",
    "litre",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Powdered milk",
   "sw": "Maziwa ya unga",
   "say": [
    "maziwa ya unga",
    "powdered milk",
    "milk powder"
   ],
   "units": [
    "tin",
    "packet",
    "sachet"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Soda",
   "sw": "Soda",
   "say": [
    "soda",
    "soft drink",
    "kinywaji baridi"
   ],
   "units": [
    "bottle",
    "crate",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Spirits",
   "sw": "Pombe kali",
   "say": [
    "pombe kali",
    "spirits",
    "konyagi",
    "gin"
   ],
   "units": [
    "bottle",
    "sachet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Water",
   "sw": "Maji",
   "say": [
    "maji",
    "maji ya kunywa",
    "water",
    "drinking water"
   ],
   "units": [
    "bottle",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Wine",
   "sw": "Mvinyo",
   "say": [
    "mvinyo",
    "wine",
    "waini"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Drinks",
   "en": "Yoghurt",
   "sw": "Mtindi",
   "say": [
    "mtindi",
    "maziwa mgando",
    "yoghurt",
    "yogurt"
   ],
   "units": [
    "bottle",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Cassava flour",
   "sw": "Unga wa muhogo",
   "say": [
    "unga wa muhogo",
    "cassava flour"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Cornflakes",
   "sw": "Cornflakes",
   "say": [
    "cornflakes",
    "kornfleks"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Macaroni",
   "sw": "Makaroni",
   "say": [
    "makaroni",
    "macaroni"
   ],
   "units": [
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Maize",
   "sw": "Mahindi",
   "say": [
    "mahindi",
    "maize",
    "corn"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Maize flour",
   "sw": "Unga wa sembe",
   "say": [
    "sembe",
    "unga wa sembe",
    "unga mweupe",
    "unga wa mahindi",
    "maize flour",
    "posho"
   ],
   "units": [
    "kg",
    "bag",
    "bale"
   ],
   "graded": true
  },
  {
   "category": "Grains and flour",
   "en": "Millet flour",
   "sw": "Unga wa ulezi",
   "say": [
    "ulezi",
    "unga wa ulezi",
    "millet flour"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Oats",
   "sw": "Oats",
   "say": [
    "oats",
    "oti"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Porridge flour",
   "sw": "Unga wa lishe",
   "say": [
    "lishe",
    "unga wa lishe",
    "unga wa uji",
    "porridge flour"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Rice",
   "sw": "Mchele",
   "say": [
    "mchele",
    "rice",
    "michele"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": true
  },
  {
   "category": "Grains and flour",
   "en": "Rice flour",
   "sw": "Unga wa mchele",
   "say": [
    "unga wa mchele",
    "rice flour"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Sorghum",
   "sw": "Mtama",
   "say": [
    "mtama",
    "sorghum"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Spaghetti",
   "sw": "Tambi",
   "say": [
    "tambi",
    "spaghetti",
    "spageti"
   ],
   "units": [
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Wheat flour",
   "sw": "Unga wa ngano",
   "say": [
    "unga wa ngano",
    "ngano",
    "wheat flour",
    "flour",
    "unga wa maandazi"
   ],
   "units": [
    "kg",
    "bag",
    "bale"
   ],
   "graded": true
  },
  {
   "category": "Grains and flour",
   "en": "Wheat grain",
   "sw": "Ngano nzima",
   "say": [
    "ngano nzima",
    "wheat grain"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Grains and flour",
   "en": "Whole maize flour",
   "sw": "Unga wa dona",
   "say": [
    "dona",
    "unga wa dona",
    "whole maize flour"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Cement",
   "sw": "Saruji",
   "say": [
    "saruji",
    "simenti",
    "cement"
   ],
   "units": [
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Iron sheets",
   "sw": "Mabati",
   "say": [
    "mabati",
    "bati",
    "iron sheets"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Nails",
   "sw": "Misumari",
   "say": [
    "misumari",
    "msumari",
    "nails"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Padlock",
   "sw": "Kufuli",
   "say": [
    "kufuli",
    "padlock",
    "lock"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Paint",
   "sw": "Rangi",
   "say": [
    "rangi",
    "paint"
   ],
   "units": [
    "litre",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Rope",
   "sw": "Kamba",
   "say": [
    "kamba",
    "rope"
   ],
   "units": [
    "metre",
    "roll"
   ],
   "graded": false
  },
  {
   "category": "Hardware",
   "en": "Wire",
   "sw": "Waya",
   "say": [
    "waya",
    "wire"
   ],
   "units": [
    "metre",
    "roll"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Air freshener",
   "sw": "Kiburudisha hewa",
   "say": [
    "air freshener",
    "manukato ya chumba"
   ],
   "units": [
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Bar soap",
   "sw": "Sabuni ya mche",
   "say": [
    "sabuni ya mche",
    "sabuni ya kufulia",
    "bar soap",
    "mche wa sabuni"
   ],
   "units": [
    "bar",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Basin",
   "sw": "Beseni",
   "say": [
    "beseni",
    "karai",
    "basin"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Bleach",
   "sw": "Jiki",
   "say": [
    "jiki",
    "bleach",
    "dawa ya kusafishia"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Broom",
   "sw": "Fagio",
   "say": [
    "fagio",
    "ufagio",
    "broom"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Bucket",
   "sw": "Ndoo",
   "say": [
    "ndoo",
    "bucket"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Candles",
   "sw": "Mishumaa",
   "say": [
    "mishumaa",
    "mshumaa",
    "candles",
    "candle"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Charcoal",
   "sw": "Mkaa",
   "say": [
    "mkaa",
    "charcoal"
   ],
   "units": [
    "bag",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Cooking gas",
   "sw": "Gesi",
   "say": [
    "gesi",
    "gesi ya kupikia",
    "cooking gas",
    "gas"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Dishwashing liquid",
   "sw": "Sabuni ya vyombo",
   "say": [
    "sabuni ya vyombo",
    "dishwashing liquid",
    "dish soap"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Insect spray",
   "sw": "Dawa ya mbu",
   "say": [
    "dawa ya mbu",
    "dawa ya kupuliza",
    "insect spray",
    "doom"
   ],
   "units": [
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Jerrycan",
   "sw": "Dumu",
   "say": [
    "dumu",
    "jerrycan"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Kerosene",
   "sw": "Mafuta ya taa",
   "say": [
    "mafuta ya taa",
    "kerosene",
    "paraffin"
   ],
   "units": [
    "litre"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Liquid soap",
   "sw": "Sabuni ya maji",
   "say": [
    "sabuni ya maji",
    "liquid soap"
   ],
   "units": [
    "bottle",
    "litre",
    "jerrycan"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Matches",
   "sw": "Kiberiti",
   "say": [
    "kiberiti",
    "viberiti",
    "matches",
    "match box"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Mop",
   "sw": "Mopu",
   "say": [
    "mopu",
    "deki",
    "mop"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Mosquito coil",
   "sw": "Dawa ya mbu ya kuchoma",
   "say": [
    "dawa ya mbu ya kuchoma",
    "coil",
    "mosquito coil"
   ],
   "units": [
    "packet",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Mosquito net",
   "sw": "Chandarua",
   "say": [
    "chandarua",
    "vyandarua",
    "mosquito net",
    "net"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Powder soap",
   "sw": "Sabuni ya unga",
   "say": [
    "sabuni ya unga",
    "omo",
    "powder soap",
    "washing powder",
    "detergent"
   ],
   "units": [
    "packet",
    "sachet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Shoe polish",
   "sw": "Rangi ya viatu",
   "say": [
    "rangi ya viatu",
    "kiwi",
    "shoe polish"
   ],
   "units": [
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Sponge",
   "sw": "Sponji",
   "say": [
    "sponji",
    "sponge"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Steel wool",
   "sw": "Steel wire",
   "say": [
    "steel wire",
    "steel wool",
    "sufu ya chuma"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Household and cleaning",
   "en": "Toilet paper",
   "sw": "Tishu ya chooni",
   "say": [
    "tishu ya chooni",
    "tishu",
    "toilet paper",
    "tissue"
   ],
   "units": [
    "roll",
    "packet",
    "bale"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Charcoal stove",
   "sw": "Jiko la mkaa",
   "say": [
    "jiko la mkaa",
    "jiko",
    "charcoal stove"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Cooking pot",
   "sw": "Sufuria",
   "say": [
    "sufuria",
    "cooking pot",
    "saucepan"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Cup",
   "sw": "Kikombe",
   "say": [
    "kikombe",
    "vikombe",
    "cup",
    "mug"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Flask",
   "sw": "Chupa ya chai",
   "say": [
    "chupa ya chai",
    "thermos",
    "flask"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Food container",
   "sw": "Hotpot",
   "say": [
    "hotpot",
    "kontena",
    "food container"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Fork",
   "sw": "Uma",
   "say": [
    "uma",
    "fork"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Jug",
   "sw": "Jagi",
   "say": [
    "jagi",
    "jug"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Knife",
   "sw": "Kisu",
   "say": [
    "kisu",
    "visu",
    "knife"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Plate",
   "sw": "Sahani",
   "say": [
    "sahani",
    "plate",
    "plates"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": false
  },
  {
   "category": "Kitchenware",
   "en": "Spoon",
   "sw": "Kijiko",
   "say": [
    "kijiko",
    "vijiko",
    "spoon"
   ],
   "units": [
    "piece",
    "dozen"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Beef",
   "sw": "Nyama ya ng'ombe",
   "say": [
    "nyama ya ng'ombe",
    "nyama",
    "beef",
    "meat"
   ],
   "units": [
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Chicken",
   "sw": "Kuku",
   "say": [
    "kuku",
    "chicken"
   ],
   "units": [
    "piece",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Fish",
   "sw": "Samaki",
   "say": [
    "samaki",
    "fish"
   ],
   "units": [
    "piece",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Goat meat",
   "sw": "Nyama ya mbuzi",
   "say": [
    "nyama ya mbuzi",
    "mbuzi",
    "goat meat"
   ],
   "units": [
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Sardines",
   "sw": "Dagaa",
   "say": [
    "dagaa",
    "sardines",
    "small fish"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Sausages",
   "sw": "Soseji",
   "say": [
    "soseji",
    "sausages",
    "sausage"
   ],
   "units": [
    "packet",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Meat and fish",
   "en": "Tinned fish",
   "sw": "Samaki wa kopo",
   "say": [
    "samaki wa kopo",
    "tinned fish",
    "sardines tin",
    "tuna"
   ],
   "units": [
    "tin",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Butter",
   "sw": "Siagi",
   "say": [
    "siagi",
    "butter"
   ],
   "units": [
    "packet",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Coconut oil",
   "sw": "Mafuta ya nazi",
   "say": [
    "mafuta ya nazi",
    "coconut oil"
   ],
   "units": [
    "bottle",
    "litre"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Cooking oil",
   "sw": "Mafuta ya kupikia",
   "say": [
    "mafuta ya kupikia",
    "mafuta ya kula",
    "cooking oil",
    "oil"
   ],
   "units": [
    "litre",
    "bottle",
    "jerrycan",
    "carton"
   ],
   "graded": true
  },
  {
   "category": "Oils and fats",
   "en": "Ghee",
   "sw": "Samli",
   "say": [
    "samli",
    "ghee"
   ],
   "units": [
    "tin",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Margarine",
   "sw": "Majarini",
   "say": [
    "majarini",
    "margarine",
    "blue band"
   ],
   "units": [
    "tin",
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Palm oil",
   "sw": "Mafuta ya mawese",
   "say": [
    "mafuta ya mawese",
    "mawese",
    "palm oil"
   ],
   "units": [
    "litre",
    "jerrycan"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Peanut butter",
   "sw": "Siagi ya karanga",
   "say": [
    "siagi ya karanga",
    "peanut butter"
   ],
   "units": [
    "bottle",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Oils and fats",
   "en": "Sunflower oil",
   "sw": "Mafuta ya alizeti",
   "say": [
    "mafuta ya alizeti",
    "alizeti",
    "sunflower oil"
   ],
   "units": [
    "litre",
    "jerrycan"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Bathing soap",
   "sw": "Sabuni ya kuogea",
   "say": [
    "sabuni ya kuogea",
    "sabuni ya kuoga",
    "bathing soap",
    "toilet soap"
   ],
   "units": [
    "piece",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Body lotion",
   "sw": "Losheni",
   "say": [
    "losheni",
    "mafuta ya kujipaka",
    "lotion",
    "body lotion"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Comb",
   "sw": "Kitana",
   "say": [
    "kitana",
    "chanuo",
    "comb"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Cotton wool",
   "sw": "Pamba",
   "say": [
    "pamba",
    "cotton wool"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Deodorant",
   "sw": "Deodoranti",
   "say": [
    "deodoranti",
    "deodorant",
    "roll on"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Hair oil",
   "sw": "Mafuta ya nywele",
   "say": [
    "mafuta ya nywele",
    "hair oil",
    "hair food"
   ],
   "units": [
    "piece",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Hand sanitiser",
   "sw": "Sanitaiza",
   "say": [
    "sanitaiza",
    "sanitizer",
    "hand sanitiser"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Nail cutter",
   "sw": "Kikata kucha",
   "say": [
    "kikata kucha",
    "nail cutter"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Perfume",
   "sw": "Pafyumu",
   "say": [
    "pafyumu",
    "manukato",
    "perfume",
    "marashi"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Petroleum jelly",
   "sw": "Mafuta ya mgando",
   "say": [
    "mafuta ya mgando",
    "vaseline",
    "petroleum jelly"
   ],
   "units": [
    "piece",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Razor blade",
   "sw": "Wembe",
   "say": [
    "wembe",
    "nyembe",
    "razor",
    "razor blade"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Sanitary pads",
   "sw": "Pedi",
   "say": [
    "pedi",
    "taulo za kike",
    "sanitary pads",
    "pads"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Shampoo",
   "sw": "Shampuu",
   "say": [
    "shampuu",
    "shampoo"
   ],
   "units": [
    "bottle",
    "sachet"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Toothbrush",
   "sw": "Mswaki",
   "say": [
    "mswaki",
    "miswaki",
    "toothbrush"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Personal care",
   "en": "Toothpaste",
   "sw": "Dawa ya meno",
   "say": [
    "dawa ya meno",
    "toothpaste",
    "colgate"
   ],
   "units": [
    "piece",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Airtime",
   "sw": "Vocha",
   "say": [
    "vocha",
    "salio",
    "airtime",
    "voucher",
    "muda wa maongezi"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Batteries",
   "sw": "Betri",
   "say": [
    "betri",
    "batteries",
    "battery",
    "jiko la tochi"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Bulb",
   "sw": "Balbu",
   "say": [
    "balbu",
    "globu",
    "bulb",
    "taa"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Earphones",
   "sw": "Earphones",
   "say": [
    "earphones",
    "hedifoni",
    "headphones"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Extension cable",
   "sw": "Ekstensheni",
   "say": [
    "ekstensheni",
    "extension",
    "extension cable"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Memory card",
   "sw": "Memori kadi",
   "say": [
    "memori kadi",
    "memory card",
    "flash"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Phone charger",
   "sw": "Chaja",
   "say": [
    "chaja",
    "charger",
    "phone charger"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Phone cover",
   "sw": "Kava ya simu",
   "say": [
    "kava ya simu",
    "kava",
    "phone cover",
    "case"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Phones and electrical",
   "en": "Torch",
   "sw": "Tochi",
   "say": [
    "tochi",
    "torch",
    "flashlight"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Envelope",
   "sw": "Bahasha",
   "say": [
    "bahasha",
    "envelope"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Exercise book",
   "sw": "Daftari",
   "say": [
    "daftari",
    "madaftari",
    "exercise book",
    "counter book"
   ],
   "units": [
    "piece",
    "dozen",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Glue",
   "sw": "Gundi",
   "say": [
    "gundi",
    "glue"
   ],
   "units": [
    "bottle",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Paper",
   "sw": "Karatasi",
   "say": [
    "karatasi",
    "rimu",
    "paper",
    "ream"
   ],
   "units": [
    "packet",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Pen",
   "sw": "Kalamu",
   "say": [
    "kalamu",
    "pen",
    "biro",
    "bic"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Pencil",
   "sw": "Penseli",
   "say": [
    "penseli",
    "pencil"
   ],
   "units": [
    "piece",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Rubber",
   "sw": "Kifutio",
   "say": [
    "kifutio",
    "rubber",
    "eraser"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Ruler",
   "sw": "Rula",
   "say": [
    "rula",
    "ruler"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Sharpener",
   "sw": "Kichongeo",
   "say": [
    "kichongeo",
    "sharpener"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Stationery",
   "en": "Tape",
   "sw": "Selotepu",
   "say": [
    "selotepu",
    "tepu",
    "tape",
    "sellotape"
   ],
   "units": [
    "roll"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Baking powder",
   "sw": "Baking powder",
   "say": [
    "baking powder",
    "bakingi pauda"
   ],
   "units": [
    "tin",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Black pepper",
   "sw": "Pilipili manga",
   "say": [
    "pilipili manga",
    "black pepper",
    "pepper"
   ],
   "units": [
    "packet",
    "gram"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Cardamom",
   "sw": "Iliki",
   "say": [
    "iliki",
    "hiliki",
    "cardamom"
   ],
   "units": [
    "packet",
    "gram"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Chilli",
   "sw": "Pilipili",
   "say": [
    "pilipili",
    "pilipili kali",
    "chilli",
    "chili"
   ],
   "units": [
    "packet",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Cinnamon",
   "sw": "Mdalasini",
   "say": [
    "mdalasini",
    "cinnamon"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Cloves",
   "sw": "Karafuu",
   "say": [
    "karafuu",
    "cloves"
   ],
   "units": [
    "packet",
    "gram"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Cocoa",
   "sw": "Kakao",
   "say": [
    "kakao",
    "cocoa"
   ],
   "units": [
    "tin",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Coconut",
   "sw": "Nazi",
   "say": [
    "nazi",
    "coconut"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Coconut milk powder",
   "sw": "Tui la nazi",
   "say": [
    "tui la nazi",
    "tui",
    "coconut milk"
   ],
   "units": [
    "packet",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Coffee",
   "sw": "Kahawa",
   "say": [
    "kahawa",
    "coffee"
   ],
   "units": [
    "packet",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Cumin",
   "sw": "Jira",
   "say": [
    "jira",
    "cumin"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Curry powder",
   "sw": "Bizari",
   "say": [
    "bizari",
    "curry",
    "curry powder",
    "pilau masala",
    "masala"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Garlic",
   "sw": "Kitunguu saumu",
   "say": [
    "kitunguu saumu",
    "vitunguu saumu",
    "saumu",
    "garlic"
   ],
   "units": [
    "kg",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Ginger",
   "sw": "Tangawizi",
   "say": [
    "tangawizi",
    "ginger"
   ],
   "units": [
    "kg",
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Honey",
   "sw": "Asali",
   "say": [
    "asali",
    "honey"
   ],
   "units": [
    "bottle",
    "litre"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Jam",
   "sw": "Jam",
   "say": [
    "jam",
    "jamu"
   ],
   "units": [
    "bottle",
    "tin"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Salt",
   "sw": "Chumvi",
   "say": [
    "chumvi",
    "salt"
   ],
   "units": [
    "packet",
    "kg",
    "bale"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Stock cubes",
   "sw": "Vidonge vya supu",
   "say": [
    "vidonge vya supu",
    "mchuzi mix",
    "royco",
    "stock cubes",
    "soup cubes"
   ],
   "units": [
    "packet",
    "carton",
    "sachet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Sugar",
   "sw": "Sukari",
   "say": [
    "sukari",
    "sugar"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": true
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Tea leaves",
   "sw": "Majani ya chai",
   "say": [
    "majani ya chai",
    "majani",
    "chai",
    "tea leaves",
    "tea"
   ],
   "units": [
    "packet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Tomato paste",
   "sw": "Nyanya ya kopo",
   "say": [
    "nyanya ya kopo",
    "tomato paste",
    "tomato sauce",
    "sosi ya nyanya"
   ],
   "units": [
    "tin",
    "sachet",
    "carton"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Turmeric",
   "sw": "Manjano",
   "say": [
    "manjano",
    "bizari ya manjano",
    "turmeric"
   ],
   "units": [
    "packet"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Vinegar",
   "sw": "Siki",
   "say": [
    "siki",
    "vinegar"
   ],
   "units": [
    "bottle"
   ],
   "graded": false
  },
  {
   "category": "Sugar, salt and spices",
   "en": "Yeast",
   "sw": "Hamira",
   "say": [
    "hamira",
    "yeast"
   ],
   "units": [
    "packet",
    "sachet"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Apples",
   "sw": "Matufaha",
   "say": [
    "matufaha",
    "tufaha",
    "apples",
    "apple",
    "apo"
   ],
   "units": [
    "piece",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Avocado",
   "sw": "Parachichi",
   "say": [
    "parachichi",
    "avocado"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Bananas",
   "sw": "Ndizi",
   "say": [
    "ndizi",
    "bananas",
    "banana"
   ],
   "units": [
    "piece",
    "bunch"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Cabbage",
   "sw": "Kabichi",
   "say": [
    "kabichi",
    "cabbage"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Carrots",
   "sw": "Karoti",
   "say": [
    "karoti",
    "carrots",
    "carrot"
   ],
   "units": [
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Cassava",
   "sw": "Muhogo",
   "say": [
    "muhogo",
    "mihogo",
    "cassava"
   ],
   "units": [
    "kg",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Cooking bananas",
   "sw": "Ndizi za kupika",
   "say": [
    "ndizi za kupika",
    "ndizi mshale",
    "matoke",
    "cooking bananas"
   ],
   "units": [
    "bunch",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Cucumber",
   "sw": "Tango",
   "say": [
    "tango",
    "matango",
    "cucumber"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Green pepper",
   "sw": "Pilipili hoho",
   "say": [
    "pilipili hoho",
    "hoho",
    "green pepper"
   ],
   "units": [
    "kg",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Kale",
   "sw": "Sukuma wiki",
   "say": [
    "sukuma wiki",
    "sukumawiki",
    "kale"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Lemon",
   "sw": "Limau",
   "say": [
    "limau",
    "malimau",
    "lemon"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Lime",
   "sw": "Ndimu",
   "say": [
    "ndimu",
    "lime"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Mangoes",
   "sw": "Maembe",
   "say": [
    "maembe",
    "embe",
    "mangoes",
    "mango"
   ],
   "units": [
    "piece",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Onions",
   "sw": "Vitunguu",
   "say": [
    "vitunguu",
    "kitunguu",
    "onions",
    "onion"
   ],
   "units": [
    "kg",
    "bag",
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Oranges",
   "sw": "Machungwa",
   "say": [
    "machungwa",
    "chungwa",
    "oranges",
    "orange"
   ],
   "units": [
    "piece",
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Pawpaw",
   "sw": "Papai",
   "say": [
    "papai",
    "mapapai",
    "pawpaw",
    "papaya"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Pineapple",
   "sw": "Nanasi",
   "say": [
    "nanasi",
    "mananasi",
    "pineapple"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Potatoes",
   "sw": "Viazi",
   "say": [
    "viazi",
    "viazi mviringo",
    "potatoes",
    "potato"
   ],
   "units": [
    "kg",
    "bag"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Spinach",
   "sw": "Mchicha",
   "say": [
    "mchicha",
    "spinach"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Sweet potatoes",
   "sw": "Viazi vitamu",
   "say": [
    "viazi vitamu",
    "sweet potatoes"
   ],
   "units": [
    "kg"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Tomatoes",
   "sw": "Nyanya",
   "say": [
    "nyanya",
    "tomatoes",
    "tomato"
   ],
   "units": [
    "kg",
    "piece",
    "tray"
   ],
   "graded": false
  },
  {
   "category": "Vegetables and fruit",
   "en": "Watermelon",
   "sw": "Tikiti maji",
   "say": [
    "tikiti maji",
    "tikiti",
    "watermelon"
   ],
   "units": [
    "piece"
   ],
   "graded": false
  }
 ]
};
