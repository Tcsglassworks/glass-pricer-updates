"""Reads glass prices from five stores and updates prices.json.

Rules that protect the price list:
- A price that is missing, zero, or can't be understood is ignored. The last good price stays.
- A price that goes up is used, unless it more than doubles: then it is nearly always a pound read as a jar.
- A price that drops by more than MAX_JUMP is NOT applied. Both kinds are listed in report.md for you to look at.
- If a store can't be reached, its prices stay as they were.
Uses only Python's standard library.
"""
import html, json, re, sys, time, urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
MAX_JUMP = 0.40          # 40% down
MAX_RISE = 2.0           # twice as much


def too_far(was, now):
    return now > was * MAX_RISE or now < was * (1 - MAX_JUMP)


RODS_PER_LB = 453.6 / 43.6   # a 7 mm x 20 in rod weighs about 43.6 g
STORES = {               # store: (name, address, collections to read; "" means the whole store)
    "abr": ("ABR Imagery", "https://abrimagery.com", ["color-glass", "clear-glass"]),
    "asheville": ("Asheville Glass Supply", "https://www.ashevilleglasssupply.com",
                  ["northstar-rods-odds", "lunar-glass"]),
    "maker": ("Glass Alchemy", "https://glassalchemy.com", ["borosilicate-glass-rod"]),
    "molten": ("Molten Aura Labs", "https://moltenaura.glass", None),
    "eastboro": ("Eastboro Glass", "https://eastboroglass.com", ["rod"]),
}
# Stores that sell their own glass. Their price goes in the "maker" field of their own brand
OWN = {"maker": "ga", "molten": "ma", "eastboro": "eb"}


def field(store):
    return "maker" if store in OWN else store


def priced(i, store):
    """This store's price for an item on our list, or None."""
    return i.get(field(store)) if store not in OWN or i["brand"] == OWN[store] else None


# ---- clear Simax. Shapes that aren't plain round rod or plain tube are marked, so the panel can sort them
SHAPES = {"tube": ["", "capillary", "daisy", "scallop", "iris", "oval"], "clear": ["", "flat", "half", "rect", "triangle"]}
SHAPE_NAME = {"capillary": "capillary", "daisy": "daisy", "scallop": "scallop", "iris": "iris", "oval": "oval", "flat": "flat rod",
              "half": "half round rod", "rect": "rectangular rod", "triangle": "triangle rod"}
SHAPE_WORD = [("capill", "capillary"), ("daisy", "daisy"), ("scallop", "scallop"), ("iris", "iris"), ("oval", "oval"), ("flat", "flat"),
              ("half", "half"), ("rectang", "rect"), ("triang", "triangle")]


def numbers(text):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace("..", "."))]


def clear_key(i):
    n = numbers(i["name"])
    return (i["type"], i.get("shape", ""), n[0], n[1] if len(n) > 1 else None) if n else None


def clear_item(key):
    kind, shape, a, b = key
    g = lambda v: f"{v:g}"
    dims = f"{g(a)} \u00d7 {g(b)}" if b else f"{g(a)} mm"
    name = f"Simax {dims}" + (f" {SHAPE_NAME[shape]}" if shape else "" if kind == "tube" else " rod")
    code = ("t" if kind == "tube" else "r") + (shape[:2] if shape else "") + g(a) + (f"x{g(b)}" if b else "mm")
    i = {"id": code, "name": name, "brand": "simax", "type": kind, "unit": "length"}
    if shape:
        i["shape"] = shape
    return i


def solid_grams(mm):
    """What a solid 1.5 m rod this wide weighs. No single piece can weigh more, so a heavier one means a wrong case count."""
    return 3.1416 / 4 * mm * mm * 1500 * 2.23 / 1000


def read_clear(store, products):
    """Every Simax size a store sells, as {key: price for one 59 inch length}, and what was left out and why."""
    found, skipped = {}, []
    for p in products:
        t = p.get("title", "")
        low = t.lower()
        if "simax" not in low or re.search(r"stringer|cullet|frit|odds?\b|seconds?\b", low):
            continue
        kind = "tube" if "tub" in low else "clear" if "rod" in low else None
        if not kind:
            continue
        shape = next((s for w, s in SHAPE_WORD if w in low), "")
        if store == "abr":
            n = numbers(t)
            if not n:
                continue
            key = (kind, shape, n[0], n[1] if len(n) > 1 else None)
            one = [money(v) for v in p.get("variants", []) if str(v.get("title", "")).strip().upper() in ("PC", "EA", "1 PIECE")]
            price = min((x for x in one if x > 0), default=None)
            if not price:             # sold by the case only
                text = re.sub(r"<[^>]+>", " ", p.get("body_html") or "")
                for v in p.get("variants", []):
                    m = re.match(r"cs\s*(\d+)", str(v.get("title", "")), re.I) or re.search(r"Pieces per Case\W*(\d+)", text, re.I)
                    if m and int(m[1]) and money(v):
                        if float(v.get("grams") or 0) / int(m[1]) > solid_grams(n[0]) * 1.3:
                            skipped.append(f"{t}: {m[1]} to a case doesn't fit its weight")
                            break
                        price = round(money(v) / int(m[1]), 2)
                if not price and not any(t in x for x in skipped):
                    skipped.append(f"{t}: only sold by the case, and it doesn't say how many are in one")
            if price and key not in found:
                found[key] = price
        else:                         # Asheville: one product for each width, one variant for each wall
            wide = numbers(t)
            for v in p.get("variants", []):
                size, _, unit = str(v.get("title", "")).partition("/")
                n = numbers(size)
                if not re.search(r"piece|single", unit, re.I) or "case" in unit.lower() or not n or not money(v) or re.search(r"[a-wyz]{3}", size, re.I):
                    continue
                if shape == "triangle":
                    if len(n) != 3 or len(set(n)) != 1:
                        continue
                    n = n[:1]
                elif not shape and kind == "tube":
                    if not wide:
                        continue
                    n = [wide[0], n[0]]
                key = (kind, shape, n[0], n[1] if len(n) > 1 else None)
                found.setdefault(key, money(v))
    return found, skipped


def read_clear_store(store, products, items):
    """Match Simax to our list. A second store's price that is far from the first one's is a mistake on its page, so it's left out."""
    found, skipped = read_clear(store, products)
    out = {}
    for i in items:
        if i["type"] == "color":
            continue
        price, abr = found.get(clear_key(i)), i.get("abr")
        if price and store != "abr" and abr and not 0.55 <= price / abr <= 1.5:
            skipped.append(f"{i['name']}: ${price:.2f} is far from ABR's ${abr:.2f}")
        elif price:
            out[i["id"]] = price
    return out, skipped


def add_clear(data, store, products):
    have = {clear_key(i) for i in data["items"] if i["type"] != "color"}
    added = []
    for key, price in read_clear(store, products)[0].items():
        if key in have:
            continue
        i = clear_item(key)
        if any(x["id"] == i["id"] for x in data["items"]):
            continue
        i[store] = round(price, 2)
        data["items"].append(i)
        have.add(key)
        added.append(i["name"])
    return added


def in_order(items):
    """Clear first, by shape and size, then color as it was."""
    clear = [i for i in items if i["type"] != "color"]
    clear.sort(key=lambda i: (i["type"] != "clear", SHAPES[i["type"]].index(i.get("shape", "")), clear_key(i)[2], clear_key(i)[3] or 0))
    return clear + [i for i in items if i["type"] == "color"]


# ---- stores that sell only their own color
def fetch_molten(base):
    """WooCommerce. A color's top price is first quality by the full pound."""
    out = []
    for page in range(1, 11):
        got = get(f"{base}/wp-json/wc/store/v1/products?per_page=100&page={page}")
        out += got
        if len(got) < 100:
            break
        time.sleep(1.5)
    return out


def own_colors(store, products):
    """{name: price for a pound} from Molten Aura or Eastboro. First quality if they have it, or the best grade they do have. Never odds, seconds or scraps."""
    out = {}
    if store == "molten":
        for p in products:
            sold_by = {a.get("name") for a in p.get("attributes", [])}
            top = ((p.get("prices") or {}).get("price_range") or {}).get("max_amount")
            if "Weight" not in sold_by or not top or re.search(r"scraps?|odd lot|sample", p.get("name", ""), re.I):
                continue
            minor = int((p.get("prices") or {}).get("currency_minor_unit", 2))
            out[html.unescape(p["name"]).strip()] = float(top) / 10 ** minor
        return out
    best = {}
    for p in products:
        name = re.sub(r"\s+", " ", re.sub(r"\brods?\b", " ", re.sub(r"[()]", " ", p.get("title", "")), flags=re.I)).strip(" -")
        if re.search(r"mystery|sample|pack\b|tub", name, re.I):
            continue
        for v in p.get("variants", []):
            m = re.match(r"\s*(1st|b\+|b)\s*/\s*1\s*lb", str(v.get("title", "")), re.I)
            if m and money(v):
                rank = ["1st", "b+", "b"].index(m[1].lower())
                if name not in best or rank < best[name][0]:
                    best[name] = (rank, money(v))
    return {n: p for n, (_, p) in best.items()}


def plain(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def read_own(store, products, items):
    ids = {plain(i["name"]): i["id"] for i in items if i["brand"] == OWN[store]}
    return {ids[plain(n)]: p for n, p in own_colors(store, products).items() if plain(n) in ids}


def add_own(data, store, products):
    brand, added = OWN[store], []
    have = {plain(i["name"]) for i in data["items"] if i["brand"] == brand}
    for name, price in sorted(own_colors(store, products).items()):
        if plain(name) in have:
            continue
        data["items"].append({"id": brand + re.sub(r"\W", "", name, flags=re.A), "name": name, "brand": brand, "type": "color", "unit": "lb", "maker": round(price, 2)})
        have.add(plain(name))
        added.append(name)
    return added



# Names the stores write differently from our list
ALIAS = {"grey": "gray", "unobtainium": "unobtanium", "exp": "experimental", "millenium": "millennium",
         "gemeni": "gemini", "rootbeer": "root beer", "amberpurple": "amber purple", "gumboldt": "gumbolt", "lokis": "loki s", "seaweed": "sea weed"}
# Titles that add or leave out a word we use (words are in A-Z order)
SAME = {"cobalt light": "blue cobalt light", "cobalt dark": "blue cobalt dark", "canary yellow": "canary", "cherry red": "cherry",
        "lava orange": "lava", "black ninja": "ninja", "blue cobalt turbo": "cobalt turbo", "green jade": "jade", "luna": "blue luna uv",
        "big bird cad dense yellow": "big bird"}
DROP = {"rod", "rods", "first", "firsts", "northstar", "ns", "lunar", "glass", "momka", "momkas", "simax",
        "clear", "tubing", "tube", "boro", "mm", "transitional", "transtional"}
REJECT = re.compile(r"\b(odds?|2nds?|seconds?|bottom|frit|powder|stringers?|slugs?|sluggers?|sample|pack|jar|"
                    r"fat|one[- ]?offs?|cane|bars?|shorts|scallop|daisy|iris|profile|grab)\b", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "glass-price-checker/1.0 (monthly personal price check)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def fetch(base, collection):
    out, path = [], f"/collections/{collection}/products.json" if collection else "/products.json"
    for page in range(1, 41):
        got = get(f"{base}{path}?limit=250&page={page}").get("products", [])
        out += got
        if len(got) < 250:
            break
        time.sleep(1.5)      # be polite to the store
    return out


def words(name):
    """Turn a product name into a comparable key: 'NS-013 Amber/Purple Rods-First' -> 'amber purple'."""
    s = name.lower().replace("’", "").replace("'", "").split(",")[0]
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\bns-?\d+(-l)?\b", " ", s)                      # NS-013, NS-007-L
    s = re.sub(r"\bexp\.?[\s-]*#?\s*\d+\b|\bb\d{2}\b", " ", s)     # Exp. #70, EXP59, B06
    s = re.sub(r"[^a-z0-9]+", " ", s)
    out = []
    for w in s.split():
        out += ALIAS.get(w, w).split()
    out = [w for w in out if w not in DROP]
    return " ".join(sorted(out))


def color_key(name):
    w = words(name)
    return SAME.get(w, w)


def money(v):
    try:
        return float(v.get("price") or 0)
    except (TypeError, ValueError):
        return 0.0


def per_lb(store, variants):
    """Best pound price from a product's sizes. Returns None if no size is understood."""
    pound = quarter = ounce = three = None
    for v in variants:
        t, p = " ".join(str(v.get(k) or "") for k in ("title", "option1", "option2", "option3")).lower(), money(v)
        if p <= 0 or REJECT.search(t.replace("4oz jar", "").replace("4 oz jar", "")) or "ok rod" in t:
            continue
        if store == "maker" and re.search(r"\b(25|38|70|82|100) grade", t):
            continue
        if re.search(r"(1/4|0?\.25|quarter)\s*-?\s*(lb|pound)|\b4\s*oz\b(?! ?jar)", t):
            quarter = p
        elif re.search(r"3\s*rods?", t):
            three = p
        elif re.search(r"(1/2|0?\.5|half)\s*-?\s*(lb|pound)", t):
            continue
        elif re.search(r"\b(1\s*)?(lb|pound)\b", t):
            pound = p
        elif store == "asheville":
            ounce = max(ounce or 0, p)      # priced by the ounce; the top price is first quality
    if pound:
        return pound
    if quarter:
        return quarter * 4
    if three:
        return three / 3 * RODS_PER_LB
    if ounce and ounce < 20:
        return ounce * 16
    return None


def read_store(store, products, items):
    """Match a store's products to our list. Returns {item id: price}."""
    color = {}
    for i in items:
        if i["type"] == "color" and (i["brand"] == "ga") == (store == "maker"):
            color.setdefault((i["brand"], color_key(i["name"])), i["id"])
    found = {}
    for p in products:
        title, vendor = p.get("title", ""), (p.get("vendor") or "")
        if REJECT.search(title):
            continue
        both = f"{title} {vendor}".lower()
        if "tub" in title.lower() or "simax" in title.lower():
            continue
        brand = "ga" if store == "maker" else "lg" if "lunar" in both else "mo" if "momka" in both else \
                "ns" if "northstar" in both or re.match(r"\s*(ns|exp)\b", title, re.I) else None
        item = color.get((brand, color_key(title)))
        price = per_lb(store, p.get("variants", [])) if item else None
        if price and item not in found:
            found[item] = price
    return found


def is_color_rod(store, p):
    t, both = p.get("title", ""), f"{p.get('title', '')} {p.get('vendor') or ''}".lower()
    if REJECT.search(t) or "tub" in t.lower() or "simax" in both or not per_lb(store, p.get("variants", [])):
        return False
    return store == "maker" or any(b in both for b in ("northstar", "lunar", "momka")) or bool(re.match(r"\s*(ns|exp)\b", t, re.I))


def nice(title, brand):
    """'Momka Rod - Cherry Brandy' -> 'Cherry Brandy', 'Triple Passion, 786' -> 'Triple Passion'."""
    t = re.sub(r"\s*\([^)]*\)", "", title)
    t = re.sub(r",\s*[\d-]+.*$", "", t)
    t = re.sub(r"^\s*(lunar glass|northstar|momka'?s?)\s*(experimental\s+)?(rods?\s*-\s*)?", "", t, flags=re.I)
    t = re.sub(r"^\s*(ns-?\d+(-L)?|(ns\s+)?exp\.?\s*#?\s*\d+)\s*", "", t, flags=re.I)
    t = re.sub(r"\s*-?\s*\b(firsts?|rods?|experimental|translucent)\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*-?\s*\b(firsts?|rods?|experimental)\s*$", "", t, flags=re.I)
    return t.strip(" -")


def add_new(data, store, products):
    """Put color rods we don't have yet on the list. Older batches of a color we have are skipped."""
    added = []
    for p in products:
        t = p.get("title", "")
        if not is_color_rod(store, p) or re.search(r"old stock|transitional", t, re.I) or read_store(store, [p], data["items"]):
            continue
        both = f"{t} {p.get('vendor') or ''}".lower()
        brand = "ga" if store == "maker" else "lg" if "lunar" in both else "mo" if "momka" in both else "ns"
        name = nice(t, brand)
        if not name or any(i["brand"] == brand and color_key(i["name"]) == color_key(name) for i in data["items"]):
            continue
        slug = brand + re.sub(r"\W", "", name, flags=re.A)
        if any(i["id"] == slug for i in data["items"]):
            continue
        data["items"].append({"id": slug, "name": name, "brand": brand, "type": "color", "unit": "lb",
                              store: round(per_lb(store, p["variants"]), 2)})
        added.append(name)
    return added


def apply(data, store, found):
    """Update prices in place. Returns (changed, needs_a_look)."""
    changed, odd = [], []
    for i in data["items"]:
        new, old = found.get(i["id"]), priced(i, store)
        if not new:
            continue
        new = round(new, 2)
        if old and too_far(old, new):
            odd.append((i["name"], old, new))
        elif not old or abs(new - old) >= 0.01:
            changed.append((i["name"], old, new))
            i[field(store)] = new
    return changed, odd


def main():
    path = HERE / "prices.json"
    data, today = json.loads(path.read_text()), date.today().isoformat()
    lines, any_change, reached = [f"# Glass price check, {today}", ""], False, 0
    for store, (name, base, collections) in STORES.items():
        lines.append(f"## {name}")
        add = "--add-new" in sys.argv
        try:
            products = fetch_molten(base) if store == "molten" else [p for c in collections for p in fetch(base, c)]
            if store == "asheville":
                clear = [p for p in fetch(base, "all") if "simax" in p.get("title", "").lower()]
            else:
                clear = products if store == "abr" else []
        except Exception as e:
            lines += [f"Couldn't be read ({type(e).__name__}: {e}). Its old prices were kept.", ""]
            continue
        own = store in ("molten", "eastboro")
        read = (lambda: read_own(store, products, data["items"])) if own else (lambda: read_store(store, products, data["items"]))
        added = (add_own(data, store, products) if own else add_new(data, store, products) + (add_clear(data, store, clear) if clear else [])) if add else []
        found, skipped = read(), []
        if clear:
            sizes, skipped = read_clear_store(store, clear, data["items"])
            found.update(sizes)
        if not found:
            lines += [f"Read {len(products)} products but matched none of them. Its old prices were kept.", ""]
            continue
        reached += 1
        changed, odd = apply(data, store, found)
        any_change |= bool(changed) or bool(added)
        if added:
            lines.append(f"Added {len(added)} new items: " + ", ".join(added))
        if skipped:
            lines += ["", "**Left out:**"] + [f"- {x}" for x in skipped] + [""]
        have = sum(1 for i in data["items"] if priced(i, store))
        lines.append(f"Read {len(products)} products and matched {len(found)} of the {have} items we have prices for.")
        for title, rows in (("Changed", changed), ("Big jumps, not applied. Please check these", odd)):
            if rows:
                lines += ["", f"**{title}:**"] + [f"- {n}: {'new' if not o else f'${o:.2f}'} to ${p:.2f}" for n, o, p in rows]
        lost = [i["name"] for i in data["items"] if priced(i, store) and i["id"] not in found]
        if lost:
            lines += ["", "**Not found this time, so the old price was kept:** " + ", ".join(lost)]
            keys = {} if own else {color_key(n): n for n in lost}
            for p in products:
                n = keys.get(color_key(REJECT.sub(" ", p.get("title", ""))))
                if n and REJECT.search(p["title"]):
                    lines.append(f"- {n} is only listed as: {p['title']}")
        extra = [] if own else [p.get("title", "") for p in products if is_color_rod(store, p) and not read_store(store, [p], data["items"])]
        if extra:
            lines += ["", f"**Color rods the store sells that aren't on our list ({len(extra)}):**"] + [f"- {t}" for t in sorted(set(extra))]
        lines.append("")
    if reached:
        data["checked"] = today
    if any_change:
        data["updated"] = today
    data["items"] = in_order(data["items"])
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    (HERE / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0 if reached else 1


if __name__ == "__main__":
    sys.exit(main())
