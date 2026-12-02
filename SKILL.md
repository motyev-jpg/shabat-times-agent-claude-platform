---
name: shabbat-times
description: Builds a one-page Hebrew PDF of this week's Shabbat times and prayer times for Talmon (טלמון), shown as Dolev (דולב). Reads the Excel data from the Google Drive folder "shabt-times-claude-platform" and saves the PDF back to it. Use when the user asks for the Shabbat times sheet/PDF (דף זמני שבת, זמני שבת טלמון), or invokes /shabbat-times.
---

# זמני שבת – טלמון (PDF), Claude platform

## Store: Google Drive

All base documents and outputs live in the Drive folder **"shabt-times-claude-platform"** (a subfolder of "זמני-שבת"):

| File | Role |
|---|---|
| `zmanei_shabbat.xlsx` | Input: parasha, Hebrew date, Gregorian `d.m`, candle lighting, end of Shabbat. Header on row 2. |
| `MINCHA-TIME.xlsx` | Input: last Shabbat mincha (`זמן מנחה`) by parasha (`פרשה`). |
| `shabbat-YYYY-MM-DD.pdf` | Output, one per Friday. |
| `last-run.log` | Log of the last run. |

The folder id is not stored in this repo. Find the folder with the Google Drive connector:
`search_files` with `title = 'shabt-times-claude-platform' and mimeType = 'application/vnd.google-apps.folder'`.

## Weekly run on platform.claude.com (primary)

A Claude Managed Agent runs every Friday at 08:00 (`Asia/Jerusalem`):

| Part | What it is |
|---|---|
| Agent | `shabbat-times-weekly`, model `claude-haiku-5-5`, bash/file tools only (web tools off) |
| Deployment | cron `0 8 * * 5`, timezone `Asia/Jerusalem`, budget cap $0.25 per run |
| Environment | cloud, limited network: yeshiva.org.il, hebcal.com, Drive download, script.google.com, GitHub, package managers |
| Vault | `SHABBAT_UPLOAD_KEY`, substituted into the request body only for script.google.com; the sandbox sees a placeholder |
| Job | `scripts/cloud_run.sh <zmanei id> <mincha id> <upload URL>`: Yom Tov guard (Hebcal, Israel schedule), browser setup, Excel download by link, `make_shabbat_pdf.py`, upload |
| Upload | Google Apps Script web app ([apps-script/Code.gs](apps-script/Code.gs)) running as the folder owner. It checks the shared key (Script property `SHARED_KEY`) and the file name, and adds `-2`, `-3`, … if the name exists |

Notes:
- yeshiva.org.il (Cloudflare) answers 403 to Python's HTTP client from cloud hosts; the script then repeats the same requests with `curl`, which is let through.
- In the sandbox the full Chromium hangs when printing; `cloud_run.sh` uses Playwright's `chrome-headless-shell`.
- Run once now: [platform/platform_run_now.py](platform/platform_run_now.py) (reads the deployment id from `platform_ids.json`, kept locally). The setup and test scripts (with the file ids, the upload URL and the key file) stay in `~/Documents/ShabbatTimes/` (`platform_setup.py`, `platform_update_agent.py`, `platform_layout_test.py`, `platform_ids.json`), not in this public repo.
- Runs, costs and logs: platform.claude.com, Managed Agents → Deployments / Sessions.

## Manual run with the Drive connector (Claude Code)

1. **Find the folder** (above), then list its files: `search_files` with `parentId = '<folder id>'`.
2. **Download the inputs**: `download_file_content` for `zmanei_shabbat.xlsx` and `MINCHA-TIME.xlsx`. The connector saves each file to a local path. Copy them, under their own names, into a new empty temporary folder (the data dir).
3. **Build the PDF**:
   ```powershell
   & "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -I "<skill dir>\scripts\make_shabbat_pdf.py" --data-dir "<data dir>" --out-dir "<data dir>\out"
   ```
   Add `--date`, `--friday` or `--last-mincha` if the user asked (see Options).
4. **Upload the PDF** to the folder: `create_file` with `title = shabbat-YYYY-MM-DD.pdf`, `parentId = <folder id>`, `contentMimeType = application/pdf`, `disableConversionToGoogleType = true`, and `base64Content` set to a file reference `sha256:<hash>:<absolute path>` (get the hash with `sha256sum`).
   If a file with the same name is already there, upload with a suffix (`-2`, `-3`, …); the connector cannot overwrite or trash files it did not create.
5. **Report**: the Drive link of the uploaded PDF and the main times (parasha, candle lighting, end of Shabbat).

If the Drive connector is not available, run step 3 without `--data-dir` and `--out-dir`. It then uses the local copies in `~/Documents/ShabbatTimes/`.

## Options (make_shabbat_pdf.py)

- `--date YYYY-MM-DD`: any day in the target week. The sheet is for the Friday on or after that date (default: today).
- `--friday MM:DD`: a specific Friday, e.g. `--friday 10:30`. The year is the one closest to today. Error if not a Friday. Not with `--date`.
- `--last-mincha HHMM`: last Shabbat mincha, e.g. `--last-mincha 1645`. Overrides `MINCHA-TIME.xlsx` and "sunset − 30 minutes".
- `--data-dir DIR`: folder with the two `.xlsx` files (default `~/Documents/ShabbatTimes`).
- `--out-dir DIR`: output folder (default `~/Documents/ShabbatTimes`).
- `--open`: open the PDF when done.

The script prints the data it used as JSON, then the PDF path.

## What goes on the sheet

| Item | Source / rule |
|---|---|
| Header line: "זמני שבת · דולב" | `TITLE_PLACE` (the times themselves are for Talmon) |
| Title: פרשת השבוע (large) | parasha name |
| כניסת / צאת השבת | `zmanei_shabbat` row matched by Saturday's `d.m`, else Friday's. No row → yeshiva.org.il (Talmon, place id 207) |
| צאת השבת לר"ת | yeshiva.org.il |
| שקיעה ערב שבת, זריחה + שקיעה שבת | yeshiva.org.il daily times for Friday and Saturday |
| מנחה ערב שבת | candle lighting + 5 minutes |
| שחרית | 6:20, 8:00, 8:45 (בבית הספר), fixed |
| מנחה שבת | 13:00, 13:15 (ספרדי), 14:00, and the last mincha from `MINCHA-TIME` for the parasha, else Shabbat sunset − 30 minutes |
| ערבית | צאת השבת |
| "שבת שלום!" (large) | footer |

Fixed times and offsets are constants at the top of `scripts/make_shabbat_pdf.py`.

## How the script fetches data (for fixing it if the site changes)

- A page view of `https://www.yeshiva.org.il/calendar/timesday` first, to get a session cookie. Without it the API returns 403.
- `GET /calendar/calaj.aspx?cacheVer=39&v=1&op=dj&pl=207&yr=Y&mn=M&dy=D&sv=false&lng=heb&chagTimes=false&x=CODE`, where `CODE = "r" + last(op) + last(mn) + "h" + last(yr) + "d" + last(pl) + last(dy) + "k" + last(lng)`.
- Response: `shabat.times`, `shabat.shabat_name`, and `times`.
- The PDF is printed with headless Microsoft Edge (Windows).

## Schedule

- **platform.claude.com** (primary): Friday 08:00 Asia/Jerusalem. Never schedule from Friday 15:00 to the end of Saturday. A Friday that is Yom Tov is skipped by the script.
- The earlier Claude Code cloud scheduled task is disabled: its sandbox could not reach yeshiva.org.il.
- The Windows task (`scripts/run_scheduled.ps1`) only does the local run into `~/Documents/ShabbatTimes`.
