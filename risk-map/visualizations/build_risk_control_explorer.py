#!/usr/bin/env python3
"""Build risk-control-explorer.html: one self-contained page for exploring
Personas impacted -> Risks -> Controls -> Components, and Controls -> Personas responsible.

Reads risk-map/yaml/ at whatever commit is checked out and writes the page next to
this script from risk_control_explorer.template.html. The page depends only on the
YAML, so it carries no build date; the footer names the commit it was built from.

    python3 risk-map/visualizations/build_risk_control_explorer.py [-o PATH]
"""

import argparse

from riskmap_common import HERE, Graph, add_core, mappings, plain, prose, text, write_page

OUT = HERE / "risk-control-explorer.html"
TEMPLATE = HERE / "risk_control_explorer.template.html"


def build():
    g = Graph("IRCKO", ("IR", "RC", "CK", "CO"))
    rm = add_core(g)

    # Personas, on both sides: current ones, plus any deprecated one the data still uses.
    used = {p for x in rm["risks"] + rm["controls"] for p in x.get("personas") or []}
    plist = [p for p in rm["personas"] if not p.get("deprecated") or p["id"] in used]
    for side in "IO":
        g.group(side, "g" + side, "Personas", [side + ":" + p["id"] for p in plist], open_=True)
    for p in plist:
        base = {
            "n": p["title"],
            "code": p["id"],
            "tip": plain(p.get("description")),
            "desc": text(p.get("description")),
            "resp": [prose(r, {}) for r in p.get("responsibilities") or []],
            "ask": [prose(q, {}) for q in p.get("identificationQuestions") or []],
            "map": mappings(rm, p.get("mappings")),
            "dep": bool(p.get("deprecated")),
        }
        for side in "IO":
            g.nodes[side + ":" + p["id"]] = {**base, "t": side, "g": "g" + side}

    # Risks name the personas they impact; controls, the personas responsible for them.
    for nid, n in g.nodes.items():
        if n["t"] == "R":
            g.edges["IR"] += [["I:" + p, nid] for p in n.pop("personas")]
        elif n["t"] == "C":
            g.edges["CO"] += [[nid, "O:" + p] for p in n.pop("personas")]
    return g.finish()


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("-o", "--output", default=str(OUT))
    args = ap.parse_args()
    write_page(TEMPLATE, build(), args.output)


if __name__ == "__main__":
    main()
