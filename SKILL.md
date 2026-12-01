---
name: shabbat-times
description: Builds a one-page Hebrew PDF of this week's Shabbat times and prayer times for Talmon (טלמון). Runs every Friday at 08:00 as a Make scenario that reads the Excel data from Google Drive and saves the PDF to Drive. Use when the user asks for the Shabbat times sheet/PDF (דף זמני שבת, זמני שבת טלמון), or invokes /shabbat-times. The local script is a fallback.
---

# זמני שבת – טלמון (PDF)

## Where it runs

- **Primary: Make scenario "Shabbat Times PDF (Drive)"** (scenario id 8897793, team "My Team", eu1.make.com). Runs every Friday at 08:00, Asia/Jerusalem.
  1. Reads `zmanei_shabbat` and `MINCHA-TIME` (Google Sheets) from the Drive folder "זמני-שבת".
  2. Fetches the day's zmanim from Hebcal (latitude 31.9258, longitude 35.1353).
  3. Claude Haiku 5.5 (`claude-haiku-5-5`) builds the one-page Hebrew HTML. The prompt is in [make/haiku-prompt.md](make/haiku-prompt.md).
  4. PDF.co converts the HTML to PDF.
  5. The PDF is uploaded to the Drive folder as `shabbat-YYYY-MM-DD.pdf`.
  The blueprint (with placeholders for ids) is in [make/scenario-blueprint.json](make/scenario-blueprint.json).
- **Fallback: local script** (below), with the Windows scheduled task "Shabbat Times PDF". It is kept until the Make run has been checked.

The Make scenario is inactive only when turned off in Make. Check its runs in Make before changing the data files.

## Data files (Google Drive)

The Excel data lives in the Drive folder "זמני-שבת" as Google Sheets (converted from the `.xlsx` files, same column names):
- `zmanei_shabbat`: parasha, Hebrew date, Gregorian `d.m`, candle lighting, end of Shabbat. Header on row 2.
- `MINCHA-TIME`: last Shabbat mincha time, parasha.

The local copies are in `~/Documents/ShabbatTimes/` (`zmanei_shabbat.xlsx`, `MINCHA-TIME.xlsx`). The local script uses these.

## Local run (fallback)

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -I "$env:USERPROFILE\.claude\skills\shabbat-times\scripts\make_shabbat_pdf.py" --open
```

Creates `~/Documents/ShabbatTimes/shabbat-YYYY-MM-DD.pdf` (the date is the Friday).

Options:
- `--date YYYY-MM-DD`: any day in the week you want. The sheet is for the Friday on or after that date (default: today).
- `--friday MM:DD`: a specific Friday, e.g. `--friday 10:30`. The year is the one that puts the date closest to today. It's an error if that day isn't a Friday. Can't be combined with `--date`.
- `--last-mincha HHMM`: time of the last Shabbat mincha, e.g. `--last-mincha 1645`. It overrides MINCHA-TIME.xlsx and "sunset − 30 minutes".
- `--out-dir DIR`: output folder.
- `--open`: open the PDF when it's done.

The script prints the data it used as JSON plus the PDF path. Tell the user the path and the main times (parasha, candle lighting, end of Shabbat).

## What goes on the sheet

| Item | Source / rule |
|---|---|
| Header line: "זמני שבת · דולב" | `TITLE_PLACE` (the times themselves are for Talmon) |
| Title: פרשת השבוע (large) | parasha name |
| כניסת / צאת השבת | `zmanei_shabbat` row matched by the Gregorian date: Saturday's `d.m`, else Friday's. No row → yeshiva.org.il (Talmon, place id 207) |
| צאת השבת לר"ת | yeshiva.org.il (local script); Make: Saturday sunset + 72 minutes |
| שקיעה ערב שבת, זריחה + שקיעה שבת | daily times for Friday and Saturday |
| מנחה ערב שבת | candle lighting + 5 minutes |
| שחרית | 6:20, 8:00, 8:45 (בבית הספר) — fixed |
| מנחה שבת | 13:00, 13:15 (ספרדי), 14:00, and the last mincha from `MINCHA-TIME` for the parasha, else Shabbat sunset − 30 minutes |
| ערבית | צאת השבת |
| "שבת שלום!" (large) | footer |

Fixed times and offsets are constants at the top of `scripts/make_shabbat_pdf.py`.

## How the local script fetches data (for fixing it if the site changes)

- A page view of `https://www.yeshiva.org.il/calendar/timesday` first, to get a session cookie. Without it the API returns 403.
- `GET /calendar/calaj.aspx?cacheVer=39&v=1&op=dj&pl=207&yr=Y&mn=M&dy=D&sv=false&lng=heb&chagTimes=false&x=CODE`, where `CODE = "r" + last(op) + last(mn) + "h" + last(yr) + "d" + last(pl) + last(dy) + "k" + last(lng)`.
- Response: `shabat.times`, `shabat.shabat_name`, and `times`.
- The PDF is printed with headless Microsoft Edge.

## Schedule

- **Make** (primary): weekly, Friday 08:00, Asia/Jerusalem. Shabbat and holidays are not checked by Make, so a holiday that falls on a Friday needs a manual check.
- **Windows task** (fallback): "Shabbat Times PDF", every Friday at 08:00, running `scripts/run_scheduled.ps1`. That script skips from Friday 15:00 through the end of Saturday. Output goes to `~/Documents/ShabbatTimes/last-run.log`.
  - Run now: `Start-ScheduledTask -TaskName "Shabbat Times PDF"`
  - Remove: `Unregister-ScheduledTask -TaskName "Shabbat Times PDF" -Confirm:$false`
