// 学习工作台 · 按安装路径隔离离线缓存。
const SCOPE = new URL(self.registration.scope);
const PREFIX = "swb:" + SCOPE.pathname + ":";
const CACHE_SHELL = PREFIX + "shell-v1";
const CACHE_MEDIA = PREFIX + "media-v1";
const CACHE_PDF = PREFIX + "pdf-v1";

const INITIAL_SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './data/db.js',
  './data/course_db.js',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png',
  './assets/offline_manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_SHELL)
      .then((cache) => cache.addAll(INITIAL_SHELL.map((url) => new Request(url, { cache: 'reload' }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  const keep = new Set([CACHE_SHELL, CACHE_MEDIA, CACHE_PDF]);
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith(PREFIX) && !keep.has(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function broadcast(msg) {
  const clients = await self.clients.matchAll({ type: 'window' });
  clients.forEach((c) => c.postMessage(msg));
}

async function fetchManifest() {
  try {
    const res = await fetch('./assets/offline_manifest.json', { cache: 'no-cache' });
    if (res.ok) {
      const clone = res.clone();
      const c = await caches.open(CACHE_SHELL);
      await c.put('./assets/offline_manifest.json', clone);
      return await res.json();
    }
  } catch (e) {}
  const cached = await (await caches.open(CACHE_SHELL)).match('./assets/offline_manifest.json');
  return cached ? await cached.json() : { shell: INITIAL_SHELL, images: [], pdfs: [] };
}

async function cacheUrlsInBatches(cacheName, urls, kind) {
  const cache = await caches.open(cacheName);
  const total = urls.length;
  let done = 0;
  let failed = 0;
  const BATCH = 6;

  for (let i = 0; i < total; i += BATCH) {
    const slice = urls.slice(i, i + BATCH);
    await Promise.all(slice.map(async (url) => {
      try {
        const hit = await cache.match(url);
        if (!hit) {
          const resp = await fetch(url);
          if (resp.ok && resp.status === 200) await cache.put(url, resp);
          else failed++;
        }
      } catch (e) {
        failed++;
      } finally {
        done++;
      }
    }));
    await broadcast({ type: 'CACHE_PROGRESS', kind, done, total, failed });
  }
  await broadcast({ type: 'CACHE_DONE', kind, done, total, failed });
}

async function getCacheStatus() {
  const mf = await fetchManifest();
  async function countCached(name, urls) {
    const cache = await caches.open(name);
    return (await Promise.all(urls.map((url) => cache.match(url)))).filter(Boolean).length;
  }
  const images = mf.images || [];
  const pdfs = mf.pdfs || [];
  const [imgCached, pdfCached] = await Promise.all([countCached(CACHE_MEDIA, images), countCached(CACHE_PDF, pdfs)]);
  await broadcast({ type: "CACHE_STATUS", imgCached, imgTotal: images.length, pdfCached, pdfTotal: pdfs.length });
}

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'CACHE_CORE') {
    event.waitUntil((async () => {
      const mf = await fetchManifest();
      await cacheUrlsInBatches(CACHE_MEDIA, mf.images || [], 'core');
      await getCacheStatus();
    })());
  } else if (data.type === 'CACHE_PDFS') {
    event.waitUntil((async () => {
      const mf = await fetchManifest();
      await cacheUrlsInBatches(CACHE_PDF, mf.pdfs || [], 'pdfs');
      await getCacheStatus();
    })());
  } else if (data.type === 'GET_STATUS') {
    event.waitUntil(getCacheStatus());
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== SCOPE.origin || !url.pathname.startsWith(SCOPE.pathname)) return;
  const relativePath = url.pathname.slice(SCOPE.pathname.length);

  // 同步 API 始终走网络，不缓存
  if (relativePath.startsWith('api/')) return;

  // 图片与 PDF：Cache-First（命中即 0ms 秒开，未命中回源并顺手缓存）
  if (/^assets\/(img|pdfs|pdf)\//.test(relativePath)) {
    const targetCache = relativePath.startsWith('assets/img/') ? CACHE_MEDIA : CACHE_PDF;
    event.respondWith(
      caches.open(targetCache).then(async (cache) => {
        const hit = await cache.match(req);
        if (hit) return hit;
        try {
          const resp = await fetch(req);
          if (resp.ok && resp.status === 200) await cache.put(req, resp.clone()).catch(() => {});
          return resp;
        } catch (e) {
          return new Response('Offline resource not cached yet.', { status: 503 });
        }
      })
    );
    return;
  }

  // 核心页面与数据包（index.html, db.js, course_db.js）：Network-First，联网拿最新版，断网秒回缓存
  event.respondWith(
    caches.open(CACHE_SHELL).then(async (cache) => {
      try {
        const resp = await fetch(req);
        if (resp.ok && resp.status === 200) await cache.put(req, resp.clone()).catch(() => {});
        return resp;
      } catch (e) {
        const hit = await cache.match(req) || (req.mode === 'navigate' ? await cache.match('./index.html') : null);
        return hit || new Response('Offline', { status: 503 });
      }
    })
  );
});
