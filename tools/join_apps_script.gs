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
  ['_st', '處理狀態'], ['_note', '秘書處備註'], ['_doc', 'Word申請書']
];

function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
  if (sh.getLastRow() === 0) {
    sh.appendRow(COLS.map(function (c) { return c[1]; }));
    sh.setFrozenRows(1);
  }
  if (sh.getRange(1, COLS.length).getValue() !== COLS[COLS.length - 1][1]) {
    sh.getRange(1, 1, 1, COLS.length).setValues([COLS.map(function (c) { return c[1]; })]);
  }
  sh.getRange(1, 1, 1, COLS.length).setFontWeight('bold').setBackground('#f2b83a');
  return sh;
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function clean_(v) {
  v = String(v == null ? '' : v).slice(0, 1000);
  if (/^[=+\-@]/.test(v)) return "'" + v; // stop spreadsheet formula injection
  if (/^[\d\s()#-]+$/.test(v) && !/^\d{4}-\d{2}-\d{2}$/.test(v)) return "'" + v; // keep phone numbers' leading 0
  return v;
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

// ---------- 匯出 Word 申請書（照原本紙本格式） ----------
var TEMPLATE_ID = '1oK4QzqdfphTYi_iOC4Tt0TLBxntaJztm'; // Word 檔「入社申請書範本（請勿刪除）.docx」，內含 {{欄位}} 記號
var WORD_FOLDER = '入社申請書（Word）';

function onOpen() {
  SpreadsheetApp.getUi().createMenu('秘書處工具')
    .addItem('匯出選取那一列為 Word 申請書', 'exportSelected')
    .addItem('匯出最新一筆為 Word 申請書', 'exportLatest')
    .addToUi();
}

function exportSelected() {
  var sh = sheet_(), r = sh.getActiveRange() ? sh.getActiveRange().getRow() : 0;
  if (SpreadsheetApp.getActiveSheet().getName() !== SHEET_NAME || r < 2) {
    SpreadsheetApp.getUi().alert('請先到「' + SHEET_NAME + '」分頁，點選要匯出的那一位申請人（任一格），再按一次。');
    return;
  }
  showDone_(exportRow_(r));
}

function exportLatest() {
  var sh = sheet_();
  if (sh.getLastRow() < 2) { SpreadsheetApp.getUi().alert('目前還沒有申請資料。'); return; }
  showDone_(exportRow_(sh.getLastRow()));
}

function ymd_(v) {
  var m = String(v || '').match(/(\d{4})\D+(\d{1,2})\D+(\d{1,2})/);
  return m ? [+m[1], +m[2], +m[3]] : null;
}
function full_(v, blank) {
  var a = ymd_(v);
  return a ? a[0] + '年' + a[1] + '月' + a[2] + '日' : (v ? String(v) : blank);
}

function exportRow_(r) {
  var sh = sheet_(), vals = sh.getRange(r, 1, 1, COLS.length).getDisplayValues()[0], d = {};
  COLS.forEach(function (c, i) { d[c[0]] = vals[i]; });
  var B = '年   月   日', club = String(d.pastclub || '').replace(/扶輪社$/, '');
  d.birth = full_(d.birth, B); d.spbirth = full_(d.spbirth, B); d.wed = full_(d.wed, B);
  d.pastline = d.past === '是' ? '■是，原為' + (club || '__________') + '扶輪社□否' : '□是，原為__________扶輪社■否';
  d.kids = String(d.kids || '').split(/\r?\n/).filter(String).join('；');
  var s = [d._s1, d._s2, d._s3].map(ymd_), y = (s.filter(Boolean)[0] || [])[0];
  d.visitline = '於西元 ' + (y || '    ') + ' 年' + ['①', '②', '③'].map(function (c, i) {
    return c + (s[i] ? ' ' + s[i][1] + ' 月 ' + s[i][2] + ' 日' : '   月   日');
  }).join('、') + '見習共計三次';
  var a = ymd_(d._in);
  d.inline = '於西元 ' + (a ? a[0] + ' 年 ' + a[1] + ' 月 ' + a[2] + ' 日' : '        年     月     日') + ' 授證入社';
  d.filled = full_(d.ts, B) + '填';

  var folders = DriveApp.getFoldersByName(WORD_FOLDER);
  var folder = folders.hasNext() ? folders.next() : DriveApp.createFolder(WORD_FOLDER);
  var stamp = (ymd_(d.ts) || []).map(function (n) { return n < 10 ? '0' + n : n; }).join('');
  var name = '入社申請書_' + (d.name || '未填姓名') + (stamp ? '_' + stamp : '');
  // Fill the original Word file directly (unzip, replace {{key}} in document.xml, zip) so the layout stays exactly the same.
  var esc = function (v) { return String(v == null ? '' : v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); };
  var parts = Utilities.unzip(DriveApp.getFileById(TEMPLATE_ID).getBlob().setContentType('application/zip'));
  var out = parts.map(function (b) {
    if (b.getName() !== 'word/document.xml') return b;
    var xml = b.getDataAsString('UTF-8').replace(/\{\{([a-z_]+)\}\}/g, function (m, k) { return esc(d[k]); });
    return Utilities.newBlob(xml, 'application/xml', 'word/document.xml');
  });
  var blob = Utilities.zip(out, name + '.docx')
    .setContentType('application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  var file = folder.createFile(blob);
  var col = COLS.length; // Word申請書
  sh.getRange(r, col).setValue(file.getUrl());
  return { name: name, url: file.getUrl(), dl: 'https://drive.google.com/uc?export=download&id=' + file.getId() };
}

function showDone_(f) {
  var h = HtmlService.createHtmlOutput(
    '<div style="font:15px sans-serif;line-height:1.8">已匯出：<b>' + f.name + '.docx</b><br>' +
    '<a href="' + f.dl + '" target="_blank">⬇ 下載 Word 檔</a>　｜　<a href="' + f.url + '" target="_blank">在雲端硬碟開啟</a><br>' +
    '<span style="color:#666;font-size:13px">檔案存在雲端硬碟「' + WORD_FOLDER + '」資料夾，連結也記在這一列最右邊。</span></div>'
  ).setWidth(460).setHeight(150);
  SpreadsheetApp.getUi().showModalDialog(h, 'Word 申請書');
}
