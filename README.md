# shabat-times-agent

Claude Code skill ושלם Make scenario שמפיקים דף PDF בעברית (עמוד אחד) עם זמני השבת וזמני התפילות. הזמנים הם עבור טלמון, מאתר [ישיבה](https://www.yeshiva.org.il) (בסקריפט המקומי) או Hebcal (ב-Make).

## ארכיטקטורה

**ראשי: Make scenario** (`make/`), כל יום שישי ב-08:00:
1. קורא את `zmanei_shabbat` ו-`MINCHA-TIME` (Google Sheets) מתיקיית Drive.
2. מושך זמנים מ-Hebcal.
3. Claude Haiku 5.5 בונה את ה-HTML לפי [make/haiku-prompt.md](make/haiku-prompt.md).
4. PDF.co ממיר ל-PDF, והקובץ נשמר בתיקיית Drive.

[make/scenario-blueprint.json](make/scenario-blueprint.json) הוא תיאור ה-scenario. ה-ids והקישורים מוחלפים ב-placeholders (`<...>`), ולכן צריך למלא אותם לפני ייבוא. ב-blueprint, שדה `content` של Claude הוא placeholder שמפנה ל-prompt; יש להדביק את הטקסט מ-`haiku-prompt.md`.

**גיבוי: סקריפט מקומי** (`scripts/`), עם Windows Task Scheduler.

## דרישות (סקריפט מקומי)

- Windows עם Microsoft Edge (משמש להפקת ה-PDF)
- Python 3.13 עם `openpyxl`

```powershell
pip install openpyxl
```

## התקנה

```powershell
git clone https://github.com/motyev-jpg/shabat-times-agent.git "$env:USERPROFILE\.claude\skills\shabbat-times"
```

## הרצה מקומית

ב-Claude Code: `/shabbat-times`

או ישירות:

```powershell
python -I "$env:USERPROFILE\.claude\skills\shabbat-times\scripts\make_shabbat_pdf.py" --open
```

כל האפשרויות מתועדות ב-[SKILL.md](SKILL.md).

## קבצי נתונים

- **Make:** שני הקבצים כ-Google Sheets באותה תיקייה ב-Drive, עם אותן עמודות.
- **מקומי:** `~/Documents/ShabbatTimes/zmanei_shabbat.xlsx` ו-`MINCHA-TIME.xlsx`. אם חסרים, הסקריפט משתמש בזמנים מאתר ישיבה ו-30 דקות לפני השקיעה.

## הרצה שבועית (מקומי)

`scripts/run_scheduled.ps1` מיועד ל-Windows Task Scheduler (יום שישי 08:00). הוא מדלג על ההרצה משישי ב-15:00 ועד סוף יום שבת. **חגים לא נבדקים** (גם לא ב-Make).

## הערות

- קואורדינטות Hebcal (31.9258 N, 35.1353 E, Dolev) הן של דולב (מקור: Wikipedia); השקיעה עשויה להיות שונה בדקה-שתיים מזו של ישיבה.
- כלל רבנו תם (שקיעה + 72 דקות) הוא הנחה שצריך לבדוק מול ישיבה.

## התאמה ליישוב אחר

הקבועים בראש `scripts/make_shabbat_pdf.py`: `PLACE_ID`, `PLACE_NAME`, `TITLE_PLACE`, וזמני התפילות. ב-Make: הקואורדינטות ב-URL של Hebcal ושם היישוב ב-prompt.
