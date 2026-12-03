# Risk Map visualizations

Self-contained HTML explorers built from `risk-map/yaml/`. Each page embeds its data and needs no server:
open the `.html` file in a browser.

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

Rebuild after changing the YAML:

```sh
python3 risk-map/visualizations/build_risk_control_explorer.py
```

The page is built from `risk_control_explorer.template.html`; edit the template, not the generated page.
