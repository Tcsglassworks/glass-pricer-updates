"""Builds glass.json, the glass list for Glass Studio OS 0.16.0 and newer: clear Simax and Schott, and color rod, tube and frit,
with prices from ABR Imagery, Asheville Glass Supply, Lampwork Supply and the makers that sell their own.
The same rules protect it as before: a missing price keeps the last good one, and one that drops over 40% or more than doubles is only reported.
Usage: pull_glass.py [--saved FOLDER]     --saved reads store lists kept in a folder instead of the stores
"""
import copy
import json, math, re, sys, time
from datetime import date
from pathlib import Path
import pull_prices as old

HERE = Path(__file__).parent
BRANDS = {"ns": "Northstar", "ga": "Glass Alchemy", "tg": "Trautman", "ma": "Molten Aura", "eb": "Eastboro", "cn": "Chinese color"}
STORES = ("abr", "asheville", "lws", "maker")
ABR, ASH, LWS, GA, EB = "https://abrimagery.com", "https://www.ashevilleglasssupply.com", "https://lampworksupply.com", "https://glassalchemy.com", "https://eastboroglass.com"
# Frit sizes, biggest first. The number is what the list keeps
SIZES = {"extra large": 0, "larger": 0, "coarse": 1, "large": 1, "medium": 2, "small": 3, "fine": 4, "forepowder": 5, "fore powder": 5, "fore": 5, "extra fine": 6, "very fine": 6, "powder": 6}
GRIT = {"25": 1, "38": 2, "70": 3, "82": 4, "100": 6}      # Glass Alchemy goes by grit
CN_LONG = 48                                              # Chinese color tubes are 4 feet


# The stores' spellings of the same color (words in A-Z order, as old.words makes them)
SAME = {"mai pink tai": "mai tai", "carmel": "caramel", "cobalt": "blue cobalt", "egyptian sand white": "egyptian white", "obtainium": "unobtanium", "blizzard elvis red": "blizzard red",
        "05 extra light orange over yellow": "extra light orange over yellow"}
NICE = {"Elvis Red": "Red Elvis", "Light Elvis Red": "Light Red Elvis", "Elvis Red Blizzard": "Red Blizzard", "Extra Light Yellow over NS 05 Orange": "Extra Light Yellow over Orange", "Extra Light Yellow Over NS Orange": "Extra Light Yellow over Orange"}


def key(name):
    n = re.sub(r"\((uv|cfl)[^)]*\)|\b(uv|cfl)( reactive)?\b|\btag-?\d+\b", " ", name, flags=re.I)
    n = re.sub(r"lollypop", "lollipop", n, flags=re.I)
    n = re.sub(r"\bblack jack\b", "blackjack", n, flags=re.I)
    k = old.color_key(n)
    return SAME.get(k, k)


def slug(name):
    return re.sub(r"\W", "", name, flags=re.A)


def g(v):
    return f"{v:g}"


class Entry(dict):
    """One thing a store sells. ident says what it is, so the same glass from two stores becomes one line."""


def put(out, ident, name, store, price=None, jar=None, **more):
    e = out.setdefault(ident, dict(name=name, prices={}, jars={}, **more))
    if price and store not in e["prices"]:
        e["prices"][store] = round(price, 2)
    if jar and store not in e["jars"]:
        e["jars"][store] = round(jar, 2)


# ---- frit. Every store writes it differently
def frit(out, brand, color, size, store, price, pound):
    color = tidy(color)
    if size is None or not price:
        return
    put(out, ("frit", brand, key(color), size), color, store, **({"price": price} if pound else {"jar": price}), size=size)


def tube(out, brand, name, store, lb):
    enc = re.search(r"simax encased", name, re.I)
    n = tidy(re.sub(r"simax encased", "", name, flags=re.I))
    put(out, ("tube", brand, key(n) + (" encased" if enc else "")), n + (" in Simax" if enc else ""), store, price=lb)


def grade(text):
    t = text.lower().replace("-", " ")
    for w in sorted(SIZES, key=len, reverse=True):
        if re.search(rf"\b{w}\b", t):
            return SIZES[w]
    return None


def tidy(name):
    n = re.sub(r"\s*\((UV|CFL)[^)]*\)|\s*-?\s*\b(UV|CFL)[ -]Reactive\b", "", name, flags=re.I)
    n = re.sub(r"\s+", " ", re.sub(r"\bFrit\s*-?\s*$", "", n)).strip(" -")
    return NICE.get(n, n)


# ---- ABR
CN_NAME = {"trans black": "transparent black", "charcoal": "transparent black", "charcoal transparent black": "transparent black", "blue": "cobalt blue", "pink": "transparent pink", "purple": "transparent purple",
           "green": "transparent green", "teal": "lake green", "blue green": "lake green", "super white": "super opaque white", "18 super opaque white": "super opaque white", "29 opaque white": "opaque white", "opaque white large": None,
           "black": "opaque black", "amber yellow": "amber", "yellow": "yellow", "lemon yellow": "yellow", "light blue": "light cobalt blue", "topaz": "light topaz", "transparent lime green lime juice": "lime green", "milky lime green margarita mix": "milky lime green",
           "cobalt 1 super light cobalt": "cobalt 1, super light", "cobalt 2 extra light cobalt": "cobalt 2, extra light", "cobalt 3 light cobalt": "cobalt 3, light", "cobalt 6 extra dark cobalt": "cobalt 6, extra dark", "59 sandstone skin tone": "sandstone",
           "striking red ruby": "striking ruby red", "cobalt 2": "cobalt 2, extra light", "cobalt 3": "cobalt 3, light", "cobalt 6": "cobalt 6, extra dark", "magic white": "super opaque white", "blue b": "cobalt blue"}


def cn_color(name):
    if name.endswith(", ABR"):
        return cn_color(name[:-5]) + ", ABR"
    n = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", name.lower())).strip()
    n = re.sub(r" (\d+ ?mm|\d+x\d).*$", "", n).replace("grey", "gray")
    n = "transparent green" if n == "green" else n
    n = CN_NAME.get(n, n)
    n = re.sub(r"^(?:bright )?cadmium (yellow|orange) shade (\d+)$", r"cadmium \1 \2", n or "") or None      # short enough for the screen
    return n[:1].upper() + n[1:] if n else None


def rod_lb(price, mm, inches=CN_LONG):
    """What a pound costs when a rod is sold by the piece."""
    grams = math.pi / 4 * (mm / 10) ** 2 * inches * 2.54 * 2.23
    return price / grams * 453.6


def cn_rod(out, color, mm, store, lb):
    c = cn_color(color)
    if c and lb:
        put(out, ("cnrod", c, mm), c, store, price=lb, mm=mm)


def cn_tube(out, color, od, wall, store, price, inches=CN_LONG):
    c = cn_color(color)
    if c and price:
        put(out, ("cntube", c, od, wall), c, store, price=price, mm=od, wall=wall, long=inches)


def read_abr(out, rows):
    loose = []
    for p in rows:
        t, vs = re.sub(r"\s+", " ", p.get("title", "")), p.get("variants", [])
        price = max((old.money(v) for v in vs), default=0)
        lb = next((old.money(v) for v in vs if str(v.get("title")).strip().upper() == "LB"), 0)
        if re.search(r"fire sale|sample|mystery (fine|powder|frit)|104 COE|dinkdink|dichro", t, re.I) or not price:
            continue
        m = re.match(r"(Northstar|Trautman Art Glass) Frit - (.+?) - (?:Frit )?([\w ]+?) ?- (4|16) ?oz$", t, re.I)
        if m:
            frit(out, "ns" if m[1][0] in "Nn" else "tg", m[2], grade(m[3]), "abr", price, m[4] == "16")
            continue
        m = re.match(r"(Northstar|Trautman Art Glass) Tubing - (.+?)(?: Tube)?(?: -)? \(?Firsts\)?$", t, re.I)
        if m and lb:
            tube(out, "ns" if m[1][0] in "Nn" else "tg", m[2], "abr", lb)
            continue
        m = re.match(r"Trautman Art Glass Rod - +(.+?) - Firsts$", t, re.I)
        if m and lb:
            put(out, ("rod", "tg", key(m[1])), tidy(m[1]), "abr", price=lb)
            continue
        m = re.match(r"Asian Frit - (.+?) (?:- (\w+)|\((\w+)\))$", t, re.I)
        if m:
            c = cn_color(m[1])
            put(out, ("frit", "cn", c, grade(m[2] or m[3])), c, "abr", jar=price, size=grade(m[2] or m[3]))
            continue
        m = re.match(r"Asian Color (?:Fat )?Rod - (.+?) - (\d+)mm(?: - (\d+)mm)?$", t, re.I)
        if m:
            if m[1].lower() in ("mint green", "light topaz", "striking red"):
                m = [m[0], m[1] + ", ABR", m[2], m[3]]      # a dearer glass under a name the other stores use for a plain one
            sizes = [int(m[2])] if not m[3] else range(int(m[2]), int(m[3]) + 1)
            pc = next((old.money(v) for v in vs if str(v.get("title")).strip().upper() == "PC"), 0)
            for mm in sizes:
                cn_rod(out, m[1], float(mm), "abr", lb or (rod_lb(pc, mm) if pc else 0))
            continue
        m = re.match(r"Asian Color Tubing - (.+?) - (\d+)mm OD$", t, re.I)
        if m:
            loose.append((m[1], float(m[2]), price))
    return loose


WALLS = {}      # which wall a tube without one was given. The stock check reads part of a store, and has to come to the same answer


def place_tubes(out, loose):
    """ABR gives a tube's width but not its wall. It goes with the same color and width we know, or gets the wall that width usually has."""
    usual = {9: 2, 10: 1.5, 12: 2, 16: 2.4, 19: 3, 25: 4, 28: 4, 32: 4, 38: 4, 44: 4, 50: 4.8, 51: 4.8}
    for color, od, price in loose:
        od = 51.0 if od == 50 else od
        c = cn_color(color)
        same = [k for k in out if k[0] == "cntube" and k[1] == c and k[2] == od]
        wall = WALLS.setdefault(("abr", c, od), min(same, key=lambda k: abs(k[3] - usual.get(od, k[3])))[3] if same else usual.get(od))
        if wall:
            cn_tube(out, color, od, float(wall), "abr", price)


# ---- Asheville. Color rod by the ounce, frit in 4 oz jars
def read_asheville(out, rows):
    for p in rows:
        t, vs = re.sub(r"\s+", " ", p.get("title", "")).strip(), p.get("variants", [])
        m = re.match(r"(NS|TAG)-?\s?\d+(?:-L)?\s+(.+?)[ -]*Frit\s*(?:4 ?oz)?$", t, re.I)
        if m:
            for v in vs:
                frit(out, "ns" if m[1].upper() == "NS" else "tg", m[2], grade(str(v.get("title"))), "asheville", old.money(v), False)
            continue
        m = re.match(r"TAG-\d+ (.+?)(?: Rods?)?$", t, re.I)
        if m and not re.search(r"tub|stringer|slug", t, re.I):
            first = next((old.money(v) for v in vs if re.match(r"firsts?$", str(v.get("title")).strip(), re.I)), 0)
            if first:
                put(out, ("rod", "tg", key(m[1])), tidy(re.sub(r"\bRods?\b", "", m[1])), "asheville", price=first * 16)
            continue
        m = re.match(r"(?:NS|WT)-\d+ (.+?) Tub(?:e|ing)$", t, re.I)
        if m and len(vs) == 1:
            tube(out, "ns", m[1], "asheville", old.money(vs[0]))
            continue
        m = re.match(r"Chinese Color (\d+)(?:x([\d.]+))?mm Tube$", t, re.I)
        if m:
            for v in vs:
                c = cn_color(str(v.get("title")))
                if not c or not old.money(v):
                    continue
                od = float(m[1])
                same = [k for k in out if k[0] == "cntube" and k[1] == c and k[2] == od]
                wall = float(m[2]) if m[2] else WALLS.setdefault(("asheville", c, od), max(same, key=lambda k: k[3])[3] if same else 4.0)
                cn_tube(out, str(v.get("title")), od, wall, "asheville", old.money(v))
            continue
        m = re.match(r"Chinese Color Rod (\d+)mm$", t, re.I)
        if m:
            for v in vs:
                name, _, sold = str(v.get("title")).partition("/")
                grams = float(v.get("grams") or 0)
                if grams and old.money(v):
                    mm = float(m[1])
                    lb = old.money(v) * 16 if mm == 7 else rod_lb(old.money(v), mm, 24 if "2 feet" in sold.lower() else CN_LONG)
                    cn_rod(out, name.strip(), mm, "asheville", lb)


def lws_whole(x):
    """One of their products the way read_lws wants it. Since December 31, 2026 their list has the same facts under other names, and no labels: then the name and the address say it."""
    x, n = dict(x), x.get("name") or ""
    path = x.get("variant_path") or x.get("variant_canonical_path") or ""
    x.update(name=n, uom=x.get("uom") or "", variant_path=path, retail_price=x.get("retail_price"), display_price=x.get("display_price"), family_name=x.get("family_name") or (x.get("family_slug") or "").replace("-", " ").title() or n)
    if x.get("spec_slugs") is None:
        x["spec_slugs"] = [s for s, w in (("first-quality", r"first quality"), ("odd-quality", r"odd quality"), ("second-quality", r"second quality"), ("frit", r"\bfrit\b"), ("tube", r"\b(tube|tubing|wonder ?tube)\b"), ("rod", r"\brods?\b")) if re.search(w, n + " " + path.replace("-", " "), re.I)]
    return x


# ---- Lampwork Supply. Their regular price, since a sale can be over long before the next check
def read_lws(out, lists):
    # They mark the quality in the name and in the product's own labels
    first = lambda x: "first-quality" in x["spec_slugs"] and not re.search(r"stringer|knuckle|off color|unique|fats?\b|transitional|second|cane|bag|tube ends", x["name"], re.I)
    bare = lambda n: tidy(re.sub(r"\s*-?\s*\b(First Quality|Standard|Rods?|Tubing|Tube|Wonder ?Tube)\b", "", re.sub(r"^(NS )?Exp\. #?\d+\s*", "", n), flags=re.I))
    for brand, cat in (("ns", "northstar"), ("tg", "trautman"), ("ga", "glass-alchemy")):
        for x in lists[cat]:
            price, kind = x["retail_price"] or x["display_price"], x["spec_slugs"]
            if not price:
                continue
            if "frit" in kind:
                m = re.match(r"(.+?) (Large|Medium|Small|Fine|Extra Fine|Fore ?powder|Powder)(?: Frit)? (4 oz|1 lb)\.", x["name"], re.I)
                if not m or x["uom"] not in ("4OZJAR", "16OZJAR"):
                    continue
                size = grade(m[2])
                if brand == "ga":
                    grit = re.search(r"\((\d+) grade\)", x["name"])
                    size = GRIT.get(grit[1]) if grit else {1: 1, 2: 2, 3: 3, 4: 4, 6: 6}.get(size)
                elif "fore-powder" in (x["variant_path"] or ""):
                    size = 5
                frit(out, brand, re.sub(r"^(NS )?Exp\. #?\d+\s*", "", m[1]), size, "lws", price, x["uom"] == "16OZJAR")
            elif x["uom"] == "LB" and "tube" in kind and first(x):
                tube(out, brand, bare(x["name"]), "lws", price)
            elif x["uom"] == "LB" and "rod" in kind and first(x):
                put(out, ("rod", brand, key(bare(x["name"]))), bare(x["name"]), "lws", price=price)
    for x in lists["chinese-color"]:
        price, n = x["retail_price"] or x["display_price"], x["name"]
        fam = re.sub(r"^Chinese Color ", "", x["family_name"])
        if not price or re.search(r"flat|twist|rectangle|triangle|600 ?mm|half|stringer|second|odd|\bends?\b", n, re.I):
            continue
        m = re.match(r"1 lb\. (.+?) Frit", n)
        if m:
            if m[1] != "Clear":
                c = cn_color(re.sub(r"\s*\(.*?\)", "", m[1]))
                put(out, ("frit", "cn", c, 1), c, "lws", price=price, size=1)      # 2 to 3 mm
            continue
        d = [float(v) for v in re.findall(r"(\d+(?:\.\d+)?) ?mm", n)]
        if x["uom"] == "TB" and "Full" in n:
            m = re.search(r"(\d+(?:\.\d+)?)(?: ?mm)? x (\d+(?:\.\d+)?) ?mm", n)
            if m and float(m[1]) >= 8:
                cn_tube(out, fam, float(m[1]), float(m[2]), "lws", price)
        elif x["uom"] == "LB" and "rod" in x["spec_slugs"] and len(d) == 1 and 4 <= d[0] <= 25:
            cn_rod(out, fam, d[0], "lws", price)


# ---- makers that sell their own
def read_ga(out, rows):
    for p in rows:
        name = old.nice(p.get("title", ""), "ga")
        if re.search(r"bundle|mystery|clear frit|sample", p.get("title", ""), re.I):
            continue
        for v in p.get("variants", []):
            m = re.match(r"Frit / .*?(1 ?lb|4 ?oz)(?: jar)? / (\d+) Grade", str(v.get("title")), re.I)
            if m and m[2] in GRIT:
                frit(out, "ga", name, GRIT[m[2]], "maker", old.money(v), "lb" in m[1].lower())


def read_eb(out, rows):
    for p in rows:
        m = re.match(r"(.+?) Frit$", p.get("title", "").strip())
        if not m:
            continue
        for v in p.get("variants", []):
            size, _, weight = str(v.get("title")).partition("/")
            put_size = grade(re.sub(r"\d+", "", size).strip())
            if re.search(r"4 ?oz|16 ?oz|1 ?lb", weight, re.I):
                frit(out, "eb", m[1], put_size, "maker", old.money(v), not re.search(r"\b4 ?oz", weight, re.I))


# ---- clear: Simax and Schott
def read_schott(out, rows):
    for p in rows:
        t = p.get("title", "")
        if not re.match(r"schott\b", t, re.I):
            continue
        n = old.numbers(t)
        kind = "tube" if "tub" in t.lower() else "clear" if "rod" in t.lower() else None
        price = next((old.money(v) for v in p.get("variants", []) if str(v.get("title")).strip().upper() == "PC"), 0)
        if not kind or not n or not price:
            continue
        shape = "scallop" if "profile" in t.lower() else "flat" if "flat" in t.lower() else ""
        put(out, ("clear", "schott", kind, shape, n[0], n[1] if kind == "tube" and len(n) > 1 else None), "", "abr", price=price)


def read_lws_clear(out, lists):
    for fam, vs in lists.items():
        name = vs[-1].get("family") or ""
        one = next((v for v in vs[:-1] if v.get("canonical_path") == "single-full-length" and v.get("sell_unit") in ("tb", "rod", "pc") and v.get("is_active")), None)
        maker = "schott" if fam.startswith("schott") or "schott" in name.lower() or fam.startswith("internal-profile") else "simax" if fam.startswith("simax") else None
        if not one or not maker or not one.get("retail_price") or re.search(r"stringer|cullet|joint|triangle|rect", name, re.I):
            continue
        n = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\(.*?\)", "", name))]
        low = name.lower()
        kind = "tube" if "tub" in low else "clear" if "rod" in low else None
        shape = "scallop" if re.search(r"scallop|profile", low) else "flat" if "flat" in low else next((s for w, s in old.SHAPE_WORD if w in low), "")
        if kind and n:
            put(out, ("clear", maker, kind, shape, n[0], n[1] if (kind == "tube" or shape == "flat") and len(n) > 1 else None), "", "lws", price=one["retail_price"])


def clear_item(maker, kind, shape, a, b):
    i = old.clear_item((kind, shape, a, b))
    if maker == "schott":
        i.update(id="s" + i["id"], name=i["name"].replace("Simax", "Schott"), brand="schott")
    return i


# ---- all of it together
def gather(raw):
    out = {}
    loose = read_abr(out, raw["abr"])
    read_lws(out, raw["lws"])
    place_tubes(out, loose)
    read_asheville(out, raw["asheville"])
    read_ga(out, raw["ga"])
    read_eb(out, raw["eb"])
    read_schott(out, raw["abr_clear"])
    read_lws_clear(out, raw["lws_clear"])
    return out


def index(items):
    """The list we have, by what each thing is."""
    by, names = {}, {}
    for i in items:
        if i["type"] in ("tube", "clear"):
            k = old.clear_key(i)
            by[("clear", i["brand"], k[0], k[1], k[2], k[3])] = i
        elif i["brand"] == "cn" and i.get("form") != "frit":
            by[("cnrod", i["name"], i["mm"]) if i.get("form") != "tube" else ("cntube", i["name"], i["mm"], i["wall"])] = i
        elif i.get("form") == "frit":
            by[("frit", i["brand"], i["name"] if i["brand"] == "cn" else key(i["name"]), i["size"])] = i
        else:
            f = i.get("form", "rod")
            enc = i["name"].endswith(" in Simax")
            by[(f, i["brand"], key(i["name"].replace(" in Simax", "")) + (" encased" if enc else ""))] = i
            if f == "rod":
                names[(i["brand"], key(i["name"]))] = i["name"]
    return by, names


def merge(items, found, report):
    """Puts what the stores sell today into the list we have. Returns how many are new."""
    by, names = index(items)
    used, new, odd = {i["id"] for i in items}, 0, []
    for ident, e in found.items():
        i = by.get(ident)
        if i is None:
            if ident[0] == "rod" and ident[1] != "tg":
                continue                                  # the rods of the other brands come from the older reader, which knows their odds and test batches
            if ident[0] == "clear":
                i = clear_item(*ident[1:])
                if ident[1] == "simax" and "abr" not in e["prices"] and "asheville" not in e["prices"] and ident[2] == "tube" and ident[5] is None:
                    continue
            else:
                brand = "cn" if ident[0].startswith("cn") else ident[1]
                name = names.get((brand, ident[2]), e["name"]) if ident[0] == "frit" and brand != "cn" else e["name"]
                i = {"id": "", "name": name, "brand": brand, "type": "color", "unit": "lb"}
                if ident[0] == "frit":
                    i.update(id=f"{brand}F{slug(name)}{e['size']}", form="frit", size=e["size"])
                elif ident[0] == "tube":
                    i.update(id=f"{brand}T{slug(name)}", form="tube")
                elif ident[0] == "cnrod":
                    i.update(id=f"cnR{slug(name)}{g(e['mm'])}", mm=e["mm"])
                elif ident[0] == "cntube":
                    i.update(id=f"cnT{slug(name)}{g(e['mm'])}x{g(e['wall'])}", form="tube", mm=e["mm"], wall=e["wall"], long=e["long"], unit="length")
                else:
                    i.update(id=f"{brand}{slug(name)}")
            if i["id"] in used:
                report.append(f"{i['name']}: two things ended up with the id {i['id']}")
                continue
            used.add(i["id"])
            items.append(i)
            by[ident] = i
            new += 1
        for field, got in (("", e["prices"]), ("4", e["jars"])):
            for store, price in got.items():
                was = i.get(store + field)
                if was and old.too_far(was, price):
                    odd.append(f"{BRANDS.get(i['brand'], '')} {i['name']}, {store}: ${was:.2f} to ${price:.2f}")
                else:
                    i[store + field] = price
    if odd:
        report += ["", "**Big jumps, not used. Please check these:**"] + [f"- {o}" for o in odd]
    return new


def checks(items, report):
    """Mistakes on the stores' own pages, found by comparing them. The odd one out is dropped, and everything dropped is in the report."""
    def drop(i, field, why):
        report.append(f"- {BRANDS.get(i['brand'], '')} {i['name']} {i.get('mm', '')} size {i.get('size', '-')}, {field}: ${i.pop(field):.2f}. {why}")

    mid = lambda v: sorted(v)[(len(v) - 1) // 2]
    for i in items:
        if i.get("form") == "frit":
            jars, pounds = [i[s + "4"] for s in STORES if i.get(s + "4")], [i[s] for s in STORES if i.get(s)]
            for s in STORES:                              # a 4 oz jar can't cost nearly as much as the pound
                p = i.get(s + "4")
                if p and pounds and p > 0.7 * mid(pounds) and (len(jars) > 1 and p > 1.8 * min(jars)):
                    drop(i, s + "4", "Too much for a 4 oz jar")
        for f in ("", "4"):
            have = {s: i[s + f] for s in STORES if i.get(s + f)}
            if len(have) > 2:
                m = mid(list(have.values()))
                for s, p in have.items():
                    if not 0.45 <= p / m <= 2.2:
                        drop(i, s + f, f"The others ask about ${m:.2f}")


ORDER = ["simax", "schott"] + list(BRANDS)
FORMS = {"": 0, "tube": 1, "frit": 2}


def in_order(items):
    clear = [i for i in items if i["type"] != "color"]
    clear.sort(key=lambda i: (ORDER.index(i["brand"]), i["type"] != "clear", old.SHAPES[i["type"]].index(i.get("shape", "")), old.clear_key(i)[2], old.clear_key(i)[3] or 0))
    color = [i for i in items if i["type"] == "color"]
    color.sort(key=lambda i: (ORDER.index(i["brand"]), FORMS[i.get("form", "")], i["name"].lower(), i.get("mm", 0), i.get("wall", 0), i.get("size", 0)))
    return clear + color


def lws_category(name):
    rows, page, last = [], 1, 1
    while page <= last:
        d = old.get(f"{LWS}/api/category/{name}?page={page}")
        last = d["products"]["last_page"]
        rows += d["products"]["data"]["hits"]
        page += 1
        time.sleep(1.5)
    return rows


def lws_family(name):
    d = old.get(f"{LWS}/api/products/{name}")
    time.sleep(1.2)
    return d["product"].get("variants", []) + [{"family": (d.get("family") or {}).get("name")}]


def lws_clear(quick=False, listed=None, opened=lws_family):
    """Clear glass by size. The list only shows the price of a case, so each size has a page of its own to open.
    quick: for the stock check. A size whose case is in stock has single pieces too, so only the others are opened."""
    out = {}
    for h in listed or [h for c in ("simax", "schott") for h in lws_category(c)]:
        name = h["family_slug"]
        if name in out:
            continue
        if quick and h.get("in_stock"):
            out[name] = [{"name": h["name"] + ", Full Length", "sell_unit": "tb", "retail_price": h["retail_price"], "canonical_path": "single-full-length", "in_stock": True, "is_active": True}, {"family": h["name"]}]
            continue
        try:
            out[name] = opened(name)
        except Exception:
            continue
    return out


def enough(name, out):
    """Stores change their sites. When less than half of what we know from one can be found, its list means something else now, and the old one stays. Pounds and jars each count by themselves."""
    mine = {"lws": ("lws", lambda i: i["type"] == "color"), "ga": ("maker", lambda i: i["brand"] == "ga" and i.get("form") == "frit")}.get(name)
    if not mine:
        return
    store, its = mine
    items = [i for i in json.loads((HERE / "glass.json").read_text())["items"] if its(i)]
    by = {v["id"]: k for k, v in index(items)[0].items()}
    for field, kind in (("", "prices"), ("4", "jars")):
        had = [i["id"] for i in items if i.get(store + field)]
        found = sum(store in out.get(by.get(i), {kind: {}})[kind] for i in had)
        if found * 2 < len(had):
            raise ValueError(f"only {found} of {len(had)} {'jars' if field else 'colors'} found, so their site has changed")


def from_stores(report, quick=False):
    """A store that can't be read gives an empty list, and its old prices stay. So does one whose list can't be understood, so that a change at one store never stops the others."""
    tries = {"abr": read_abr, "abr_clear": read_schott, "asheville": read_asheville, "ga": read_ga, "eb": read_eb, "lws": read_lws, "lws_clear": read_lws_clear}
    empty = {c: [] for c in ("northstar", "trautman", "glass-alchemy", "chinese-color")}
    jobs = {"abr": (lambda: old.fetch(ABR, ""), []), "abr_clear": (lambda: old.fetch(ABR, "clear-glass"), []), "asheville": (lambda: old.fetch(ASH, ""), []), "ga": (lambda: old.fetch(GA, "borosilicate-glass-rod"), []), "eb": (lambda: old.fetch(EB, ""), []),
            "lws": (lambda: {c: [lws_whole(x) for x in lws_category(c)] for c in empty}, empty), "lws_clear": (lambda: lws_clear(quick), {}), "ma": (lambda: old.fetch_molten("https://moltenaura.glass"), [])}
    raw = {}
    for name, (job, nothing) in jobs.items():
        try:
            raw[name] = job()
            if name in tries:
                out = {}
                tries[name](out, copy.deepcopy(raw[name]))
                enough(name, out)
        except Exception as e:
            report.append(f"{name} couldn't be read ({type(e).__name__}: {e}). Its old prices were kept.")
            raw[name] = nothing
    WALLS.clear()
    return raw


def remember(changes, before, items, today):
    """What every store's price did, newest first: [day, id, which price, was, now]. A year of it, for the panel. Under 1% is only rounding."""
    was = {i["id"]: i for i in before}
    for i in items:
        for f in (s + k for s in STORES for k in ("", "4", "_o", "_s")):
            a, b = was.get(i["id"], {}).get(f), i.get(f)
            if not a or not b or abs(b - a) < a * .01:
                continue
            same = next((c for c in changes if c[:3] == [today, i["id"], f]), None)      # twice in one day: from where it began
            if same:
                same[4] = b
            else:
                changes.insert(0, [today, i["id"], f, a, b])
    year = str(int(today[:4]) - 1) + today[4:]
    return [c for c in changes if c[0] > year and c[3] != c[4]][:400]


def main():
    path, today = HERE / "glass.json", date.today().isoformat()
    data, report = json.loads(path.read_text()), [f"# Glass price check, {today}", ""]
    before = json.dumps(data["items"], sort_keys=True)
    data.setdefault("changes", [])
    raw = json.loads((Path(sys.argv[sys.argv.index("--saved") + 1]) / "raw.json").read_text()) if "--saved" in sys.argv else from_stores(report)
    items = data["items"]
    # the brands from before, read the way they always were
    for store, rows in (("abr", raw["abr"]), ("asheville", raw["asheville"]), ("maker", raw["ga"])):      # one after the other, so the report reads the same way
        mine = [i for i in items if not i.get("form") and i["brand"] in ("ns", "ga")]
        changed, odd = old.apply({"items": mine}, store, old.read_store(store, rows, mine))
        simax = [i for i in items if i["brand"] == "simax"]
        if store != "maker" and rows:
            c2, o2 = old.apply({"items": simax}, store, old.read_clear_store(store, raw["abr_clear"] if store == "abr" else rows, simax)[0])
            changed, odd = changed + c2, odd + o2
        report.append(f"{store}: {len(rows)} products read, {len(changed)} prices changed")
        report += [f"- big jump, not used: {n}: ${a:.2f} to ${b:.2f}" for n, a, b in odd]
    for store, rows in (("molten", raw["ma"]), ("eastboro", raw["eb"])):
        mine = [i for i in items if not i.get("form")]
        old.apply({"items": mine}, store, old.read_own(store, rows, mine))
    new = merge(items, gather(raw), report)
    report += ["", "**Odds and seconds:**"]
    import pull_grades      # here, because it uses this file too
    new += pull_grades.add(items, raw, report)
    report += ["", f"{new} new items", "", "**Prices that don't fit:**"]
    checks(items, report)
    data["items"] = in_order([i for i in items if any(i.get(s + f) for s in STORES for f in ("", "4", "_o", "_s"))])
    if any(raw[k] for k in ("abr", "asheville")):
        data["checked"] = today
    data["changes"] = remember(data["changes"], json.loads(before), data["items"], today)
    if json.dumps(data["items"], sort_keys=True) != before:
        data["updated"] = today
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace('{"id"', '\n{"id"') + "\n")
    (HERE / "report.md").write_text("\n".join(report) + "\n")
    print("\n".join(report[:12]), f"\n{len(data['items'])} items")


if __name__ == "__main__":
    main()
