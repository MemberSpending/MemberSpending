"""Share cards: one 1200x630 JPEG per member, used as the link preview (og:image, twitter:image).
Labels and numbers only, no sentences. Same layout and wording for every member and both parties.
Party color goes only on the numbers and the R/D/I tag. Cards are cached in data/build/cards and
redrawn only when their numbers, photo or this design change."""
import hashlib, json, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT, CACHE = ROOT / "src/fonts", ROOT / "data/build/cards"
DESIGN = "3"   # raise to redraw every card after a design change
W, H = 1200, 630
BG, EDGE, GOLD, TXT, MUTE = (16, 15, 14), (201, 152, 70), (226, 190, 92), (245, 245, 240), (178, 180, 186)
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


def background(sen):
    """The owner's party-neutral background (data/lookup/card_bg), fitted to 1200x630 without squashing:
    a plain strip is taken out of the dark lower middle so the gold frame and the dome stay whole."""
    from PIL import Image
    k = "senate" if sen else "house"
    if k not in _fonts:
        im = Image.open(ROOT / f"data/lookup/card_bg/{k}-wide.png").convert("RGB"); w, h = im.size
        cut = h - round(w * H / W); a, f = round(h * .7), 24   # rows a..a+cut go, with a 24-row blend
        top, bot = im.crop((0, 0, w, a + f)), im.crop((0, a + cut, w, h))
        out = Image.new("RGB", (w, h - cut)); out.paste(top, (0, 0)); out.paste(bot, (0, a))
        mask = Image.linear_gradient("L").resize((w, f)); out.paste(top.crop((0, a, w, a + f)), (0, a), Image.eval(mask, lambda v: 255 - v))
        _fonts[k] = out.resize((W, H), Image.LANCZOS)
    return _fonts[k].copy()


def draw(c, photo):
    from PIL import ImageDraw, ImageOps, Image
    im = background(c["sen"]); d = ImageDraw.Draw(im); col = PARTY[c["p"]]
    px, py, pw, ph = 880, 52, 260, 317   # portrait on the right; the House dome sits top left
    if photo:
        p = ImageOps.fit(Image.open(photo).convert("RGB"), (pw, ph), Image.LANCZOS, centering=(.5, .15))
        im.paste(p, (px, py)); d.rectangle((px - 2, py - 2, px + pw + 1, py + ph + 1), outline=EDGE, width=2)
        d.text((px + pw, py + ph + 12), "Official portrait, U.S. Congress", font=font("inter", 15, 500), fill=MUTE, anchor="ra")
    else:   # initials in the neutral site color
        r = 120; cx, cy = px + pw // 2, py + ph // 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(38, 36, 34), outline=EDGE, width=3)
        d.text((cx, cy), c["ini"], font=font("anton", 110), fill=GOLD, anchor="mm")
    x1 = 60 if c["sen"] else 240; wn = px - 40 - x1
    d.text((x1, 52), c["name"], font=fit(d, c["name"], "inter", 58, wn, 800), fill=TXT)
    tag = c["p"]; tf = font("inter", 30, 800); tw = d.textlength(tag, font=tf)
    d.rounded_rectangle((x1, 140, x1 + tw + 28, 184), 8, fill=col); d.text((x1 + 14, 162), tag, font=tf, fill=BG, anchor="lm")
    d.text((x1 + tw + 46, 162), c["seat"], font=fit(d, c["seat"], "inter", 30, wn - tw - 46, 600), fill=TXT, anchor="lm")
    nums = c["nums"][:3]; x0, wr = 60, px - 40 - 60; cw = wr / max(1, len(nums))
    lab = lambda k: LABEL[k].format(y=c.get("year", ""), q=c.get("qn", "")).upper()
    nf = min((fit(d, v, "anton", 96, cw - 18) for _, v in nums), key=lambda f: f.size, default=None)   # one size for all numbers
    for i, (k, v) in enumerate(nums):
        x = x0 + i * cw
        d.text((x, 290), lab(k), font=fit(d, lab(k), "inter", 19, cw - 16, 700), fill=MUTE)
        d.text((x, 318), v, font=nf, fill=col)
    d.line((60, 448, W - 60, 448), fill=(92, 78, 46), width=2)
    u = "memberspending.com" + c["url"].rstrip("/")
    d.text((60, 466), u, font=fit(d, u, "inter", 40, W - 120, 800), fill=TXT)
    d.text((60, 530), c["src"], font=fit(d, c["src"], "inter", 19, 760, 500), fill=MUTE)
    d.text((60, 558), "Not affiliated with the U.S. House or Senate", font=font("inter", 17, 500), fill=MUTE)
    d.text((W - 60, 580), "MemberSpending", font=font("anton", 40), fill=GOLD, anchor="rs")
    return im


def make(c, photo, out):
    """c: name, ini, p (D/R/I), sen, seat, url, nums [(label key, text)], src, year. Writes out (a .jpg path)."""
    assert all(k in LABELS for k, _ in c["nums"]), c["nums"]
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1((DESIGN + json.dumps(c, sort_keys=True) + (str(photo.stat().st_mtime) if photo else "")).encode()).hexdigest()[:16]
    f = CACHE / f"{c['slug']}-{key}.jpg"
    if not f.exists():
        for old in CACHE.glob(f"{c['slug']}-*.*"):
            if old.stem.rsplit("-", 1)[0] == c["slug"]: old.unlink()
        im = draw(c, photo)   # JPEG with full color detail: the soft glow makes PNG too big
        for q in (88, 85, 82, 78, 74, 70):
            im.save(f, "JPEG", quality=q, optimize=True, progressive=True, subsampling=0)
            if f.stat().st_size <= 140_000: break
    out.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, out)
