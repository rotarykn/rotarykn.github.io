/**
 * 高雄北區扶輪社 線上入社申請書 — Google Apps Script
 *
 * Paste this into Extensions > Apps Script of a private Google Sheet owned by
 * the club account, then Deploy > New deployment > Web app
 * (Execute as: Me, Who has access: Anyone). Put the web app URL into
 * ENDPOINT in join/index.html. Submissions live only in that Sheet; nothing
 * is stored on the public website or in the GitHub repository.
 */
var SHEET_NAME = '入社申請';
var NOTIFY_EMAIL = ''; // empty = the club account that owns this script

var COLS = [
  ['ts', '送出時間'], ['name', '中文姓名'], ['birth', '出生日期'], ['ename', '英文姓名'],
  ['nick', '英文社名'], ['bplace', '出生地'], ['edu', '學歷'], ['past', '曾為扶輪社友'],
  ['pastclub', '原屬扶輪社'], ['ri', 'RI社籍ID'], ['cls', '職業類別'], ['org', '服務單位'],
  ['title', '職稱'], ['otel', '辦公電話'], ['oaddr', '辦公地址'], ['addr', '通訊地址'],
  ['mobile', '行動電話'], ['htel', '住家電話'], ['fax', '傳真'], ['email', 'E-mail'],
  ['sp', '配偶姓名'], ['spbirth', '配偶出生日期'], ['spmobile', '配偶行動電話'], ['wed', '結婚日期'],
  ['kids', '子女姓名/生日'], ['intro', '介紹人'], ['agree', '個資同意'],
  // filled in by the secretariat
  ['_s1', '見習日期①'], ['_s2', '見習日期②'], ['_s3', '見習日期③'], ['_in', '授證入社日期'],
  ['_st', '處理狀態'], ['_note', '秘書處備註']
];

function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
  if (sh.getLastRow() === 0) {
    sh.appendRow(COLS.map(function (c) { return c[1]; }));
    sh.setFrozenRows(1);
    sh.getRange(1, 1, 1, COLS.length).setFontWeight('bold').setBackground('#f2b83a');
  }
  return sh;
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function clean_(v) {
  v = String(v == null ? '' : v).slice(0, 1000);
  return /^[=+\-@]/.test(v) ? "'" + v : v; // stop spreadsheet formula injection
}

function doPost(e) {
  try {
    var d = JSON.parse(e.postData.contents);
    if (d.web) return out_({ ok: true }); // spam trap
    if (!d.name || !d.mobile || !d.email || d.agree !== '同意') return out_({ ok: false, error: 'missing' });
    var lock = LockService.getScriptLock();
    lock.waitLock(20000);
    try {
      d.ts = Utilities.formatDate(new Date(), 'Asia/Taipei', 'yyyy/MM/dd HH:mm');
      d._st = '新申請';
      sheet_().appendRow(COLS.map(function (c) { return clean_(d[c[0]]); }));
    } finally { lock.releaseLock(); }
    var to = NOTIFY_EMAIL || Session.getEffectiveUser().getEmail();
    MailApp.sendEmail(to, '【入社申請】' + d.name + '（' + (d.org || '') + '）',
      '網站收到一份新的入社申請：\n\n姓名：' + d.name + '\n服務單位：' + (d.org || '') +
      '\n介紹人：' + (d.intro || '（未填）') + '\n\n完整資料請開啟試算表：\n' +
      SpreadsheetApp.getActiveSpreadsheet().getUrl());
    return out_({ ok: true });
  } catch (err) {
    return out_({ ok: false, error: 'server' });
  }
}

function doGet() {
  return out_({ ok: true, service: 'rotarykn-join' });
}

// Run once from the editor: creates the header row and asks for permissions.
function setup() {
  sheet_();
  Logger.log('mail quota: ' + MailApp.getRemainingDailyQuota());
}
