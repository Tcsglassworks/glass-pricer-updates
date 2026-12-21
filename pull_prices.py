"""Reads glass prices from three Shopify stores and updates prices.json.

Rules that protect the price list:
- A price that is missing, zero, or can't be understood is ignored. The last good price stays.
- A price that jumps more than MAX_JUMP is NOT applied. It is listed in report.md for you to look at.
- If a store can't be reached, its prices stay as they were.
Uses only Python's standard library.
"""
import json, re, sys, time, urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
MAX_JUMP = 0.40          # 40%
RODS_PER_LB = 453.6 / 43.6   # a 7 mm x 20 in rod weighs about 43.6 g
STORES = {               # store: (name, address, collections to read; "" means the whole store)
    "abr": ("ABR Imagery", "https://abrimagery.com", ["color-glass", "clear-glass"]),
    "asheville": ("Asheville Glass Supply", "https://www.ashevilleglasssupply.com",
                  ["northstar-rods-odds", "lunar-glass"]),
    "maker": ("Glass Alchemy", "https://glassalchemy.com", ["borosilicate-glass-rod"]),
}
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


def size(name):
    """'Simax 32mm x 4.0mm Clear Tubing' -> (32.0, 4.0); a clear rod gives (22.0, None)."""
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", name)]
    return (n[0], n[1] if len(n) > 1 else None) if n else None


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


def each(variants):
    """Lowest price for one full clear tube or rod."""
    p = [money(v) for v in variants if money(v) > 0 and "case" not in str(v.get("title", "")).lower()]
    return min(p) if p else None


def read_store(store, products, items):
    """Match a store's products to our list. Returns {item id: price}."""
    color = {}
    for i in items:
        if i["type"] == "color" and (i["brand"] == "ga") == (store == "maker"):
            color.setdefault((i["brand"], color_key(i["name"])), i["id"])
    clear = {(i["type"],) + size(i["name"]): i["id"] for i in items if i["type"] != "color"}
    found = {}
    for p in products:
        title, vendor = p.get("title", ""), (p.get("vendor") or "")
        if REJECT.search(title):
            continue
        both = f"{title} {vendor}".lower()
        if store == "abr" and "simax" in title.lower():
            kind = "tube" if "tubing" in title.lower() else "clear" if "rod" in title.lower() else None
            key = kind and size(title) and (kind,) + size(title)
            price = each(p.get("variants", [])) if key in clear else None
            if price:
                found[clear[key]] = price
            continue
        if "tub" in title.lower():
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
        new, old = found.get(i["id"]), i.get(store)
        if not new:
            continue
        new = round(new, 2)
        if old and abs(new - old) / old > MAX_JUMP:
            odd.append((i["name"], old, new))
        elif not old or abs(new - old) >= 0.01:
            changed.append((i["name"], old, new))
            i[store] = new
    return changed, odd


def main():
    path = HERE / "prices.json"
    data, today = json.loads(path.read_text()), date.today().isoformat()
    lines, any_change, reached = [f"# Glass price check, {today}", ""], False, 0
    for store, (name, base, collections) in STORES.items():
        lines.append(f"## {name}")
        try:
            products = [p for c in collections for p in fetch(base, c)]
        except Exception as e:
            lines += [f"Couldn't be read ({type(e).__name__}: {e}). Its old prices were kept.", ""]
            continue
        found = read_store(store, products, data["items"])
        if not found:
            lines += [f"Read {len(products)} products but matched none of them. Its old prices were kept.", ""]
            continue
        reached += 1
        changed, odd = apply(data, store, found)
        any_change |= bool(changed)
        if "--add-new" in sys.argv:
            added = add_new(data, store, products)
            any_change |= bool(added)
            if added:
                lines += [f"Added {len(added)} new colors: " + ", ".join(added)]
                found.update(read_store(store, products, data["items"]))
        have = sum(1 for i in data["items"] if i.get(store))
        lines.append(f"Read {len(products)} products and matched {len(found)} of the {have} items we have prices for.")
        for title, rows in (("Changed", changed), ("Big jumps, not applied. Please check these", odd)):
            if rows:
                lines += ["", f"**{title}:**"] + [f"- {n}: {'new' if not o else f'${o:.2f}'} to ${p:.2f}" for n, o, p in rows]
        lost = [i["name"] for i in data["items"] if i.get(store) and i["id"] not in found]
        if lost:
            lines += ["", "**Not found this time, so the old price was kept:** " + ", ".join(lost)]
            keys = {color_key(n): n for n in lost}
            for p in products:
                n = keys.get(color_key(REJECT.sub(" ", p.get("title", ""))))
                if n and REJECT.search(p["title"]):
                    lines.append(f"- {n} is only listed as: {p['title']}")
        extra = [p.get("title", "") for p in products if is_color_rod(store, p) and not read_store(store, [p], data["items"])]
        if extra:
            lines += ["", f"**Color rods the store sells that aren't on our list ({len(extra)}):**"] + [f"- {t}" for t in sorted(set(extra))]
        lines.append("")
    if reached:
        data["checked"] = today
    if any_change:
        data["updated"] = today
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    (HERE / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0 if reached else 1


if __name__ == "__main__":
    sys.exit(main())
