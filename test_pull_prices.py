"""Quick checks with made-up store data. Run: python3 test_pull_prices.py"""
import copy, json
from pathlib import Path
import pull_prices as p

data = json.loads((Path(__file__).parent / "prices.json").read_text())
V = lambda *a: [{"title": t, "price": x} for t, x in a]
P = lambda t, *v, vendor="": {"title": t, "vendor": vendor, "variants": V(*v)}

abr = p.read_store("abr", [
    P("Northstar Amber Purple Rod", ("1/4 LB", "30.00"), ("LB", "101.00")),
    P("Northstar Aurora Rod", ("1/4 LB", "26.90"), ("LB", "0.00")),
    P("Northstar Amber Purple Tubing", ("LB", "100.00")),
    P("Northstar Forest Green (Seconds)", ("LB", "41.00")),
    P("Simax - Clear Rod - 22mm", ("PC", "18.86")),
    P("Momka Infinity 2 Rod", ("1/4 LB", "24.15"), ("LB", "80.50")),
    P("Lunar Glass Yitai Green Opal", ("1/4 LB", "17.70"), ("1 LB", "59.00")),
], data["items"])
assert abr["ap"] == 101 and abr["aur"] == 26.90 * 4
assert abr["moInfinity2"] == 80.5 and abr["lgYitaiGreenOpal"] == 59 and len(abr) == 4, abr

avl = p.read_store("asheville", [
    P("NS-013 Amber/Purple Rods-First", ("First", "6.25"), ("Odd", "4.68")),
    P("NS-026 Double AmberPurple Rod", ("Default Title", "7.81")),
    P("NS-084 Goldenrod rod", ("Default Title", "4.75")),
    P("NS-104 Unobtainium", ("Default Title", "4.75")),
    P("NS-037 Rootbeer Rod", ("Default Title", "5.93")),
    P("NS-160 Canyon Rose", ("Default Title", "0.00")),
    P("NS-095 Oregon Gray Rods", ("Default Title", "4.54")),
    P("Lunar Glass Billow Blue EXP59", ("Default Title", "3.69")),
    P("Exp. #195 Big Bird- Dense Cad. Yellow", ("Default Title", "5.12")),
    P("NS-098 Loch Ness Odds", ("Default Title", "3.66")),
], data["items"])
assert avl["ap"] == 100 and avl["nsGoldenrod"] == 76 and avl["nsUnobtanium"] == 76 and "nsCanyonRose" not in avl, avl
assert avl["nsBigBird"] == 5.12 * 16 and avl["nsDoubleAmberPurple"] == 7.81 * 16 and "nsLochNess" not in avl, avl
assert avl["nsRootBeer"] == 5.93 * 16 and avl["nsOregonGrey"] == 4.54 * 16 and avl["lgBillowBlue"] == 3.69 * 16, avl

ga = p.read_store("maker", [
    P("Triple Passion, 786", ("First Quality Rod / 1lb / Rod", "65.00"), ("First Quality Rod / 3 Rods / 4oz jar / Rod", "18.25"),
      ("GA-OK Rod / 1lb / Rod", "48.75"), ("Frit / 1lb / 25 Grade", "70.00")),
    P("Banana, 303", ("First Quality Rod / 3 Rods", "19.25")),
], data["items"])
assert ga["gaTriplePassion"] == 65 and round(ga["gaBanana"], 2) == 66.76, ga

d = copy.deepcopy(data)
for i in d["items"]:            # fixed prices, so real price changes never affect this check
    if i["id"] in ("ap", "aur"):
        i["abr"] = {"ap": 100, "aur": 89.65}[i["id"]]
changed, odd = p.apply(d, "abr", {"ap": 104, "aur": 9.0})
item = {i["id"]: i for i in d["items"]}
assert [c[0] for c in changed] == ["Amber Purple"] and item["ap"]["abr"] == 104 and item["aur"]["abr"] == 89.65 and odd
d = copy.deepcopy(data)
d["items"] = [i for i in d["items"] if i["id"] in ("ap", "moInfinity2")]
got = p.add_new(d, "abr", [P("Momka Rod - Cherry Brandy", ("LB", "80.50")), P("Momka Infinity 2 Rod", ("LB", "80.50")),
                           P("Northstar Rod - Mauvelous - Firsts", ("LB", "76.00")), P("Northstar Fat Rod - Pomegranate - Firsts", ("LB", "76.00"))])
assert got == ["Cherry Brandy", "Mauvelous"] and d["items"][-1]["id"] == "nsMauvelous", got
assert p.nice("Dragon Tears, 5981", "ga") == "Dragon Tears" and p.nice("Lunar Glass Royal Blue", "lg") == "Royal Blue"

# Clear Simax, sorted out by shape. Cases are divided, impossible case counts are refused, and a second store can't be wildly off
def C(t, v, price, n=None, grams=0):
    return {"title": t, "vendor": "", "body_html": f"<p>Pieces per Case - {n}</p>" if n else "", "variants": [{"title": v, "price": price, "grams": grams}]}
sizes, left = p.read_clear("abr", [
    P("Simax 32mm x 4.0mm Clear Tubing", ("1 Piece", "21.50"), ("Case", "269.70")), P("Simax - Clear Tubing - 32mm x 2mm", ("CS 25", "233.79"), ("PC", "12.16")),
    P("Simax - Clear Rod - 22mm", ("PC", "20.20")), P("Simax - Clear Flat Rod - 38mm X 9.8mm", ("PC", "30.00")), P("Simax - Clear Half Round Rod - 13mm", ("PC", "3.34")),
    P("Simax - Clear Daisy Tubing - 22mm x 11.5mm", ("PC", "12.57")), C("Simax - Clear Capillary Tubing - 10mm x 2mm", "CS", "283.22", 64, 18144),
    C("Simax - Clear Oval Tubing - 18mm x 8mm", "CS", "315.78", 4, 16166), C("Simax - Clear Capillary Tubing - 6mm x 1.5mm", "CS", "250.58"),
    P("Blow More Glass Stringers 2mm - Simax Clear", ("EA", "54.95")), P("Simax Clear Cullet", ("EA", "20"))])
assert sizes == {("tube", "", 32, 4): 21.5, ("tube", "", 32, 2): 12.16, ("clear", "", 22, None): 20.2, ("clear", "flat", 38, 9.8): 30, ("clear", "half", 13, None): 3.34,
                 ("tube", "daisy", 22, 11.5): 12.57, ("tube", "capillary", 10, 2): 4.43}, sizes
assert len(left) == 2, left
sizes, _ = p.read_clear("asheville", [
    P("Simax Glass Tube 38mm", ("2.8 / 1 Piece", "15.35"), ("2.8 / Case (16 Pieces)", "245.62"), ("4.0 - corning / 1 Piece", "21.18")), P("Simax Glass Tube 6mm", ("1..0 / 1 Piece", "0.71")),
    P("Simax Clear Rods", ("3mm / Single Rod", "0.31"), ("3mm / Case", "216.42")), P("Simax Triangle Profile Rod", ("9x9x9 / Single rod", "1.86"), ("16x6.5 / Single rod", "3.32")),
    P("Simax Scallop Tube", ("11x1 / 1 Piece", "3.09"))])
assert sizes == {("tube", "", 38, 2.8): 15.35, ("tube", "", 6, 1): .71, ("clear", "", 3, None): .31, ("clear", "triangle", 9, None): 1.86, ("tube", "scallop", 11, 1): 3.09}, sizes
for k in sizes:                 # a new size always reads back as itself
    assert p.clear_key(p.clear_item(k)) == k, k
near = [{"id": "a", "name": "Simax 8 \u00d7 2", "brand": "simax", "type": "tube", "abr": 2.04}, {"id": "b", "name": "Simax 8 \u00d7 1.5", "brand": "simax", "type": "tube", "abr": 1.8}]
ok, left = p.read_clear_store("asheville", [P("Simax Glass Tube 8mm", ("1.5 / 1 Piece", "1.38"), ("2.0 / 1 Piece", "0.84"))], near)
assert ok == {"b": 1.38} and len(left) == 1

# Stores with their own color
M = lambda n, top, *a: {"name": n, "attributes": [{"name": x} for x in a], "prices": {"currency_minor_unit": 2, "price_range": top and {"min_amount": "100", "max_amount": top}}}
ma = [M("Gold Ruby", "18000", "Quality", "Weight"), M("Gold Ruby SCRAPS", "8000", "Quality", "Weight"), M("Moonstone Odd Lot", "10000", "Quality", "Weight"), M("Sticker Pack", None), M("Black Tee", "2000", "Size")]
assert p.own_colors("molten", ma) == {"Gold Ruby": 180}
eb = p.own_colors("eastboro", [P("Phoenix Rod", ("B / 1lb", "80"), ("B+ / 1lb", "90")), P("Exp. Green Opal Rod", ("B / 1lb", "70")), P("Exp. Green Opal Rod", ("1st / 1lb", "90"), ("2nds / 1lb", "60")),
                               P("Glopal Rod", ("Odds / 1lb", "70")), P("1lb Mystery Pack (Shorts)", ("Short / 1lb", "60"))])
assert eb == {"Phoenix": 90, "Exp. Green Opal": 90}, eb
d = {"items": [{"id": "gaPhoenix", "name": "Phoenix", "brand": "ga", "type": "color", "maker": 50}]}
assert p.add_own(d, "molten", ma) == ["Gold Ruby"] and d["items"][1]["maker"] == 180 and p.add_own(d, "molten", ma) == []
assert p.read_own("eastboro", [P("Phoenix Rod", ("1st / 1lb", "100"))], d["items"]) == {}          # another brand's color with the same name
assert p.apply(d, "molten", {"maGoldRuby": 170})[0] == [("Gold Ruby", 180, 170)] and d["items"][0]["maker"] == 50
print("All checks passed")
