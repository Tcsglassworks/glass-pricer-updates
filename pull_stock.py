"""Which stores are sold out of what. Reads the stores the same way as pull_glass.py, once with everything and once with only what they can sell today.
What is in the first and not in the second is sold out. Writes stock.json, which is small, so the panel can fetch it often.
A letter for each store that is out: a ABR, s Asheville, l Lampwork, m the maker. A capital is the 4 oz jar of a frit, a small one everything else.
1 to 4 are the odds at those four stores, and 5 to 8 the seconds."""
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pull_glass as glass
import pull_grades as grades
import pull_prices as old

HERE = Path(__file__).parent
LETTER = {"abr": "a", "asheville": "s", "lws": "l", "maker": "m"}


def in_stock(raw):
    """The same lists with everything sold out taken away."""
    shop = lambda rows: [dict(p, variants=[v for v in p.get("variants", []) if v.get("available") is not False]) for p in rows]
    can = lambda rows: [x for x in rows if x.get("in_stock") is not False]
    return dict(raw, abr=shop(raw["abr"]), abr_clear=shop(raw["abr_clear"]), asheville=shop(raw["asheville"]), ga=shop(raw["ga"]), eb=shop(raw["eb"]),
                ma=[p for p in raw["ma"] if p.get("is_in_stock") is not False], lws={c: can(v) for c, v in raw["lws"].items()},
                lws_clear={f: can(v[:-1]) + v[-1:] for f, v in raw["lws_clear"].items() if v})


def sold(items, raw):
    """{(id, store, is it the jar)} for all that these lists offer."""
    out = set()
    for store, rows in (("abr", raw["abr"]), ("asheville", raw["asheville"]), ("maker", raw["ga"])):
        mine = [i for i in items if not i.get("form") and i["brand"] in ("ns", "ga")]
        out |= {(k, store, False) for k in old.read_store(store, rows, mine)}
        if store != "maker":
            simax = [i for i in items if i["brand"] == "simax"]
            out |= {(k, store, False) for k in old.read_clear_store(store, raw["abr_clear"] if store == "abr" else rows, simax)[0]}
    for store, rows in (("molten", raw["ma"]), ("eastboro", raw["eb"])):
        out |= {(k, "maker", False) for k in old.read_own(store, rows, [i for i in items if not i.get("form")])}
    by = glass.index(items)[0]
    for ident, e in glass.gather(raw).items():
        if ident in by:
            out |= {(by[ident]["id"], s, False) for s in e["prices"]} | {(by[ident]["id"], s, True) for s in e["jars"]}
    return out


def check(items, raw, last=None):
    """({id: letters}, the prices for things a store doesn't list any more). A store that couldn't be read keeps what last said."""
    last = last or {}
    glass.WALLS.clear()
    every = sold(items, raw)
    today = sold(items, in_stock(raw))
    lower = {g: (grades.read(items, grades.only(in_stock(raw), g))[0], first) for g, first in (("o", 1), ("s", 5))}
    read = {"abr": raw["abr"] and raw["abr_clear"], "asheville": raw["asheville"], "lws": any(raw["lws"].values()) and raw["lws_clear"]}
    maker = {"ga": raw["ga"], "eb": raw["eb"], "ma": raw["ma"]}
    out, gone = {}, []
    for i in items:
        s = ""
        for n, (store, letter) in enumerate(LETTER.items()):
            if not (maker.get(i["brand"]) if store == "maker" else read[store]):
                s += "".join(c for c in last.get(i["id"], "") if c.lower() == letter or c in (str(1 + n), str(5 + n)))
                continue
            for jar in (False, True):
                if not i.get(store + ("4" if jar else "")):
                    continue
                k = (i["id"], store, jar)
                if k not in today:
                    s += letter.upper() if jar else letter
                    if k not in every:
                        gone.append(f"{i['name']} ({i['id']}), {store}")
            for g, (has, first) in lower.items():
                if i.get(f"{store}_{g}") and (i["id"], store) not in has:
                    s += str(first + n)
        if s:
            out[i["id"]] = s
    return out, gone


def main():
    items = json.loads((HERE / "glass.json").read_text())["items"]
    report = []
    raw = json.loads((Path(sys.argv[sys.argv.index("--saved") + 1]) / "raw.json").read_text()) if "--saved" in sys.argv else glass.from_stores(report, quick=True)
    path = HERE / "stock.json"
    out, gone = check(items, copy.deepcopy(raw), json.loads(path.read_text()).get("out") if path.exists() else {})
    known = "".join(LETTER[s] for s, k in (("abr", raw["abr"] and raw["abr_clear"]), ("asheville", raw["asheville"]), ("lws", any(raw["lws"].values()) and raw["lws_clear"])) if k)
    known += "m" * bool(raw["ga"] and raw["eb"] and raw["ma"])
    if not known:
        sys.exit("No store could be read, so the last list stays.\n" + "\n".join(report))
    d = {"checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "stores": known, "out": out}
    path.write_text(json.dumps(d, separators=(",", ":")) + "\n")
    print("\n".join(report))
    print(len(out), "things are sold out somewhere.", len(gone), "prices are for things a store doesn't list any more")
    return out, gone


if __name__ == "__main__":
    main()
