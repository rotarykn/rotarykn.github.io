#!/usr/bin/env python3
"""One-off helper: list / delete events in the club Google Calendar that the site sync
did NOT create (no private extendedProperty src=rotarykn-site).

  python3 tools/gcal_cleanup.py            list them
  python3 tools/gcal_cleanup.py IDS_FILE   delete the event ids listed in IDS_FILE
                                           (ids carrying our marker are refused)
Deleted events go to Google Calendar's trash and can be restored there for 30 days.
"""
import json, os, sys
from urllib.parse import quote
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

MARK = 'rotarykn-site'
cred = service_account.Credentials.from_service_account_info(
    json.loads(os.environ['GOOGLE_SERVICE_ACCOUNT']), scopes=['https://www.googleapis.com/auth/calendar.events'])
s = AuthorizedSession(cred)
url = 'https://www.googleapis.com/calendar/v3/calendars/%s/events' % quote(os.environ['GCAL_ID'].strip(), safe='')

items, tok = [], None
while True:
    p = {'maxResults': 2500}
    if tok:
        p['pageToken'] = tok
    r = s.get(url, params=p)
    if r.status_code != 200:
        sys.exit('list failed %s: %s' % (r.status_code, r.text[:500]))
    j = r.json()
    items += j.get('items', [])
    tok = j.get('nextPageToken')
    if not tok:
        break

ours = [e for e in items if (e.get('extendedProperties', {}).get('private', {}).get('src') == MARK)]
other = [e for e in items if e not in ours]
start = lambda e: (e.get('start') or {}).get('dateTime') or (e.get('start') or {}).get('date') or ''
other.sort(key=start)
print('ours=%d other=%d' % (len(ours), len(other)))

if len(sys.argv) < 2:
    for e in other:
        print('EV\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s' % (
            e['id'], start(e), (e.get('end') or {}).get('dateTime') or (e.get('end') or {}).get('date') or '',
            e.get('summary', ''), e.get('colorId', '-'), e.get('eventType', ''),
            'R' if e.get('recurrence') or e.get('recurringEventId') else '-',
            (e.get('creator') or {}).get('email', '') + ' ' + e.get('created', '')[:10]))
    sys.exit(0)

ids = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
ok = {e['id'] for e in other}
n = 0
for i in ids:
    if i not in ok:
        print('SKIP (not a hand-added event):', i)
        continue
    r = s.delete(url + '/' + i)
    if r.status_code not in (200, 204, 410):
        sys.exit('delete %s failed %s: %s' % (i, r.status_code, r.text[:300]))
    n += 1
print('deleted %d' % n)
