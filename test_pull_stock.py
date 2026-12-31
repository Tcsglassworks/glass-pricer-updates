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
print("Stock checker: all good")
