# Architecture — Shabbat Times Agent

How the agent works, shown as flowcharts. The design rules and decisions are in [spec.md](spec.md).

## 1. Components

| Component | Where | Role |
|---|---|---|
| Make scenario "Shabbat Times PDF (Drive)" | Make, team "My Team" | **Primary.** Runs every Friday 08:00. |
| Local script `make_shabbat_pdf.py` | `~/.claude/skills/shabbat-times/scripts/` | **Fallback.** Builds the PDF on the PC from yeshiva.org.il. |
| Windows task "Shabbat Times PDF" | Task Scheduler | Runs `run_scheduled.ps1` on Fridays at 08:00 and skips Friday 15:00 to Saturday end. |
| Skill `shabbat-times` | `~/.claude/skills/shabbat-times/SKILL.md` | Instructions for `/shabbat-times` in Claude Code. |
| Repository | GitHub `shabat-times-agent` (public) | Skill copy, Make blueprint (placeholders), Haiku prompt, these docs. |

## 2. Overview

```mermaid
flowchart LR
    T([Friday 08:00]) --> MAKE[Make scenario<br/>primary]
    MAKE --> DRIVE[(Drive folder<br/>זמני-שבת)]
    W([Windows task<br/>Friday 08:00]) --> FB[Local script<br/>fallback]
    FB --> PCF[(~/Documents/ShabbatTimes)]
    USER([User: /shabbat-times]) --> FB
```

## 3. Weekly run (Make, primary)

```mermaid
flowchart TD
    T([Weekly schedule<br/>Friday 08:00 Asia/Jerusalem]) --> M1

    subgraph Sources["Data sources"]
        S1[(Google Sheet<br/>zmanei_shabbat)]
        S2[(Google Sheet<br/>MINCHA-TIME)]
        H1[[Hebcal API<br/>zmanim Friday]]
        H2[[Hebcal API<br/>zmanim Saturday]]
    end

    M1["1. HTTP GET CSV"] --> M2["2. HTTP GET CSV"]
    M2 --> M3["3. HTTP GET Hebcal Fri"]
    M3 --> M4["4. HTTP GET Hebcal Sat"]
    M4 --> M5["5. Claude Haiku 5.5<br/>build one-page RTL HTML"]
    M5 --> M6["6. PDF.co<br/>HTML to PDF"]
    M6 --> M7["7. HTTP download PDF"]
    M7 --> M8["8. Google Drive upload"]
    M8 --> OUT[(Drive folder<br/>shabbat-YYYY-MM-DD.pdf)]

    S1 -. read .-> M1
    S2 -. read .-> M2
    H1 -. read .-> M3
    H2 -. read .-> M4
```

Step 6 input: `{{join(map(5.content; "text"); "")}}`, which joins the text blocks of Claude's reply.

## 4. Inside step 5 (prompt logic)

```mermaid
flowchart LR
    A[Friday date from Hebcal] --> B[Saturday = Friday + 1]
    B --> C{zmanei_shabbat row<br/>for Saturday d.m?}
    C -- yes --> E[Parasha, candle lighting,<br/>end of Shabbat]
    C -- no --> C2{row for<br/>Friday d.m?}
    C2 -- yes --> E
    C2 -- no --> X[Stop: no row found]
    E --> F{MINCHA-TIME row<br/>for parasha?}
    F -- yes --> G[Last Shabbat mincha = sheet value]
    F -- no --> G2[Last mincha = Sat sunset - 30 min]
    E --> H[Erev mincha = candle lighting + 5]
    E --> I[Rabbeinu Tam = Sat sunset + 72 min]
    G --> J[Fixed times: Shacharit 6:20, 8:00, 8:45<br/>Shabbat mincha 13:00, 13:15, 14:00]
    G2 --> J
    H --> J
    I --> J
    J --> K[One HTML page]
```

## 5. Fallback (local PC)

```mermaid
flowchart TD
    W([Windows task<br/>Fri 08:00]) --> R[run_scheduled.ps1]
    R --> D{Friday 15:00 or Saturday?}
    D -- yes --> SK[Log 'skipped', exit]
    D -- no --> P[Python make_shabbat_pdf.py]
    P --> Y[(yeshiva.org.il<br/>session cookie + API)]
    P --> X1[(~/Documents/ShabbatTimes<br/>zmanei_shabbat.xlsx,<br/>MINCHA-TIME.xlsx)]
    Y --> HT[Build HTML]
    X1 --> HT
    HT --> ED[Microsoft Edge headless<br/>print to PDF]
    ED --> OUT2[(~/Documents/ShabbatTimes<br/>shabbat-YYYY-MM-DD.pdf)]
    P --> LOG[(last-run.log)]
```

Manual run: `/shabbat-times` in Claude Code runs the same script with `--open`.

## 6. Tools and services

```mermaid
flowchart LR
    subgraph Claude["Claude Code (builder)"]
        CC1[Bash / PowerShell]
        CC2[Read / Write / Edit]
        CC3[Skills, AskUserQuestion]
        CC4[WebSearch]
    end
    subgraph MCP["MCP connectors"]
        M_D[Google Drive]
        M_K[Make API]
    end
    subgraph Ext["External services"]
        E1[Hebcal]
        E2[Google Sheets CSV]
        E3[Anthropic - Haiku 5.5]
        E4[PDF.co]
        E5[yeshiva.org.il<br/>fallback only]
        E6[Edge headless<br/>fallback only]
        E7[GitHub - gh, git]
    end
    CC1 --> E6
    CC1 --> E7
    M_K --> E3
    M_K --> E4
    M_D --> E2
```

Note: Claude Code builds and maintains the setup. It does not run in the weekly path.

## 7. Storage map

```mermaid
flowchart LR
    subgraph Drive["Google Drive — folder זמני-שבת (link-shared)"]
        G1[(zmanei_shabbat Sheet)]
        G2[(MINCHA-TIME Sheet)]
        G3[(xlsx copies)]
        G4[(shabbat-YYYY-MM-DD.pdf)]
    end
    subgraph Make["Make — team My Team"]
        MS[Scenario blueprint]
        MC[Connections<br/>Anthropic, PDF.co, Drive]
    end
    subgraph PC["Local PC"]
        L1[(~/Documents/ShabbatTimes)]
        L2[(~/.claude/skills/shabbat-times)]
        L3[Windows Task Scheduler]
    end
    subgraph GH["GitHub — shabat-times-agent (public)"]
        R1[SKILL.md, README.md, spec.md, Architecture.md]
        R2[make/scenario-blueprint.json<br/>(placeholders)]
        R3[make/haiku-prompt.md]
        R4[scripts/]
    end
    MS -->|reads| G1
    MS -->|reads| G2
    MS -->|writes| G4
    L2 -. copy of .-> R4
    MS -. copy of .-> R2
    MS -. prompt copy .-> R3
```

Keys (Anthropic, PDF.co) are stored only in Make connections. No keys are in Drive, the PC or GitHub.
