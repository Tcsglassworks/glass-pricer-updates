"""Odds and seconds. The stores sell the same colors in three grades: first quality, odds and seconds.
Each store's list is cut down to one grade and relabeled as first quality, so the very same readers and rules can read it."""
import re

import pull_glass as glass
import pull_prices as old

GRADES = {"o": re.compile(r"\b(odd lots?|odd quality|odds?)\b", re.I), "s": re.compile(r"\b(second quality|seconds?|2nds?)\b", re.I)}
SKIP = re.compile(r"slugger|textured|\bbags?\b|\bfat\b|mystery|\bcane\b", re.I)      # not a color of its own


def only(raw, g):
    """The stores' lists with nothing but this grade, written as if it were first quality. Frit and clear glass aren't graded."""
    mark, other = GRADES[g], GRADES["s" if g == "o" else "o"]

    def shop(rows, word):
        out = []
        for p in rows:
            t = p.get("title", "")
            if re.search(r"\bfrit\b|fire sale", t, re.I) or other.search(t):
                continue
            if mark.search(t):
                out.append(dict(p, title=mark.sub("Firsts", t)))
                continue
            vs = [dict(v, **{k: mark.sub(word, v[k]) for k in ("title", "option1", "option2", "option3") if isinstance(v.get(k), str)}) for v in p.get("variants", []) if mark.search(str(v.get("title")))]
            if vs:
                out.append(dict(p, variants=vs))
        return out

    def lws(rows):
        out = []
        for x in rows:
            if x["uom"] == "LB" and mark.search(x["name"]) and not other.search(x["name"]):
                out.append(dict(x, name=mark.sub("First Quality", x["name"]), spec_slugs=[s for s in x["spec_slugs"] if "quality" not in s] + ["first-quality"]))
        return out
    return dict(raw, abr=shop(raw["abr"], "Firsts"), abr_clear=[], asheville=shop(raw["asheville"], "Firsts"), ga=[], ma=[], eb=shop(raw["eb"], "1st"),
                lws={c: lws(v) if c in ("northstar", "trautman", "glass-alchemy") else [] for c, v in raw["lws"].items()}, lws_clear={})


def read(items, raw):
    """({(id, store): price}, {ident: Entry} for colors that aren't on the list)"""
    out = {}
    mine = [i for i in items if not i.get("form") and i["brand"] in ("ns", "ga")]
    for store in ("abr", "asheville"):
        out.update({(k, store): round(p, 2) for k, p in old.read_store(store, raw[store], mine).items()})
    out.update({(k, "maker"): round(p, 2) for k, p in old.read_own("eastboro", raw["eb"], [i for i in items if not i.get("form")]).items()})
    by, new = glass.index(items)[0], {}
    for ident, e in glass.gather(raw).items():
        if ident[0] not in ("rod", "tube"):
            continue
        if ident in by:
            for s, p in e["prices"].items():
                out.setdefault((by[ident]["id"], s), p)
        else:
            new[ident] = e
    return out, new


def add(items, raw, report):
    """Puts the odds and seconds prices on the list, as abr_o, abr_s and so on. Returns how many colors are new because nobody has them as first quality."""
    new = 0
    for g in GRADES:
        found, more = read(items, only(raw, g))
        used = {i["id"] for i in items}
        for ident, e in more.items():
            name = glass.tidy(re.sub(r"^(NS )?EXP\.?\s*#?\s*\d+\s*", "", e["name"], flags=re.I))
            again = (ident[0], ident[1], glass.key(name))
            i = glass.index(items)[0].get(again) if name else None
            if not name or SKIP.search(name) or ident[1] not in ("ns", "tg"):
                continue
            if i is None:
                i = {"id": ident[1] + ("T" if ident[0] == "tube" else "") + glass.slug(name), "name": name, "brand": ident[1], "type": "color", "unit": "lb"}
                if ident[0] == "tube":
                    i["form"] = "tube"
                if i["id"] in used:
                    continue
                items.append(i)
                used.add(i["id"])
                new += 1
            found.update({(i["id"], s): p for s, p in e["prices"].items() if (i["id"], s) not in found})
        by = {i["id"]: i for i in items}
        for (k, store), p in found.items():
            i, f = by[k], f"{store}_{g}"
            if i.get(f) and abs(p - i[f]) / i[f] > old.MAX_JUMP:
                report.append(f"- {i['name']}, {f}: ${i[f]:.2f} to ${p:.2f}, not used")
            else:
                i[f] = p
    # Some pages only have odds or seconds left, and the older reader took their top price for first quality
    left = lambda rows: [dict(p, variants=[v for v in p.get("variants", []) if not any(m.search(str(v.get("title"))) for m in GRADES.values())]) for p in rows]
    real = read(items, dict(only(raw, "o"), asheville=left(raw["asheville"]), abr=[], eb=[], lws={c: [] for c in ("northstar", "trautman", "glass-alchemy", "chinese-color")}))[0]
    for i in items:
        p = i.get("asheville")
        if p and not i.get("form") and i["type"] == "color" and p in (i.get("asheville_o"), i.get("asheville_s")) and (i["id"], "asheville") not in real:
            del i["asheville"]
            report.append(f"- {i['name']}: Asheville only has odds or seconds of it")
    # A lower grade never costs more than first quality, so a price that does is a mistake
    for i in items:
        for g in GRADES:
            for store in glass.STORES:
                p = i.get(f"{store}_{g}")
                if p and i.get(store) and p > i[store] * 1.001:
                    del i[f"{store}_{g}"]
                    report.append(f"- {i['name']}, {store}_{g}: ${p:.2f} is more than first quality")
    return new
