# spec.md — Shabbat Times Agent (Claude Platform)

The design: what the agent does, its rules, the tools it uses and where data is stored.
How a run happens, with flowcharts, is in [architecture.md](architecture.md).
Ids, links and keys are intentionally left out of this public repo.

## 1. Purpose

Every Friday morning, produce a one-page Hebrew PDF with the Shabbat and prayer times for Dolev
(times taken for Talmon, the nearby settlement with published times) and save it to a Google Drive folder.

## 2. Requirements

| ID | Requirement |
|---|---|
| R1 | Every Friday at 08:00 `Asia/Jerusalem`, produce `shabbat-YYYY-MM-DD.pdf` for that Friday. |
| R2 | One A4 page, Hebrew, right to left. |
| R3 | Base data comes from the two Excel files in the Drive folder; daily zmanim come from yeshiva.org.il. |
| R4 | The PDF is saved to the same Drive folder. |
| R5 | The model is Claude Haiku 5.5, running on platform.claude.com and billed to API credits. |
| R6 | Each run has a hard spend cap ($0.25). |
| R7 | No run on Yom Tov, and nothing is ever scheduled from Friday 15:00 to the end of Saturday. |
| R8 | The owner can create the PDF on demand, before Friday. |
| R9 | The public repo holds no keys, ids or private links. |

## 3. Content and calculation rules

Times are shown as H:MM.

| Item | Rule |
|---|---|
| Header | "זמני שבת · דולב" |
| Title | "פרשת " + parasha name (festival names as-is) |
| Dates | Hebrew date, Gregorian Friday – Saturday |
| כניסת / צאת השבת | `zmanei_shabbat.xlsx` row whose Gregorian `d.m` equals Saturday's, else Friday's; no row → yeshiva.org.il |
| צאת השבת לרבנו תם | yeshiva.org.il |
| שקיעה ערב שבת, זריחה, שקיעה שבת | yeshiva.org.il, Friday and Saturday |
| מנחה ערב שבת | candle lighting + 5 minutes |
| שחרית | 6:20, 8:00, 8:45 (בבית הספר) — fixed |
| מנחה שבת | 13:00, 13:15 (ספרדי), 14:00, and the last mincha from `MINCHA-TIME.xlsx` for the parasha, else Saturday sunset − 30 minutes |
| ערבית מוצאי שבת | צאת השבת |
| Footer | "שבת שלום!" and the source line |

Fixed times and offsets are constants at the top of `scripts/make_shabbat_pdf.py`.

## 4. Tools and services

| Tool / service | Used for |
|---|---|
| **Claude Managed Agents** (platform.claude.com) | Agent definition, scheduled deployment, sessions, budget cap, vault. |
| **Claude Haiku 5.5** (`claude-haiku-5-5`) | The agent's model: runs the job, repairs the environment if a tool is missing, writes the report. |
| Agent toolset | Bash and file tools in the sandbox. Web search and web fetch are off. |
| **Cloud sandbox** (Linux) | Runs the job. Network limited to an allow-list. |
| `scripts/cloud_run.sh` | The job: Yom Tov guard, browser setup, data download, PDF build, upload. |
| `scripts/make_shabbat_pdf.py` | Python 3 + `openpyxl`: fetch zmanim, read the Excel tables, render HTML, print to PDF. |
| `curl` | Downloads, and the fallback client for yeshiva.org.il (Python's client gets 403 from cloud hosts). |
| Playwright `chrome-headless-shell` | Prints the HTML page to PDF in the cloud (Edge on Windows for local runs). |
| **yeshiva.org.il** | Daily zmanim for Talmon (place 207), with a session cookie from a page view. |
| **Hebcal API** | Is today Yom Tov (Israel schedule). |
| **Google Apps Script** web app | Receives the PDF and saves it to Drive as the folder owner. Source: `apps-script/Code.gs`. |
| **GitHub** (this repo) | The code the sandbox clones on every run. |
| Anthropic Python SDK | Setup, manual runs and tests from the owner's PC. |

## 5. Storage

| What | Where | Notes |
|---|---|---|
| `zmanei_shabbat.xlsx`, `MINCHA-TIME.xlsx` | Drive folder "shabt-times-claude-platform" | Link-shared; edited by the owner; read on every run. |
| `shabbat-YYYY-MM-DD.pdf` | Same Drive folder | One per Friday; `-2`, `-3` … if the name already exists. |
| Code | GitHub, this repo (public) | Cloned fresh on every run, so a pushed change applies from the next run. |
| Agent, deployment, environment | platform.claude.com | Agent is versioned; the deployment points to one version. |
| Upload key | Vault on platform.claude.com, and the Apps Script's script properties | Never in the repo, the prompt or the sandbox. |
| Run history, logs, cost | platform.claude.com (sessions, deployment runs) | |
| Setup and test scripts, ids, key file | Owner's PC, `Documents/ShabbatTimes` | Not in the repo. |
| Temporary files | Sandbox `/tmp/shabbat` | Gone when the session ends. |

## 6. Design decisions

| Decision | Choice | Reason |
|---|---|---|
| Where it runs | Managed Agents on platform.claude.com | No PC needed; API credits; per-run budget; schedule with an IANA time zone (summer time handled). |
| Who builds the sheet | The script; the model runs it | Same rules and layout every week; a run costs about one cent. |
| Zmanim source | yeshiva.org.il | Required by the owner. |
| Upload | Apps Script web app | Google OAuth for a personal app needs a published consent screen with a verified domain; an unpublished app's token expires after 7 days. Apps Script runs as the owner with nothing to refresh. |
| Upload key | Vault credential, body injection, one host | Keeps the key out of the sandbox and the prompt. |
| Cloud PDF printer | `chrome-headless-shell` | The full Chromium hangs when printing in the sandbox. |
| Holidays | Hebcal check inside the job | A Friday that is Yom Tov is skipped. |
| Replaced | Claude Code cloud scheduled task (disabled) | Its sandbox could not reach yeshiva.org.il. |

## 7. Limits and open points

- yeshiva.org.il may change its API or block cloud clients fully; the run then fails and the session log shows the error.
- If a row is missing in `zmanei_shabbat.xlsx`, entry and exit times come from yeshiva.org.il.
- Running more than once for the same Friday creates `-2`, `-3` files; extra copies are deleted by hand.
- The upload key must be the same in the vault and in the Apps Script's script properties.
