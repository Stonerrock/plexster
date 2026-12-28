/* Client-side iTunes (JSONP) & MusicBrainz (fetch) original-year lookup with strict rate limits. */
(() => {
  "use strict";

  const ITUNES_MIN_GAP_MS = 3100;
  const ITUNES_WINDOW_MS = 60000;
  const ITUNES_MAX_PER_WINDOW = 20;

  const MB_MIN_GAP_MS = 1500;
  const MB_RETRY_DELAY_MS = 2500;
  const MB_COOLDOWN_MS = 10000;

  const itunesCache = new Map();
  const itunesTimestamps = [];
  let itunesLastEnd = 0;
  let itunesQueue = Promise.resolve();
  let jsonpSeq = 0;

  const mbCache = new Map();
  let mbLastEnd = 0;
  let mbCooldownUntil = 0;
  let mbQueue = Promise.resolve();

  function sleep(ms, signal) {
    return new Promise((resolve) => {
      if (ms <= 0 || (signal && signal.aborted)) {
        resolve();
        return;
      }
      const timer = setTimeout(() => {
        if (signal) signal.removeEventListener("abort", onAbort);
        resolve();
      }, ms);
      const onAbort = () => {
        clearTimeout(timer);
        resolve();
      };
      if (signal) signal.addEventListener("abort", onAbort, { once: true });
    });
  }

  function normalizeText(value) {
    let text = String(value || "").toLowerCase();
    // Strip common edition/remix/live markers
    text = text.replace(/\s*[\(\[]\s*(?:remaster(?:ed)?|live|bonus|radio edit|edit|version|deluxe|mono|stereo|feat\.?[^)\]]*).*?[\)\]]/gi, " ");
    text = text.replace(/\s*-\s*(?:\d{4}\s*)?(?:remaster(?:ed)?|live|single version|radio edit|album version).*$/i, " ");
    text = text.replace(/[^a-z0-9äöüß]+/gi, " ").trim();
    return text;
  }

  function matchesTrack(queryArtist, queryTitle, candArtist, candTitle) {
    const qa = normalizeText(queryArtist);
    const qt = normalizeText(queryTitle);
    const ca = normalizeText(candArtist);
    const ct = normalizeText(candTitle);
    if (!qt || !ct) return false;

    const titleOk = ct === qt || ct.includes(qt) || qt.includes(ct);
    if (!titleOk) return false;

    if (window.PlexsterTags.isPlaceholderArtist(queryArtist)) {
      return true;
    }
    if (!qa || !ca) return false;
    return ca === qa || ca.includes(qa) || qa.includes(ca);
  }

  function parseYearFromDate(raw) {
    return window.PlexsterTags.parseYear(raw);
  }

  function fetchItunesJsonp(term, signal) {
    return new Promise((resolve, reject) => {
      if (signal && signal.aborted) {
        resolve(null);
        return;
      }
      const cbName = `__plexster_itunes_cb_${Date.now()}_${++jsonpSeq}`;
      const script = document.createElement("script");
      let settled = false;

      const cleanup = () => {
        clearTimeout(timer);
        try {
          delete window[cbName];
        } catch (_) {
          window[cbName] = undefined;
        }
        if (script.parentNode) script.parentNode.removeChild(script);
        if (signal) signal.removeEventListener("abort", onAbort);
      };

      const onAbort = () => {
        if (settled) return;
        settled = true;
        cleanup();
        resolve(null);
      };

      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        cleanup();
        reject(new Error("timeout"));
      }, 10000);

      window[cbName] = (payload) => {
        if (settled) return;
        settled = true;
        cleanup();
        resolve(payload);
      };

      script.onerror = () => {
        if (settled) return;
        settled = true;
        cleanup();
        reject(new Error("network"));
      };

      if (signal) signal.addEventListener("abort", onAbort, { once: true });

      const url =
        `https://itunes.apple.com/search?term=${encodeURIComponent(term)}` +
        `&entity=song&limit=15&callback=${encodeURIComponent(cbName)}`;
      script.src = url;
      document.head.appendChild(script);
    });
  }

  function lookupItunes(artist, title, logCb, signal) {
    const cacheKey = `${normalizeText(artist)}||${normalizeText(title)}`;
    if (itunesCache.has(cacheKey)) {
      return Promise.resolve(itunesCache.get(cacheKey));
    }

    const task = itunesQueue.then(async () => {
      if (signal && signal.aborted) return null;
      if (itunesCache.has(cacheKey)) return itunesCache.get(cacheKey);

      const now = Date.now();
      while (itunesTimestamps.length > 0 && now - itunesTimestamps[0] >= ITUNES_WINDOW_MS) {
        itunesTimestamps.shift();
      }
      if (itunesTimestamps.length >= ITUNES_MAX_PER_WINDOW) {
        if (logCb) logCb(window.PlexsterI18n.t("log.itunes_limit"));
        return null;
      }

      const waitMs = Math.max(0, ITUNES_MIN_GAP_MS - (Date.now() - itunesLastEnd));
      if (waitMs > 0) {
        await sleep(waitMs, signal);
        if (signal && signal.aborted) return null;
      }

      const term = window.PlexsterTags.isPlaceholderArtist(artist) ? title : `${artist} ${title}`;
      let match = null;
      try {
        itunesTimestamps.push(Date.now());
        const data = await fetchItunesJsonp(term, signal);
        if (signal && signal.aborted) return null;
        const results = (data && Array.isArray(data.results)) ? data.results : [];
        let bestYear = null;
        let bestArtist = "";
        let bestAlbum = "";

        for (const item of results) {
          if (!matchesTrack(artist, title, item.artistName, item.trackName)) continue;
          const y = parseYearFromDate(item.releaseDate);
          if (y !== null && (bestYear === null || y < bestYear)) {
            bestYear = y;
            bestArtist = String(item.artistName || "").trim();
            bestAlbum = String(item.collectionName || "").trim();
          } else if (bestYear === null) {
            if (!bestArtist && item.artistName) bestArtist = String(item.artistName).trim();
            if (!bestAlbum && item.collectionName) bestAlbum = String(item.collectionName).trim();
          }
        }
        if (bestYear !== null || bestArtist || bestAlbum) {
          match = { year: bestYear, artist: bestArtist, album: bestAlbum, source: "itunes" };
        }
        itunesCache.set(cacheKey, match);
      } catch (_) {
        if (logCb) logCb(window.PlexsterI18n.t("log.itunes_unreachable"));
      } finally {
        itunesLastEnd = Date.now();
      }
      return match;
    });

    itunesQueue = task.catch(() => {});
    return task;
  }

  function lookupMusicBrainz(artist, title, logCb, signal) {
    const cacheKey = `${normalizeText(artist)}||${normalizeText(title)}`;
    if (mbCache.has(cacheKey)) {
      return Promise.resolve(mbCache.get(cacheKey));
    }

    const task = mbQueue.then(async () => {
      if (signal && signal.aborted) return null;
      if (mbCache.has(cacheKey)) return mbCache.get(cacheKey);

      const now = Date.now();
      if (now < mbCooldownUntil) {
        const secs = Math.max(1, Math.ceil((mbCooldownUntil - now) / 1000));
        if (logCb) logCb(window.PlexsterI18n.t("log.mb_paused", { seconds: secs }));
        return null;
      }

      const waitMs = Math.max(0, MB_MIN_GAP_MS - (Date.now() - mbLastEnd));
      if (waitMs > 0) {
        await sleep(waitMs, signal);
        if (signal && signal.aborted) return null;
      }

      const cleanTitle = title.replace(/"/g, "");
      const cleanArtist = artist.replace(/"/g, "");
      const query = window.PlexsterTags.isPlaceholderArtist(artist)
        ? `recording:"${cleanTitle}"`
        : `artist:"${cleanArtist}" AND recording:"${cleanTitle}"`;
      const url = `https://musicbrainz.org/ws/2/recording?query=${encodeURIComponent(query)}&fmt=json&limit=10`;

      const doFetch = () => fetch(url, { headers: { Accept: "application/json" }, signal });

      let match = null;
      try {
        let res = await doFetch();
        if (res.status === 503 || res.status === 429) {
          if (logCb) {
            logCb(window.PlexsterI18n.t("log.mb_retry", { status: res.status, delay: (MB_RETRY_DELAY_MS / 1000).toFixed(1) }));
          }
          await sleep(MB_RETRY_DELAY_MS, signal);
          if (signal && signal.aborted) return null;
          res = await doFetch();
          if (res.status === 503 || res.status === 429) {
            mbCooldownUntil = Date.now() + MB_COOLDOWN_MS;
            if (logCb) {
              logCb(window.PlexsterI18n.t("log.mb_cooldown", { status: res.status, cooldown: Math.round(MB_COOLDOWN_MS / 1000) }));
            }
            return null;
          }
        }
        if (!res.ok) {
          if (logCb) logCb(window.PlexsterI18n.t("log.mb_http", { status: res.status }));
          return null;
        }
        const data = await res.json();
        const recordings = Array.isArray(data.recordings) ? data.recordings : [];
        let bestYear = null;
        let bestArtist = "";
        let bestAlbum = "";

        for (const rec of recordings) {
          const recArtist = Array.isArray(rec["artist-credit"])
            ? rec["artist-credit"].map((c) => c.name || "").join("")
            : "";
          if (!matchesTrack(artist, title, recArtist, rec.title)) continue;

          const firstYear = parseYearFromDate(rec["first-release-date"]);
          if (firstYear !== null && (bestYear === null || firstYear < bestYear)) {
            bestYear = firstYear;
            bestArtist = recArtist.trim();
            if (Array.isArray(rec.releases) && rec.releases.length > 0) {
              bestAlbum = String(rec.releases[0].title || "").trim();
            }
          }
          if (Array.isArray(rec.releases)) {
            for (const rel of rec.releases) {
              const ry = parseYearFromDate(rel.date);
              if (ry !== null && (bestYear === null || ry < bestYear)) {
                bestYear = ry;
                bestArtist = recArtist.trim() || bestArtist;
                bestAlbum = String(rel.title || "").trim() || bestAlbum;
              } else if (!bestAlbum && rel.title) {
                bestAlbum = String(rel.title || "").trim();
              }
            }
          }
        }
        if (bestYear !== null || bestArtist || bestAlbum) {
          match = { year: bestYear, artist: bestArtist, album: bestAlbum, source: "musicbrainz" };
        }
        mbCache.set(cacheKey, match);
      } catch (_) {
        if (!signal || !signal.aborted) {
          if (logCb) logCb(window.PlexsterI18n.t("log.mb_unreachable"));
        }
      } finally {
        mbLastEnd = Date.now();
      }
      return match;
    });

    mbQueue = task.catch(() => {});
    return task;
  }

  function needsFallback(track, match) {
    if (!match) return true;
    if (match.year === null || match.year === undefined) return true;
    if (track.isSampler) {
      if (window.PlexsterTags.isPlaceholderArtist(track.artist) && !match.artist) return true;
      if (!match.album) return true;
    }
    return false;
  }

  async function enrichTrack(track, { order = "itunes_first", logCb = null, signal = null } = {}) {
    const t = window.PlexsterI18n.t;
    const label = `${track.artist} - ${track.title}`;

    if (window.PlexsterTags.hasGenericMetadata(track.artist, track.title)) {
      track.yearSource = track.tagYear !== null ? "tag" : "unknown";
      if (logCb) logCb(t("enrich.generic_skipped", { label }));
      return track;
    }

    const primary = order === "musicbrainz_first" ? "musicbrainz" : "itunes";
    const secondary = primary === "itunes" ? "musicbrainz" : "itunes";
    const callProvider = (name) =>
      name === "itunes"
        ? lookupItunes(track.artist, track.title, logCb, signal)
        : lookupMusicBrainz(track.artist, track.title, logCb, signal);

    let chosen = await callProvider(primary);
    if (signal && signal.aborted) return track;

    let usedFallback = false;
    if (needsFallback(track, chosen)) {
      const fbMatch = await callProvider(secondary);
      if (signal && signal.aborted) return track;
      if (fbMatch) {
        if (!chosen) {
          chosen = fbMatch;
          usedFallback = true;
        } else if (chosen.year === null && fbMatch.year !== null) {
          chosen = {
            year: fbMatch.year,
            artist: chosen.artist || fbMatch.artist,
            album: chosen.album || fbMatch.album,
            source: secondary,
          };
          usedFallback = true;
        } else {
          if (!chosen.artist && fbMatch.artist) chosen.artist = fbMatch.artist;
          if (!chosen.album && fbMatch.album) chosen.album = fbMatch.album;
        }
      }
    }

    if (!chosen) {
      track.yearSource = track.tagYear !== null ? "tag" : "unknown";
      return track;
    }

    const src = chosen.source || primary;
    const notes = [];
    if (chosen.year !== null && (track.tagYear === null || chosen.year < track.tagYear)) {
      track.originalYear = chosen.year;
      track.yearSource = src;
      notes.push(
        track.tagYear !== null
          ? t("enrich.note_year_diff", { year: chosen.year, tag_year: track.tagYear })
          : t("enrich.note_year", { year: chosen.year })
      );
    } else {
      track.yearSource = track.tagYear !== null ? "tag" : "unknown";
    }

    if (track.isSampler) {
      if (window.PlexsterTags.isPlaceholderArtist(track.artist) && chosen.artist) {
        track.originalArtist = chosen.artist;
        track.metadataSource = src;
        notes.push(t("enrich.note_artist", { artist: chosen.artist }));
      }
      if (chosen.album) {
        track.originalAlbum = chosen.album;
        track.metadataSource = src;
        notes.push(t("enrich.note_album", { album: chosen.album }));
      }
    }

    if (notes.length > 0 && logCb) {
      const prefix =
        src === "itunes"
          ? usedFallback ? t("enrich.prefix_itunes_fb") : t("enrich.prefix_itunes")
          : usedFallback ? t("enrich.prefix_mb_fb") : t("enrich.prefix_mb");
      logCb(`${prefix}: '${track.title}' → ${notes.join(", ")}`);
    }

    return track;
  }

  window.PlexsterOnlineLookup = { enrichTrack };
})();
