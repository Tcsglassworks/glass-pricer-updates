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
# One product without its labels, and a store whose list makes no sense
import pull_glass as pg

bare = dict(raw()["lws"]["northstar"][0])
del bare["spec_slugs"], bare["variant_path"]
assert pg.lws_whole(bare)["spec_slugs"] == ["first-quality", "rod"] and pg.lws_whole({"name": "Jar", "spec_slugs": ["frit"]})["spec_slugs"] == ["frit"]
new = {"name": "Milky Blue 32 x 4mm Tubing - Full 4 ft Tube", "uom": "TB", "retail_price": 30, "display_price": 30, "family_slug": "chinese-color-milky-blue", "variant_canonical_path": "tube-32x4mm-full-4-ft"}      # their list since December 31, 2026
pre = {"name": "Star White Fore Powder Frit 4 oz.", "uom": "4OZJAR", "retail_price": 15, "display_price": 15, "family_slug": "northstar-star-white-54", "variant_canonical_path": "frit-fore-powder-4-oz-jar"}
got = {}
pg.read_lws(got, {"northstar": [pg.lws_whole(pre), pg.lws_whole(dict(pre, name="Star White Rod", uom="LB", variant_canonical_path="rod-second-quality"))], "trautman": [], "glass-alchemy": [], "chinese-color": [pg.lws_whole(new)]})
assert sorted((k[0], e["name"], e.get("size")) for k, e in got.items()) == [("cntube", "Milky blue", None), ("frit", "Star White", 5)], got
got = {}
pg.read_ga(got, [{"title": "Raven, 9749", "variants": [{"title": "Frit / 4oz / 38 Grade", "price": "12.00"}, {"title": "Frit / 4oz Jar / 70 Grade", "price": "12.50"}, {"title": "Frit / 1lb / 70 Grade", "price": "48.00"}]}])
assert [(e["size"], e["prices"], e["jars"]) for e in got.values()] == [(2, {}, {"maker": 12.0}), (3, {"maker": 48.0}, {"maker": 12.5})], got
# Price rises are used, a doubling or a big drop isn't, and what changed is remembered
assert [pg.old.too_far(29, n) for n in (41.25, 57, 59, 20, 17)] == [False, False, True, False, True]
ch = pg.remember([], [{"id": "a", "abr": 10, "lws": 50}, {"id": "b", "maker4": 12}], [{"id": "a", "abr": 14, "lws": 50.2}, {"id": "b", "maker4": 11, "abr": 5}], "2027-01-01")
assert sorted(ch) == [["2027-01-01", "a", "abr", 10, 14], ["2027-01-01", "b", "maker4", 12, 11]], ch
ch = pg.remember(ch, [{"id": "a", "abr": 14}], [{"id": "a", "abr": 15}], "2027-01-01")
assert ["2027-01-01", "a", "abr", 10, 15] in ch and len(ch) == 2
assert pg.remember(ch, [{"id": "b", "maker4": 11}], [{"id": "b", "maker4": 13}], "2028-01-01") == [["2028-01-01", "b", "maker4", 11, 13]]
real = (pg.enough, pg.lws_category, pg.lws_clear, pg.old.fetch, pg.old.fetch_molten)
pg.lws_category = lambda c: [bare] if c == "northstar" else []
pg.lws_clear = lambda quick=False: {}
pg.old.fetch = lambda url, c: [{"title": None, "variants": 5}] if url == pg.ASH else raw()["abr"] if url == pg.ABR and not c else []
pg.old.fetch_molten = lambda url: []
said = []
assert pg.from_stores(said, quick=True)["lws"] == {c: [] for c in ("northstar", "trautman", "glass-alchemy", "chinese-color")} and any("site has changed" in s for s in said), said
pg.enough = lambda name, out: None
said = []
got = pg.from_stores(said, quick=True)
assert got["asheville"] == [] and len(got["abr"]) == 3 and len(said) == 1 and "asheville" in said[0], (said, got["asheville"])
found = pg.gather(got)
assert [e["prices"] for k, e in found.items() if k[0] == "rod"] == [{"lws": 82}], found
pg.enough, pg.lws_category, pg.lws_clear, pg.old.fetch, pg.old.fetch_molten = real
print("Stock checker: all good")
