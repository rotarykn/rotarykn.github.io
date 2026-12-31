#!/usr/bin/env python3
"""Calendar subscription feed for the public site.

build.py calls add_calendar(t, out): it writes calendar.ics from the page's
<script id="cal-data"> and adds a 「訂閱到 Google 日曆」 bar under the calendar title.

Run on its own to refresh an already built copy:  python3 tools/calendar_ics.py .
"""
import hashlib, json, os, re, sys
from urllib.parse import quote
from datetime import date, datetime, timedelta, timezone

SITE = 'https://rotarykn.github.io'
FEED = SITE + '/calendar.ics'
CALNAME = '高雄北區扶輪社行事曆'
# The club's public Google Calendar that tools/gcal_sync.py writes to. When set, the
# 「訂閱到 Google 日曆」 button adds that calendar (updates within minutes) instead of calendar.ics.
GCAL_PUBLIC_ID = 'rotarykn.d3510@gmail.com'

# Same labels and keyword rules as the page's CATN / calCat().
CATN = {'dist': '地區活動', 'svc': '社區服務', 'spk': '專題演講', 'fam': '眷屬聯誼', 'club': '社內活動',
        'bod': '理事會議', 'sis': '姐妹社交流', 'joint': '聯合例會', 'visit': '職業參訪', 'job': '職業介紹',
        'home': '家庭訪問', 'talk': '懇談會', 'mtg': '例會時間', 'off': '休會'}
RULES = [('off', r'休會'), ('joint', r'聯合例會'), ('dist', r'地區|總監|PETS|CLLS|世界年會|聯席會議|DMS|DRFS|GMS'),
         ('club', r'新舊任社長交接|就職典禮'), ('sis', r'姐妹社|釜山|三RC|西門社'), ('joint', r'社授證|社慶'),
         ('bod', None), ('talk', r'懇談會'), ('job', r'職業介紹|職業分享'), ('home', r'家庭訪問|家訪'),
         ('visit', r'職業參觀|職業參訪|參訪|參觀'), ('svc', r'社區服務|捐贈|捐助|捐血|義診|淨灘|植樹|公益'),
         ('spk', r'專題演講|演講|講座'), ('fam', r'眷屬|家庭日|旅遊|親睦|高球|聯誼|團拜'), ('mtg', r'例會時間')]


def cal_cat(x):
    if x.get('k') in CATN:
        return x['k']
    t = x.get('t') or ''
    for k, rx in RULES:
        if k == 'bod':
            if re.search(r'理事會|籌備會', t) and not re.search(r'演講', t):
                return k
        elif re.search(rx, t):
            return k
    return 'club'


def cal_times(x, d):
    """(start, end) as 'HH:MM' strings, or None for an all-day event. Mirrors calTime()."""
    src = x.get('tm') or ''
    if not src:
        m = re.search(r'(?:^|[^\d])([0-2]?\d)[:：]([0-5]\d)(?:\s*[~～\-–]\s*([0-2]?\d)[:：]([0-5]\d))?', x.get('t') or '')
        if m:
            return ('%02d:%s' % (int(m.group(1)), m.group(2)),
                    '%02d:%s' % (int(m.group(3)), m.group(4)) if m.group(3) else None)
        if d.weekday() == 2 and cal_cat(x) != 'off' and re.search(r'漢來|金冠', x.get('p') or ''):
            return ('18:30', None)
        return None
    m = re.search(r'([0-2]?\d)[:：]([0-5]\d)(?:\s*[~～\-–]\s*([0-2]?\d)[:：]([0-5]\d))?', src)
    if not m:
        return None
    return ('%02d:%s' % (int(m.group(1)), m.group(2)),
            '%02d:%s' % (int(m.group(3)), m.group(4)) if m.group(3) else None)


def esc(s):
    return s.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r', '').replace('\n', '\\n')


def fold(line):
    out, b = [], line.encode('utf-8')
    while len(b) > 75:
        cut = 75 if not out else 74
        while (b[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(b[:cut].decode('utf-8'))
        b = b[cut:]
    out.append(b.decode('utf-8'))
    return '\r\n '.join(out)


def ymd(s):
    try:
        return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
    except (ValueError, TypeError):
        return None


def events(cal):
    """The calendar as a list of dicts shared by calendar.ics and the Google Calendar sync.

    id: stable 20-char hex id (valid as a Google Calendar event id); start/end: date (all-day,
    end exclusive) or naive datetime in Asia/Taipei.
    """
    out, seen = [], {}
    for x in cal.get('ev') or []:
        d = ymd(x.get('d') or '')
        if not d or x.get('tbd'):
            continue
        t = (x.get('t') or '').strip()
        head = re.sub(r'^節目\s*[：:]\s*', '', t.split('\n')[0]).strip() or '活動'
        k = cal_cat(x)
        key = '%s|%s|%s' % (x['d'], k, head)
        seen[key] = seen.get(key, 0) + 1
        eid = hashlib.sha1(('%s|%d' % (key, seen[key])).encode('utf-8')).hexdigest()[:20]
        summary = re.sub(r'^\s*[0-2]?\d[:：][0-5]\d\s*|\s*[0-2]?\d[:：][0-5]\d\s*$', '', head) or head
        if k == 'mtg':
            summary = '例會' + ('（第%s次）' % x['no'] if x.get('no') else '') + ('：' + head if head not in ('待公告', '例會時間') else '')
        elif k == 'off' and '休會' not in summary:
            summary = '休會：' + summary
        desc = ['分類：' + CATN[k]]
        if x.get('no'):
            desc.append('例會次數：第%s次' % x['no'])
        if t:
            desc.append(t)
        if x.get('dr'):
            desc.append('服裝：' + x['dr'].strip())
        desc.append('網站行事曆：' + SITE + '/#cal')
        e = ymd(x.get('e') or '')
        tm = None if (e and e > d) else cal_times(x, d)
        if tm:
            sh, sm = map(int, tm[0].split(':'))
            start = datetime(d.year, d.month, d.day, min(sh, 23), sm)
            end = None
            if tm[1]:
                eh, em = map(int, tm[1].split(':'))
                end = datetime(d.year, d.month, d.day, min(eh, 23), em)
            if not end or end <= start:
                end = start + timedelta(hours=2)
        else:
            start, end = d, (e if (e and e > d) else d) + timedelta(days=1)
        out.append({'id': eid, 'cat': k, 'summary': summary, 'description': '\n'.join(desc),
                    'location': (x.get('p') or '').strip(), 'start': start, 'end': end})
    return out


def build_ics(cal):
    now = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//rotarykn.github.io//calendar//ZH-TW', 'CALSCALE:GREGORIAN',
         'METHOD:PUBLISH', 'X-WR-CALNAME:' + CALNAME, 'X-WR-TIMEZONE:Asia/Taipei',
         'X-WR-CALDESC:' + esc(cal.get('title') or CALNAME), 'REFRESH-INTERVAL;VALUE=DURATION:PT6H',
         'X-PUBLISHED-TTL:PT6H',
         'BEGIN:VTIMEZONE', 'TZID:Asia/Taipei', 'BEGIN:STANDARD', 'DTSTART:19700101T000000',
         'TZOFFSETFROM:+0800', 'TZOFFSETTO:+0800', 'TZNAME:CST', 'END:STANDARD', 'END:VTIMEZONE']
    evs = events(cal)
    for v in evs:
        L += ['BEGIN:VEVENT', 'UID:' + v['id'] + '@rotarykn.github.io', 'DTSTAMP:' + now]
        if isinstance(v['start'], datetime):
            L += ['DTSTART;TZID=Asia/Taipei:' + v['start'].strftime('%Y%m%dT%H%M%S'),
                  'DTEND;TZID=Asia/Taipei:' + v['end'].strftime('%Y%m%dT%H%M%S')]
        else:
            L += ['DTSTART;VALUE=DATE:' + v['start'].strftime('%Y%m%d'),
                  'DTEND;VALUE=DATE:' + v['end'].strftime('%Y%m%d'), 'TRANSP:TRANSPARENT']
        L += ['SUMMARY:' + esc(v['summary']), 'DESCRIPTION:' + esc(v['description']), 'CATEGORIES:' + esc(CATN[v['cat']])]
        if v['location']:
            L.append('LOCATION:' + esc(v['location']))
        L += ['URL:' + SITE + '/#cal', 'END:VEVENT']
    L.append('END:VCALENDAR')
    return '\r\n'.join(fold(l) for l in L) + '\r\n', len(evs)


def cal_data(t):
    m = re.search(r'<script type="application/json" id="cal-data">(.*?)</script>', t, re.S)
    if not m:
        sys.exit('build: could not find cal-data')
    return json.loads(m.group(1).replace('<\\/', '</'))


SUB_BAR = (
    '<style id="calsubscribe">'
    '#cal .calsubs{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;margin:-12px 0 22px;font-size:14px;color:var(--mute)}'
    '#cal .calsubs a,#cal .calsubs button{display:inline-flex;align-items:center;gap:6px;padding:7px 14px;border-radius:999px;'
    'border:1px solid currentColor;font:inherit;font-weight:600;text-decoration:none;cursor:pointer;background:transparent;color:var(--k-mtg)}'
    '#cal .calsubs a.gcal{background:var(--k-mtg);border-color:var(--k-mtg);color:#fff}'
    '#cal .calsubs details{flex-basis:100%;line-height:1.7}'
    '#cal .calsubs summary{cursor:pointer;width:max-content;max-width:100%}'
    '#cal .calsubs ol{margin:6px 0 0;padding-left:1.4em}'
    '#cal .calsubs code{word-break:break-all;font-size:13px}'
    '</style>'
    '<div class="calsubs">'
    '<a class="gcal" href="https://calendar.google.com/calendar/render?cid=' + (quote(GCAL_PUBLIC_ID, safe='') if GCAL_PUBLIC_ID else FEED.replace('https://', 'webcal://')) + '" target="_blank" rel="noopener">📅 訂閱到 Google 日曆</a>'
    '<a href="' + FEED.replace('https://', 'webcal://') + '">iPhone／Outlook 訂閱</a>'
    '<button type="button" onclick="(function(b){var u=\'' + FEED + '\';'
    'function ok(){b.textContent=\'✓ 已複製\';setTimeout(function(){b.textContent=\'複製訂閱網址\'},2000)}'
    'if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(u).then(ok,function(){prompt(\'訂閱網址\',u)})}else{prompt(\'訂閱網址\',u)}})(this)">複製訂閱網址</button>'
    '<details><summary>怎麼訂閱？</summary><ol>'
    '<li>用<b>電腦</b>按「📅 訂閱到 Google 日曆」，登入自己的 Google 帳號後按「新增」。</li>'
    '<li>或在 Google 日曆左側「其他日曆」旁按 ＋ →「透過網址新增」，貼上 <code>' + FEED + '</code>。</li>'
    '<li>完成後手機上的 Google 日曆會自動出現「' + CALNAME + '」（若沒看到，到 App 設定裡把這個日曆的「同步處理」打開）。</li>'
    '<li>iPhone 內建行事曆：用手機按「iPhone／Outlook 訂閱」→「訂閱」即可。</li>'
    '</ol>' + ('用「📅 訂閱到 Google 日曆」按鈕加入的，網站更新後幾分鐘內就會同步；用網址訂閱的（第 2、4 項）要過幾小時到一天才會更新。' if GCAL_PUBLIC_ID else '網站行事曆更新後，Google 日曆通常要過幾小時到一天才會自動更新。') + '</details>'
    '</div>'
)


def add_calendar(t, out):
    ics, n = build_ics(cal_data(t))
    with open(os.path.join(out, 'calendar.ics'), 'w', encoding='utf-8', newline='') as f:
        f.write(ics)
    if 'id="calsubscribe"' in t:
        t, c = re.subn(r'<style id="calsubscribe">.*?</details></div>', lambda mm: SUB_BAR, t, count=1, flags=re.S)
        if c != 1:
            sys.exit('build: could not replace the calendar subscribe bar')
    else:
        new, c = re.subn(r'(<h2>年度行事曆</h2><p class="calsub">.*?</p>)', lambda mm: mm.group(1) + SUB_BAR, t, count=1, flags=re.S)
        if c != 1:
            sys.exit('build: could not find calendar title (calsub)')
        t = new
    print('calendar.ics: %d events' % n)
    return t


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    p = os.path.join(out, 'index.html')
    t = add_calendar(open(p, encoding='utf-8').read(), out)
    open(p, 'w', encoding='utf-8').write(t)
