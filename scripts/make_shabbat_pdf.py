"""Build a one-page Shabbat-times PDF for Talmon from yeshiva.org.il.

Usage:
    python make_shabbat_pdf.py [--date YYYY-MM-DD | --friday MM:DD]
                               [--last-mincha HHMM] [--out-dir DIR] [--open]

--date   any date in the target week; the PDF is for the Friday on/after it
         (default: today).
--friday   a specific Friday as MM:DD (year closest to today).
--last-mincha  last Shabbat mincha as HHMM; overrides MINCHA-TIME.xlsx and
         the default of sunset - 30 min.
--out-dir  where the PDF is written (default: ~/Documents/ShabbatTimes).
--data-dir  folder with zmanei_shabbat.xlsx and MINCHA-TIME.xlsx
         (default: ~/Documents/ShabbatTimes).
"""
import argparse
import datetime as dt
import html
import http.cookiejar
import json
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

PLACE_ID = 207          # טלמון on yeshiva.org.il
PLACE_NAME = "טלמון"    # the place the times are taken for
TITLE_PLACE = "דולב"    # the name shown in the sheet's header
SITE = "https://www.yeshiva.org.il"

SHACHARIT = ["6:20", "8:00", "8:45 (בבית הספר)"]
MINCHA_SHABBAT_FIXED = ["13:00", "13:15 (ספרדי)", "14:00"]
MINCHA_EREV_OFFSET = 5      # minutes after candle lighting
MINCHA_BEFORE_SUNSET = 30   # minutes before Shabbat sunset

DATA_DIR = Path.home() / "Documents" / "ShabbatTimes"
SHABBAT_XLSX = DATA_DIR / "zmanei_shabbat.xlsx"   # candle lighting / end of Shabbat by Gregorian date
MINCHA_XLSX = DATA_DIR / "MINCHA-TIME.xlsx"       # last Shabbat mincha by parasha

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


# ---------- fetching ----------

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept": "application/json, text/plain, */*",
           "Referer": f"{SITE}/calendar/timesday"}


class UrllibFetcher:
    def __init__(self):
        ctx = ssl.create_default_context()
        # Python 3.13+ rejects some intermediate certs (e.g. TLS-inspecting proxies)
        # under strict mode; normal chain verification stays on.
        ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            urllib.request.HTTPSHandler(context=ctx),
        )
        self.op.addheaders = list(HEADERS.items())

    def get(self, url: str) -> bytes:
        return self.op.open(url, timeout=30).read()


class CurlFetcher:
    """Same requests through the curl binary (used when urllib gets 403,
    e.g. from cloud hosts where the site treats Python's client differently)."""
    def __init__(self):
        self.jar = Path(tempfile.mkdtemp()) / "cookies.txt"

    def get(self, url: str) -> bytes:
        cmd = ["curl", "-sS", "--fail", "--max-time", "30", "-c", str(self.jar), "-b", str(self.jar)]
        for k, v in HEADERS.items():
            cmd += ["-H", f"{k}: {v}"]
        return subprocess.run(cmd + [url], check=True, capture_output=True).stdout


def make_opener():
    """A fetcher holding the site's session cookie. The API answers 403 without
    the cookie set by a normal page view."""
    page = f"{SITE}/calendar/timesday"
    op = UrllibFetcher()
    try:
        op.get(page)
        return op
    except urllib.error.HTTPError as e:
        if e.code != 403 or not shutil.which("curl"):
            raise
        print("note: urllib got 403 from the site; using curl")
    op = CurlFetcher()
    op.get(page)
    return op


def day_times(op, day: dt.date) -> dict:
    """Full zmanim for one civil date (same call the site's 'times by date' page makes)."""
    last = lambda v: str(v)[-1]
    o, lng = "dj", "heb"
    code = f"r{last(o)}{last(day.month)}h{last(day.year)}d{last(PLACE_ID)}{last(day.day)}k{last(lng)}"
    url = (f"{SITE}/calendar/calaj.aspx?cacheVer=39&v=1&op={o}&pl={PLACE_ID}"
           f"&yr={day.year}&mn={day.month}&dy={day.day}&sv=false&lng={lng}"
           f"&chagTimes=false&x={code}&lang=heb")
    return json.loads(op.get(url).decode("utf-8"))


def find(items, *names):
    for n in names:
        for it in items:
            if it.get("name") == n:
                return it["value"]
    raise KeyError(f"none of {names} in response")


# ---------- time helpers ----------

def to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def fmt(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02d}"


def add(hhmm: str, delta: int) -> str:
    return fmt(to_min(hhmm) + delta)


# ---------- local Excel tables ----------

def cell_hhmm(v) -> str | None:
    """A time cell (datetime.time or 'H:MM' text) -> 'H:MM'."""
    if isinstance(v, (dt.time, dt.datetime)):
        return fmt(v.hour * 60 + v.minute)
    if isinstance(v, str) and v.strip():
        try:
            return fmt(to_min(v.strip()))
        except ValueError:
            return None
    return None


def norm_name(s) -> str:
    """Parasha name -> comparable form (no 'פרשת', quotes, hyphens or spaces)."""
    s = str(s or "").strip()
    if s.startswith("פרשת "):
        s = s[5:]
    return "".join(ch for ch in s if ch.isalpha())


def read_sheet(path: Path):
    """Rows of the first sheet, or None (with a note) if the file can't be read."""
    if not path.exists():
        print(f"note: {path.name} not found")
        return None
    try:
        import openpyxl
        return list(openpyxl.load_workbook(path, data_only=True).active.iter_rows(values_only=True))
    except Exception as e:
        print(f"note: could not read {path.name}: {e}")
        return None


def shabbat_row(friday: dt.date):
    """(parasha, start, end) from zmanei_shabbat.xlsx for this Shabbat, matched by the
    Gregorian date (Saturday's d.m, else Friday's). None if there is no such row."""
    rows = read_sheet(SHABBAT_XLSX)
    if not rows:
        return None
    keys = [f"{d.day}.{d.month}" for d in (friday + dt.timedelta(days=1), friday)]
    for key in keys:
        for r in rows[1:]:
            if r and len(r) >= 5 and str(r[2]).strip() == key:
                start, end = cell_hhmm(r[3]), cell_hhmm(r[4])
                if start and end:
                    return str(r[0]), start, end
    print(f"note: no row for {' / '.join(keys)} in {SHABBAT_XLSX.name}; using yeshiva.org.il times")
    return None


def mincha_for(*names) -> str | None:
    """Last Shabbat mincha from MINCHA-TIME.xlsx (columns 'זמן מנחה', 'פרשה') for the parasha."""
    rows = read_sheet(MINCHA_XLSX)
    if not rows:
        return None
    head = [str(h or "").strip() for h in rows[0]]
    t_col = head.index("זמן מנחה") if "זמן מנחה" in head else 0
    p_col = head.index("פרשה") if "פרשה" in head else 1
    wanted = set()
    for n in names:
        wanted.add(norm_name(n))
        wanted.add(norm_name(str(n).split(" - ")[0]))
    wanted.discard("")
    for r in rows[1:]:
        if r and len(r) > max(t_col, p_col) and norm_name(r[p_col]) in wanted:
            t = cell_hhmm(r[t_col])
            if t:
                return t
    return None


# ---------- data ----------

def collect(friday: dt.date, last_mincha: str | None = None) -> dict:
    op = make_opener()
    fri = day_times(op, friday)
    sat = day_times(op, friday + dt.timedelta(days=1))

    sh = sat["shabat"]
    start = find(sh["times"], "כניסת שבת")
    end = find(sh["times"], "צאת שבת")
    end_rt = find(sh["times"], 'צאת שבת ר"ת')
    xl = shabbat_row(friday)
    if xl:
        xl_name, start, end = xl
    sunrise_sat = find(sat["times"], "הנץ החמה")
    sunset_fri = find(fri["times"], "שקיעה")
    sunset_sat = find(sat["times"], "שקיעה")

    name = sh["shabat_name"].strip()
    title = name if name.startswith(("שבת", "חג", "ראש", "יום", "פסח", "סוכות", "שבועות")) else f"פרשת {name}"

    if not last_mincha:
        last_mincha = mincha_for(name, xl_name if xl else "")

    return {
        "title": title,
        "heb_date": sat["date"]["heb"]["hebdate"].replace("  ", " "),
        "greg_fri": friday.strftime("%d/%m/%Y"),
        "greg_sat": (friday + dt.timedelta(days=1)).strftime("%d/%m/%Y"),
        "start": start,
        "end": end,
        "end_rt": end_rt,
        "sunset_fri": sunset_fri,
        "sunrise_sat": sunrise_sat,
        "sunset_sat": sunset_sat,
        "mincha_erev": add(start, MINCHA_EREV_OFFSET),
        "shacharit": SHACHARIT,
        "mincha_shabbat": MINCHA_SHABBAT_FIXED + [last_mincha or add(sunset_sat, -MINCHA_BEFORE_SUNSET)],
        "last_mincha_fixed": last_mincha is not None,
        "arvit": end,
    }


# ---------- rendering ----------

def row(label, value, note="", cls="val"):
    note_html = f'<span class="note">{html.escape(note)}</span>' if note else ""
    return (f'<tr><td class="lbl">{html.escape(label)}{note_html}</td>'
            f'<td class="{cls}">{value}</td></tr>')


def times_list(values):
    return " &nbsp;|&nbsp; ".join(
        f'<span class="t">{html.escape(v.split(" ", 1)[0])}</span>' +
        (f'<span class="sub"> {html.escape(v.split(" ", 1)[1])}</span>' if " " in v else "")
        for v in values)


def render_html(d: dict) -> str:
    mincha_vals = d["mincha_shabbat"]
    mincha_html = times_list(mincha_vals)
    shacharit_html = " &nbsp;|&nbsp; ".join(
        f'<span class="t">{html.escape(v.split(" ", 1)[0])}</span>' +
        (f'<span class="sub"> {html.escape(v.split(" ", 1)[1])}</span>' if " " in v else "")
        for v in d["shacharit"])

    shabbat_rows = "".join([
        row("כניסת השבת", d["start"], " הדלקת נרות"),
        row("שקיעה", d["sunset_fri"], " ערב שבת"),
        row("זריחה", d["sunrise_sat"], " שבת"),
        row("שקיעה", d["sunset_sat"], " שבת"),
        row("צאת השבת", d["end"]),
        row("צאת השבת לרבנו תם", d["end_rt"]),
    ])
    tefila_rows = "".join([
        row("מנחה ערב שבת", d["mincha_erev"]),
        row("שחרית", shacharit_html, cls="val multi"),
        row("מנחה שבת", mincha_html, cls="val multi"),
        row("ערבית מוצאי שבת", d["arvit"]),
    ])

    return f"""<!doctype html>
<html lang="he" dir="rtl"><head><meta charset="utf-8">
<title>זמני שבת - {html.escape(d['title'])}</title>
<style>
  @page {{ size: A4; margin: 16mm 18mm; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Segoe UI", "Noto Sans Hebrew", Arial, sans-serif; color: #1f2430;
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .page {{ border: 2px solid #b08d3c; border-radius: 14px; padding: 12mm 14mm 10mm;
          height: 258mm; overflow: hidden; display: flex; flex-direction: column; }}
  header {{ text-align: center; margin-bottom: 4mm; }}
  .place {{ font-size: 15pt; color: #6b5a2e; letter-spacing: .5px; }}
  h1 {{ font-size: 40pt; margin: 4mm 0 3mm; color: #1d3557; font-weight: 700; }}
  .date {{ font-size: 13pt; color: #555; }}
  .rule {{ width: 60%; margin: 7mm auto 0; border-top: 1.5px solid #b08d3c; }}
  h2 {{ font-size: 18pt; color: #1d3557; margin: 6mm 0 3mm; padding-bottom: 2mm;
        border-bottom: 1px solid #d9cba5; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 15pt; table-layout: fixed; }}
  td {{ padding: 2.2mm 2mm; border-bottom: 1px dotted #d6d6d6; vertical-align: baseline; }}
  td.lbl {{ width: 38%; font-weight: 600; white-space: nowrap; }}
  td.val {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
  td.multi {{ font-size: 13pt; }}
  .note, .sub {{ font-weight: 400; color: #777; font-size: 11.5pt; }}
  .note {{ margin-inline-start: 1.5mm; }}
  td.multi .sub {{ font-size: 10pt; }}
  .t {{ direction: ltr; unicode-bidi: isolate; font-weight: 600; }}
  footer {{ margin-top: auto; text-align: center; padding-top: 6mm; }}
  .shalom {{ font-size: 46pt; font-weight: 700; color: #b08d3c; line-height: 1.1; }}
  .src {{ font-size: 9pt; color: #999; margin-top: 2mm; }}
</style></head>
<body><div class="page">
  <header>
    <div class="place">זמני שבת · {TITLE_PLACE}</div>
    <h1>{html.escape(d['title'])}</h1>
    <div class="date">{html.escape(d['heb_date'])} &nbsp;·&nbsp; <span class="t" style="font-weight:400">{d['greg_fri']} – {d['greg_sat']}</span></div>
    <div class="rule"></div>
  </header>
  <section><h2>זמני השבת</h2><table>{shabbat_rows}</table></section>
  <section><h2>זמני תפילות</h2><table>{tefila_rows}</table></section>
  <footer>
    <div class="shalom">שבת שלום!</div>
    <div class="src">הזמנים לפי אתר ישיבה (yeshiva.org.il) עבור {PLACE_NAME}</div>
  </footer>
</div></body></html>"""


def find_browser() -> str | None:
    """Edge on Windows; on Linux (cloud runs) Chrome/Chromium, incl. Playwright's."""
    env = os.environ.get("BROWSER_PATH")
    if env and os.path.exists(env):
        return env
    for p in EDGE_PATHS:
        if os.path.exists(p):
            return p
    for name in ("microsoft-edge", "google-chrome", "google-chrome-stable",
                 "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    pw = sorted(Path.home().glob(".cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
    return str(pw[-1]) if pw else None


def html_to_pdf(html_path: Path, pdf_path: Path) -> Path:
    """Print to a fresh temp file, then move it into place. If pdf_path is locked
    (e.g. still open in a PDF viewer), write shabbat-...-2.pdf etc. instead.
    Returns the path actually written."""
    edge = find_browser()
    if not edge:
        raise RuntimeError("no Edge/Chrome/Chromium found; needed to print the PDF "
                           "(set BROWSER_PATH, or: pip install playwright && playwright install chromium)")
    extra = ["--no-sandbox"] if os.name != "nt" else []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_pdf = Path(tmp) / "out.pdf"
        subprocess.run([
            edge, "--headless", "--disable-gpu", "--no-first-run", *extra,
            f"--user-data-dir={Path(tmp) / 'profile'}", "--no-pdf-header-footer",
            f"--print-to-pdf={tmp_pdf}", html_path.as_uri(),
        ], check=True, timeout=120, capture_output=True)
        if not tmp_pdf.exists():
            raise RuntimeError("Edge did not produce the PDF")
        target, n = pdf_path, 1
        while True:
            try:
                shutil.move(str(tmp_pdf), str(target))
                return target
            except PermissionError:
                n += 1
                if n > 20:
                    raise
                target = pdf_path.with_stem(f"{pdf_path.stem}-{n}")
                print(f"note: {pdf_path.name} is open/locked; writing {target.name}")


def parse_hhmm(s: str) -> str:
    """'1730' -> '17:30'."""
    if len(s) != 4 or not s.isdigit() or int(s[:2]) > 23 or int(s[2:]) > 59:
        raise argparse.ArgumentTypeError(f"expected HHMM (e.g. 1730), got {s!r}")
    return f"{int(s[:2])}:{s[2:]}"


def parse_friday(s: str) -> dt.date:
    """'MM:DD' -> that Friday, in whichever year puts it closest to today."""
    try:
        mm, dd = (int(p) for p in s.split(":"))
        today = dt.date.today()
        friday = min((dt.date(y, mm, dd) for y in (today.year - 1, today.year, today.year + 1)),
                     key=lambda d: abs(d - today))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected MM:DD (e.g. 10:30), got {s!r}")
    if friday.weekday() != 4:
        raise argparse.ArgumentTypeError(f"{friday.strftime('%d/%m/%Y')} is not a Friday")
    return friday


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    when = ap.add_mutually_exclusive_group()
    when.add_argument("--date", help="YYYY-MM-DD in the target week (default: today)")
    when.add_argument("--friday", type=parse_friday, help="the Friday as MM:DD")
    ap.add_argument("--last-mincha", type=parse_hhmm,
                    help="last Shabbat mincha as HHMM (default: sunset - 30 min)")
    ap.add_argument("--out-dir", default=str(Path.home() / "Documents" / "ShabbatTimes"))
    ap.add_argument("--data-dir", default=str(DATA_DIR),
                    help="folder with zmanei_shabbat.xlsx and MINCHA-TIME.xlsx")
    ap.add_argument("--open", action="store_true", help="open the PDF when done")
    a = ap.parse_args()

    global SHABBAT_XLSX, MINCHA_XLSX
    SHABBAT_XLSX = Path(a.data_dir) / SHABBAT_XLSX.name
    MINCHA_XLSX = Path(a.data_dir) / MINCHA_XLSX.name

    if a.friday:
        friday = a.friday
    else:
        base = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
        friday = base + dt.timedelta(days=(4 - base.weekday()) % 7)

    data = collect(friday, a.last_mincha)
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"shabbat-{friday.isoformat()}"
    html_path = out_dir / f"{stem}.html"
    pdf_path = out_dir / f"{stem}.pdf"
    html_path.write_text(render_html(data), encoding="utf-8")
    pdf_path = html_to_pdf(html_path, pdf_path)
    html_path.unlink()

    print(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"PDF: {pdf_path}")
    if a.open:
        os.startfile(pdf_path)


if __name__ == "__main__":
    main()
