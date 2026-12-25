"""Run once when a Congress starts with new district lines: ZIP -> district shares and outlines for that Congress, saved in data/lookup.
Usage: .venv/bin/python scripts/new_lines.py 120   (needs shapely, plus the block files from fetch_zip_pop.sh)
Unchanged states keep the outlines they have. For redrawn states the Census detailed lines are trimmed to the same coastline and simplified."""
import collections, csv, io, json, pathlib, struct, sys, zipfile
import shapely
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union
ROOT = pathlib.Path(__file__).resolve().parent.parent
exec((ROOT / "scripts/zip_lookup.py").read_text().split("def zips")[0])   # state codes and the district name rule
B = ROOT / "data/raw/census"; C = int(sys.argv[1]); P = C - 1
name = lambda k, c: LK / f"{k}{'' if c == 119 else f'_{c}'}.json"
def blocks(c):
    z = zipfile.ZipFile(B / f"cd{c}.zip"); r = csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if "National" in n)), "utf-8-sig")); next(r)
    return {x[0]: x[-1].strip().zfill(2)[-2:] for x in r}
a, b = blocks(P), blocks(C); red = sorted({k[:2] for k in b if a.get(k) != b[k]}); print("redrawn:", [ST[s] for s in red]); del a
pop = {}
for s in red:
    for l in open(B / f"pop_{ST[s].lower()}.txt"): k, n = l.split("|"); pop[k] = int(n)
T = collections.defaultdict(collections.Counter); land = collections.defaultdict(collections.Counter); rs = set(red); other = set(); lost = 0
for l in open(B / "block_zcta.txt"):
    k, z = l.strip().split("|")
    if k[:2] in rs and k not in b: lost += pop.get(k, 0); continue
    if k[:2] in rs: T[z][key(k[:2], b[k])] += pop.get(k, 0); land[z][key(k[:2], b[k])] += 1
old = json.loads(name("zip_districts", P).read_text()); out = dict(old); R = {ST[s] for s in red}
for z, d in land.items():
    if any(x[:2] not in R for x, _ in old.get(z, [])): other.add(z)   # a ZIP that crosses into a state that kept its lines: counted below
print("people in blocks without a district:", lost)
allpop = {}
if other:
    need = {x[:2] for z in other for x, _ in old[z]} - R
    for s in need:
        for l in open(B / f"pop_{s.lower()}.txt"): k, n = l.split("|"); allpop[k] = int(n)
    for l in open(B / "block_zcta.txt"):
        k, z = l.strip().split("|")
        if z in other and k[:2] not in rs and k in allpop: T[z][key(k[:2], b.get(k, "00"))] += allpop[k]
for z in land:
    d = {k: n for k, n in T[z].items() if n}; t = sum(d.values())
    out[z] = [[k, round(100 * n / t, 1)] for k, n in sorted(d.items(), key=lambda x: -x[1])] if t else [[k, None] for k, _ in land[z].most_common()]
if set(out) != set(old): print("ZIPs added", len(set(out) - set(old)), "gone", len(set(old) - set(out)))
name("zip_districts", C).write_text(json.dumps(out, separators=(",", ":")))
# people per district: redrawn districts must be close to equal
D = collections.Counter()
for k, n in pop.items():
    if k in b: D[key(k[:2], b[k])] += n
    elif n: print('no district', k, n)
for s in sorted(R): v = [n for k, n in D.items() if k[:2] == s]; print(s, len(v), "districts, people per district", min(v), "to", max(v))
# outlines
def read(z):
    z = zipfile.ZipFile(z); rd = lambda e: z.read(next(n for n in z.namelist() if n.endswith(e))); dbf, shp = rd(".dbf"), rd(".shp")
    n, hl, rl = struct.unpack("<IHH", dbf[4:12]); F = []; o = 1; p = 32; pos = 100
    while dbf[p] != 13: F.append((dbf[p:p+11].split(b"\0")[0].decode(), o, dbf[p+16])); o += dbf[p+16]; p += 32
    for i in range(n):
        r = {a: dbf[hl+i*rl+s:hl+i*rl+s+l].decode("latin1").strip() for a, s, l in F}; ln = struct.unpack(">i", shp[pos+4:pos+8])[0] * 2; q = shp[pos+8:pos+8+ln]; pos += 8 + ln
        np, nt = struct.unpack("<ii", q[36:44]); parts = list(struct.unpack(f"<{np}i", q[44:44+4*np])) + [nt]; xy = struct.unpack(f"<{2*nt}d", q[44+4*np:44+4*np+16*nt])
        yield r, [[(xy[2*j], xy[2*j+1]) for j in range(u, v)] for u, v in zip(parts, parts[1:])]
def poly(rings):
    g = Polygon()
    for q in rings:
        if len(q) > 3: g = g.symmetric_difference(shapely.make_valid(Polygon(q)))
    return shapely.make_valid(g)
sh = json.loads(name("district_shapes", P).read_text()); new = {k: v for k, v in sh.items() if k[:2] not in R}
for s in red:
    coast = unary_union([poly(v) for k, v in sh.items() if k[:2] == ST[s]]).buffer(.0005)
    K, G = zip(*[(key(s, next(v for a_, v in r.items() if a_.startswith("CD") and a_.endswith("FP"))), poly(g)) for r, g in read(B / f"cd{C}_lines/{s}.zip") if "ZZ" not in r.values()])
    for k, g in zip(K, shapely.coverage_simplify(list(G), .004)):
        g = shapely.make_valid(g).intersection(coast); L = [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if isinstance(p, Polygon) and p.area > 2e-5] or [max((p for p in g.geoms if isinstance(p, Polygon)), key=lambda p: p.area)]
        new[k] = [[(round(x, 4), round(y, 4)) for x, y in ring.coords] for p in L for ring in (p.exterior, *p.interiors)]
print("outlines", len(new), "same districts as before:", set(new) == set(sh)); name("district_shapes", C).write_text(json.dumps(new, separators=(",", ":")))
name("redrawn", C).write_text(json.dumps(sorted(R)))
ch = sum([x[0] for x in out[z]] != [x[0] for x in old.get(z, [])] for z in out); print("ZIPs", len(out), "in a different district than before:", ch)
