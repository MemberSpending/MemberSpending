"""Share cards. One card definition, four sizes: 1200x630 (link preview), 1200x675 (X post),
1920x1080 (wide video, YouTube) and 1080x1920 (tall video, TikTok, Reels, Shorts).
Labels and numbers only, no sentences, no differences or minus signs. Same layout and wording for every
member and both parties. Party color goes only on the member's own numbers and the R/D/I tag.
The build writes the 1200x630 card per member (cached in data/build/cards, redrawn only when its
numbers, photo or DESIGN change); the other sizes come from the same draw().
`python3 scripts/cards.py test [folder]` draws every size for long and short names, House and Senate,
photo and initials, and fails on overlapping text or text outside the safe area."""
import hashlib, json, pathlib, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT, CACHE = ROOT / "src/fonts", ROOT / "data/build/cards"
DESIGN = "5"   # raise to redraw every card after a design change
SIZES = {"preview": (1200, 630), "x": (1200, 675), "wide": (1920, 1080), "tall": (1080, 1920)}
BG, EDGE, GOLD, TXT, MUTE = (16, 15, 14), (201, 152, 70), (226, 190, 92), (245, 245, 240), (186, 186, 190)
PARTY = {"D": (88, 150, 255), "R": (240, 84, 84), "I": (180, 184, 192)}   # 5.4:1, 4.9:1 and 8.9:1 on BG
LABEL = {"office": "Office spending {}", "avg_house": "House average", "budget": "Office budget {}", "raised": "Campaign money raised {}"}   # the fixed label list
NEUTRAL = {"avg_house"}   # an average is not the member's own number: gray, never party color
SITE = "MemberSpending.com"
_cache = {}


def font(name, size, weight=None):
    k = (name, round(size), weight)
    if k not in _cache:
        from PIL import ImageFont
        f = ImageFont.truetype(str(FONT / f"{name}.woff2"), round(size))
        if weight: f.set_variation_by_axes([weight])
        _cache[k] = f
    return _cache[k]


def background(sen, w, h):
    """The owner's party-neutral background (data/lookup/card_bg), fitted without squashing: when the
    target is wider than the source, a plain strip is taken out of the dark lower middle, so the gold
    frame and the dome stay whole."""
    from PIL import Image
    k = ("senate" if sen else "house", w, h)
    if k not in _cache:
        im = Image.open(ROOT / f"data/lookup/card_bg/{k[0]}-{'tall' if h > w else 'wide'}.png").convert("RGB"); sw, sh = im.size
        cut = sh - round(sw * h / w)
        if cut > 4:
            a, f = round(sh * .7), 24
            top, bot = im.crop((0, 0, sw, a + f)), im.crop((0, a + cut, sw, sh))
            out = Image.new("RGB", (sw, sh - cut)); out.paste(top, (0, 0)); out.paste(bot, (0, a))
            mask = Image.linear_gradient("L").resize((sw, f)); out.paste(top.crop((0, a, sw, a + f)), (0, a), Image.eval(mask, lambda v: 255 - v))
            im = out
        _cache[k] = im.resize((w, h), Image.LANCZOS)
    return _cache[k].copy()


def safe(w, h):
    """Where text may go. Wide: inside the gold frame with room to spare (X crops edges).
    Tall: 150px clear at the top, 400px at the bottom (captions), 140px on the right (app buttons)."""
    if h > w: return (60, 150, w - 140, h - 400)
    k = w / 1200; return (round(48 * k), round(32 * k), w - round(48 * k), h - round(32 * k))


class Pen:
    """Draws text and remembers every box, so the test can look for overlaps."""
    def __init__(s, im):
        from PIL import ImageDraw
        s.d = ImageDraw.Draw(im); s.boxes = []
    def fit(s, text, name, size, width, weight=None, low=12):
        while size > low and s.d.textlength(text, font=font(name, size, weight)) > width: size -= 1
        return font(name, size, weight)
    def text(s, xy, t, f, fill, anchor="la", tag=None):
        s.d.text(xy, t, font=f, fill=fill, anchor=anchor); s.boxes.append((tag or t, s.d.textbbox(xy, t, font=f, anchor=anchor)))
    def wrap(s, xy, t, name, size, width, weight, fill, gap=1.25, lines=2, anchor="la"):
        """One line if it fits at `size`, else break at the most even space; shrink only as a last resort.
        Returns the y under the last line."""
        f = font(name, size, weight); words = t.split(" ")
        if s.d.textlength(t, font=f) > width and len(words) > 1 and lines > 1:
            i = min(range(1, len(words)), key=lambda i: max(s.d.textlength(" ".join(words[:i]), font=f), s.d.textlength(" ".join(words[i:]), font=f)))
            parts = [" ".join(words[:i]), " ".join(words[i:])]
        else: parts = [t]
        f = min((s.fit(p, name, size, width, weight) for p in parts), key=lambda f: f.size)
        y = xy[1]
        for p in parts: s.text((xy[0], y), p, f, fill, anchor); y += round(f.size * gap)
        return y


def portrait(im, P, c, photo, box, k):
    from PIL import Image, ImageOps
    px, py, pw, ph = box; d = P.d
    if photo:
        p = ImageOps.fit(Image.open(photo).convert("RGB"), (pw, ph), Image.LANCZOS, centering=(.5, .15))
        im.paste(p, (px, py)); d.rectangle((px - 2, py - 2, px + pw + 1, py + ph + 1), outline=EDGE, width=2)
        P.boxes.append(("photo", (px - 2, py - 2, px + pw + 1, py + ph + 1)))
        return ("Official portrait, U.S. Congress", font("inter", 17 * k, 500))
    r = min(pw, ph) // 2; cx, cy = px + pw // 2, py + ph // 2   # initials in the neutral site color
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(38, 36, 34), outline=EDGE, width=3)
    P.boxes.append(("photo", (cx - r, cy - r, cx + r, cy + r)))
    d.text((cx, cy), c["ini"], font=font("anton", r * .9), fill=GOLD, anchor="mm")
    return None


def tagline(P, c, x, y, width, k, center=False):
    """R/D/I tag in party color, then 'Representative · MI-07'. Returns the bottom y."""
    d = P.d; tf = font("inter", 30 * k, 800); tw = d.textlength(c["p"], font=tf); th = round(44 * k); g = round(18 * k)
    sf = P.fit(c["seat"], "inter", 30 * k, width - tw - 28 * k - g, 600); total = tw + 28 * k + g + d.textlength(c["seat"], font=sf)
    if center: x = x + (width - total) / 2
    d.rounded_rectangle((x, y, x + tw + 28 * k, y + th), round(8 * k), fill=PARTY[c["p"]]); P.boxes.append(("tag", (x, y, x + tw + 28 * k, y + th)))
    d.text((x + 14 * k, y + th / 2), c["p"], font=tf, fill=BG, anchor="lm")
    P.text((x + tw + 28 * k + g, y + th / 2), c["seat"], sf, TXT, "lm")
    return y + th


def lab(key, arg): return LABEL[key].format(arg or "").strip().upper()


def draw_wide(c, photo, w, h):
    im = background(c["sen"], w, h); P = Pen(im); d = P.d; k = w / 1200; oy = (h / k - 630) / 2 * k; S = safe(w, h)
    col = PARTY[c["p"]]; R = lambda v: round(v * k)
    px, py, pw, ph = R(880), round(R(52) + oy), R(260), R(317)   # portrait on the right; the House dome sits top left
    cr = portrait(im, P, c, photo, (px, py, pw, ph), k)
    if cr: P.text((px + pw, py + ph + R(10)), cr[0], cr[1], MUTE, "ra")
    x1 = R(60 if c["sen"] else 240); wn = px - R(40) - x1; y = round(R(52) + oy)
    P.text((x1, y), c["name"], P.fit(c["name"], "inter", 58 * k, wn, 800), TXT)
    tagline(P, c, x1, y + R(88), wn, k)
    nums = c["nums"][:3]; gap = R(40); gx0, gx1 = R(60), px - R(40); cw = (gx1 - gx0 - 2 * gap) / 3; gy = round(R(268) + oy)
    ly = max((P.wrap((round(gx0 + i * (cw + gap)), gy), lab(key, a), "inter", 19 * k, cw, 700, MUTE) for i, (key, v, a) in enumerate(nums)), default=gy)
    for i, (key, v, a) in enumerate(nums):   # a number shrinks to fit its own column, never into the next
        P.text((round(gx0 + i * (cw + gap)), ly + R(6)), v, P.fit(v, "anton", 92 * k, cw), MUTE if key in NEUTRAL else col)
    by = round(R(448) + oy); d.line((R(60), by, w - R(60), by), fill=(92, 78, 46), width=2)
    logo = font("anton", 40 * k); lw = d.textlength(SITE, font=logo); fw = w - R(120) - lw - R(40)
    y = by + R(14); P.text((R(60), y), "memberspending.com/c/" + c["code"], font("inter", 24 * k, 800), TXT); y += R(38)
    for line in c["src"] + ["Not affiliated with the U.S. House or Senate"]: y = P.wrap((R(60), y), line, "inter", 22 * k, fw, 500, MUTE, 1.25, 1)
    P.text((w - R(60), round(R(594) + oy)), SITE, logo, GOLD, "rs")
    return im, P.boxes


def draw_tall(c, photo, w, h):
    """1080x1920: art at the top, big photo centered, name and tag, the numbers stacked one per row (label
    above each), then the site name, proof link and source. Tries the largest photo and numbers first and
    steps down until everything sits in the safe zone."""
    tries = [(py, ph, nh) for nh in (150, 136, 122, 110, 100) for ph in (520, 480, 440, 400, 360, 330, 300) for py in ((236, 160) if c["sen"] else (300, 230, 160))]
    for t in tries:
        im, boxes = _tall(c, photo, w, h, *t)
        if not problems(boxes, w, h): return im, boxes
    return im, boxes


def _tall(c, photo, w, h, py, ph, nh):
    im = background(c["sen"], w, h); P = Pen(im); d = P.d; S = safe(w, h)
    col = PARTY[c["p"]]; cx = (S[0] + S[2]) // 2; sw = S[2] - S[0]
    pw = round(ph * 300 / 366) if photo else ph
    cr = portrait(im, P, c, photo, (w // 2 - pw // 2, py, pw, ph), 1.0); y = py + ph + 12   # photo on the dome's axis; text stays in the safe zone
    if cr: P.text((cx, y), cr[0], cr[1], MUTE, "ma"); y += 30
    y += 18
    P.text((cx, y), c["name"], P.fit(c["name"], "inter", 66, sw, 800), TXT, "ma"); y = P.boxes[-1][1][3] + 22
    y = tagline(P, c, S[0], y, sw, 1.2, center=True) + 30
    for key, v, a in c["nums"][:3]:
        y = P.wrap((cx, y), lab(key, a), "inter", 26, sw, 700, MUTE, 1.2, 1, "ma") + 2
        f = P.fit(v, "anton", nh / .875, sw)
        top = d.textbbox((0, 0), v, font=f, anchor="ma")[1]   # Anton's box starts below its ascent: line the digits up under the label
        P.text((cx, y - top), v, f, MUTE if key in NEUTRAL else col, "ma"); y = P.boxes[-1][1][3] + 22
    d.line((S[0], y, S[2], y), fill=(92, 78, 46), width=2); y += 18
    P.text((cx, y), SITE, font("anton", 54), GOLD, "ma"); y = P.boxes[-1][1][3] + 16
    link = "memberspending.com/c/" + c["code"]
    P.text((cx, y), link, P.fit(link, "inter", 30, sw, 800), TXT, "ma"); y = P.boxes[-1][1][3] + 14
    for line in c["src"] + ["Not affiliated with the U.S. House or Senate"]: y = P.wrap((cx, y), line, "inter", 24, sw, 500, MUTE, 1.3, 1, "ma")
    return im, P.boxes


def draw(c, photo, size="preview"):
    """c: slug, sen, name, ini, p (D/R/I), seat, code, nums [(label key, text, label period)], src [lines].
    Returns (image, boxes)."""
    w, h = SIZES[size]
    return draw_tall(c, photo, w, h) if h > w else draw_wide(c, photo, w, h)


def make(c, photo, out):
    """Writes the 1200x630 card to out (a .jpg path)."""
    assert all(k in LABEL for k, _, _ in c["nums"]), c["nums"]
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1((DESIGN + json.dumps(c, sort_keys=True) + (str(photo.stat().st_mtime) if photo else "")).encode()).hexdigest()[:16]
    f = CACHE / f"{c['slug']}-{key}.jpg"
    if not f.exists():
        for old in CACHE.glob(f"{c['slug']}-*.*"):
            if old.stem.rsplit("-", 1)[0] == c["slug"]: old.unlink()
        im, _ = draw(c, photo)   # JPEG with full color detail: the soft glow makes PNG too big
        for q in (88, 85, 82, 78, 74, 70):
            im.save(f, "JPEG", quality=q, optimize=True, progressive=True, subsampling=0)
            if f.stat().st_size <= 140_000: break
    out.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, out)


def problems(boxes, w, h):
    """Text that overlaps other text or the photo, or leaves the safe area."""
    S = safe(w, h); bad = []
    for n, (a, b) in enumerate(boxes):
        if a != "photo" and (b[0] < S[0] - 1 or b[1] < S[1] - 1 or b[2] > S[2] + 1 or b[3] > S[3] + 1): bad.append(f"outside safe area: {a} {tuple(round(v) for v in b)}")
        for a2, b2 in boxes[n + 1:]:
            if b[0] < b2[2] and b2[0] < b[2] and b[1] < b2[3] and b2[1] < b[3]: bad.append(f"overlap: {a} / {a2}")
    return bad


CASES = [   # the hardest layouts: longest name, three wide numbers, two numbers, initials
    dict(slug="t1", sen=False, name='Charles J. "Chuck" Fleischmann', ini="CF", p="R", seat="Representative · TN-03", code="tn03",
         nums=[("office", "$1.9M", "Jan–Sep 2026"), ("avg_house", "$1.3M", None), ("raised", "$38.4M", "2025–26")], src=["Data: U.S. House Statement of Disbursements, Jan–Sep 2026", "Federal Election Commission, 2025–26"]),
    dict(slug="t2", sen=False, name="Ed Case", ini="EC", p="D", seat="Representative · HI-01", code="hi01",
         nums=[("office", "$988K", "Jul–Sep 2026"), ("avg_house", "$412K", None)], src=["Data: U.S. House Statement of Disbursements, Jul–Sep 2026"]),
    dict(slug="t3", sen=True, name='Henry C. "Hank" Johnson, Jr.', ini="HJ", p="I", seat="Former Senator · North Carolina", code="nc-sen-johnson",
         nums=[("office", "$10.4M", "Oct 2025–Mar 2026"), ("budget", "$6.7M", "Oct 2025–Sep 2026"), ("raised", "$104.4M", "2025–26")], src=["Data: Secretary of the Senate, Oct 2025–Mar 2026", "Federal Election Commission, 2025–26"])]


def test(out=None):
    photo = next((ROOT / "data/raw/photos").glob("*.jpg"), None); bad = []
    for c in CASES:
        for ph in (photo, None):
            for s, (w, h) in SIZES.items():
                im, boxes = draw(c, ph, s)
                bad += [f"{s} {c['name']} {'photo' if ph else 'initials'}: {p}" for p in problems(boxes, w, h)]
                if out: im.save(pathlib.Path(out) / f"test-{c['slug']}-{'photo' if ph else 'initials'}-{s}.png")
    print(len(CASES) * 2 * len(SIZES), "cards tested,", len(bad), "problems"); print("\n".join(bad[:30]))
    return not bad


def render(codes, out):
    """Draw real members (by card code, from the last build) in every size: python3 scripts/cards.py render al04 ca-sen-schiff DIR"""
    D = json.loads((ROOT / "data/build/cards/defs.json").read_text()); pathlib.Path(out).mkdir(parents=True, exist_ok=True)
    for code in codes:
        c = D[code]; ph = ROOT / f"data/raw/photos/{c['b']}.jpg"
        for s, (w, h) in SIZES.items():
            im, boxes = draw(c, ph if ph.exists() else None, s); im.save(pathlib.Path(out) / f"{code}-{s}-{w}x{h}.png")
            if p := problems(boxes, w, h): print(code, s, p)


if __name__ == "__main__" and sys.argv[1:2] == ["render"]: render(sys.argv[2:-1], sys.argv[-1])
if __name__ == "__main__" and sys.argv[1:2] == ["test"]: sys.exit(0 if test(sys.argv[2] if len(sys.argv) > 2 else None) else 1)
