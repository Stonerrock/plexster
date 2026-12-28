/* Pure client-side audio metadata reader & sampler/placeholder detection (zero dependencies). */
(() => {
  "use strict";

  const SUPPORTED_EXTENSIONS = [".mp3", ".flac", ".m4a", ".ogg", ".wav"];
  const HEADER_SLICE_BYTES = 524288;
  const MAX_ID3_SLICE_BYTES = 4 * 1024 * 1024;
  const TAIL_SLICE_BYTES = 131072;

  const PLACEHOLDER_ARTISTS = new Set([
    "",
    "various artists",
    "various",
    "verschiedene interpreten",
    "diverse",
    "diverse interpreten",
    "va",
    "v.a.",
    "unknown artist",
    "[unknown artist]",
    "unknown",
    "unbekannt",
    "unbekannter interpret",
    "artist",
    "sampler",
    "compilation",
    "none",
    "n/a",
  ]);

  const PLACEHOLDER_TITLES = new Set([
    "",
    "unbekannt",
    "unknown",
    "untitled",
    "no title",
    "kein titel",
    "none",
    "n/a",
  ]);

  const PLACEHOLDER_ALBUMS = new Set([
    "",
    "[unknown album]",
    "unknown album",
    "unbekanntes album",
    "unbekannt",
  ]);

  const SAMPLER_ALBUM_KEYWORDS = [
    "bravo hits",
    "fetenhits",
    "kuschelrock",
    "the dome",
    "just the best",
    "now that's what",
    "top 100",
    "charts",
    "sampler",
    "compilation",
    "greatest hits",
    "best of",
    "club sounds",
    "ballermann",
  ];

  const GENERIC_TITLE_RE = /^(?:(?:audio\s*track|track|titel|title|song|spure?n?|cd\s*track|disk\s*track)\s*[-_#.]?\s*\d+|\d+)\s*$/i;
  const YEAR_RE = /\b(19\d{2}|20\d{2})\b/;
  const TRACK_PREFIX_RE = /^\s*\d{1,3}\s*[-._)]\s*/;

  const utf8Decoder = new TextDecoder("utf-8", { fatal: false });
  const latin1Decoder = new TextDecoder("iso-8859-1", { fatal: false });
  const utf16leDecoder = new TextDecoder("utf-16le", { fatal: false });
  const utf16beDecoder = new TextDecoder("utf-16be", { fatal: false });

  function getExt(name) {
    const idx = name.lastIndexOf(".");
    return idx >= 0 ? name.slice(idx).toLowerCase() : "";
  }

  function isSupportedAudioFile(file) {
    if (!file || !file.name) return false;
    return SUPPORTED_EXTENSIONS.includes(getExt(file.name));
  }

  function isPlaceholderArtist(name) {
    return PLACEHOLDER_ARTISTS.has(String(name || "").trim().toLowerCase());
  }

  function isPlaceholderTitle(title) {
    const cleaned = String(title || "").trim();
    if (PLACEHOLDER_TITLES.has(cleaned.toLowerCase())) return true;
    return GENERIC_TITLE_RE.test(cleaned);
  }

  function hasGenericMetadata(artist, title) {
    return isPlaceholderArtist(artist) || isPlaceholderTitle(title);
  }

  function isPlaceholderAlbum(name) {
    return PLACEHOLDER_ALBUMS.has(String(name || "").trim().toLowerCase());
  }

  function isSamplerTrack(albumArtist, trackArtist, album) {
    if (isPlaceholderArtist(albumArtist) || isPlaceholderArtist(trackArtist)) return true;
    if (isPlaceholderAlbum(album)) return true;
    const aa = String(albumArtist || "").trim().toLowerCase();
    const ta = String(trackArtist || "").trim().toLowerCase();
    if (aa && ta && aa !== ta) return true;
    const alb = String(album || "").trim().toLowerCase();
    return SAMPLER_ALBUM_KEYWORDS.some((kw) => alb.includes(kw));
  }

  function parseYear(raw) {
    if (raw == null) return null;
    const match = YEAR_RE.exec(String(raw));
    if (!match) return null;
    const year = Number(match[1]);
    const maxYear = new Date().getFullYear();
    return year >= 1900 && year <= maxYear ? year : null;
  }

  function fallbackFromFilename(filename) {
    const extIdx = filename.lastIndexOf(".");
    let stem = extIdx > 0 ? filename.slice(0, extIdx) : filename;
    stem = stem.replace(TRACK_PREFIX_RE, "").trim();
    if (stem.includes(" - ")) {
      const splitIdx = stem.indexOf(" - ");
      const artist = stem.slice(0, splitIdx).trim();
      const title = stem.slice(splitIdx + 3).trim();
      return { artist: artist || "", title: title || stem };
    }
    return { artist: "", title: stem || filename };
  }

  function cleanNulls(str) {
    return String(str || "").replace(/\0+/g, " ").trim();
  }

  function readAscii(view, offset, length) {
    if (offset < 0 || offset + length > view.byteLength) return "";
    let out = "";
    for (let i = 0; i < length; i++) {
      out += String.fromCharCode(view.getUint8(offset + i));
    }
    return out;
  }

  function readSyncsafe32(view, offset) {
    if (offset < 0 || offset + 4 > view.byteLength) return 0;
    return (
      ((view.getUint8(offset) & 0x7f) << 21) |
      ((view.getUint8(offset + 1) & 0x7f) << 14) |
      ((view.getUint8(offset + 2) & 0x7f) << 7) |
      (view.getUint8(offset + 3) & 0x7f)
    );
  }

  function decodeId3Text(bytes, encoding) {
    if (!bytes || bytes.byteLength === 0) return "";
    try {
      if (encoding === 0) {
        return cleanNulls(latin1Decoder.decode(bytes));
      }
      if (encoding === 1) {
        if (bytes.byteLength >= 2) {
          if (bytes[0] === 0xff && bytes[1] === 0xfe) {
            return cleanNulls(utf16leDecoder.decode(bytes.subarray(2)));
          }
          if (bytes[0] === 0xfe && bytes[1] === 0xff) {
            return cleanNulls(utf16beDecoder.decode(bytes.subarray(2)));
          }
        }
        return cleanNulls(utf16leDecoder.decode(bytes));
      }
      if (encoding === 2) {
        return cleanNulls(utf16beDecoder.decode(bytes));
      }
      return cleanNulls(utf8Decoder.decode(bytes));
    } catch (_) {
      return "";
    }
  }

  function applyField(out, key, value) {
    const val = String(value || "").trim();
    if (!val) return;
    if (key === "title" && !out.title) out.title = val;
    else if (key === "artist" && !out.artist) out.artist = val;
    else if (key === "albumArtist" && !out.albumArtist) out.albumArtist = val;
    else if (key === "album" && !out.album) out.album = val;
    else if (key === "origYear") {
      const y = parseYear(val);
      if (y !== null && out.origYear === null) out.origYear = y;
    } else if (key === "year") {
      const y = parseYear(val);
      if (y !== null && out.year === null) out.year = y;
    }
  }

  function parseId3v2(buffer, startOffset, out) {
    const view = new DataView(buffer);
    if (startOffset + 10 > view.byteLength) return;
    if (readAscii(view, startOffset, 3) !== "ID3") return;

    const major = view.getUint8(startOffset + 3);
    if (major < 2 || major > 4) return;
    const flags = view.getUint8(startOffset + 5);
    const tagSize = readSyncsafe32(view, startOffset + 6);
    const tagEnd = Math.min(view.byteLength, startOffset + 10 + tagSize);

    let pos = startOffset + 10;
    // Skip extended header when present (v2.3 / v2.4)
    if (major >= 3 && (flags & 0x40) !== 0 && pos + 4 <= tagEnd) {
      const extSize = major === 4 ? readSyncsafe32(view, pos) : view.getUint32(pos, false);
      pos += major === 4 ? extSize : 4 + extSize;
    }

    const bytes = new Uint8Array(buffer);
    const mapV2 = { TT2: "title", TP1: "artist", TP2: "albumArtist", TAL: "album", TOR: "origYear", TYE: "year" };
    const mapV34 = {
      TIT2: "title",
      TPE1: "artist",
      TPE2: "albumArtist",
      TALB: "album",
      TDOR: "origYear",
      TORY: "origYear",
      TDRC: "year",
      TYER: "year",
    };

    while (pos < tagEnd) {
      let frameId = "";
      let frameSize = 0;
      let headerLen = 0;

      if (major === 2) {
        if (pos + 6 > tagEnd) break;
        frameId = readAscii(view, pos, 3);
        if (!/^[A-Z0-9]{3}$/.test(frameId)) break;
        frameSize = (view.getUint8(pos + 3) << 16) | (view.getUint8(pos + 4) << 8) | view.getUint8(pos + 5);
        headerLen = 6;
      } else {
        if (pos + 10 > tagEnd) break;
        frameId = readAscii(view, pos, 4);
        if (!/^[A-Z0-9]{4}$/.test(frameId)) break;
        if (major === 4) {
          const syncSize = readSyncsafe32(view, pos + 4);
          const rawSize = view.getUint32(pos + 4, false);
          frameSize = syncSize;
          if (syncSize !== rawSize && rawSize > 0 && pos + 10 + rawSize <= tagEnd) {
            const syncNext = pos + 10 + syncSize;
            const syncOk =
              syncNext === tagEnd ||
              (syncNext < tagEnd && bytes[syncNext] === 0) ||
              (syncNext + 4 <= tagEnd && /^[A-Z0-9]{4}$/.test(readAscii(view, syncNext, 4)));
            if (!syncOk) {
              frameSize = rawSize;
            }
          }
        } else {
          frameSize = view.getUint32(pos + 4, false);
        }
        headerLen = 10;
      }

      if (frameSize <= 0) break;
      const dataStart = pos + headerLen;
      const dataEnd = dataStart + frameSize;
      if (dataEnd > tagEnd) break;

      const mapped = major === 2 ? mapV2[frameId] : mapV34[frameId];
      if (mapped && frameSize >= 2) {
        const encoding = bytes[dataStart];
        const text = decodeId3Text(bytes.subarray(dataStart + 1, dataEnd), encoding);
        applyField(out, mapped, text);
      } else if (frameId === "TXXX" && frameSize >= 3) {
        const encoding = bytes[dataStart];
        const payload = bytes.subarray(dataStart + 1, dataEnd);
        let sepIdx = -1;
        if (encoding === 1 || encoding === 2) {
          for (let j = 0; j + 1 < payload.length; j += 2) {
            if (payload[j] === 0 && payload[j + 1] === 0) {
              sepIdx = j;
              break;
            }
          }
          if (sepIdx > 0) {
            const desc = decodeId3Text(payload.subarray(0, sepIdx), encoding).toLowerCase();
            const val = decodeId3Text(payload.subarray(sepIdx + 2), encoding);
            if (desc === "originalyear" || desc === "originaldate") applyField(out, "origYear", val);
            else if (desc === "year" || desc === "date") applyField(out, "year", val);
          }
        } else {
          sepIdx = payload.indexOf(0);
          if (sepIdx > 0) {
            const desc = decodeId3Text(payload.subarray(0, sepIdx), encoding).toLowerCase();
            const val = decodeId3Text(payload.subarray(sepIdx + 1), encoding);
            if (desc === "originalyear" || desc === "originaldate") applyField(out, "origYear", val);
            else if (desc === "year" || desc === "date") applyField(out, "year", val);
          }
        }
      }

      pos = dataEnd;
    }
  }

  function parseId3v1(buffer, out) {
    if (buffer.byteLength < 128) return;
    const base = buffer.byteLength - 128;
    const view = new DataView(buffer);
    if (readAscii(view, base, 3) !== "TAG") return;
    const bytes = new Uint8Array(buffer);
    applyField(out, "title", cleanNulls(latin1Decoder.decode(bytes.subarray(base + 3, base + 33))));
    applyField(out, "artist", cleanNulls(latin1Decoder.decode(bytes.subarray(base + 33, base + 63))));
    applyField(out, "album", cleanNulls(latin1Decoder.decode(bytes.subarray(base + 63, base + 93))));
    applyField(out, "year", cleanNulls(latin1Decoder.decode(bytes.subarray(base + 93, base + 97))));
  }

  function parseVorbisComments(bytes, offset, end, out) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (offset + 4 > end) return;
    const vendorLen = view.getUint32(offset, true);
    let pos = offset + 4 + vendorLen;
    if (pos + 4 > end) return;
    const count = view.getUint32(pos, true);
    pos += 4;
    for (let i = 0; i < count && pos + 4 <= end; i++) {
      const len = view.getUint32(pos, true);
      pos += 4;
      if (len < 0 || pos + len > end) break;
      const entry = utf8Decoder.decode(bytes.subarray(pos, pos + len));
      pos += len;
      const eq = entry.indexOf("=");
      if (eq <= 0) continue;
      const k = entry.slice(0, eq).trim().toLowerCase();
      const v = entry.slice(eq + 1).trim();
      if (k === "title") applyField(out, "title", v);
      else if (k === "artist") applyField(out, "artist", v);
      else if (k === "albumartist" || k === "album artist") applyField(out, "albumArtist", v);
      else if (k === "album") applyField(out, "album", v);
      else if (k === "originaldate" || k === "originalyear") applyField(out, "origYear", v);
      else if (k === "date" || k === "year") applyField(out, "year", v);
    }
  }

  function parseFlac(buffer, out) {
    const view = new DataView(buffer);
    if (view.byteLength < 8 || readAscii(view, 0, 4) !== "fLaC") return;
    const bytes = new Uint8Array(buffer);
    let pos = 4;
    while (pos + 4 <= view.byteLength) {
      const header = view.getUint8(pos);
      const isLast = (header & 0x80) !== 0;
      const blockType = header & 0x7f;
      const len = (view.getUint8(pos + 1) << 16) | (view.getUint8(pos + 2) << 8) | view.getUint8(pos + 3);
      pos += 4;
      const blockEnd = pos + len;
      if (blockEnd > view.byteLength) break;
      if (blockType === 4) {
        parseVorbisComments(bytes, pos, blockEnd, out);
        break;
      }
      pos = blockEnd;
      if (isLast) break;
    }
  }

  function parseOgg(buffer, out) {
    const bytes = new Uint8Array(buffer);
    // Find "\x03vorbis" or "OpusTags" inside the header slice
    const vorbisSig = [0x03, 0x76, 0x6f, 0x72, 0x62, 0x69, 0x73];
    const opusSig = [0x4f, 0x70, 0x75, 0x73, 0x54, 0x61, 0x67, 0x73];

    const findSig = (sig) => {
      outer: for (let i = 0; i <= bytes.length - sig.length; i++) {
        for (let j = 0; j < sig.length; j++) {
          if (bytes[i + j] !== sig[j]) continue outer;
        }
        return i + sig.length;
      }
      return -1;
    };

    const vorbisPos = findSig(vorbisSig);
    if (vorbisPos >= 0) {
      parseVorbisComments(bytes, vorbisPos, bytes.length, out);
      return;
    }
    const opusPos = findSig(opusSig);
    if (opusPos >= 0) {
      parseVorbisComments(bytes, opusPos, bytes.length, out);
    }
  }

  function parseMp4Ilst(bytes, view, start, end, out) {
    let pos = start;
    while (pos + 8 <= end) {
      const size = view.getUint32(pos, false);
      if (size < 8 || pos + size > end) break;
      const atomType = readAscii(view, pos + 4, 4);
      const atomEnd = pos + size;

      // Search inner "data" atom
      let inner = pos + 8;
      while (inner + 16 <= atomEnd) {
        const dSize = view.getUint32(inner, false);
        if (dSize < 16 || inner + dSize > atomEnd) break;
        const dType = readAscii(view, inner + 4, 4);
        if (dType === "data") {
          const valBytes = bytes.subarray(inner + 16, inner + dSize);
          const val = cleanNulls(utf8Decoder.decode(valBytes));
          if (atomType === "\xa9nam") applyField(out, "title", val);
          else if (atomType === "\xa9ART") applyField(out, "artist", val);
          else if (atomType === "aART") applyField(out, "albumArtist", val);
          else if (atomType === "\xa9alb") applyField(out, "album", val);
          else if (atomType === "\xa9day") applyField(out, "year", val);
          break;
        }
        inner += dSize;
      }
      pos = atomEnd;
    }
  }

  function findMp4Boxes(bytes, view, start, end, out) {
    let pos = start;
    while (pos + 8 <= end) {
      let size = view.getUint32(pos, false);
      const boxType = readAscii(view, pos + 4, 4);
      let headerLen = 8;
      if (size === 1) {
        if (pos + 16 > end) break;
        const high = view.getUint32(pos + 8, false);
        const low = view.getUint32(pos + 12, false);
        size = high * 4294967296 + low;
        headerLen = 16;
      } else if (size === 0) {
        size = end - pos;
      }
      if (size < headerLen || pos + size > end) break;
      const bodyStart = pos + headerLen;
      const bodyEnd = pos + size;
      if (boxType === "moov" || boxType === "udta") {
        findMp4Boxes(bytes, view, bodyStart, bodyEnd, out);
      } else if (boxType === "meta") {
        findMp4Boxes(bytes, view, bodyStart + 4, bodyEnd, out);
      } else if (boxType === "ilst") {
        parseMp4Ilst(bytes, view, bodyStart, bodyEnd, out);
      }
      pos = bodyEnd;
    }
  }

  function parseMp4Buffer(buffer, out) {
    if (buffer.byteLength < 16) return;
    const bytes = new Uint8Array(buffer);
    const view = new DataView(buffer);
    findMp4Boxes(bytes, view, 0, buffer.byteLength, out);
    // Fallback: if moov sits at end of file inside a sliced tail buffer, scan for "ilst" marker
    if (!out.title && !out.artist) {
      const sig = [0x69, 0x6c, 0x73, 0x74]; // "ilst"
      for (let i = 4; i <= bytes.length - 8; i++) {
        if (bytes[i] === sig[0] && bytes[i + 1] === sig[1] && bytes[i + 2] === sig[2] && bytes[i + 3] === sig[3]) {
          const boxSize = view.getUint32(i - 4, false);
          if (boxSize > 8 && i - 4 + boxSize <= bytes.length) {
            parseMp4Ilst(bytes, view, i + 4, i - 4 + boxSize, out);
            break;
          }
        }
      }
    }
  }

  function parseWav(buffer, out) {
    const view = new DataView(buffer);
    if (view.byteLength < 12) return;
    if (readAscii(view, 0, 4) !== "RIFF" || readAscii(view, 8, 4) !== "WAVE") return;
    const bytes = new Uint8Array(buffer);
    let pos = 12;
    while (pos + 8 <= view.byteLength) {
      const chunkId = readAscii(view, pos, 4);
      const chunkSize = view.getUint32(pos + 4, true);
      const bodyStart = pos + 8;
      const bodyEnd = Math.min(view.byteLength, bodyStart + chunkSize);

      if (chunkId === "id3 " || chunkId === "ID3 ") {
        parseId3v2(buffer, bodyStart, out);
      } else if (chunkId === "LIST" && bodyStart + 4 <= bodyEnd && readAscii(view, bodyStart, 4) === "INFO") {
        let infoPos = bodyStart + 4;
        while (infoPos + 8 <= bodyEnd) {
          const subId = readAscii(view, infoPos, 4);
          const subLen = view.getUint32(infoPos + 4, true);
          const sStart = infoPos + 8;
          const sEnd = Math.min(bodyEnd, sStart + subLen);
          const val = cleanNulls(utf8Decoder.decode(bytes.subarray(sStart, sEnd)));
          if (subId === "INAM") applyField(out, "title", val);
          else if (subId === "IART") applyField(out, "artist", val);
          else if (subId === "IPRD") applyField(out, "album", val);
          else if (subId === "ICRD") applyField(out, "year", val);
          infoPos = sStart + subLen + (subLen % 2);
        }
      }

      pos = bodyStart + chunkSize + (chunkSize % 2);
      if (chunkSize < 0) break;
    }
  }

  function finalizeParsedTags(out, filename) {
    if (!out.artist && out.albumArtist) {
      out.artist = out.albumArtist;
    }

    const fb = fallbackFromFilename(filename || "");
    const artist = out.artist || fb.artist || window.PlexsterI18n.t("common.unknown");
    const title = out.title || fb.title || filename || "";
    const rawAlbum = out.album || "";
    const album = isPlaceholderAlbum(rawAlbum) ? "" : rawAlbum;
    const tagYear = out.origYear !== null ? out.origYear : out.year;
    const isSampler = isSamplerTrack(out.albumArtist, artist, rawAlbum);

    return { title, artist, album, albumArtist: out.albumArtist, tagYear, isSampler };
  }

  function parseBufferTags(buffer, filename, tailBuffer = null) {
    const ext = getExt(filename || ".mp3");
    const out = { title: "", artist: "", albumArtist: "", album: "", origYear: null, year: null };

    try {
      if (ext === ".mp3" || !ext) {
        parseId3v2(buffer, 0, out);
        if (tailBuffer && (!out.title || !out.artist || (out.origYear === null && out.year === null))) {
          parseId3v1(tailBuffer, out);
        }
      } else if (ext === ".flac") {
        parseFlac(buffer, out);
      } else if (ext === ".ogg") {
        parseOgg(buffer, out);
      } else if (ext === ".m4a") {
        parseMp4Buffer(buffer, out);
        if (tailBuffer && (!out.title || !out.artist)) {
          parseMp4Buffer(tailBuffer, out);
        }
      } else if (ext === ".wav") {
        parseWav(buffer, out);
        if (tailBuffer && (!out.title || !out.artist)) {
          const bytes = new Uint8Array(tailBuffer);
          for (let i = 0; i <= bytes.length - 10; i++) {
            if (bytes[i] === 0x49 && bytes[i + 1] === 0x44 && bytes[i + 2] === 0x33) {
              parseId3v2(tailBuffer, i, out);
              break;
            }
          }
        }
      }
    } catch (_) {
      // Malformed tags fall back gracefully to filename
    }

    return finalizeParsedTags(out, filename || "");
  }

  async function readAudioTags(file) {
    const ext = getExt(file.name);
    let headBuf = null;
    let tailBuf = null;

    try {
      headBuf = await file.slice(0, Math.min(file.size, HEADER_SLICE_BYTES)).arrayBuffer();
      if (ext === ".mp3") {
        // Re-slice larger header if ID3v2 tag (e.g. embedded cover art) exceeds initial slice
        if (headBuf.byteLength >= 10) {
          const view = new DataView(headBuf);
          if (readAscii(view, 0, 3) === "ID3") {
            const declaredEnd = 10 + readSyncsafe32(view, 6);
            if (declaredEnd > headBuf.byteLength && declaredEnd <= MAX_ID3_SLICE_BYTES && file.size > headBuf.byteLength) {
              headBuf = await file.slice(0, Math.min(file.size, declaredEnd)).arrayBuffer();
            }
          }
        }
        if (file.size >= 128) {
          tailBuf = await file.slice(file.size - 128, file.size).arrayBuffer();
        }
      } else if ((ext === ".m4a" || ext === ".wav") && file.size > HEADER_SLICE_BYTES) {
        const tailStart = Math.max(0, file.size - TAIL_SLICE_BYTES);
        tailBuf = await file.slice(tailStart, file.size).arrayBuffer();
      }
    } catch (_) {
      // Fallback handled below
    }

    if (!headBuf) {
      return finalizeParsedTags({ title: "", artist: "", albumArtist: "", album: "", origYear: null, year: null }, file.name);
    }
    return parseBufferTags(headBuf, file.name, tailBuf);
  }

  window.PlexsterTags = {
    SUPPORTED_EXTENSIONS,
    isSupportedAudioFile,
    isPlaceholderArtist,
    isPlaceholderTitle,
    hasGenericMetadata,
    isPlaceholderAlbum,
    isSamplerTrack,
    parseYear,
    fallbackFromFilename,
    parseBufferTags,
    readAudioTags,
  };
})();
