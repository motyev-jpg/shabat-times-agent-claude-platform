/**
 * Shabbat PDF upload endpoint (Google Apps Script web app).
 * Receives the weekly PDF from the Claude agent and saves it to the Drive folder
 * "shabt-times-claude-platform".
 *
 * Setup: Project Settings -> Script properties -> add SHARED_KEY (the secret the agent sends).
 * Deploy: Deploy -> New deployment -> Web app, Execute as: Me, Who has access: Anyone.
 *
 * Request: POST JSON {"key": "...", "filename": "shabbat-YYYY-MM-DD.pdf", "data_b64": "<base64 PDF>"}
 * Response: JSON {"ok": true, "name": ..., "url": ...} or {"ok": false, "error": ...}
 */
const FOLDER_ID = '1wkqW5ytKJjWj68PGNwZ-hyssEJCQwaFi';

function doPost(e) {
  try {
    const body = JSON.parse(e.postData.contents);
    const key = PropertiesService.getScriptProperties().getProperty('SHARED_KEY');
    if (!key || body.key !== key) return out_({ ok: false, error: 'unauthorized' });

    let name = String(body.filename || '');
    if (!/^shabbat-\d{4}-\d{2}-\d{2}\.pdf$/.test(name)) return out_({ ok: false, error: 'bad filename' });

    const bytes = Utilities.base64Decode(String(body.data_b64 || ''));
    if (bytes.length < 1000 || bytes.length > 5 * 1024 * 1024) return out_({ ok: false, error: 'bad size' });

    const folder = DriveApp.getFolderById(FOLDER_ID);
    const base = name.replace(/\.pdf$/, '');
    for (let n = 2; folder.getFilesByName(name).hasNext(); n++) name = base + '-' + n + '.pdf';

    const file = folder.createFile(Utilities.newBlob(bytes, 'application/pdf', name));
    return out_({ ok: true, name: name, url: file.getUrl() });
  } catch (err) {
    return out_({ ok: false, error: String(err) });
  }
}

/** Run once from the editor to grant Drive access before deploying. */
function authorize() {
  Logger.log(DriveApp.getFolderById(FOLDER_ID).getName());
}

function out_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
