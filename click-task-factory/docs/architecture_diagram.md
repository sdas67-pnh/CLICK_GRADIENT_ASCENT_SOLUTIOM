# Architecture diagrams (Mermaid)

These render on GitHub, in VS Code (Markdown Preview Mermaid Support) and at https://mermaid.live (paste the code
without the ```mermaid fences).

## 1. Full pipeline

```mermaid
flowchart TD
    %% ---------- inputs ----------
    CLICK[("pallets/click 8.5.1<br/>commit cf19179")]

    %% ---------- generation ----------
    subgraph GEN["LLM pipeline · python -m factory.run run"]
        direction TB
        AN["Analyzer<br/><i>ast, no LLM</i><br/>→ repo_map.json"]
        ID["Ideator<br/><i>LLM</i><br/>→ feature.json<br/>≥2 ideas × 5 categories"]
        CTX["Context pack<br/><i>ast + real --help output, no LLM</i><br/>→ context.md"]
        RD["Reader<br/><i>LLM</i><br/>→ facts.md"]
        SP["Spec writer<br/><i>LLM + lint + fact check</i><br/>→ instruction.md"]
        SOL["Solution agent<br/><i>LLM, sees spec + click code</i><br/>→ solution.patch<br/>≤2 repair rounds"]
        TST["Blind test agent<br/><i>LLM, sees spec + public API ONLY</i><br/>→ test_feature.py + fail_to_pass.json"]

        AN --> ID --> CTX --> RD --> SP
        SP --> SOL
        SP --> TST
    end

    CLICK --> AN
    CLICK --> CTX

    %% ---------- LLM gateway ----------
    subgraph GW["LLM gateway · factory/llm.py"]
        direction LR
        CACHE[("Disk cache<br/>sha256(model, system, prompt, temp)")]
        LEDGER[("Spend ledger<br/>budget cap $8")]
        PROV["Providers<br/>OpenAI (gpt-6-luna)<br/>Perplexity router (backup)"]
        CACHE --- LEDGER --- PROV
    end

    ID -.-> GW
    RD -.-> GW
    SP -.-> GW
    SOL -.-> GW
    TST -.-> GW

    %% ---------- local checks ----------
    subgraph LOCAL["Free local checks · scripts/ (click's pyproject settings)"]
        direction TB
        ORA["Oracle pre-check<br/>patch applied → all tests pass"]
        NOP["nop check<br/>unmodified click → all tests fail"]
        FLK["Flakiness<br/>3 + 3 runs, hash seeds 0/1/2"]
        MUT["Mutation score + patch coverage<br/>target ≥ 0.8, reject < 0.6"]
    end

    SOL --> LOCAL
    TST --> LOCAL

    %% ---------- selection ----------
    SEL["Selection · factory/diversity.py<br/>one per category:<br/>valid → not excluded → fewest fixes<br/>→ highest mutation → least similar<br/>(NMF topics = check)"]
    HUM[/"Human decisions<br/>selection_overrides.json<br/>manual_fixes.md"/]
    REP["Report · factory/report.py<br/>→ evidence/report.md"]

    LOCAL --> SEL
    HUM --> SEL
    SEL --> REP

    %% ---------- validation ----------
    subgraph HARB["Validation · Docker + Harbor 0.25.x"]
        direction TB
        DOCK["Docker image<br/>click @ base commit"]
        HNOP{"nop = 0.0 ?"}
        HORA{"oracle = 1.0<br/>(+ repeat runs) ?"}
        RR[("evidence/&lt;id&gt;/run_result.json")]
        DOCK --> HNOP --> HORA --> RR
    end

    REP -->|"zip: 5 tasks + 5 spares"| DOCK
    RR -->|"python -m factory.run report<br/>(valid_source: harbor)"| REP
    HORA -->|"fail"| FIX["Fix by hand<br/>or switch to spare"]
    FIX --> LOCAL

    OUT(["5 valid Harbor tasks<br/>→ submission"])
    RR --> OUT

    classDef llm fill:#e8f0fe,stroke:#4a6fd1,color:#000
    classDef free fill:#e9f7ef,stroke:#3c9a5f,color:#000
    classDef judge fill:#fff4e5,stroke:#d18a2c,color:#000
    class ID,RD,SP,SOL,TST llm
    class AN,CTX,ORA,NOP,FLK,MUT,SEL,REP free
    class DOCK,HNOP,HORA,RR judge
```

## 2. Blind-test information wall

```mermaid
flowchart LR
    SPEC["instruction.md<br/>(spec)"]
    API["Public API summary<br/>(repo_map.json)"]
    CODE["click source +<br/>context.md + facts.md"]

    SOLA["Solution agent"]
    TESTA["Blind test agent"]

    SPEC --> SOLA
    CODE --> SOLA
    SPEC --> TESTA
    API --> TESTA
    CODE -. "never sees" .-x TESTA
    SOLA -. "never sees solution" .-x TESTA

    SOLA --> PATCH["solution.patch"]
    TESTA --> TESTS["test_feature.py<br/>(input hashes in tests_report.json)"]
    PATCH --> CHECK{"Patch passes blind tests?<br/>→ spec is complete"}
    TESTS --> CHECK
```

## 3. Validity rule

```mermaid
flowchart LR
    T["Candidate task"] --> L{"Local checks pass?"}
    L -- no --> X1["Not sent to Docker"]
    L -- yes --> H{"Harbor nop = 0.0<br/>AND oracle = 1.0<br/>AND repeats equal?"}
    H -- no --> X2["Invalid → fix or spare"]
    H -- yes --> V["VALID task"]
    N["LLM output"] -. "can never mark valid" .-x V
```

## 4. Selected tasks by category

```mermaid
mindmap
  root((5 categories))
    dispatch
      group-default-command
      spare: group-case-insensitive
    cross_param_rule
      option-disjoint-values
      spare: option-one-of-group
    modify_existing
      intrange-floatrange-step
      spare: option-max-count
    output_format
      argument-show-default
      spare: command-sort-options
    parsing
      json-type
      spare: option-split
```
