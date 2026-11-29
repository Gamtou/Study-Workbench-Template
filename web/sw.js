// ACCA SBL 学习工作台 Service Worker (v3.2 Offline-First PWA)
const CACHE_SHELL = 'sbl-shell-v3';
const CACHE_MEDIA = 'sbl-media-v3';
const CACHE_PDF = 'sbl-pdf-v3';

const INITIAL_SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './data/db.js',
  './data/course_db.js',
  './assets/favicon.svg',
  './assets/icons/icon-180.png',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png',
  './assets/offline_manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_SHELL)
      .then((cache) => Promise.all(
        INITIAL_SHELL.map((u) => cache.add(new Request(u, { cache: 'reload' })).catch(() => {}))
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  const keep = new Set([CACHE_SHELL, CACHE_MEDIA, CACHE_PDF]);
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => !keep.has(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function broadcast(msg) {
  const clients = await self.clients.matchAll({ includeUncontrolled: true, type: 'window' });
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
  const cached = await caches.match('./assets/offline_manifest.json');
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
          if (resp && resp.ok) await cache.put(url, resp);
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
  const cMedia = await caches.open(CACHE_MEDIA);
  const cPdf = await caches.open(CACHE_PDF);
  const mediaKeys = await cMedia.keys();
  const pdfKeys = await cPdf.keys();
  const imgTotal = (mf.images || []).length;
  const pdfTotal = (mf.pdfs || []).length;
  await broadcast({
    type: 'CACHE_STATUS',
    imgCached: Math.min(imgTotal, mediaKeys.length),
    imgTotal,
    pdfCached: Math.min(pdfTotal, pdfKeys.length),
    pdfTotal,
    coreMb: (mf.stats && mf.stats.core_mb) || 31,
    pdfMb: (mf.stats && mf.stats.pdf_mb) || 33
  });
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
  if (url.origin !== self.location.origin) return;

  // 同步 API 始终走网络，不缓存
  if (url.pathname.startsWith('/api/')) return;

  // 图片与 PDF：Cache-First（命中即 0ms 秒开，未命中回源并顺手缓存）
  if (url.pathname.includes('/assets/img/') || url.pathname.includes('/assets/pdf/')) {
    const targetCache = url.pathname.includes('/assets/pdf/') ? CACHE_PDF : CACHE_MEDIA;
    event.respondWith(
      caches.open(targetCache).then(async (cache) => {
        const hit = await cache.match(req);
        if (hit) return hit;
        try {
          const resp = await fetch(req);
          if (resp && resp.ok) cache.put(req, resp.clone());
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
        if (resp && resp.ok) cache.put(req, resp.clone());
        return resp;
      } catch (e) {
        const hit = await cache.match(req) || (req.mode === 'navigate' ? await cache.match('./index.html') : null);
        return hit || new Response('Offline', { status: 503 });
      }
    })
  );
});
