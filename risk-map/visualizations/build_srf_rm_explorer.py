#!/usr/bin/env python3
"""Build srf-rm-explorer.html: the CoSAI Risk Map seen through the AI Shared Responsibility
Framework (SRF). Risks -> Controls -> Components, and Controls -> the five SRF layers, with
two selectors on top: the deployment mode (who owns each layer) and regulatory regimes
(which controls each regime asks for).

Reads risk-map/yaml/ at whatever commit is checked out, plus two files next to this script:
srf.yaml (transcribed from SRF v1.0) and regimes.yaml (a draft regime -> control mapping).
Control -> layer links come from each control's `personas` and the SRF's persona -> layer
assignment (SRF 3.1).

    python3 risk-map/visualizations/build_srf_rm_explorer.py [-o PATH]
"""

import argparse
import re

import riskmap_common
from riskmap_common import HERE, Graph, add_core, load, write_page

OUT = HERE / "srf-rm-explorer.html"
TEMPLATE = HERE / "srf_rm_explorer.template.html"


def clause_key(s):
    """Same clause however it is written: 'Article 14' / 'Art. 14', 'MEASURE-2.7' / 'MEASURE 2.7'."""
    s = re.sub(r"^Article\s+", "Art. ", s.strip())
    return re.sub(r"^(GOVERN|MAP|MEASURE|MANAGE)-", r"\1 ", s)


def regimes(rm):
    doc = load(HERE / "regimes.yaml")
    known = {c["id"] for c in rm["controls"]}
    out = []
    for r in doc["regimes"]:
        obl = {}
        for o in r.get("obligations") or []:
            key = clause_key(o["clause"])
            e = obl.setdefault(key, {"clause": key, "title": o.get("title", ""), "links": {}})
            for c in o["controls"]:
                if c not in known:
                    raise SystemExit(f"regimes.yaml {r['id']} {o['clause']}: {c} is not a Risk Map control")
                e["links"].setdefault("C:" + c, "draft")
        # Links the Risk Map records itself win over the draft.
        for c in rm["controls"]:
            for v in (c.get("mappings") or {}).get(r["id"], []):
                key = clause_key(v.split("@")[0])
                e = obl.setdefault(key, {"clause": key, "title": "", "links": {}})
                e["links"]["C:" + c["id"]] = "rm"
        out.append(
            {
                "id": r["id"],
                "name": r["name"],
                "short": r.get("short", r["name"]),
                "title": r["title"],
                "kind": r.get("kind", ""),
                "url": r.get("url", ""),
                "note": r.get("note", ""),
                "obl": [{**o, "links": [[c, s] for c, s in o["links"].items()]} for o in obl.values()],
            }
        )
    return out


def build():
    riskmap_common.PREFIX.pop("persona", None)  # no persona nodes here; mentions stay plain text
    g = Graph("RCKL", ("RC", "CK", "CL"))
    rm = add_core(g)
    srf = load(HERE / "srf.yaml")

    layers = srf["layers"]
    pl = srf["persona_layers"]
    personas = {p["id"]: p["title"] for p in rm["personas"]}
    for p in pl:
        if p not in personas:
            raise SystemExit(f"srf.yaml persona_layers: {p} is not a Risk Map persona")
    g.group("L", "gL", "SRF layers", ["L:" + x["id"] for x in layers], open_=True)
    for x in layers:
        g.nodes["L:" + x["id"]] = {
            "t": "L",
            "g": "gL",
            "n": x["title"],
            "code": x["id"],
            "sec": x["section"],
            "tip": x["scope"],
            "scope": x["scope"],
            "personas": [p for p, ls in pl.items() if x["id"] in ls],
        }

    for nid, n in g.nodes.items():
        ps = n.pop("personas") if n["t"] in "RC" else []
        if n["t"] != "C":
            continue
        n["personas"] = ps
        via = {}
        for p in ps:
            for lay in pl.get(p, []):
                via.setdefault(lay, []).append(p)
        g.edges["CL"] += [[nid, "L:" + lay, tuple(v)] for lay, v in via.items()]

    data = g.finish()
    data["regimes"] = regimes(rm)
    data["srf"] = {
        "source": srf["source"],
        "modes": srf["modes"],
        "shares": srf["shares"],
        "layers": [x["id"] for x in layers],
        "persona": {p: personas[p] for p in pl},
    }
    return data


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("-o", "--output", default=str(OUT))
    args = ap.parse_args()
    write_page(TEMPLATE, build(), args.output)


if __name__ == "__main__":
    main()
