# architecture.md — Shabbat Times Agent (Claude Platform)

How the agent runs: what triggers it, what each run does, and what happens to the output.
The design, tools and storage are in [spec.md](spec.md).

## 1. Triggers

| Trigger | How | Message the agent gets |
|---|---|---|
| **Schedule** | Deployment, cron `0 8 * * 5`, time zone `Asia/Jerusalem` (Friday 08:00, may start up to a few minutes late) | "Run this week's job." |
| **Console session** | platform.claude.com → Sessions → New session: agent `shabbat-times-weekly`, environment `shabbat-times-env`, vault `shabbat-times`; then type `run` | whatever the owner types, e.g. `run` |
| **Manual run from the PC** | [platform/platform_run_now.py](platform/platform_run_now.py) runs the deployment once | "Run this week's job." |

All three start a **session**: a fresh Linux sandbox with the agent (Claude Haiku 5.5) attached.
The agent's instructions hold the job command, so any "run" request does the same work.
A run on any weekday makes the sheet for the coming Friday.

```mermaid
flowchart LR
    C([Friday 08:00<br/>Asia/Jerusalem]) --> DEP[Deployment]
    PC([platform/platform_run_now.py]) --> DEP
    CON([Console:<br/>New session + 'run']) --> S
    DEP -->|creates| S[Session<br/>sandbox + Haiku 5.5<br/>budget $0.25]
    S --> JOB[cloud_run.sh]
```

## 2. One run, step by step

```mermaid
flowchart TD
    A([Session starts]) --> B[Agent runs one bash command:<br/>clone repo, run cloud_run.sh]
    B --> H{Hebcal: is today<br/>Yom Tov in Israel?}
    H -- yes --> SKIP[RESULT: skipped]
    H -- no --> P[pip install openpyxl]
    P --> BR{Headless browser<br/>that can print?}
    BR -- no --> INS[Install Playwright Chromium]
    INS --> BR
    BR -- yes --> DL[Download zmanei_shabbat.xlsx<br/>and MINCHA-TIME.xlsx from Drive]
    DL --> Y[yeshiva.org.il: page view for the cookie,<br/>then zmanim for Friday and Saturday]
    Y --> Y403{Python client<br/>got 403?}
    Y403 -- yes --> CURL[Repeat the requests with curl]
    Y403 -- no --> CALC
    CURL --> CALC[Apply the rules:<br/>sheet row, mincha, offsets]
    CALC --> HTML[Render one-page RTL HTML]
    HTML --> PDF[Print to PDF<br/>chrome-headless-shell]
    PDF --> UP[POST PDF + key to Apps Script]
    UP --> OK{Apps Script<br/>answers ok?}
    OK -- yes --> DONE[RESULT: ok]
    OK -- no --> FAIL[RESULT: failed]
    DONE --> REP[Agent report]
    FAIL --> FIX{Environment problem?<br/>at most 2 retries}
    FIX -- yes --> B
    FIX -- no --> REP
    SKIP --> REP
```

## 3. Who talks to whom

```mermaid
sequenceDiagram
    autonumber
    participant T as Trigger
    participant A as Agent (Haiku 5.5)
    participant S as Sandbox
    participant G as GitHub
    participant H as Hebcal
    participant D as Drive
    participant Y as yeshiva.org.il
    participant V as Vault / egress proxy
    participant AS as Apps Script

    T->>A: start session + message
    A->>S: bash command
    S->>G: git clone
    S->>H: holidays today
    S->>D: download the two xlsx (link-shared)
    S->>Y: page view, then zmanim (curl if 403)
    S->>S: build HTML, print PDF
    S->>V: POST {key placeholder, filename, PDF}
    V->>AS: same request, real key in the body
    AS->>D: save shabbat-YYYY-MM-DD.pdf
    AS-->>S: {ok, name, url}
    S-->>A: RESULT line + JSON of the times
    A-->>T: report (session log)
```

## 4. What happens to the output

| Output | Where it goes | Who uses it |
|---|---|---|
| `shabbat-YYYY-MM-DD.pdf` | Saved by the Apps Script into the Drive folder "shabt-times-claude-platform". If the name exists, `-2`, `-3` … is added. | The owner: print or share from Drive. |
| Agent report | The session on platform.claude.com: RESULT line, Drive link, parasha, candle lighting, end of Shabbat, last mincha. | The owner, to confirm the run. |
| Run record and cost | platform.claude.com: deployment runs and session usage. | The owner, for history and spend. |
| Temporary files | Sandbox `/tmp/shabbat`, deleted with the session. | — |

```mermaid
flowchart LR
    PDF[PDF in sandbox] -->|Apps Script| DR[(Drive folder<br/>shabbat-YYYY-MM-DD.pdf)]
    RES[RESULT + times] --> LOG[(Session log<br/>platform.claude.com)]
    RUN[Run status + cost] --> HIST[(Deployment runs)]
    DR --> OWN([Owner prints / shares])
    LOG --> OWN
```

## 5. Failure handling

| Where it fails | What the run does | What the owner sees |
|---|---|---|
| Today is Yom Tov | Stops before any work. | `RESULT: skipped` |
| No browser / missing package | Agent installs it and re-runs, at most 2 times. | `RESULT: ok` after the retry, or the error. |
| yeshiva.org.il blocks both clients | Stops; no PDF. | `RESULT: failed` with the HTTP error. |
| Upload "unauthorized" | Stops; the vault was not attached (Console session). | Message to start the session with vault `shabbat-times`. |
| Budget reached ($0.25) | Platform pauses the session. | Session idle with `budget_reached`. |
| Session cannot start | The deployment records a failed run; it tries again next Friday. | Failed run in the deployment history. |
