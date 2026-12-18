/**
 * Free tools sign-up collector for evolifeval.com/free
 *
 * Paste this into Extensions > Apps Script of a private Google Sheet and
 * deploy it as a web app (see README.md). Each sign-up:
 *   1. adds a row to the "Signups" tab of the Sheet (private to you),
 *   2. emails the visitor the five download links,
 *   3. emails you when the visitor says they are a Head / Director / VP.
 */

/* Alerts go to the Gmail account that owns this script. Visitor replies go
   to REPLY_TO: leave it empty (replies come to this Gmail) until mail for
   sreejith@evolifeval.com is working, then set it to that address. */
const OWNER = Session.getEffectiveUser().getEmail();
const REPLY_TO = '';
/* Every email the script sends is also copied (blind) to this address. */
const COPY_TO = 'sreejisworld@gmail.com';
const SITE = 'https://evolifeval.com/free/';
const SEND_VISITOR_EMAIL = true;
const ALERT_ON_HEADS = true;
const FREE_MAIL = /@(gmail|googlemail|yahoo|outlook|hotmail|live|icloud|me|aol|proton|protonmail)\./i;

function doPost(e) {
  const p = (e && e.parameter) || {};
  const email = String(p.email || '').trim().slice(0, 200);
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return ContentService.createTextOutput('bad email');
  }
  const clean = function (v) { return String(v || '').trim().slice(0, 300); };
  const domain = email.split('@')[1].toLowerCase();
  const company = FREE_MAIL.test(email) ? '(personal email)' : domain;

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const sheet = getSheet_();
    const seen = sheet.getRange(2, 2, Math.max(sheet.getLastRow() - 1, 1), 1)
      .getValues().some(function (r) { return String(r[0]).toLowerCase() === email.toLowerCase(); });
    sheet.appendRow([
      new Date(), email, clean(p.name), clean(p.area), clean(p.level),
      company, clean(p.source), clean(p.referrer), seen ? 'repeat' : 'new'
    ]);
    if (seen) return ContentService.createTextOutput('ok');
  } finally {
    lock.releaseLock();
  }

  try {
  if (SEND_VISITOR_EMAIL) {
    const hi = clean(p.name) ? 'Hi ' + clean(p.name) + ',' : 'Hi,';
    MailApp.sendEmail({
      to: email,
      replyTo: REPLY_TO || OWNER,
      bcc: COPY_TO,
      name: 'Sreejith Kanhirangadan',
      subject: 'Your free AI-in-GxP tools',
      body: hi + '\n\nHere are your five free tools:\n\n'
        + 'AI Use Sort: ' + SITE + 'AI-Use-Sort.pdf\n'
        + 'AI Draft Review Checklist: ' + SITE + 'AI-Draft-Review-Checklist.pdf\n'
        + 'Test Script Assistant: ' + SITE + 'Test-Script-Assistant-Template.pdf\n'
        + 'Risk Sorting Sheet: ' + SITE + 'Risk-Sorting-Sheet.pdf\n'
        + 'Test Script Evidence Rules: ' + SITE + 'Test-Script-Evidence-Rules.pdf\n\n'
        + 'Each one ends with a "Make it your own" page, so you can fit it '
        + 'to your SOPs and your risk approach.\n\n'
        + 'For more tools like these and what I am learning about AI in GxP, '
        + 'follow me on LinkedIn: '
        + 'https://www.linkedin.com/in/sreejith-kanhirangadan-csv-advisor/\n\n'
        + 'Reply to this email if you have a question. I read every one.\n\n'
        + 'Sreejith\nevolifeval.com'
    });
  }

  if (ALERT_ON_HEADS && /head|director|vp/i.test(clean(p.level))) {
    MailApp.sendEmail({to: OWNER, cc: COPY_TO === OWNER ? '' : COPY_TO,
      subject: 'Free tools sign-up: ' + clean(p.level), body: email + '\n' + clean(p.name) + '\n' + clean(p.area) + '\n'
      + company + '\nsource: ' + clean(p.source) + '\nreferrer: ' + clean(p.referrer)});
  }
  } catch (err) {
    /* daily email quota reached: the row is already saved */
  }
  return ContentService.createTextOutput('ok');
}

function getSheet_() {
  /* Works whether the script was made from a Sheet or on its own: with no
     Sheet attached, it creates "EvoLV free tools sign-ups" in your Drive
     once and remembers it. */
  const props = PropertiesService.getScriptProperties();
  let ss = null;
  try { ss = SpreadsheetApp.getActiveSpreadsheet(); } catch (err) {}
  if (!ss) {
    const id = props.getProperty('SHEET_ID');
    ss = id ? SpreadsheetApp.openById(id)
            : SpreadsheetApp.create('EvoLV free tools sign-ups');
    props.setProperty('SHEET_ID', ss.getId());
  }
  let sheet = ss.getSheetByName('Signups');
  if (!sheet) {
    sheet = ss.insertSheet('Signups');
    sheet.appendRow(['Time', 'Email', 'Name', 'Area', 'Level',
      'Company (email domain)', 'Source', 'Came from', 'New or repeat']);
    sheet.setFrozenRows(1);
  }
  return sheet;
}

/** Run once from the editor to approve permissions and send yourself a test. */
function testSetup() {
  getSheet_();
  Logger.log('Sign-ups sheet: ' + SpreadsheetApp.openById(
    PropertiesService.getScriptProperties().getProperty('SHEET_ID')
    || SpreadsheetApp.getActiveSpreadsheet().getId()).getUrl());
  doPost({parameter: {email: OWNER, name: 'Test', area: 'CSV / validation',
    level: 'Head / Director / VP', source: 'test'}});
}
