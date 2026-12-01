# Haiku prompt (Make module "Create a Prompt", model claude-haiku-5-5)

Inputs mapped into the prompt: the CSV export of `zmanei_shabbat` (module 1), the CSV export of `MINCHA-TIME` (module 2), Hebcal zmanim JSON for Friday (module 3) and Saturday (module 4).

```
Create ONE A4 page as a complete HTML document (<!doctype html>, <html lang="he" dir="rtl">, UTF-8, inline CSS, @page size A4 with 16mm margins, the page must fit on one sheet). Output ONLY the HTML, no commentary.

DATA
Sheet zmanei_shabbat, CSV with header on row 2 (columns: parasha, Hebrew date, Gregorian d.m, candle lighting, end of Shabbat):
{{1.data}}

Sheet MINCHA-TIME, CSV (columns: last mincha time, parasha):
{{2.data}}

Hebcal zmanim for Friday (JSON, use times.sunset): {{3.data}}
Hebcal zmanim for Saturday (JSON, use times.sunset and times.sunrise): {{4.data}}

RULES
1. Saturday = the day after Friday, where Friday is the date in Hebcal Friday JSON. Saturday's Gregorian d.m is the match key (no leading zeros, e.g. 28.11). Find the zmanei_shabbat row whose Gregorian d.m equals Saturday's d.m; if none, use Friday's d.m. Take the parasha, candle lighting and end of Shabbat from that row.
2. Title: the parasha name with the prefix "פרשת " (if the name starts with "שבת" or "חג" use it as-is).
3. Last Shabbat mincha: the MINCHA-TIME row for this parasha (ignore "פרשת" and hyphens when matching). If none, use Saturday sunset minus 30 minutes.
4. Erev Shabbat mincha = candle lighting + 5 minutes.
5. Rabbeinu Tam end of Shabbat = Saturday sunset + 72 minutes.
6. Fixed times: Shacharit 6:20 | 8:00 | 8:45 (בבית הספר). Shabbat mincha 13:00 | 13:15 (ספרדי) | 14:00 | then the last mincha.
7. Show in Hebrew: header "זמני שבת · דולב", title (large), Gregorian Friday–Saturday dates in dd/mm/yyyy.
8. Sections: "זמני השבת" with rows: כניסת השבת (candle lighting), שקיעה ערב שבת (Friday sunset), זריחה שבת (Saturday sunrise), שקיעה שבת (Saturday sunset), צאת השבת (end), צאת השבת לרבנו תם. "זמני תפילות" with rows: מנחה ערב שבת, שחרית, מנחה שבת, ערבית מוצאי שבת (= end of Shabbat).
9. Footer: large "שבת שלום!" and small note "הזמנים לפי אתר ישיבה (yeshiva.org.il) עבור טלמון". Use times as H:MM (e.g. 16:18), no seconds.
```

Notes for maintainers:
- Hebcal coordinates (31.9 N, 35.0 E) are an approximation of Talmon. Sunset may differ from yeshiva.org.il by a minute or two.
- The Rabbeinu Tam rule (+72 minutes) is an assumption; check it against yeshiva.org.il once.
- The MINCHA-TIME sheet only has the parashot from Vayera to Vayigash; other parashot use the sunset fallback.
