"""Run before the stores are read, so a mistake here never reaches the panel."""
import pull_stock as p

ITEMS = [{"id": "nsAmber", "name": "Amber", "brand": "ns", "type": "color", "unit": "lb", "abr": 80, "lws": 82}, {"id": "nsFAmber4", "name": "Amber", "brand": "ns", "type": "color", "unit": "lb", "form": "frit", "size": 4, "abr": 80, "abr4": 20},
         {"id": "gaPeach", "name": "Peach", "brand": "ga", "type": "color", "unit": "lb", "maker": 50}]


def shop(title, *variants):
    return {"title": title, "vendor": "Northstar", "variants": [{"title": t, "price": c, "available": a} for t, c, a in variants]}


def raw(rod=True, jar=True, pound=True, lws=True, peach=True):
    first = {"name": "Amber First Quality Rod", "retail_price": 82, "display_price": 60, "uom": "LB", "spec_slugs": ["rod", "first-quality"], "variant_path": "", "family_name": "Amber", "in_stock": lws}
    return {"abr": [shop("Northstar Rod - Amber - Firsts", ("LB", "80", rod)), shop("Northstar Frit - Amber - Fine - 4oz", ("EA", "20", jar)), shop("Northstar Frit - Amber - Fine - 16oz", ("EA", "80", pound))],
            "abr_clear": [shop("Simax Clear Tubing 12mm x 2mm", ("PC", "3", True))], "asheville": [], "ga": [dict(shop("Peach, 123", ("First Quality Rod / 1lb", "50", peach)), vendor="Glass Alchemy")], "eb": [], "ma": [],
            "lws": {"northstar": [first], "trautman": [], "glass-alchemy": [], "chinese-color": []}, "lws_clear": {"simax-x": [{"family": "x"}]}}


def ask(last=None, **k):
    return p.check([dict(i) for i in ITEMS], raw(**k), last)[0]


assert ask() == {}, ask()
assert ask(rod=False) == {"nsAmber": "a"}, ask(rod=False)
assert ask(jar=False) == {"nsFAmber4": "A"}, ask(jar=False)
assert ask(pound=False) == {"nsFAmber4": "a"}
assert ask(rod=False, lws=False, peach=False) == {"nsAmber": "al", "gaPeach": "m"}
off = raw()
off["lws"] = {k: [] for k in off["lws"]}
assert p.check([dict(i) for i in ITEMS], off, {"nsAmber": "al"})[0] == {"nsAmber": "l"}      # Lampwork couldn't be read, so its last answer stays, and ABR's is new
# Odds and seconds: read apart from first quality, for the price and for what is sold out
import pull_grades as g


def rods(odd=True, second=True):
    r = raw()
    r["abr"] += [shop("Northstar Rod - Amber - Odds", ("LB", "60", odd)), shop("Northstar Rod - Amber - Seconds", ("LB", "40", second)), shop("Northstar Rod - Zebra - Seconds", ("LB", "35", True))]
    r["lws"]["northstar"] += [dict(r["lws"]["northstar"][0], name="Lucid Odd Quality Rod", retail_price=55, spec_slugs=["rod", "odd-quality"], family_name="Lucid"), dict(r["lws"]["northstar"][0], name="Lucid Slugger Bar Second Quality Rod", retail_price=30, spec_slugs=["rod", "second-quality"], family_name="Lucid")]
    return r


items = [dict(i) for i in ITEMS]
assert g.add(items, rods(), []) == 1, [i["name"] for i in items]
amber = items[0]
assert (amber["abr"], amber["abr_o"], amber["abr_s"], amber.get("lws_o")) == (80, 60, 40, None), amber
assert items[-1]["name"] == "Lucid" and items[-1]["lws_o"] == 55 and "lws" not in items[-1]
assert p.check(items, rods())[0] == {}
assert p.check(items, rods(odd=False))[0] == {"nsAmber": "1"}
assert p.check(items, rods(odd=False, second=False))[0] == {"nsAmber": "15"}
print("Stock checker: all good")
