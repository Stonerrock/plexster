// Minimal pass-through service worker for PWA installability.
self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  // Always go to the network so live quiz state and audio streams are never stale.
  if (event.request.method !== "GET") {
    return;
  }
  event.respondWith(fetch(event.request));
});
