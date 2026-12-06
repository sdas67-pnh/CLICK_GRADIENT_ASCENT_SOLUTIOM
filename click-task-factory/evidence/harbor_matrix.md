# Harbor validation matrix

Harbor 0.25.0, Docker, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Command per run:
`harbor run -p tasks/<id> -a <nop|oracle> -k 1 -o harbor_out --no-delete -y`.

Reward: any pass_to_pass test fails -> 0.0; else share of fail_to_pass tests passing.

| Task | Agent | Reward | fail_to_pass passed | pass_to_pass failed | Harbor job |
|---|---|---|---|---|---|
| `click-group-default-command` | nop | 0.0 | 0/15 | 0 | `harbor_out/2026-12-06__10-27-09` |
| `click-group-default-command` | oracle | 1.0 | 15/15 | 0 | `harbor_out/2026-12-06__10-27-56` |
| `click-group-default-command` | oracle | 1.0 | 15/15 | 0 | `harbor_out/2026-12-06__10-28-39` |
| `click-group-default-command` | oracle | 1.0 | 15/15 | 0 | `harbor_out/2026-12-06__10-29-21` |
| `click-option-disjoint-values` | nop | 0.0 | 0/12 | 0 | `harbor_out/2026-12-06__10-30-02` |
| `click-option-disjoint-values` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-30-47` |
| `click-option-disjoint-values` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-31-33` |
| `click-option-disjoint-values` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-32-18` |
| `click-intrange-floatrange-step` | nop | 0.0 | 0/12 | 0 | `harbor_out/2026-12-06__10-33-38` |
| `click-intrange-floatrange-step` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-34-22` |
| `click-intrange-floatrange-step` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-35-15` |
| `click-intrange-floatrange-step` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__10-35-59` |
| `click-argument-show-default` | nop | 0.0 | 0/12 | 0 | `harbor_out/2026-12-06__14-38-11` |
| `click-argument-show-default` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__14-39-13` |
| `click-argument-show-default` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__14-40-17` |
| `click-argument-show-default` | oracle | 1.0 | 12/12 | 0 | `harbor_out/2026-12-06__14-41-22` |
| `click-json-type` | nop | 0.0 | 0/10 | 0 | `harbor_out/2026-12-06__14-45-55` |
| `click-json-type` | oracle | 1.0 | 10/10 | 0 | `harbor_out/2026-12-06__14-46-46` |
| `click-json-type` | oracle | 1.0 | 10/10 | 0 | `harbor_out/2026-12-06__14-47-41` |
| `click-json-type` | oracle | 1.0 | 10/10 | 0 | `harbor_out/2026-12-06__14-48-32` |
