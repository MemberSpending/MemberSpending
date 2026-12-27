"""Share cards: one 1200x630 PNG per member, used as the link preview (og:image, twitter:image).
Labels and numbers only, no sentences. Same layout and wording for every member and both parties.
Party color goes only on the numbers and the R/D/I tag. Cards are cached in data/build/cards and
redrawn only when their numbers, photo or this design change."""
import hashlib, json, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT, CACHE = ROOT / "src/fonts", ROOT / "data/build/cards"
DESIGN = "2"   # raise to redraw every card after a design change
W, H = 1200, 630
BG, EDGE, GOLD, TXT, MUTE = (22, 24, 29), (201, 162, 39), (226, 190, 92), (245, 245, 240), (178, 180, 186)
PARTY = {"D": (88, 150, 255), "R": (240, 84, 84), "I": (180, 184, 192)}   # 5.4:1, 4.9:1 and 8.9:1 on BG
LABELS = {"office_year", "office_q", "office_6mo", "vs_house", "vs_senate", "raised"}   # the fixed label list, see LABEL
LABEL = {"office_year": "Office spending {y}", "office_q": "Office spending Q{q}", "office_6mo": "Office spending", "vs_house": "Vs House average", "vs_senate": "Vs Senate average", "raised": "Campaign money raised"}
_fonts = {}


def font(name, size, weight=None):
    k = (name, size, weight)
    if k not in _fonts:
        from PIL import ImageFont
        f = ImageFont.truetype(str(FONT / f"{name}.woff2"), size)
        if weight: f.set_variation_by_axes([weight])
        _fonts[k] = f
    return _fonts[k]


def fit(d, text, name, size, width, weight=None):
    """Largest size up to `size` at which text fits in `width`."""
    while size > 18 and d.textlength(text, font=font(name, size, weight)) > width: size -= 2
    return font(name, size, weight)


def draw(c, photo):
    from PIL import Image, ImageDraw, ImageOps
    im = Image.new("RGB", (W, H), BG)
    glow = Image.new("L", (W, H), 0); g = ImageDraw.Draw(glow)
    for i in range(60, 0, -1): g.ellipse((W * .5 - 9 * i, H * .5 - 5 * i, W * .5 + 9 * i, H * .5 + 5 * i), fill=int(28 * (1 - i / 60) + 2))
    im.paste(Image.new("RGB", (W, H), (60, 52, 30)), (0, 0), glow)
    d = ImageDraw.Draw(im); col = PARTY[c["p"]]
    d.rectangle((10, 10, W - 11, H - 11), outline=EDGE, width=2)
    x0 = 60
    if photo:   # official portrait, 300 x 366
        p = ImageOps.fit(Image.open(photo).convert("RGB"), (282, 344), Image.LANCZOS, centering=(.5, .15))
        im.paste(p, (x0, 60)); d.rectangle((x0 - 2, 58, x0 + 283, 405), outline=EDGE, width=2)
    else:       # initials in the neutral site color
        d.ellipse((x0 + 11, 90, x0 + 271, 350), fill=(44, 46, 54), outline=EDGE, width=3)
        d.text((x0 + 141, 220), c["ini"], font=font("anton", 120), fill=GOLD, anchor="mm")
    d.text((x0, 432), "Official portrait, U.S. Congress" if photo else "", font=font("inter", 17, 500), fill=MUTE)
    x1, wr = 390, W - 390 - 60
    d.text((x1, 58), c["name"], font=fit(d, c["name"], "inter", 58, wr, 800), fill=TXT)
    tag = c["p"]; tf = font("inter", 30, 800); tw = d.textlength(tag, font=tf)
    d.rounded_rectangle((x1, 140, x1 + tw + 28, 184), 8, fill=col); d.text((x1 + 14, 162), tag, font=tf, fill=BG, anchor="lm")
    d.text((x1 + tw + 46, 162), c["seat"], font=fit(d, c["seat"], "inter", 30, wr - tw - 46, 600), fill=TXT, anchor="lm")
    nums = c["nums"][:3]; cw = wr / max(1, len(nums))
    nf = min((fit(d, v, "anton", 92, cw - 18) for _, v in nums), key=lambda f: f.size, default=None)   # one size for all numbers
    for i, (k, v) in enumerate(nums):
        x = x1 + i * cw
        d.text((x, 226), LABEL[k].format(y=c.get("year", ""), q=c.get("qn", "")).upper(), font=fit(d, LABEL[k].format(y=c.get("year", ""), q=c.get("qn", "")).upper(), "inter", 19, cw - 16, 700), fill=MUTE)
        d.text((x, 256), v, font=nf, fill=col)
    d.line((x1, 400, W - 60, 400), fill=(70, 66, 52), width=2)
    u = "memberspending.com" + c["url"].rstrip("/")
    d.text((x1, 420), u, font=fit(d, u, "inter", 40, wr, 800), fill=TXT)
    d.text((x1, 490), c["src"], font=fit(d, c["src"], "inter", 20, wr, 500), fill=MUTE)
    d.text((x1, 522), "Not affiliated with the U.S. House or Senate", font=font("inter", 18, 500), fill=MUTE)
    d.text((x0, 540), "MemberSpending", font=font("anton", 44), fill=GOLD)
    return im


def make(c, photo, out):
    """c: name, ini, p (D/R/I), seat, url, nums [(label key, text)], src, year. Writes out (a .png path)."""
    assert all(k in LABELS for k, _ in c["nums"]), c["nums"]
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1((DESIGN + json.dumps(c, sort_keys=True) + (str(photo.stat().st_mtime) if photo else "")).encode()).hexdigest()[:16]
    f = CACHE / f"{c['slug']}-{key}.png"
    if not f.exists():
        for old in CACHE.glob(f"{c['slug']}-*.png"):
            if old.stem.rsplit("-", 1)[0] == c["slug"]: old.unlink()
        im = draw(c, photo).quantize(256, method=2, dither=0)
        im.save(f, "PNG", optimize=True)
    out.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, out)
