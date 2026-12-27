/* 名古屋行程網站 service worker（2026-12-25）
   策略：stale-while-revalidate
   - 同源 GET（index / data.json / manifest / icon 等）：先回快取（離線可看），
     同時背景抓新版更新快取，下次開啟就是最新。
   - data.json 帶 ?t= 快取破壞參數，統一以無參數的 key 存取。
   - 跨源請求（地圖、圖片、造訪統計）不攔截，照常走網路。 */
const CACHE = 'nagoya-trip-v25-20261227-livecam-official';
const CORE = ['./', './index.html', './data.json', './manifest.webmanifest', './icon.svg', './og.svg'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => Promise.allSettled(CORE.map((u) => cache.add(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function cacheKey(url) {
  // 去掉 query（data.json?t=...），讓離線時對得上快取
  return url.origin + url.pathname;
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const key = cacheKey(url);
  event.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const cached = await cache.match(key, { ignoreSearch: true });
      const network = fetch(req)
        .then((res) => {
          if (res && res.ok) cache.put(key, res.clone());
          return res;
        })
        .catch(() => null);
      const isPage = req.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');
      if (isPage) {
        const freshPage = await network;
        if (freshPage) return freshPage;
        if (cached) return cached;
      }
      if (cached) {
        event.waitUntil(network);
        return cached;
      }
      const fresh = await network;
      if (fresh) return fresh;
      // 離線且無快取：導航請求退回快取的首頁
      if (req.mode === 'navigate') {
        const shell = await cache.match('./index.html', { ignoreSearch: true });
        if (shell) return shell;
      }
      return new Response('離線中，且尚無快取資料。請連上網路開啟一次後再試。', {
        status: 503,
        headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      });
    })
  );
});
