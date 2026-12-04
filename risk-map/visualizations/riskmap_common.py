"""Shared by the visualization builds: read risk-map/yaml/, render its prose subset, and
assemble the risk, control and component nodes every explorer starts from.

Node IDs are prefixed by type: R: risk, C: control, K: component (persona prefixes are
up to each explorer). Prose is rendered per risk-map/docs/yaml-authoring-subset.md.
"""

import html
import json
import re
import subprocess
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
YAML = ROOT / "risk-map/yaml"

# Where {{entity}} mentions in prose link to. Personas link to the explorer's left-hand side.
PREFIX = {"risk": "R:", "control": "C:", "component": "K:", "persona": "I:"}
TITLES = {}


def load(path):
    path = Path(path)
    with open(path if path.is_absolute() else YAML / path, encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------- prose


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


# ---------------------------------------------------------------- Risk Map

RISK_ORDER = [
    "risksSupplyChainAndDevelopment",
    "risksRuntimeInputSecurity",
    "risksRuntimeDataSecurity",
    "risksRuntimeOutputSecurity",
    "risksDeploymentAndInfrastructure",
]


class Graph:
    """Nodes, column groups and typed edge lists, plus the raw Risk Map it was built from."""

    def __init__(self, types, edge_kinds):
        self.nodes = {}
        self.groups = {t: [] for t in types}
        self.edges = {k: [] for k in edge_kinds}
        self.rm = {}

    def group(self, t, gid, title, items, open_=False):
        self.groups[t].append({"id": gid, "title": title, "items": items, "open": open_})

    def finish(self):
        """Dedupe and sort edges; fail on a link to an ID the data lacks."""
        for k, es in self.edges.items():
            self.edges[k] = [list(e) for e in sorted({tuple(e) for e in es})]
            for e in self.edges[k]:
                for n in e[:2]:
                    if n not in self.nodes:
                        raise SystemExit(f"{k} edge {e[:2]}: {n} is not in the data")
        for n in self.nodes.values():
            for x in n.get("to", []) + n.get("from", []):
                if x not in self.nodes:
                    raise SystemExit(f"{n['code']} edge names {x}, not in components.yaml")
        return {"nodes": self.nodes, "groups": self.groups, "edges": self.edges, "meta": commit()}


def load_riskmap():
    rm = {
        "risks": load("risks.yaml")["risks"],
        "controls_doc": load("controls.yaml"),
        "comps_doc": load("components.yaml"),
        "personas": load("personas.yaml")["personas"],
        "frameworks": {f["id"]: f for f in load("frameworks.yaml")["frameworks"]},
        "vocab": {
            "life": {x["id"]: x["title"] for x in load("lifecycle-stage.yaml")["lifecycleStages"]},
            "impact": {x["id"]: x["title"] for x in load("impact-type.yaml")["impactTypes"]},
            "actor": {x["id"]: x["title"] for x in load("actor-access.yaml")["actorAccessLevels"]},
        },
    }
    rm["controls"] = rm["controls_doc"]["controls"]
    rm["comps"] = rm["comps_doc"]["components"]
    for d in (rm["risks"], rm["controls"], rm["comps"], rm["personas"]):
        for x in d:
            TITLES[x["id"]] = x["title"]
    return rm


def mappings(rm, m):
    out = []
    for fid, ids in (m or {}).items():
        f = rm["frameworks"].get(fid, {})
        pattern = f.get("techniqueUriPattern")
        vals = []
        for v in ids:
            bare = v.split("@")[0]
            vals.append({"t": bare, "u": pattern.replace("{id}", bare) if pattern else ""})
        out.append({"fw": f.get("name", fid), "v": vals})
    return out


def common(rm, x):
    refs = {e["id"]: e for e in x.get("externalReferences") or []}
    v = rm["vocab"]
    return refs, {
        "n": x["title"],
        "code": x["id"],
        "life": [v["life"].get(i, i) for i in x.get("lifecycleStage") or []],
        "impact": [v["impact"].get(i, i) for i in x.get("impactType") or []],
        "actor": [v["actor"].get(i, i) for i in x.get("actorAccess") or []],
        "map": mappings(rm, x.get("mappings")),
        "xrefs": [{"t": e["title"], "u": e.get("url", ""), "k": e.get("type", "")} for e in refs.values()],
    }


def add_core(g):
    """Risks (R), controls (C), components (K) and the RC and CK edges."""
    rm = g.rm = load_riskmap()
    risks, controls, comps = rm["risks"], rm["controls"], rm["comps"]

    def order(c):
        return (RISK_ORDER.index(c) if c in RISK_ORDER else 99, c)

    rcats = sorted({r["category"] for r in risks}, key=order)
    for cat in rcats:
        ids = [r["id"] for r in risks if r["category"] == cat]
        g.group("R", "gR" + cat, humanize(cat, "risks"), ["R:" + i for i in ids])
    for r in risks:
        refs, c = common(rm, r)
        g.nodes["R:" + r["id"]] = {
            **c,
            "t": "R",
            "g": "gR" + r["category"],
            "cat": humanize(r["category"], "risks"),
            "tip": plain(r.get("shortDescription")),
            "short": text(r.get("shortDescription"), refs),
            "long": text(r.get("longDescription"), refs),
            "ex": text(r.get("examples"), refs),
            "personas": r.get("personas") or [],
        }
        for cid in r.get("controls") or []:
            g.edges["RC"].append(["R:" + r["id"], "C:" + cid])

    sub_title = {}
    for cat in rm["comps_doc"]["categories"]:
        for sub in cat.get("subcategory") or []:
            sub_title[(cat["id"], sub["id"])] = (cat["title"], sub["title"])
    for (cat, sub), (ctitle, stitle) in sub_title.items():
        ids = [k["id"] for k in comps if k["category"] == cat and k.get("subcategory") == sub]
        if ids:
            title = f"{ctitle.replace(' components', '')} · {stitle}"
            g.group("K", f"gK{cat}.{sub}", title, ["K:" + i for i in ids])
    for k in comps:
        if (k["category"], k.get("subcategory")) not in sub_title:
            raise SystemExit(f"{k['id']}: category {k['category']}/{k.get('subcategory')} not in components.yaml")
        refs = {e["id"]: e for e in k.get("externalReferences") or []}
        edges = k.get("edges") or {}
        g.nodes["K:" + k["id"]] = {
            "t": "K",
            "g": f"gK{k['category']}.{k['subcategory']}",
            "n": k["title"],
            "code": k["id"],
            "cat": " · ".join(sub_title[(k["category"], k["subcategory"])]),
            "tip": plain(k.get("description")),
            "desc": text(k.get("description"), refs),
            "to": ["K:" + i for i in edges.get("to") or []],
            "from": ["K:" + i for i in edges.get("from") or []],
        }

    for cat in rm["controls_doc"]["categories"]:
        ids = [c["id"] for c in controls if c["category"] == cat["id"]]
        if ids:
            g.group("C", "gC" + cat["id"], cat["title"].replace(" Controls", ""), ["C:" + i for i in ids])
    for c in controls:
        _, base = common(rm, c)
        rs, ks = c.get("risks"), c.get("components")
        g.nodes["C:" + c["id"]] = {
            **base,
            "t": "C",
            "g": "gC" + c["category"],
            "tip": plain(c.get("description")),
            "desc": text(c.get("description")),
            "ur": rs == "all",
            "uk": ks if isinstance(ks, str) else "",
            "personas": c.get("personas") or [],
        }
        if isinstance(rs, list):
            for r in rs:
                g.edges["RC"].append(["R:" + r, "C:" + c["id"]])
        if isinstance(ks, list):
            for k in ks:
                g.edges["CK"].append(["C:" + c["id"], "K:" + k])
    return rm


def commit():
    try:
        rev = subprocess.run(
            ["git", "-C", str(ROOT), "log", "-1", "--format=%h %cs"], capture_output=True, text=True, check=True
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        rev = []
    return {"commit": rev[0] if rev else "", "date": rev[1] if len(rev) > 1 else ""}


def write_page(template, data, out):
    page = Path(template).read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    Path(out).write_text(page.replace("/*DATA*/null", blob), encoding="utf-8")
    count = {}
    for v in data["nodes"].values():
        count[v["t"]] = count.get(v["t"], 0) + 1
    print(f"wrote {out}: {count}, edges { {k: len(v) for k, v in data['edges'].items()} }")
