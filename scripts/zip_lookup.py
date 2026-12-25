"""Run once per district map: ZIP -> [[district, % of residents]] and simplified district outlines, saved in data/lookup."""
import json, io, math, struct, zipfile, pathlib, csv
from collections import defaultdict
ROOT = pathlib.Path(__file__).resolve().parent.parent; C = ROOT / "data/raw/census"; LK = ROOT / "data/lookup"
ST = dict(x.split() for x in "01 AL,02 AK,04 AZ,05 AR,06 CA,08 CO,09 CT,10 DE,11 DC,12 FL,13 GA,15 HI,16 ID,17 IL,18 IN,19 IA,20 KS,21 KY,22 LA,23 ME,24 MD,25 MA,26 MI,27 MN,28 MS,29 MO,30 MT,31 NE,32 NV,33 NH,34 NJ,35 NM,36 NY,37 NC,38 ND,39 OH,40 OK,41 OR,42 PA,44 RI,45 SC,46 SD,47 TN,48 TX,49 UT,50 VT,51 VA,53 WA,54 WV,55 WI,56 WY,60 AS,66 GU,69 MP,72 PR,78 VI".split(","))
key = lambda st, cd: f"{ST[st]}-{'00' if cd in ('98', '00') else cd}"
def zips():
    pop = {}
    for f in C.glob("pop_*.txt"):
        for l in open(f): b, n = l.split("|"); pop[b] = int(n)
    z = zipfile.ZipFile(C / "cd119.zip"); dist = {}
    for n in sorted(z.namelist(), key=lambda n: "National" not in n):   # state files are newer, so they go last
        if not n.lower().endswith((".txt", ".csv")): continue
        for r in csv.reader(io.TextIOWrapper(z.open(n), "utf-8-sig")):
            if len(r) > 1 and r[0] in pop: dist[r[0]] = key(r[0][:2], r[1].strip().zfill(2)[-2:])
    T = defaultdict(lambda: defaultdict(int)); lost = 0
    for l in open(C / "block_zcta.txt"):
        b, zc = l.strip().split("|")
        if b in pop:
            if b in dist: T[zc][dist[b]] += pop[b]
            elif b[:2] in ("02", "10", "11", "38", "46", "50", "56", "72"): T[zc][key(b[:2], "00")] += pop[b]
            else: lost += pop[b]
    out = {}
    for zc, L in json.loads((ROOT / "data/build/zips.json").read_text()).items(): out[zc] = [[d, None] for d in L]   # unpopulated or island ZIPs: by land
    for zc, d in T.items():
        t = sum(d.values()); out[zc] = [[k, round(100 * n / t, 1)] for k, n in sorted(d.items(), key=lambda x: -x[1])]
    (LK / "zip_districts.json").write_text(json.dumps(out, separators=(",", ":")))
    print("people in blocks", sum(pop.values()), "| blocks without district, people:", lost, "| ZIPs", len(out), "split", sum(len(v) > 1 for v in out.values()), "| districts", len({d for v in T.values() for d in v}))
    print(out["30303"], out["30318"], out["10001"])
def shapes():
    z = zipfile.ZipFile(C / "cd119_shapes.zip"); rd = lambda e: z.read(next(n for n in z.namelist() if n.endswith(e)))
    dbf, shp = rd(".dbf"), rd(".shp")
    n, hl, rl = struct.unpack("<IHH", dbf[4:12]); F = []; o = 1; p = 32
    while dbf[p] != 13: nm = dbf[p:p+11].split(b"\0")[0].decode(); F.append((nm, o, dbf[p+16])); o += dbf[p+16]; p += 32
    recs = [{a: dbf[hl+i*rl+s:hl+i*rl+s+l].decode("latin1").strip() for a, s, l in F} for i in range(n)]
    out = {}; pos = 100
    for r in recs:
        ln = struct.unpack(">i", shp[pos+4:pos+8])[0] * 2; b = shp[pos+8:pos+8+ln]; pos += 8 + ln
        cd = next(v for k, v in r.items() if k.startswith("CD") and k.endswith("FP"))
        if cd == "ZZ" or r["STATEFP"] not in ST: continue
        np, nt = struct.unpack("<ii", b[36:44]); parts = list(struct.unpack(f"<{np}i", b[44:44+4*np])) + [nt]
        xy = struct.unpack(f"<{2*nt}d", b[44+4*np:44+4*np+16*nt])
        out[key(r["STATEFP"], cd)] = [[(round(xy[2*i] - (360 if xy[2*i] > 0 and r["STATEFP"] == "02" else 0), 4), round(xy[2*i+1], 4)) for i in range(a, c)] for a, c in zip(parts, parts[1:])]
    (LK / "district_shapes.json").write_text(json.dumps(out, separators=(",", ":"))); print("shapes", len(out))
shapes(); zips()
