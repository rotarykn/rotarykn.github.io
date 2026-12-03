// 高雄北區扶輪社 app: always fetch the newest page; use the saved copy only when offline.
const CACHE = 'rotarykn-v1';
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
