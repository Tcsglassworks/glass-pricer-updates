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
    P("Simax 32mm x 4.0mm Clear Tubing", ("1 Piece", "21.50"), ("Case", "269.70")),
    P("Simax 32mm x 2mm Clear Tubing", ("PC", "11.35")),
    P("Simax 22mm Clear Boro Rod", ("PC", "18.86")),
    P("Simax 22mm x 11.5mm Daisy Tubing", ("PC", "12.57")),
    P("Momka Infinity 2 Rod", ("1/4 LB", "24.15"), ("LB", "80.50")),
    P("Lunar Glass Yitai Green Opal", ("1/4 LB", "17.70"), ("1 LB", "59.00")),
], data["items"])
assert abr["ap"] == 101 and abr["aur"] == 26.90 * 4 and abr["t324"] == 21.5 and abr["t322"] == 11.35 and abr["r22"] == 18.86
assert abr["moInfinity2"] == 80.5 and abr["lgYitaiGreenOpal"] == 59 and len(abr) == 7, abr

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
print("All checks passed")
