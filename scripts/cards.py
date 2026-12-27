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
DESIGN = "7"   # raise to redraw every card after a design change
SIZES = {"preview": (1200, 630), "x": (1200, 675), "wide": (1920, 1080), "tall": (1080, 1920)}
BG, EDGE, GOLD, TXT, MUTE = (16, 15, 14), (86, 86, 86), (226, 190, 92), (245, 245, 240), (186, 186, 190)
LOGO = (207, 207, 207)   # white at 80% on the dark card: it signs the card without competing with the numbers
G0, G1 = (0x3B, 0x5B, 0xDB), (0xD6, 0x45, 0x45)   # frame and divider gradient, drawn at 40%
AVG_OF = {"avg_house": "office"}   # an average sits right after the member's own number it averages, never alone
PARTY = {"D": (88, 150, 255), "R": (240, 84, 84), "I": (180, 184, 192)}   # 5.4:1, 4.9:1 and 8.9:1 on BG
LABEL = {"office": "Office spending {}", "avg_house": "House average office spending {}", "budget": "Office budget {}", "raised": "Campaign money raised {}"}   # the fixed label list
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


def unframe(im):
    """Remove the owner art's gold frame line (found on each side as the brightest pixel near the edge),
    blending the colours on either side of it. Returns the frame's inset."""
    w, h = im.size; px = im.load(); L = lambda c: sum(c); lim = round(min(w, h) * .05); band = max(6, round(w / 160))
    def find(get, n): return max(range(2, lim), key=lambda i: L(get(i)))
    sides = [find(lambda i: px[i, h // 2], w), find(lambda i: px[w - 1 - i, h // 2], w), find(lambda i: px[w // 2, i], h), find(lambda i: px[w // 2, h - 1 - i], h)]
    mix = lambda a, b, t: tuple(round(a[j] + (b[j] - a[j]) * t) for j in range(3))
    for y in range(h):
        for s0, fl in ((sides[0], False), (sides[1], True)):
            x0, x1 = max(0, s0 - band), s0 + band
            if fl: x0, x1 = w - 1 - x1, w - 1 - max(0, s0 - band)
            a, b = px[max(0, x0 - 1), y], px[min(w - 1, x1 + 1), y]
            for x in range(x0, x1 + 1): px[x, y] = mix(a, b, (x - x0 + 1) / (x1 - x0 + 2))
    for x in range(w):
        for s0, fl in ((sides[2], False), (sides[3], True)):
            y0, y1 = max(0, s0 - band), s0 + band
            if fl: y0, y1 = h - 1 - y1, h - 1 - max(0, s0 - band)
            a, b = px[x, max(0, y0 - 1)], px[x, min(h - 1, y1 + 1)]
            for y in range(y0, y1 + 1): px[x, y] = mix(a, b, (y - y0 + 1) / (y1 - y0 + 2))
    return round(sum(sides) / 4)


def tone(im):
    """Grey the art: the dome or marble lines end up about white at 25% on the dark card, the warm glow a faint grey."""
    from PIL import Image
    g = im.convert("L").point(lambda v: round(14 + max(0, v - 14) * .33))
    return Image.merge("RGB", (g, g, g))


def gradient(w, h):
    from PIL import Image
    k = ("grad", w, h)
    if k not in _cache:
        ramp = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))
        _cache[k] = Image.merge("RGB", [ramp.point(lambda v, i=i: round(G0[i] + (G1[i] - G0[i]) * v / 255)) for i in range(3)])
    return _cache[k]


def glines(im, rects=(), lines=(), width=2):
    """Frame rectangles and divider lines in the blue-to-red gradient at 40%."""
    from PIL import Image, ImageDraw
    m = Image.new("L", im.size, 0); d = ImageDraw.Draw(m)
    for r in rects: d.rectangle(r, outline=102, width=width)
    for l in lines: d.line(l, fill=102, width=width)
    im.paste(gradient(*im.size), (0, 0), m)


def fair(nums):
    """An average only right after the number it averages (owner rule 2026-12-27)."""
    ks = [k for k, _, _ in nums]
    for i, k in enumerate(ks):
        if k in AVG_OF and (i == 0 or ks[i - 1] != AVG_OF[k]): raise SystemExit(f"card numbers {ks}: {k} must follow {AVG_OF[k]}")


def name_lines(P, t, size, width, two=None):
    """A name on one line, shrinking to 70%; if still too wide, two lines broken between words only
    (never inside a word). Returns (lines, font)."""
    f = P.fit(t, "inter", size, width, 800, low=round(size * .7))
    if P.d.textlength(t, font=f) <= width or " " not in t: return [t], f
    w = t.split(" "); tl = lambda x: P.d.textlength(x, font=f)
    i = min(range(1, len(w)), key=lambda i: max(tl(" ".join(w[:i])), tl(" ".join(w[i:]))))
    parts = [" ".join(w[:i]), " ".join(w[i:])]
    return parts, min((P.fit(x, "inter", two or size * .7, width, 800) for x in parts), key=lambda f: f.size)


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
        im = im.resize((w, h), Image.LANCZOS); ins = unframe(im); im = tone(im)
        glines(im, [(ins, ins, w - 1 - ins, h - 1 - ins)], width=max(2, round(w / 600)))
        _cache[k] = im
    return _cache[k].copy()


def safe(w, h):
    """Where text may go. Wide: inside the gold frame with room to spare (X crops edges).
    Tall: 150px clear at the top, nothing right of x=940 (app buttons), text centred so 140px on the left too."""
    if h > w: return (140, 150, w - 140, h - 190)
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
    d.text((cx, cy), c["ini"], font=font("anton", r * .9), fill=LOGO, anchor="mm")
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
    ls, nf = name_lines(P, c["name"], 58 * k, wn)
    for i, t in enumerate(ls): P.text((x1, y + round(i * nf.size * 1.15)), t, nf, TXT, tag="name:" + t)
    tagline(P, c, x1, max(y + R(88), P.boxes[-1][1][3] + R(18)), wn, k)
    nums = c["nums"][:3]; gap = R(40); gx0, gx1 = R(60), px - R(40); cw = (gx1 - gx0 - 2 * gap) / 3; gy = round(R(268) + oy)
    ly = max((P.wrap((round(gx0 + i * (cw + gap)), gy), lab(key, a), "inter", 19 * k, cw, 700, MUTE) for i, (key, v, a) in enumerate(nums)), default=gy)
    for i, (key, v, a) in enumerate(nums):   # a number shrinks to fit its own column, never into the next
        P.text((round(gx0 + i * (cw + gap)), ly + R(6)), v, P.fit(v, "anton", 92 * k, cw), MUTE if key in NEUTRAL else col)
    by = round(R(448) + oy); glines(im, lines=[(R(60), by, w - R(60), by)], width=max(2, R(2)))
    logo = font("anton", 30 * k); lw = d.textlength(SITE, font=logo); fw = w - R(120) - lw - R(40)
    y = by + R(14); P.text((R(60), y), "memberspending.com/c/" + c["code"], font("inter", 24 * k, 800), TXT); y += R(38)
    for line in c["src"] + ["Not affiliated with the U.S. House or Senate"]: y = P.wrap((R(60), y), line, "inter", 22 * k, fw, 500, MUTE, 1.25, 1)
    P.text((w - R(60), round(R(594) + oy)), SITE, logo, LOGO, "rs")
    return im, P.boxes


CX = 540   # the tall card's one vertical line


def tall_bg(sen):
    """1080x1920 background: the owner's art with its frame moved to a 30px inset and the art itself
    (House dome, or a mirrored marble vein for the Senate) placed 200px tall at y 70-270 on the centre line."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    k = ("tallbg", sen)
    if k in _cache: return _cache[k].copy()
    w, h = 1080, 1920
    im = Image.open(ROOT / f"data/lookup/card_bg/{'senate' if sen else 'house'}-tall.png").convert("RGB").resize((w, h), Image.LANCZOS)
    px = im.load()
    unframe(im); px = im.load()
    if sen:   # marble accent: the top-right vein, its lines lifted off the plain stone (no mirroring: two crossed veins read as a logo)
        v = im.crop((760, 34, 1046, 330)).convert("L")
        base = sorted(v.histogram() and [g for g, n in enumerate(v.histogram()) for _ in range(n)])[v.width * v.height // 2]
        art = v.point(lambda g: min(255, max(0, g - base - 6) * 3)).convert("RGB")
    else:     # the dome, cut out and the hole filled row by row from the colours on either side
        x0, y0, x1, y1 = 355, 34, 725, 412
        art = im.crop((x0, y0, x1, y1))
        for y in range(y0, y1):
            l, r = px[x0 - 4, y], px[x1 + 3, y]
            for x in range(x0, x1):
                t = (x - x0) / (x1 - x0); px[x, y] = tuple(round(l[i] + (r[i] - l[i]) * t) for i in range(3))
    art = art.resize((round(art.width * 200 / art.height), 200), Image.LANCZOS)
    ax = CX - art.width // 2; spot = im.crop((ax, 70, ax + art.width, 270))
    mix = ImageChops.add(spot, art) if sen else ImageChops.lighter(spot, art)
    if sen:
        m = Image.new("L", art.size, 0); ImageDraw.Draw(m).ellipse((10, 10, art.width - 10, 190), fill=255)
        mix = Image.composite(mix, spot, m.filter(ImageFilter.GaussianBlur(18)))
    im.paste(mix, (ax, 70))
    im = tone(im); glines(im, [(30, 30, w - 31, h - 31)], width=2)
    _cache[k] = im; _cache[("tallart", sen)] = (ax, 70, ax + art.width, 270)
    return im.copy()


def ctext(P, top, t, f, fill, tag=None):
    """Text whose ink is centred on CX and whose ink top sits at `top`. Returns the ink bottom."""
    b = P.d.textbbox((0, 0), t, font=f, anchor="la")
    P.text((CX - (b[0] + b[2]) / 2, top - b[1]), t, f, fill, "la", tag); return P.boxes[-1][1][3]


def draw_tall(c, photo, w, h):
    """1080x1920, everything centred on x=540 (owner layout 2026-12-27): art 70-270, photo 400x500 at 290-790,
    name at 840, tag line at 930, three numbers 1000-1480, logo 1500, proof link 1580, source 1630-1720.
    Text is at most 800px wide, so nothing sits right of x=940 (app buttons)."""
    im = tall_bg(c["sen"]); P = Pen(im); d = P.d; col = PARTY[c["p"]]; W = 800
    P.boxes.append(("art", _cache[("tallart", c["sen"])]))
    cr = portrait(im, P, c, photo, (CX - 200, 290, 400, 500), 1.0)
    if cr: ctext(P, 800, cr[0], font("inter", 22, 500), MUTE)
    ls, nf = name_lines(P, c["name"], 76, W, two=42)
    if len(ls) == 1: ctext(P, 840, ls[0], nf, TXT, "name:" + ls[0])
    else: [ctext(P, 828 + i * round(nf.size * 1.12), t, nf, TXT, "name:" + t) for i, t in enumerate(ls)]
    S = Pen(im.copy()); tagline(S, c, 0, 0, W, 40 / 30)   # measure the tag and seat as one group, then centre it
    gx0 = min(b[0] for _, b in S.boxes); gx1 = max(b[2] for _, b in S.boxes)
    n0 = len(P.boxes); tagline(P, c, CX - (gx1 + gx0) / 2, 930, W, 40 / 30)
    grp = P.boxes[n0:]; del P.boxes[n0:]
    P.boxes.append(("tag line", (min(b[0] for _, b in grp), min(b[1] for _, b in grp), max(b[2] for _, b in grp), max(b[3] for _, b in grp))))
    nums = c["nums"][:3]; pitch = 480 / max(len(nums), 1)
    for i, (key, v, a) in enumerate(nums):   # even rows: label 30px, number 130px, each block centred in its row
        lf = P.fit(lab(key, a), "inter", 30, W, 700); nf = P.fit(v, "anton", 130, W)
        lh = d.textbbox((0, 0), lab(key, a), font=lf)[3] - d.textbbox((0, 0), lab(key, a), font=lf)[1]
        nh = d.textbbox((0, 0), v, font=nf)[3] - d.textbbox((0, 0), v, font=nf)[1]
        top = 1000 + i * pitch + (pitch - (lh + 14 + nh)) / 2
        y = ctext(P, top, lab(key, a), lf, MUTE)
        ctext(P, y + 14, v, nf, MUTE if key in NEUTRAL else col)
    ctext(P, 1500, SITE, font("anton", 48), LOGO)
    link = "memberspending.com/c/" + c["code"]; ctext(P, 1580, link, P.fit(link, "inter", 36, W, 800), TXT)
    for i, line in enumerate(c["src"] + ["Not affiliated with the U.S. House or Senate"]):
        ctext(P, 1630 + i * 30, line, P.fit(line, "inter", 24, W, 500), MUTE)
    return im, P.boxes


def tall_problems(boxes, w=1080, h=1920):
    """Owner rules for the tall card: content fills at least 75% of the height, the photo never touches the
    art, and every text and the photo are centred on x=540 within 4px."""
    bad = []; top = min(b[1] for _, b in boxes); bot = max(b[3] for _, b in boxes)
    if (bot - top) / h < .75: bad.append(f"content uses {(bot - top) / h:.0%} of the height")
    art = next(b for n, b in boxes if n == "art"); ph = next(b for n, b in boxes if n == "photo")
    if ph[1] < art[3] and art[1] < ph[3] and ph[0] < art[2] and art[0] < ph[2]: bad.append("photo overlaps the art")
    for n, b in boxes:
        if abs((b[0] + b[2]) / 2 - CX) > 4: bad.append(f"off-centre by {(b[0] + b[2]) / 2 - CX:+.0f}px: {n}")
    return bad


def draw(c, photo, size="preview"):
    """c: slug, sen, name, ini, p (D/R/I), seat, code, nums [(label key, text, label period)], src [lines].
    Returns (image, boxes)."""
    w, h = SIZES[size]
    return draw_tall(c, photo, w, h) if h > w else draw_wide(c, photo, w, h)


def make(c, photo, out):
    """Writes the 1200x630 card to out (a .jpg path)."""
    assert all(k in LABEL for k, _, _ in c["nums"]), c["nums"]
    fair(c["nums"])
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
        if a not in ("photo", "art") and (b[0] < S[0] - 1 or b[1] < S[1] - 1 or b[2] > S[2] + 1 or b[3] > S[3] + 1): bad.append(f"outside safe area: {a} {tuple(round(v) for v in b)}")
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


CASES.append(dict(slug="t4", sen=False, name="Bartholomew Alexander Montgomery-Wellington Fitzwilliam III", ini="BF", p="D", seat="Representative · CA-52", code="ca52",
    nums=[("office", "$1.20M", "Jan–Sep 2026"), ("avg_house", "$1.25M", "Jan–Sep 2026"), ("raised", "$1.31M", "2025–26")], src=["Data: U.S. House Statement of Disbursements, Jan–Sep 2026", "Federal Election Commission, 2025–26"]))


def test(out=None):
    photo = next((ROOT / "data/raw/photos").glob("*.jpg"), None); bad = []
    for nums in ([("raised", "$1M", "2025–26"), ("avg_house", "$1M", "x")], [("avg_house", "$1M", "x"), ("office", "$1M", "x")]):
        try: fair(nums); bad.append(f"fair() let an average through without its number: {[k for k, _, _ in nums]}")
        except SystemExit: pass
    for c in CASES:   # names never break inside a word: every drawn name line is whole words of the name
        for s_, (w_, h_) in SIZES.items():
            _, bx = draw(c, None, s_); words = c["name"].split(" ")
            lines = [n[5:] for n, _ in bx if isinstance(n, str) and n.startswith("name:")]
            if " ".join(lines) != c["name"] or len(lines) > 2: bad.append(f"{s_} {c['name']}: name lines {lines}")
    for c in CASES:
        for ph in (photo, None):
            for s, (w, h) in SIZES.items():
                im, boxes = draw(c, ph, s)
                bad += [f"{s} {c['name']} {'photo' if ph else 'initials'}: {p}" for p in problems(boxes, w, h) + (tall_problems(boxes) if h > w else [])]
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
            if p := problems(boxes, w, h) + (tall_problems(boxes) if h > w else []): print(code, s, p)


if __name__ == "__main__" and sys.argv[1:2] == ["render"]: render(sys.argv[2:-1], sys.argv[-1])
if __name__ == "__main__" and sys.argv[1:2] == ["test"]: sys.exit(0 if test(sys.argv[2] if len(sys.argv) > 2 else None) else 1)
