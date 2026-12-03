#!/usr/bin/env python3
"""Write the site calendar into the club's Google Calendar (one way: site -> Google).

Runs in GitHub Actions after each sync (.github/workflows/gcal-sync.yml).
Needs:
  GOOGLE_SERVICE_ACCOUNT  repository secret: the service account's JSON key
  GCAL_ID                 repository secret or variable: the Google Calendar ID
                          (the calendar is shared with the service account as
                          「變更活動」/ "Make changes to events")

Events are matched by a stable id from tools/calendar_ics.events(). Events this script
created but that are no longer on the site are deleted. Events someone added by hand in
Google Calendar (without our marker) are left alone; edits to ours are overwritten.

Usage:  python3 tools/gcal_sync.py [index.html] [--dry-run]
"""
import json, os, sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from calendar_ics import SITE, cal_data, events  # noqa: E402

API = 'https://www.googleapis.com/calendar/v3/calendars/%s/events'
MARK = 'rotarykn-site'
TZ = 'Asia/Taipei'
# Google Calendar colorId per site category (closest of Google's 11 event colours).
COLOR = {'mtg': '9', 'dist': '7', 'svc': '4', 'spk': '1', 'fam': '6', 'club': '5', 'bod': '3',
         'sis': '10', 'joint': '9', 'visit': '2', 'job': '11', 'home': '8', 'talk': '5', 'off': '8'}


def body(v):
    if isinstance(v['start'], datetime):
        start = {'dateTime': v['start'].strftime('%Y-%m-%dT%H:%M:%S'), 'timeZone': TZ}
        end = {'dateTime': v['end'].strftime('%Y-%m-%dT%H:%M:%S'), 'timeZone': TZ}
        transp = 'opaque'
    else:
        start, end, transp = {'date': v['start'].isoformat()}, {'date': v['end'].isoformat()}, 'transparent'
    return {'id': v['id'], 'summary': v['summary'], 'description': v['description'],
            'location': v['location'], 'start': start, 'end': end, 'transparency': transp,
            'colorId': COLOR.get(v['cat'], '5'), 'status': 'confirmed',
            'source': {'title': '高雄北區扶輪社行事曆', 'url': SITE + '/#cal'},
            'extendedProperties': {'private': {'src': MARK, 'cat': v['cat']}}}


def same(want, have):
    def norm(t):
        t = dict(t or {})
        if 'dateTime' in t:
            # Google returns "2026-10-07T18:30:00+08:00"; compare the local wall time.
            return ('dt', t['dateTime'][:19])
        return ('d', t.get('date'))
    return (have.get('status') == 'confirmed'
            and all((have.get(k) or '') == (want.get(k) or '') for k in ('summary', 'description', 'location', 'colorId'))
            and (have.get('transparency') or 'opaque') == want['transparency']
            and norm(have.get('start')) == norm(want['start']) and norm(have.get('end')) == norm(want['end']))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    page = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'index.html')
    want = {v['id']: body(v) for v in events(cal_data(open(page, encoding='utf-8').read()))}

    cal_id = os.environ.get('GCAL_ID', '').strip()
    key = os.environ.get('GOOGLE_SERVICE_ACCOUNT', '').strip()
    if dry or not (cal_id and key):
        if not dry:
            print('::notice::GCAL_ID or GOOGLE_SERVICE_ACCOUNT is not set yet; skipping Google Calendar sync.')
        print('%d events on the site' % len(want))
        return

    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    from urllib.parse import quote
    cred = service_account.Credentials.from_service_account_info(
        json.loads(key), scopes=['https://www.googleapis.com/auth/calendar.events'])
    s = AuthorizedSession(cred)
    url = API % quote(cal_id, safe='')

    have, tok = {}, None
    while True:
        params = {'showDeleted': 'true', 'maxResults': 2500, 'privateExtendedProperty': 'src=' + MARK}
        if tok:
            params['pageToken'] = tok
        r = s.get(url, params=params)
        if r.status_code != 200:
            sys.exit('list failed %s: %s' % (r.status_code, r.text[:500]))
        j = r.json()
        for e in j.get('items', []):
            have[e['id']] = e
        tok = j.get('nextPageToken')
        if not tok:
            break

    add = upd = rm = keep = 0
    for eid, w in want.items():
        h = have.get(eid)
        if h is None:
            r = s.post(url, json=w)
            if r.status_code == 409:  # id used before (e.g. deleted outside our marker): overwrite it
                r = s.put(url + '/' + eid, json=w)
            add += 1
        elif same(w, h):
            keep += 1
            continue
        else:
            r = s.put(url + '/' + eid, json=w)
            upd += 1
        if r.status_code not in (200, 201):
            sys.exit('write %s failed %s: %s' % (eid, r.status_code, r.text[:500]))
    for eid, h in have.items():
        if eid not in want and h.get('status') != 'cancelled':
            r = s.delete(url + '/' + eid)
            if r.status_code not in (200, 204, 410):
                sys.exit('delete %s failed %s: %s' % (eid, r.status_code, r.text[:500]))
            rm += 1
    print('Google Calendar: %d added, %d updated, %d removed, %d unchanged' % (add, upd, rm, keep))


if __name__ == '__main__':
    main()
