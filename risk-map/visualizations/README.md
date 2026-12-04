# Risk Map visualizations

Self-contained HTML explorers built from `risk-map/yaml/`. Each page embeds its data and needs no server:
open the `.html` file in a browser.

Rebuild after changing the YAML:

```sh
python3 risk-map/visualizations/build_risk_control_explorer.py
python3 risk-map/visualizations/build_srf_rm_explorer.py
```

Each page is built from its `*.template.html`; edit the template, not the generated page.
`riskmap_common.py` holds what both builds share: reading the YAML, rendering its prose subset, and
assembling risks, controls and components.

## Risk and Control Explorer

`risk-control-explorer.html` lays the Risk Map out in five columns:

**Personas impacted** → **Risks** → **Controls** → **Components**, and Controls → **Personas responsible**.

| Link | Source in the YAML |
|---|---|
| Persona impacted → Risk | `risks.yaml` `personas` |
| Risk → Control | `risks.yaml` `controls` and `controls.yaml` `risks` (union) |
| Control → Component | `controls.yaml` `components` |
| Control → Persona responsible | `controls.yaml` `personas` |

The YAML links components only to controls, so components sit to the right of controls. A risk's components
are shown only as derived ("reached through controls"). Controls with `risks: all` or `components: all | none`
are tagged rather than drawn.

## Shared Responsibility Explorer

`srf-rm-explorer.html` shows the Risk Map through the CoSAI
[AI Shared Responsibility Framework](https://github.com/cosai-oasis/ws3-ai-risk-governance/tree/main/shared-responsibility-framework)
(SRF) v1.0: **Risks** → **Controls** → **Components**, and Controls → the five **SRF layers**. Two selectors
sit on top:

- **Deployment mode** (AI-SaaS, AI-PaaS, Agent-PaaS, IaaS) colors each layer, and each control's layer strip,
  by the customer's share of that layer (SRF §3.2.1).
- **Regimes** (EU AI Act, NIST AI RMF, ISO/IEC 42001, HIPAA, SOC 2) keeps the controls the chosen regimes
  ask for, and what those controls reach.

| Link | Source |
|---|---|
| Risk → Control, Control → Component | as above |
| Control → SRF layer | the control's `personas`, through the SRF's persona → layer assignment (SRF §3.1), in `srf.yaml` |
| Layer → customer share per mode | SRF §3.2.1 matrix, in `srf.yaml` |
| Regime → Control | `controls.yaml` `mappings` for `eu-ai-act` and `nist-ai-rmf` (sourced), plus `regimes.yaml` (**draft**) |

`srf.yaml` is transcribed from the published SRF, with section references. `regimes.yaml` is an unreviewed,
best-effort draft mapping; the page marks its links as draft (dashed) and the Risk Map's own mappings as
sourced (solid).
