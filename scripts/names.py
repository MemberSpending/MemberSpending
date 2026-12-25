"""Shared name rules: title groups, and which payees are safe to show (never private people)."""
import csv, re, pathlib, unicodedata
LK = pathlib.Path(__file__).resolve().parent.parent / "data/lookup"
rows_of = lambda f: list(csv.DictReader(open(LK / f, encoding="utf8")))
TITLES = [(re.compile(r["pattern"]), r["group"]) for r in rows_of("titles.csv")]
def title_group(t): return next((g for p, g in TITLES if p.search(t)), "")
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"\b(JR|SR|II|III|IV|HON)\b\.?", " ", s.replace("'", "").replace(".", " "))
    return re.sub(r"[^A-Z]+", " ", s).split()

BIZ = re.compile(r"\b(LLC|L L C|INC|CORP|CO|COMPANY|LP|LLP|LTD|PLLC|PC|GROUP|SERVICES?|CITY|COUNTY|TOWN|STATE|UNIVERSITY|COLLEGE|BANK|TRUST|PROPERT\w+|REALTY|ESTATE|HOLDINGS|PARTNERS\w*|ASSOC\w*|MEDIA|NEWS\w*|TIMES|POST|PRINT\w*|FRANKING|COMMUNICATIONS|STRATEG\w+|SOLUTIONS|MANAGEMENT|CENTER|AUTHORITY|DEPARTMENT|ENERGY|ELECTRIC|WATER|POWER|GAS|WIRELESS|CABLE|OFFICE|RADIO|BROADCASTING|DIGITAL|ADVERTISING|AIRPORT|SCHOOL|INVESTMENTS|DEVELOPMENT|BUILDING|PLAZA|FOUNDATION|CHAMBER|SYSTEMS|TECHNOLOG\w+|SUPPLY|OUTDOOR|MARKETING|STUDIOS?|AFFAIRS|CLEANING|JANITORIAL|PARKING|STORAGE|INSURANCE|INS|UTILIT\w+|COMM|GRAPHICS?|MAIL|SUPPLIES|BUSINESS|TOWNSHIP|BOROUGH|VILLAGE|PARISH|GOVERNMENT|BOARD|COUNCIL|CLUB|CENTRE|MALL|TOWERS?|UNION|FINANCIAL|FEDERAL|NATIONAL|AMERICAN|TELE\w*|INTERNET|LIMITED|PARTNERSHIP|ENTERPRISES?|INTERNATIONAL|LEASING|MOTORS?|MOBILITY|TRIBE|GRID|LIGHT|DEPT|GOVT|GSA|STRATEGY|LAW|DESIGNS?|PROMOTIONS|OUTFRONT|PRODUCTIONS?|CONSULTING|SECURITY|COMMISSION\w*|DISTRICT|PUBLISHING|JOURNAL|HERALD|TRIBUNE|GAZETTE)\b")
BRANDS = [(r"AT&T|ATT (BILL|BUS|CONS)", "AT&T"), (r"VERIZON|VZW", "Verizon"), (r"COMCAST|XFINITY", "Comcast"), (r"STAPLES|STAPLS", "Staples"),
    (r"COX (BUS|COMM|KANSAS|NEW|OK)", "Cox"), (r"COMED\b", "ComEd"), (r"BESTBUY|BEST BUY", "Best Buy"), (r"IHEART", "iHeartMedia"), (r"APPLE\.COM", "Apple"),
    (r"T-?MOBILE", "T-Mobile"), (r"(THE )?NEW YORK TIMES|NYTIMES", "The New York Times"), (r"UNITED STATES POSTAL|USPS", "U.S. Postal Service"), (r"SPECTRUM|CHARTER COMM", "Spectrum / Charter"),
    (r"GSA PUBLIC", "GSA Public Buildings Service"), (r"AMPLIFY,? INC", "Amplify Inc"), (r"OPENAI", "OpenAI"), (r"ANTHROPIC", "Anthropic"), (r"COSTCO|INSTACART", "Costco / Instacart")]
def vendor(n, travel, staff, staff_sets):
    u = re.sub(r"\s+", " ", n.upper()).strip()
    if not u: return "House internal transfers (no vendor listed)"
    if u.startswith("HON ") or u.startswith("HON."): return "Reimbursements to the member"
    card = re.match(r"(CITIBANK|CITI PCARD) ?-", u)
    if card:
        u = u[card.end():].strip()
        if re.match(r"AMAZON|AMZN", u): return "Amazon"
        if re.match(r"FACEBK|META|FACEBOOK", u): return "Facebook / Meta"
        if re.match(r"GOOGLE", u): return "Google"
        u = re.sub(r"[*#].*$|\s+\S*\d\S*$", "", u).strip() or "Purchase card"
    if u.startswith("CITIBANK"): return "Citibank (government travel and purchase cards)"
    u = re.sub(r"^(IN|SQ|SPI|PAYPAL|TST|PAY|SP|IC|FSI|DNH) ", "", u)
    for pat, name in BRANDS:
        if re.match(pat, u): return name
    w = [x for x in norm(u) if len(x) > 1]
    if n in staff or frozenset(w) in staff_sets: return None
    # Strict: a multi-word payee with no business word, digit, "&" or web address may be a private person
    if not BIZ.search(u) and (travel or (len(w) > 1 and not re.search(r"\d|&|\.(COM|ORG|NET|IO|NEWS)", u))): return None
    if "(" in u and not BIZ.search(u): return None
    return u

