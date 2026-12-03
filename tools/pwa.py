#!/usr/bin/env python3
"""Make the public site installable as a phone app (PWA).

build.py calls add_pwa() on every sync, so the tags survive when index.html is
regenerated from the claude.ai artifact. The icons in app/ are fixed files that
the sync never touches; this script (re)writes manifest.webmanifest and sw.js.

Run on its own to refresh an already built copy:  python3 tools/pwa.py .

The service worker is network-first: members always get the newest page when
they are online, and only see the last saved copy when there is no connection.
"""
import json, os, re, sys

NAME = '高雄北區扶輪社'
THEME = '#0a1a3f'
# Bump when sw.js changes, so phones pick up the new worker.
SW_VERSION = 'v1'

MANIFEST = {
    'name': NAME,
    'short_name': NAME,
    'description': '高雄北區扶輪社官方網站：例會、行事曆、活動花絮、社友與歷屆大事紀。',
    'lang': 'zh-Hant',
    'dir': 'ltr',
    'id': '/',
    'start_url': '/',
    'scope': '/',
    'display': 'standalone',
    'orientation': 'any',
    'theme_color': THEME,
    'background_color': THEME,
    'icons': [
        {'src': '/app/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
        {'src': '/app/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
        {'src': '/app/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
    ],
}

SW_JS = """// 高雄北區扶輪社 app: always fetch the newest page; use the saved copy only when offline.
const CACHE = 'rotarykn-%(v)s';
const SHELL = ['/', '/app/icon-192.png', '/manifest.webmanifest'];
self.addEventListener('install', e => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).catch(() => {}));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  if (r.mode !== 'navigate') return; // photos, data and calendar go straight to the network as usual
  e.respondWith(
    fetch(r, {cache: 'no-cache'}).then(res => {
      if (res.ok && new URL(r.url).pathname === '/') {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put('/', copy));
      }
      return res;
    }).catch(() => caches.match(r, {ignoreSearch: true}).then(m => m || caches.match('/')))
  );
});
""" % {'v': SW_VERSION}

HEAD = (
    '<!--pwa-->'
    '<link rel="manifest" href="/manifest.webmanifest">'
    '<meta name="theme-color" content="%(theme)s">'
    '<link rel="icon" type="image/png" sizes="32x32" href="/app/favicon-32.png">'
    '<link rel="apple-touch-icon" href="/app/apple-touch-icon.png">'
    '<meta name="mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-title" content="%(name)s">'
    '<meta name="apple-mobile-web-app-status-bar-style" content="default">'
    '<meta name="application-name" content="%(name)s">'
    '<!--/pwa-->'
) % {'theme': THEME, 'name': NAME}

# Small bottom bar for phone visitors who have not installed the app yet.
# Android/Chrome: a real 安裝 button. iPhone: points to 分享 → 加入主畫面.
# LINE/Facebook in-app browsers cannot install, so it says to open in Safari/Chrome.
BODY = r"""<!--pwa-->
<style id="pwa-style">
#pwa-tip{position:fixed;left:10px;right:10px;bottom:calc(10px + env(safe-area-inset-bottom,0px));z-index:9999;display:none;
 background:#0a1a3f;color:#fff;border:2px solid #f2b83a;border-radius:14px;padding:12px 40px 12px 12px;
 box-shadow:0 8px 28px rgba(0,0,0,.35);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Noto Sans TC",sans-serif;max-width:520px;margin:0 auto}
#pwa-tip.on{display:flex;gap:10px;align-items:center}
#pwa-tip img{width:44px;height:44px;border-radius:10px;flex:none}
#pwa-tip b{color:#f2b83a}
#pwa-tip .pwa-x{position:absolute;top:4px;right:6px;background:none;border:0;color:#fff;font-size:22px;line-height:1;padding:6px;cursor:pointer}
#pwa-tip .pwa-go{flex:none;background:#f2b83a;color:#0a1a3f;border:0;border-radius:999px;padding:8px 14px;font-weight:700;font-size:15px;cursor:pointer}
#pwa-tip a{color:#f2b83a}
</style>
<div id="pwa-tip" role="dialog" aria-label="安裝 App"><img src="/app/icon-192.png" alt=""><div class="pwa-msg"></div><button class="pwa-x" aria-label="關閉">×</button></div>
<script id="pwa-js">(function(){
if('serviceWorker' in navigator)addEventListener('load',function(){navigator.serviceWorker.register('/sw.js').catch(function(){})});
var ua=navigator.userAgent,KEY='pwaTipClosed';
var standalone=matchMedia('(display-mode: standalone)').matches||navigator.standalone;
var ios=/iPhone|iPad|iPod/.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
var android=/Android/.test(ua),inapp=/Line\/|FBAN|FBAV|Instagram|MicroMessenger/i.test(ua);
if(standalone||!(ios||android))return;
try{var t=+localStorage.getItem(KEY);if(t&&Date.now()-t<30*864e5)return}catch(e){}
var tip=document.getElementById('pwa-tip'),msg=tip.querySelector('.pwa-msg'),deferred=null;
var help=' <a href="/app/">怎麼安裝？</a>';
function show(h){msg.innerHTML=h;tip.classList.add('on')}
tip.querySelector('.pwa-x').onclick=function(){tip.classList.remove('on');try{localStorage.setItem(KEY,Date.now())}catch(e){}};
if(inapp){setTimeout(function(){show('想把網站變成手機 App？請先點右上角「⋯」，選<b>用瀏覽器開啟</b>（iPhone 用 Safari）'+help)},4000);return}
if(ios){setTimeout(function(){show('加到主畫面當 App：點下方<b>分享</b>按鈕 <span aria-hidden="true">⎙</span>，再點<b>「加入主畫面」</b>'+help)},4000);return}
addEventListener('beforeinstallprompt',function(e){e.preventDefault();deferred=e;
 show('把<b>高雄北區扶輪社</b>放到手機桌面，像 App 一樣開啟');
 var b=document.createElement('button');b.className='pwa-go';b.textContent='安裝';
 b.onclick=function(){tip.classList.remove('on');deferred.prompt();deferred.userChoice.then(function(){deferred=null})};
 tip.insertBefore(b,tip.querySelector('.pwa-x'))});
setTimeout(function(){if(!deferred&&!tip.classList.contains('on'))show('加到主畫面當 App：點右上角<b>「⋮」</b>，選<b>「安裝應用程式」</b>或<b>「加到主畫面」</b>'+help)},8000);
addEventListener('appinstalled',function(){tip.classList.remove('on')});
})();</script>
<!--/pwa-->"""


def add_pwa(t, out):
    """Insert the app tags into index.html text t and write manifest + service worker into out."""
    t = re.sub(r'<!--pwa-->.*?<!--/pwa-->\n?', '', t, flags=re.S)
    t, n = re.subn(r'(<title>[^<]*</title>)', lambda m: m.group(1) + HEAD, t, count=1)
    if n != 1:
        sys.exit('build: could not find <title> for app tags')
    i = t.rfind('</body>')
    if i < 0:
        sys.exit('build: could not find </body> for app tip')
    t = t[:i] + BODY + '\n' + t[i:]
    with open(os.path.join(out, 'manifest.webmanifest'), 'w', encoding='utf-8') as f:
        json.dump(MANIFEST, f, ensure_ascii=False, indent=1)
        f.write('\n')
    with open(os.path.join(out, 'sw.js'), 'w', encoding='utf-8') as f:
        f.write(SW_JS)
    for icon in ('icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png', 'favicon-32.png'):
        if not os.path.exists(os.path.join(out, 'app', icon)):
            sys.exit('build: app/' + icon + ' is missing')
    return t


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    p = os.path.join(out, 'index.html')
    t = add_pwa(open(p, encoding='utf-8').read(), out)
    open(p, 'w', encoding='utf-8').write(t)
    print('app tags added')
