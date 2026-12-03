#!/usr/bin/env python3
"""Build risk-control-explorer.html: one self-contained page for exploring
Personas impacted -> Risks -> Controls -> Components, and Controls -> Personas responsible.

Reads risk-map/yaml/ at whatever commit is checked out and writes the page next to
this script from risk_control_explorer.template.html. The page depends only on the
YAML, so it carries no build date; the footer names the commit it was built from.

    python3 risk-map/visualizations/build_risk_control_explorer.py [-o PATH]
"""

import argparse
import html
import json
import re
import subprocess
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
YAML = ROOT / "risk-map/yaml"
OUT = HERE / "risk-control-explorer.html"
TEMPLATE = HERE / "risk_control_explorer.template.html"

# Node ID prefixes. Personas appear twice: once as impacted (left), once as responsible (right).
PREFIX = {"risk": "R:", "control": "C:", "component": "K:", "persona": "I:"}


def load(name):
    with open(YAML / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------- prose

TITLES = {}


def node_id(entity):
    for word, pre in PREFIX.items():
        if entity.startswith(word):
            return pre + entity
    return None


def prose(s, refs):
    """One prose string: **bold**, *italic* / _italic_, {{entity}} and {{ref:id}} sentinels."""
    s = html.escape(str(s).strip(), quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"(?<![\w])_(?![\s_])(.+?)(?<![\s_])_(?![\w])", r"<i>\1</i>", s)

    def token(m):
        key = m[1]
        if key.startswith("ref:"):
            r = refs.get(key[4:])
            if r and r.get("url"):
                url, title = html.escape(r["url"]), html.escape(r["title"])
                return f'<a href="{url}" target="_blank" rel="noopener">{title}</a>'
            return html.escape(r["title"] if r else key[4:])
        title = html.escape(TITLES.get(key, key))
        nid = node_id(key)
        return f'<a class="xref" data-id="{nid}">{title}</a>' if nid and key in TITLES else title

    return re.sub(r"\{\{([^}]+)\}\}", token, s)


def text(paras, refs=None):
    """Prose field: list of paragraphs, a paragraph may itself be a list (bullets)."""
    refs = refs or {}
    if isinstance(paras, str):
        paras = [paras]
    out = []
    for p in paras or []:
        if isinstance(p, list):
            out.append("<ul>" + "".join(f"<li>{prose(i, refs)}</li>" for i in p) + "</ul>")
        else:
            out.append(f"<p>{prose(p, refs)}</p>")
    return "".join(out)


def plain(paras):
    """First paragraph as plain text, for tooltips."""
    first = next((p for p in paras or [] if isinstance(p, str)), "")
    s = re.sub(r"\{\{(?:ref:)?([^}]+)\}\}", lambda m: TITLES.get(m[1], m[1]), first)
    return re.sub(r"[*_]{1,2}(\S.*?\S|\S)[*_]{1,2}", r"\1", s).strip()[:300]


def humanize(cat, prefix):
    words = re.sub(r"(?<!^)(?=[A-Z])", " ", cat[len(prefix) :]).split()
    return " ".join([words[0]] + [w.lower() for w in words[1:]])


# ---------------------------------------------------------------- build


def build():
    risks = load("risks.yaml")["risks"]
    controls_doc = load("controls.yaml")
    controls = controls_doc["controls"]
    comps_doc = load("components.yaml")
    comps = comps_doc["components"]
    personas = load("personas.yaml")["personas"]
    frameworks = {f["id"]: f for f in load("frameworks.yaml")["frameworks"]}
    vocab = {
        "life": {x["id"]: x["title"] for x in load("lifecycle-stage.yaml")["lifecycleStages"]},
        "impact": {x["id"]: x["title"] for x in load("impact-type.yaml")["impactTypes"]},
        "actor": {x["id"]: x["title"] for x in load("actor-access.yaml")["actorAccessLevels"]},
    }
    for d in (risks, controls, comps, personas):
        for x in d:
            TITLES[x["id"]] = x["title"]

    nodes, groups = {}, {t: [] for t in "IRCKO"}
    edges = {"IR": [], "RC": [], "CK": [], "CO": []}

    def group(t, gid, title, items, open_=False):
        groups[t].append({"id": gid, "title": title, "items": items, "open": open_})

    def mappings(m):
        out = []
        for fid, ids in (m or {}).items():
            f = frameworks.get(fid, {})
            pattern = f.get("techniqueUriPattern")
            vals = []
            for v in ids:
                bare = v.split("@")[0]
                vals.append({"t": bare, "u": pattern.replace("{id}", bare) if pattern else ""})
            out.append({"fw": f.get("name", fid), "v": vals})
        return out

    def common(x):
        refs = {e["id"]: e for e in x.get("externalReferences") or []}
        return refs, {
            "n": x["title"],
            "code": x["id"],
            "life": [vocab["life"].get(i, i) for i in x.get("lifecycleStage") or []],
            "impact": [vocab["impact"].get(i, i) for i in x.get("impactType") or []],
            "actor": [vocab["actor"].get(i, i) for i in x.get("actorAccess") or []],
            "map": mappings(x.get("mappings")),
            "xrefs": [{"t": e["title"], "u": e.get("url", ""), "k": e.get("type", "")} for e in refs.values()],
        }

    # Personas: current ones, plus any deprecated one the data still uses.
    used = {p for x in risks + controls for p in x.get("personas") or []}
    plist = [p for p in personas if not p.get("deprecated") or p["id"] in used]
    for side in "IO":
        group(side, "g" + side, "Personas", [side + ":" + p["id"] for p in plist], open_=True)
    for p in plist:
        base = {
            "n": p["title"],
            "code": p["id"],
            "tip": plain(p.get("description")),
            "desc": text(p.get("description")),
            "resp": [prose(r, {}) for r in p.get("responsibilities") or []],
            "ask": [prose(q, {}) for q in p.get("identificationQuestions") or []],
            "map": mappings(p.get("mappings")),
            "dep": bool(p.get("deprecated")),
        }
        for side in "IO":
            nodes[side + ":" + p["id"]] = {**base, "t": side, "g": "g" + side}

    # Risks, by category in lifecycle order.
    rorder = [
        "risksSupplyChainAndDevelopment",
        "risksRuntimeInputSecurity",
        "risksRuntimeDataSecurity",
        "risksRuntimeOutputSecurity",
        "risksDeploymentAndInfrastructure",
    ]
    rcats = sorted({r["category"] for r in risks}, key=lambda c: (rorder.index(c) if c in rorder else 99, c))
    for cat in rcats:
        ids = [r["id"] for r in risks if r["category"] == cat]
        group("R", "gR" + cat, humanize(cat, "risks"), ["R:" + i for i in ids])
    for r in risks:
        refs, c = common(r)
        nodes["R:" + r["id"]] = {
            **c,
            "t": "R",
            "g": "gR" + r["category"],
            "cat": humanize(r["category"], "risks"),
            "tip": plain(r.get("shortDescription")),
            "short": text(r.get("shortDescription"), refs),
            "long": text(r.get("longDescription"), refs),
            "ex": text(r.get("examples"), refs),
        }
        for p in r.get("personas") or []:
            edges["IR"].append(["I:" + p, "R:" + r["id"]])
        for cid in r.get("controls") or []:
            edges["RC"].append(["R:" + r["id"], "C:" + cid])

    # Components, by category and subcategory.
    sub_title = {}
    for cat in comps_doc["categories"]:
        for sub in cat.get("subcategory") or []:
            sub_title[(cat["id"], sub["id"])] = (cat["title"], sub["title"])
    for (cat, sub), (ctitle, stitle) in sub_title.items():
        ids = [k["id"] for k in comps if k["category"] == cat and k.get("subcategory") == sub]
        if ids:
            title = f"{ctitle.replace(' components', '')} · {stitle}"
            group("K", f"gK{cat}.{sub}", title, ["K:" + i for i in ids])
    for k in comps:
        if (k["category"], k.get("subcategory")) not in sub_title:
            raise SystemExit(f"{k['id']}: category {k['category']}/{k.get('subcategory')} not in components.yaml")
        refs = {e["id"]: e for e in k.get("externalReferences") or []}
        nodes["K:" + k["id"]] = {
            "t": "K",
            "g": f"gK{k['category']}.{k['subcategory']}",
            "n": k["title"],
            "code": k["id"],
            "cat": " · ".join(sub_title[(k["category"], k["subcategory"])]),
            "tip": plain(k.get("description")),
            "desc": text(k.get("description"), refs),
            "to": ["K:" + i for i in (k.get("edges") or {}).get("to") or []],
            "from": ["K:" + i for i in (k.get("edges") or {}).get("from") or []],
        }

    # Controls, by category.
    for cat in controls_doc["categories"]:
        ids = [c["id"] for c in controls if c["category"] == cat["id"]]
        if ids:
            group("C", "gC" + cat["id"], cat["title"].replace(" Controls", ""), ["C:" + i for i in ids])
    for c in controls:
        _, base = common(c)
        rs, ks = c.get("risks"), c.get("components")
        nodes["C:" + c["id"]] = {
            **base,
            "t": "C",
            "g": "gC" + c["category"],
            "tip": plain(c.get("description")),
            "desc": text(c.get("description")),
            "ur": rs == "all",
            "uk": ks if isinstance(ks, str) else "",
        }
        if isinstance(rs, list):
            for r in rs:
                edges["RC"].append(["R:" + r, "C:" + c["id"]])
        if isinstance(ks, list):
            for k in ks:
                edges["CK"].append(["C:" + c["id"], "K:" + k])
        for p in c.get("personas") or []:
            edges["CO"].append(["C:" + c["id"], "O:" + p])

    for k, es in edges.items():
        edges[k] = [list(e) for e in sorted({tuple(e) for e in es})]
        for e in edges[k]:
            for n in e:
                if n not in nodes:
                    raise SystemExit(f"{k} edge {e}: {n} is not in the Risk Map")
    for n in nodes.values():
        for x in n.get("to", []) + n.get("from", []):
            if x not in nodes:
                raise SystemExit(f"{n['code']} edge names {x}, not in components.yaml")

    try:
        rev = subprocess.run(
            ["git", "-C", str(ROOT), "log", "-1", "--format=%h %cs"], capture_output=True, text=True, check=True
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        rev = []
    meta = {"commit": rev[0] if rev else "", "date": rev[1] if len(rev) > 1 else ""}
    return {"nodes": nodes, "groups": groups, "edges": edges, "meta": meta}


def render():
    data = build()
    page = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return page.replace("/*DATA*/null", blob), data


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("-o", "--output", default=str(OUT))
    args = ap.parse_args()
    page, data = render()
    Path(args.output).write_text(page, encoding="utf-8")
    count = {t: sum(1 for v in data["nodes"].values() if v["t"] == t) for t in "IRCKO"}
    print(f"wrote {args.output}: {count}, edges { {k: len(v) for k, v in data['edges'].items()} }")


if __name__ == "__main__":
    main()
