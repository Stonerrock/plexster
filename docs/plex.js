/* Direct browser-to-Plex API client (PIN login, account servers, libraries, tracks). */
(() => {
  "use strict";

  const CLIENT_ID_KEY = "plexster_pages_client_id";

  function getClientId() {
    try {
      let existing = localStorage.getItem(CLIENT_ID_KEY);
      if (existing && existing.length >= 8) return existing;
      const generated =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `plexster-web-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      localStorage.setItem(CLIENT_ID_KEY, generated);
      return generated;
    } catch (_) {
      return `plexster-web-${Date.now()}`;
    }
  }

  function plexHeaders(token = "") {
    const h = {
      Accept: "application/json",
      "X-Plex-Product": "Plexster",
      "X-Plex-Version": window.PLEXSTER_VERSION || "1.3.1",
      "X-Plex-Client-Identifier": getClientId(),
      "X-Plex-Platform": "Web",
      "X-Plex-Device-Name": "Plexster Browser",
    };
    if (token) h["X-Plex-Token"] = token;
    return h;
  }

  async function fetchWithTimeout(url, options = {}, timeoutMs = 4500) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } finally {
      clearTimeout(timer);
    }
  }

  async function startPinLogin() {
    const res = await fetch("https://plex.tv/api/v2/pins?strong=false", {
      method: "POST",
      headers: plexHeaders(),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!data || !data.id || !data.code) {
      throw new Error(window.PlexsterI18n.t("dialog.pin.error_no_code"));
    }
    return { id: data.id, code: String(data.code), linkUrl: "https://plex.tv/link" };
  }

  async function pollPin(pinId) {
    const res = await fetch(`https://plex.tv/api/v2/pins/${encodeURIComponent(pinId)}`, {
      headers: plexHeaders(),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return {
      authToken: data.authToken || "",
      expired: Boolean(data.expiresIn !== undefined && data.expiresIn <= 0 && !data.authToken),
    };
  }

  async function listAccountServers(token) {
    if (!token) throw new Error(window.PlexsterI18n.t("dialog.test_missing_token"));
    const res = await fetch("https://plex.tv/api/v2/resources?includeHttps=1&includeRelay=1", {
      headers: plexHeaders(token),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const items = await res.json();
    const servers = (Array.isArray(items) ? items : [])
      .filter((r) => String(r.provides || "").includes("server"))
      .map((r) => ({
        id: String(r.clientIdentifier || ""),
        name: String(r.name || "Plex Server"),
        owned: Boolean(r.owned),
        owner: String(r.sourceTitle || "").trim(),
        accessToken: String(r.accessToken || token),
        connections: Array.isArray(r.connections) ? r.connections : [],
      }));
    servers.sort((a, b) => {
      if (a.owned !== b.owned) return a.owned ? -1 : 1;
      return a.name.toLowerCase().localeCompare(b.name.toLowerCase());
    });
    return servers;
  }

  function serverLabel(server) {
    const t = window.PlexsterI18n.t;
    if (server.owned) return t("server.owned", { name: server.name });
    if (server.owner) return t("server.shared_by", { name: server.name, owner: server.owner });
    return t("server.shared", { name: server.name });
  }

  function sortConnections(connections) {
    const isHttpsPage = window.location.protocol === "https:";
    const filtered = (connections || []).filter((c) => {
      const uri = String(c.uri || "");
      if (!uri) return false;
      if (isHttpsPage && uri.startsWith("http://")) return false;
      return true;
    });
    filtered.sort((a, b) => {
      const score = (c) => {
        const uri = String(c.uri || "");
        let s = 0;
        if (uri.startsWith("https://")) s += 100;
        if (c.local) s += 30;
        if (!c.relay) s += 20;
        return s;
      };
      return score(b) - score(a);
    });
    return filtered;
  }

  async function probeServer(uri, token) {
    const clean = String(uri || "").replace(/\/+$/, "");
    const url = `${clean}/identity?X-Plex-Token=${encodeURIComponent(token)}`;
    const res = await fetchWithTimeout(url, { headers: { Accept: "application/json" } }, 4500);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return clean;
  }

  async function connectToServer(server, fallbackToken = "") {
    const token = server.accessToken || fallbackToken;
    const candidates = sortConnections(server.connections);
    if (candidates.length === 0) {
      throw new Error(window.PlexsterI18n.t("error.plex_mixed_content"));
    }

    for (const conn of candidates) {
      try {
        const uri = await probeServer(conn.uri, token);
        return { name: server.name, uri, token, viaAccount: true };
      } catch (_) {
        // try next candidate
      }
    }
    throw new Error(window.PlexsterI18n.t("error.plex_no_reachable"));
  }

  async function connectManual(rawUrl, token) {
    const clean = String(rawUrl || "").trim().replace(/\/+$/, "");
    if (!clean || !token) throw new Error(window.PlexsterI18n.t("error.plex_creds_needed"));
    if (window.location.protocol === "https:" && clean.startsWith("http://")) {
      throw new Error(window.PlexsterI18n.t("error.plex_mixed_content"));
    }
    const uri = await probeServer(clean, token);
    let friendlyName = clean;
    try {
      const res = await fetchWithTimeout(`${uri}/?X-Plex-Token=${encodeURIComponent(token)}`, {
        headers: { Accept: "application/json" },
      }, 4500);
      if (res.ok) {
        const data = await res.json();
        if (data && data.MediaContainer && data.MediaContainer.friendlyName) {
          friendlyName = String(data.MediaContainer.friendlyName);
        }
      }
    } catch (_) {}
    return { name: friendlyName, uri, token, viaAccount: false };
  }

  async function getMusicLibraries(conn) {
    const res = await fetchWithTimeout(
      `${conn.uri}/library/sections?X-Plex-Token=${encodeURIComponent(conn.token)}`,
      { headers: { Accept: "application/json" } },
      8000
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const dirs = (data && data.MediaContainer && Array.isArray(data.MediaContainer.Directory))
      ? data.MediaContainer.Directory
      : [];
    return dirs
      .filter((d) => d.type === "artist")
      .map((d) => ({ id: String(d.key), title: String(d.title || "Music") }));
  }

  function extractPlexYear(item) {
    if (!item || typeof item !== "object") return null;
    const tags = window.PlexsterTags;
    for (const key of ["year", "parentYear", "originallyAvailableAt", "parentOriginallyAvailableAt"]) {
      const parsed = tags.parseYear(item[key]);
      if (parsed !== null) return parsed;
    }
    return null;
  }

  async function scanLibraryTracks(conn, libraryKey) {
    const url =
      `${conn.uri}/library/sections/${encodeURIComponent(libraryKey)}/all?type=10` +
      `&X-Plex-Token=${encodeURIComponent(conn.token)}`;
    const res = await fetchWithTimeout(url, { headers: { Accept: "application/json" } }, 30000);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const items = (data && data.MediaContainer && Array.isArray(data.MediaContainer.Metadata))
      ? data.MediaContainer.Metadata
      : [];
    const tags = window.PlexsterTags;
    const unknown = window.PlexsterI18n.t("common.unknown");

    const tracks = [];
    for (const item of items) {
      const part =
        Array.isArray(item.Media) &&
        item.Media[0] &&
        Array.isArray(item.Media[0].Part) &&
        item.Media[0].Part[0]
          ? item.Media[0].Part[0]
          : null;
      if (!part || !part.key) continue;

      const albumArtist = String(item.grandparentTitle || "").trim();
      const origArtist = String(item.originalTitle || "").trim();
      const artist =
        origArtist && !tags.isPlaceholderArtist(origArtist)
          ? origArtist
          : albumArtist || unknown;
      const rawAlbum = String(item.parentTitle || "").trim();
      const album = tags.isPlaceholderAlbum(rawAlbum) ? "" : rawAlbum;
      const tagYear = extractPlexYear(item);
      const fileName = String(part.file || "").split(/[\\/]/).pop() || "";

      tracks.push({
        id: String(item.ratingKey || part.key),
        ratingKey: String(item.ratingKey || ""),
        parentRatingKey: String(item.parentRatingKey || ""),
        fileName,
        title: String(item.title || "").trim() || unknown,
        artist,
        albumArtist,
        album,
        isSampler: tags.isSamplerTrack(albumArtist, artist, rawAlbum),
        tagYear,
        originalYear: null,
        originalArtist: "",
        originalAlbum: "",
        yearSource: tagYear !== null ? "tag" : "unknown",
        metadataSource: "",
        streamUrl: `${conn.uri}${part.key}?X-Plex-Token=${encodeURIComponent(conn.token)}`,
        source: "plex",
      });
    }
    return tracks;
  }

  async function prepareTrack(conn, track) {
    if (!track || track.tagYear !== null) return track;
    const tags = window.PlexsterTags;

    // A) Track metadata endpoint (often contains originallyAvailableAt / parentYear)
    if (track.ratingKey) {
      try {
        const res = await fetchWithTimeout(
          `${conn.uri}/library/metadata/${encodeURIComponent(track.ratingKey)}?X-Plex-Token=${encodeURIComponent(conn.token)}`,
          { headers: { Accept: "application/json" } },
          4500
        );
        if (res.ok) {
          const data = await res.json();
          const meta = data && data.MediaContainer && Array.isArray(data.MediaContainer.Metadata)
            ? data.MediaContainer.Metadata[0]
            : null;
          if (meta) {
            const yr = extractPlexYear(meta);
            if (yr !== null) {
              track.tagYear = yr;
              track.yearSource = "tag";
            }
            if (!track.album && meta.parentTitle && !tags.isPlaceholderAlbum(meta.parentTitle)) {
              track.album = String(meta.parentTitle).trim();
            }
          }
        }
      } catch (_) {}
    }

    // B) Parent album metadata endpoint
    if (track.tagYear === null && track.parentRatingKey) {
      try {
        const res = await fetchWithTimeout(
          `${conn.uri}/library/metadata/${encodeURIComponent(track.parentRatingKey)}?X-Plex-Token=${encodeURIComponent(conn.token)}`,
          { headers: { Accept: "application/json" } },
          4500
        );
        if (res.ok) {
          const data = await res.json();
          const albumMeta = data && data.MediaContainer && Array.isArray(data.MediaContainer.Metadata)
            ? data.MediaContainer.Metadata[0]
            : null;
          if (albumMeta) {
            const yr = extractPlexYear(albumMeta);
            if (yr !== null) {
              track.tagYear = yr;
              track.yearSource = "tag";
            }
          }
        }
      } catch (_) {}
    }

    // C) Fallback: read embedded audio tag header (e.g. [Unknown Album] tracks where Plex dropped TYER/TDOR)
    if (track.tagYear === null && track.streamUrl) {
      try {
        const res = await fetchWithTimeout(
          track.streamUrl,
          { headers: { Range: "bytes=0-131071" } },
          4500
        );
        if (res.ok || res.status === 206) {
          const buf = await res.arrayBuffer();
          const parsed = tags.parseBufferTags(buf, track.fileName || "track.mp3");
          if (parsed && parsed.tagYear !== null) {
            track.tagYear = parsed.tagYear;
            track.yearSource = "tag";
          }
        }
      } catch (_) {}
    }

    return track;
  }

  window.PlexsterPlex = {
    startPinLogin,
    pollPin,
    listAccountServers,
    serverLabel,
    connectToServer,
    connectManual,
    getMusicLibraries,
    scanLibraryTracks,
    prepareTrack,
  };
})();
