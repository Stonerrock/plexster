/* Main controller for Plexster GitHub Pages client-side Web-App. */
(() => {
  "use strict";

  const APP_VERSION = "1.3.1";
  window.PLEXSTER_VERSION = APP_VERSION;
  const CONFIG_KEY = "plexster_pages_config";
  const BUFFER_SIZE = 3;
  const $ = (id) => document.getElementById(id);
  const { t, getLanguage, setLanguage } = window.PlexsterI18n;
  const Tags = window.PlexsterTags;
  const Plex = window.PlexsterPlex;

  function loadConfig() {
    const defaults = {
      sourceMode: "local",
      plexEnabled: true,
      plexToken: "",
      plexUrl: "",
      plexServerId: "",
      plexServerName: "",
    };
    try {
      const raw = JSON.parse(localStorage.getItem(CONFIG_KEY) || "{}");
      if (raw && typeof raw === "object") {
        return {
          ...defaults,
          sourceMode: raw.sourceMode === "plex" ? "plex" : "local",
          plexEnabled: raw.plexEnabled !== false,
          plexToken: typeof raw.plexToken === "string" ? raw.plexToken : "",
          plexUrl: typeof raw.plexUrl === "string" ? raw.plexUrl : "",
          plexServerId: typeof raw.plexServerId === "string" ? raw.plexServerId : "",
          plexServerName: typeof raw.plexServerName === "string" ? raw.plexServerName : "",
        };
      }
    } catch (_) {}
    return defaults;
  }

  function saveConfig() {
    try {
      localStorage.setItem(CONFIG_KEY, JSON.stringify(config));
    } catch (_) {}
  }

  let config = loadConfig();
  if (!config.plexEnabled) config.sourceMode = "local";

  // App state
  let localFiles = [];
  let localSourceName = "";
  let logs = [];

  let plexState = "idle"; // idle | connecting | connected | error
  let plexConnection = null;
  let plexError = "";
  let accountServers = [];
  let plexLibraries = [];
  let selectedLibraryId = "";
  let loadingLibraries = false;

  // Quiz state
  let gameActive = false;
  let gameAbort = null;
  let allTracks = [];
  let remainingTracks = [];
  let songQueue = [];
  let currentTrack = null;
  let currentObjectUrl = "";
  let roundCount = 0;
  let revealed = false;
  let paused = false;
  let activeSourceLabel = "";
  let statusKey = "game.status.scanning";

  // Modal state
  let modalDraftLang = getLanguage();
  let modalPlexMode = "account"; // "account" | "manual"
  let modalServers = [];
  let helpExpanded = false;
  let pinTimer = null;
  let pinActive = false;
  let modalTestState = "idle"; // "idle" | "testing" | "ok" | "error"
  let modalTestMessage = "";
  let modalVerifiedSig = null;
  let modalVerifiedMessage = "";

  function addLog(text) {
    const now = new Date();
    const ts = now.toTimeString().slice(0, 8);
    logs.push({ time: ts, text: String(text) });
    if (logs.length > 200) logs.shift();
    renderLogs();
  }

  function renderLogs() {
    for (const cid of ["logContainer", "gameLogContainer"]) {
      const container = $(cid);
      if (!container) continue;
      container.innerHTML = "";
      for (const entry of logs) {
        const line = document.createElement("div");
        line.className = "log-line";
        const timeSpan = document.createElement("span");
        timeSpan.className = "log-time";
        timeSpan.textContent = entry.time;
        line.appendChild(timeSpan);
        line.appendChild(document.createTextNode(entry.text));
        container.appendChild(line);
      }
      container.scrollTop = container.scrollHeight;
    }
  }

  function formatYearSource(track) {
    return track.tagYear !== null && track.tagYear !== undefined
      ? t("game.reveal.source_tag")
      : t("game.reveal.source_unknown");
  }

  function displayYear(track) {
    if (track.tagYear !== null && track.tagYear !== undefined) return String(track.tagYear);
    return "—";
  }

  function displayArtist(track) {
    return track.artist || t("common.unknown");
  }

  function displayAlbum(track) {
    return track.album || "—";
  }

  function hasPlexCreds() {
    return Boolean(config.plexToken && (config.plexServerId || config.plexServerName || config.plexUrl));
  }

  function render() {
    document.documentElement.lang = getLanguage();
    document.title = t("app.window_title");

    const verFooter = $("appVersionFooter");
    if (verFooter) verFooter.textContent = `Plexster v${APP_VERSION}`;
    const starLink = $("githubStarLink");
    if (starLink) starLink.textContent = t("footer.github_star");

    $("startView").classList.toggle("hidden", gameActive);
    $("gameView").classList.toggle("hidden", !gameActive);

    if (gameActive) {
      renderGameView();
    } else {
      renderStartView();
    }
  }

  function renderStartView() {
    const isLocal = config.sourceMode !== "plex" || !config.plexEnabled;
    $("appSubtitle").textContent = config.plexEnabled ? t("app.subtitle") : t("app.subtitle_local");
    $("privacyBadge").textContent = `🔒 ${t("app.privacy_badge")}`;
    $("openSettingsBtn").textContent = t("settings.open_btn");
    $("sectionSourceTitle").textContent = t("settings.section.source");
    $("tabLocalBtn").textContent = t("settings.tab.local");
    $("tabPlexBtn").textContent = t("settings.tab.plex");

    // Status pill
    const pill = $("statusPill");
    pill.className = "pill";
    if (isLocal) {
      if (localFiles.length > 0) {
        pill.textContent = t("settings.status.folder", { count: localFiles.length });
        pill.classList.add("pill-ok");
      } else {
        pill.textContent = t("settings.status.no_folder");
        pill.classList.add("pill-neutral");
      }
    } else if (plexState === "connected" && plexConnection) {
      pill.textContent = t("settings.status.connected_server", { name: plexConnection.name });
      pill.classList.add("pill-ok");
    } else if (plexState === "connecting") {
      pill.textContent = t("settings.status.connecting");
      pill.classList.add("pill-busy");
    } else if (plexState === "error") {
      pill.textContent = t("settings.status.connection_failed");
      pill.classList.add("pill-err");
    } else {
      pill.textContent = t("settings.status.idle");
      pill.classList.add("pill-neutral");
    }

    // Source tabs
    const tabLocal = $("tabLocalBtn");
    const tabPlex = $("tabPlexBtn");
    tabLocal.className = "source-tab";
    tabPlex.className = "source-tab";
    if (!config.plexEnabled) {
      tabLocal.classList.add("active");
      tabPlex.classList.add("disabled-plex");
      tabPlex.title = t("settings.tab.plex_disabled_tip");
    } else if (isLocal) {
      tabLocal.classList.add("active");
      tabPlex.title = "";
    } else {
      tabPlex.classList.add("active");
      tabPlex.title = "";
    }

    $("localSourcePanel").classList.toggle("hidden", !isLocal);
    $("plexSourcePanel").classList.toggle("hidden", isLocal || !config.plexEnabled);
    $("quizConfigCard").classList.toggle("hidden", isLocal);
    $("libraryRow").classList.toggle("hidden", isLocal);
    $("refreshListsBtn").classList.toggle("hidden", isLocal);

    // Local panel
    $("localFolderLabel").textContent = t("settings.local.folder_label");
    $("chooseFolderBtn").textContent = t("settings.local.choose_folder_btn");
    $("chooseFilesBtn").textContent = t("settings.local.choose_files_btn");
    $("localSummary").textContent = localFiles.length > 0
      ? t("settings.local.selected_summary", { name: localSourceName, count: localFiles.length })
      : t("settings.local.none_selected");
    $("localHintText").textContent = t("settings.local.hint");

    // Plex panel
    const summary = $("plexSummaryText");
    const connBtn = $("connectStatusBtn");
    connBtn.className = "btn btn-sm";
    if (plexState === "connected" && plexConnection) {
      const mode = plexConnection.viaAccount ? t("settings.plex.summary_account_mode") : plexConnection.uri;
      summary.textContent = t("settings.plex.summary_connected", { name: plexConnection.name, mode });
      connBtn.textContent = t("settings.connect.connected");
      connBtn.classList.add("btn-status-ok");
      connBtn.disabled = false;
    } else if (plexState === "connecting") {
      summary.textContent = t("settings.connect.connecting");
      connBtn.textContent = t("settings.connect.connecting");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = true;
    } else if (plexState === "error") {
      summary.textContent = plexError || t("settings.plex.summary_missing");
      connBtn.textContent = t("settings.connect.error");
      connBtn.classList.add("btn-status-err");
      connBtn.disabled = false;
    } else if (config.plexServerName) {
      summary.textContent = t("settings.plex.summary_account", { name: config.plexServerName });
      connBtn.textContent = t("settings.connect.idle");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = false;
    } else if (config.plexToken && config.plexUrl) {
      summary.textContent = t("settings.plex.summary_url", { url: config.plexUrl });
      connBtn.textContent = t("settings.connect.idle");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = false;
    } else {
      summary.textContent = t("settings.plex.summary_missing");
      connBtn.textContent = t("settings.connect.error");
      connBtn.classList.add("btn-status-err");
      connBtn.disabled = false;
    }

    // Quiz config
    $("sectionQuizTitle").textContent = t("settings.section.quiz");
    $("refreshListsBtn").disabled = loadingLibraries;
    $("refreshListsBtn").textContent = loadingLibraries ? t("settings.refresh_btn_loading") : t("settings.refresh_btn");
    $("libraryLabel").textContent = t("settings.library_label");
    $("libraryLoadingBadge").textContent = t("common.loading_badge");
    $("libraryLoadingBadge").classList.toggle("hidden", !loadingLibraries);

    const libSel = $("librarySelect");
    libSel.innerHTML = "";
    if (plexLibraries.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = loadingLibraries
        ? t("settings.library_placeholder_loading")
        : plexState === "connected"
          ? t("settings.library_placeholder_empty")
          : t("settings.library_placeholder_idle");
      libSel.appendChild(opt);
      libSel.disabled = true;
    } else {
      for (const lib of plexLibraries) {
        const opt = document.createElement("option");
        opt.value = lib.id;
        opt.textContent = lib.title;
        libSel.appendChild(opt);
      }
      libSel.disabled = false;
      if (selectedLibraryId && plexLibraries.some((l) => l.id === selectedLibraryId)) {
        libSel.value = selectedLibraryId;
      } else {
        selectedLibraryId = plexLibraries[0].id;
        libSel.value = selectedLibraryId;
      }
    }

    $("sectionLogTitle").textContent = t("settings.section.log");
    $("clearLogBtn").textContent = t("settings.clear_log");
    $("startQuizBtn").textContent = t("settings.start_btn");
    $("pwaHintText").textContent = t("web.pwa_hint");
    renderLogs();
  }

  function renderGameView() {
    $("roundBadge").textContent = t("game.round", { count: roundCount });
    $("bufferBadge").textContent = t("game.buffer", { count: songQueue.length, total: BUFFER_SIZE });
    $("gamePlayerInfo").textContent = t("game.player_info", { source: activeSourceLabel || "-" });
    $("gameStatusText").textContent = t(statusKey);

    $("heroIdleText").textContent = t("game.card.idle");
    $("heroMysteryTitle").textContent = t("game.card.mystery_title");
    $("heroMysteryHint").textContent = t("game.card.mystery_hint");
    $("revealBandLabel").textContent = t("game.reveal.label_band");
    $("revealAlbumLabel").textContent = t("game.reveal.label_album");
    $("revealTrackLabel").textContent = t("game.reveal.label_track");
    $("gameSectionLogTitle").textContent = t("settings.section.log");
    $("gameClearLogBtn").textContent = t("settings.clear_log");
    renderLogs();

    const hasTrack = currentTrack !== null;
    $("heroCard").classList.toggle("revealed", revealed);
    $("heroIdleState").classList.toggle("hidden", hasTrack);
    $("heroMysteryState").classList.toggle("hidden", !hasTrack || revealed);
    $("heroRevealState").classList.toggle("hidden", !revealed);

    if (revealed && currentTrack) {
      $("revealYear").textContent = displayYear(currentTrack);
      $("revealYearSource").textContent = formatYearSource(currentTrack);
      $("revealBandValue").textContent = displayArtist(currentTrack);
      $("revealAlbumValue").textContent = displayAlbum(currentTrack);
      $("revealTrackValue").textContent = currentTrack.title || t("common.unknown");
    }

    $("audioPanel").classList.toggle("hidden", !hasTrack);
    $("autoplayHint").textContent = t("web.audio_autoplay_hint");

    $("nextSongBtn").textContent = t("game.btn.next");
    $("nextSongBtn").disabled = songQueue.length === 0;
    $("pauseBtn").disabled = !hasTrack;
    $("pauseBtn").classList.toggle("is-paused", paused);
    $("pauseBtn").textContent = paused ? t("game.btn.resume") : t("game.btn.pause");
    $("revealBtn").textContent = t("game.btn.reveal");
    $("revealBtn").disabled = !hasTrack || revealed;
    $("backBtn").textContent = t("game.btn.back");
  }

  // ==================== PLEX CONNECTION ====================
  async function connectPlex() {
    if (!config.plexEnabled) return;
    if (!hasPlexCreds()) {
      plexState = "error";
      plexError = t("log.plex_creds_missing");
      addLog(plexError);
      render();
      return;
    }

    plexState = "connecting";
    plexError = "";
    loadingLibraries = true;
    addLog(t("log.plex_connecting"));
    render();

    try {
      let conn = null;
      if (config.plexServerId || config.plexServerName) {
        if (accountServers.length === 0) {
          accountServers = await Plex.listAccountServers(config.plexToken);
        }
        const match = accountServers.find(
          (s) => (config.plexServerId && s.id === config.plexServerId) || (config.plexServerName && s.name === config.plexServerName)
        );
        if (match) {
          conn = await Plex.connectToServer(match, config.plexToken);
        }
      }
      if (!conn && config.plexUrl) {
        conn = await Plex.connectManual(config.plexUrl, config.plexToken);
      }
      if (!conn) {
        throw new Error(t("error.plex_no_reachable"));
      }

      plexConnection = conn;
      plexState = "connected";
      const hint = conn.viaAccount ? t("log.plex_connected_account") : conn.uri;
      addLog(t("log.plex_connected", { name: conn.name, hint }));
      await loadPlexLibraries();
    } catch (err) {
      plexState = "error";
      plexConnection = null;
      plexLibraries = [];
      loadingLibraries = false;
      plexError = err && err.message ? err.message : String(err);
      addLog(t("log.plex_connect_error", { error: plexError }));
    }
    render();
  }

  async function loadPlexLibraries() {
    if (!plexConnection) return;
    loadingLibraries = true;
    render();
    try {
      plexLibraries = await Plex.getMusicLibraries(plexConnection);
      if (plexLibraries.length > 0 && !plexLibraries.some((l) => l.id === selectedLibraryId)) {
        selectedLibraryId = plexLibraries[0].id;
      }
      addLog(t("log.libraries_found", { count: plexLibraries.length }));
    } catch (err) {
      plexLibraries = [];
      addLog(t("log.libraries_error", { error: err.message || err }));
    } finally {
      loadingLibraries = false;
      render();
    }
  }

  // ==================== QUIZ ENGINE (CLIENT-SIDE) ====================
  function shuffle(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function pickNextRawTrack() {
    if (allTracks.length === 0) return null;
    if (remainingTracks.length === 0) {
      remainingTracks = shuffle([...allTracks]);
    }
    return remainingTracks.pop();
  }

  async function fillBuffer(abortSignal) {
    while (!abortSignal.aborted && gameActive) {
      if (songQueue.length < BUFFER_SIZE) {
        const raw = pickNextRawTrack();
        if (!raw) break;
        try {
          let track = raw;
          if (raw.source === "local") {
            const meta = await Tags.readAudioTags(raw.file);
            if (abortSignal.aborted) return;
            track = {
              id: raw.id,
              file: raw.file,
              title: meta.title,
              artist: meta.artist,
              album: meta.album,
              albumArtist: meta.albumArtist,
              isSampler: meta.isSampler,
              tagYear: meta.tagYear,
              yearSource: meta.tagYear !== null ? "tag" : "unknown",
              source: "local",
            };
          } else {
            track = { ...raw };
            if (plexConnection) {
              await Plex.prepareTrack(plexConnection, track);
              if (abortSignal.aborted) return;
            }
          }

          songQueue.push(track);
          if (roundCount === 0 && currentTrack === null) {
            statusKey = "game.status.ready";
          }
          renderGameView();
        } catch (err) {
          addLog(t("log.preload_error", { error: err.message || err }));
        }
        await new Promise((r) => setTimeout(r, 120));
      } else {
        await new Promise((r) => setTimeout(r, 500));
      }
    }
  }

  function revokeCurrentUrl() {
    if (currentObjectUrl) {
      try {
        URL.revokeObjectURL(currentObjectUrl);
      } catch (_) {}
      currentObjectUrl = "";
    }
  }

  async function startQuiz() {
    const errBanner = $("startErrorBanner");
    errBanner.classList.add("hidden");

    const isLocal = config.sourceMode !== "plex" || !config.plexEnabled;
    if (isLocal) {
      if (localFiles.length === 0) {
        errBanner.textContent = t("log.no_local_files");
        errBanner.classList.remove("hidden");
        return;
      }
    } else if (plexState !== "connected" || !plexConnection || !selectedLibraryId) {
      errBanner.textContent = t("log.invalid_plex_selection");
      errBanner.classList.remove("hidden");
      return;
    }

    if (gameAbort) gameAbort.abort();
    gameAbort = new AbortController();
    const signal = gameAbort.signal;

    gameActive = true;
    songQueue = [];
    allTracks = [];
    remainingTracks = [];
    currentTrack = null;
    revokeCurrentUrl();
    roundCount = 0;
    revealed = false;
    paused = false;
    statusKey = "game.status.scanning";
    $("autoplayHint").classList.add("hidden");

    if (isLocal) {
      activeSourceLabel = localSourceName || t("settings.tab.local");
      allTracks = localFiles.map((file, idx) => ({
        id: `local-${idx}-${file.name}`,
        file,
        source: "local",
      }));
      remainingTracks = shuffle([...allTracks]);
      addLog(t("log.songs_ready", { count: allTracks.length }));
      statusKey = "game.status.buffering";
      render();
      fillBuffer(signal);
    } else {
      const lib = plexLibraries.find((l) => l.id === selectedLibraryId);
      activeSourceLabel = lib ? lib.title : "Plex";
      addLog(t("log.scanning", { title: activeSourceLabel }));
      render();
      try {
        const tracks = await Plex.scanLibraryTracks(plexConnection, selectedLibraryId);
        if (signal.aborted) return;
        allTracks = tracks;
        remainingTracks = shuffle([...allTracks]);
        if (tracks.length === 0) {
          addLog(t("log.no_songs", { title: activeSourceLabel }));
          statusKey = "game.status.no_songs";
          render();
          return;
        }
        addLog(t("log.songs_ready", { count: tracks.length }));
        statusKey = "game.status.buffering";
        render();
        fillBuffer(signal);
      } catch (err) {
        addLog(t("log.quiz_start_error", { error: err.message || err }));
        statusKey = "game.status.load_error";
        render();
      }
    }
  }

  function playNextSong() {
    if (songQueue.length === 0) {
      statusKey = "game.status.waiting";
      renderGameView();
      return;
    }

    const track = songQueue.shift();
    currentTrack = track;
    roundCount += 1;
    revealed = false;
    paused = false;
    statusKey = "game.status.playing";
    $("autoplayHint").classList.add("hidden");

    const audio = $("audioPlayer");
    audio.pause();
    revokeCurrentUrl();

    if (track.source === "local" && track.file) {
      currentObjectUrl = URL.createObjectURL(track.file);
      audio.src = currentObjectUrl;
    } else if (track.streamUrl) {
      audio.src = track.streamUrl;
    }

    // Call play() synchronously inside the user click handler for mobile autoplay compatibility
    const playPromise = audio.play();
    if (playPromise && typeof playPromise.catch === "function") {
      playPromise.catch(() => {
        $("autoplayHint").classList.remove("hidden");
      });
    }

    renderGameView();
  }

  function togglePause() {
    if (!currentTrack) return;
    const audio = $("audioPlayer");
    if (paused) {
      paused = false;
      statusKey = "game.status.playing";
      audio.play().catch(() => {
        $("autoplayHint").classList.remove("hidden");
      });
    } else {
      paused = true;
      statusKey = "game.status.paused";
      audio.pause();
    }
    renderGameView();
  }

  function revealTrack() {
    if (!currentTrack) return;
    revealed = true;
    statusKey = "game.status.reveal";
    renderGameView();
  }

  function stopQuiz() {
    if (gameAbort) {
      gameAbort.abort();
      gameAbort = null;
    }
    const audio = $("audioPlayer");
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    revokeCurrentUrl();
    gameActive = false;
    currentTrack = null;
    songQueue = [];
    revealed = false;
    paused = false;
    addLog(t("log.quiz_stopped"));
    render();
  }

  // ==================== SETTINGS MODAL ====================
  function stopPinPoll() {
    pinActive = false;
    if (pinTimer) {
      clearTimeout(pinTimer);
      pinTimer = null;
    }
  }

  function getPlexTestSignature() {
    const token = $("dialogTokenInput").value.trim();
    if (modalPlexMode === "account") {
      return `account|${$("dialogServerSelect").value || ""}|${token}`;
    }
    return `manual|${$("dialogUrlInput").value.trim()}|${token}`;
  }

  function renderTestConnUi() {
    const btn = $("testConnBtn");
    const status = $("testConnStatus");
    if (!btn || !status) return;
    btn.className = "btn btn-sm";
    status.className = "hint-text";
    if (modalTestState === "testing") {
      btn.classList.add("btn-secondary");
      btn.disabled = true;
      btn.textContent = t("dialog.test_btn_busy");
      status.textContent = modalTestMessage || t("dialog.test_connecting");
    } else if (modalTestState === "ok") {
      btn.classList.add("btn-status-ok");
      btn.disabled = true;
      btn.textContent = t("dialog.test_btn_ok");
      status.className = "status-text-ok";
      status.textContent = modalTestMessage;
    } else if (modalTestState === "error") {
      btn.classList.add("btn-status-err");
      btn.disabled = false;
      btn.textContent = t("dialog.test_btn");
      status.className = "status-text-err";
      status.textContent = modalTestMessage;
    } else {
      btn.classList.add("btn-secondary");
      btn.disabled = false;
      btn.textContent = t("dialog.test_btn");
      status.textContent = t("dialog.test_idle");
    }
  }

  function syncModalTestStateWithInputs() {
    if (modalTestState === "testing") return;
    if (modalVerifiedSig !== null && getPlexTestSignature() === modalVerifiedSig) {
      modalTestState = "ok";
      modalTestMessage = modalVerifiedMessage;
    } else {
      modalTestState = "idle";
      modalTestMessage = "";
    }
    renderTestConnUi();
  }

  function setModalPlexMode(mode) {
    modalPlexMode = mode === "manual" ? "manual" : "account";
    $("plexTabAccountBtn")?.classList.toggle("active", modalPlexMode === "account");
    $("plexTabManualBtn")?.classList.toggle("active", modalPlexMode === "manual");
    $("plexAccountPanel")?.classList.toggle("hidden", modalPlexMode !== "account");
    $("plexManualPanel")?.classList.toggle("hidden", modalPlexMode !== "manual");
  }

  function renderModalTexts() {
    $("dialogHeader").textContent = t("dialog.header");
    const dialogVer = $("dialogVersionBadge");
    if (dialogVer) dialogVer.textContent = `v${APP_VERSION}`;
    $("dialogSubtitle").textContent = t("dialog.subtitle");
    $("dialogLangSection").textContent = t("dialog.section.language");
    $("dialogLangLabel").textContent = t("dialog.language_label");

    $("dialogPlexEnabledLabel").textContent = t("dialog.plex_enabled");
    $("dialogPlexSection").textContent = t("dialog.section.plex");
    const tabAccountBtn = $("plexTabAccountBtn");
    if (tabAccountBtn) tabAccountBtn.textContent = t("dialog.plex_mode.account");
    const tabManualBtn = $("plexTabManualBtn");
    if (tabManualBtn) tabManualBtn.textContent = t("dialog.plex_mode.manual");
    $("pinLoginBtn").textContent = t("dialog.pin_login_btn");
    $("pinCancelBtn").textContent = t("dialog.pin_cancel_btn");
    $("signOutBtn").textContent = t("dialog.sign_out_btn");
    $("pinOpenLink").textContent = t("dialog.pin.open_link");
    $("pinCopyBtn").textContent = t("dialog.pin.copy_code");

    $("dialogServerLabel").textContent = t("dialog.server_label");
    $("loadServersBtn").textContent = t("dialog.load_servers_btn");
    $("dialogUrlLabel").textContent = t("dialog.url_label");
    $("dialogUrlInput").placeholder = t("dialog.url_placeholder");
    $("dialogTokenLabel").textContent = t("dialog.token_label");
    $("dialogTokenInput").placeholder = config.plexToken
      ? t("dialog.token_saved_placeholder")
      : t("dialog.token_placeholder");
    $("toggleTokenBtn").textContent = $("dialogTokenInput").type === "password"
      ? t("dialog.token_show")
      : t("dialog.token_hide");

    renderTestConnUi();
    const prefix = helpExpanded ? "▾" : "▸";
    $("helpToggleBtn").textContent = t("dialog.help_toggle", { prefix });
    // Static trusted HTML from our own i18n catalog.
    $("helpBox").innerHTML = t("dialog.help_html");
    $("helpBox").classList.toggle("hidden", !helpExpanded);
    $("dialogStorageHint").textContent = t("dialog.storage_hint");
    $("dialogCancelBtn").textContent = t("dialog.cancel_btn");
    $("dialogSaveBtn").textContent = t("dialog.save_btn");
  }

  function populateServerSelect(selectedId = "", selectedName = "") {
    const sel = $("dialogServerSelect");
    sel.innerHTML = "";

    let matched = false;
    for (const s of modalServers) {
      const opt = document.createElement("option");
      opt.value = s.id || s.name;
      opt.dataset.serverName = s.name || "";
      opt.textContent = Plex.serverLabel(s);
      sel.appendChild(opt);
      if ((selectedId && s.id === selectedId) || (!selectedId && selectedName && s.name === selectedName)) {
        sel.value = opt.value;
        matched = true;
      }
    }
    if (!matched && (selectedId || selectedName)) {
      const opt = document.createElement("option");
      opt.value = selectedId || selectedName;
      opt.dataset.serverName = selectedName || selectedId;
      opt.textContent = t("server.saved", { name: selectedName || selectedId });
      sel.appendChild(opt);
      sel.value = opt.value;
      matched = true;
    }
    if (sel.options.length === 0) {
      const ph = document.createElement("option");
      ph.value = "";
      ph.textContent = t("dialog.server_placeholder");
      sel.appendChild(ph);
      sel.disabled = true;
    } else {
      sel.disabled = false;
      if (!matched) sel.selectedIndex = 0;
    }
  }

  function openSettingsModal() {
    modalDraftLang = getLanguage();
    modalServers = [...accountServers];
    helpExpanded = false;

    const defaultMode = (!config.plexServerId && !config.plexServerName && config.plexUrl && config.plexToken)
      ? "manual"
      : "account";
    setModalPlexMode(defaultMode);

    $("dialogLangSelect").value = modalDraftLang;
    $("dialogPlexEnabled").checked = Boolean(config.plexEnabled);
    $("dialogPlexFields").classList.toggle("hidden", !config.plexEnabled);
    $("dialogUrlInput").value = config.plexUrl || "";
    $("dialogTokenInput").value = "";
    $("dialogTokenInput").type = "password";
    $("testConnStatus").textContent = t("dialog.test_idle");
    $("serversStatusText").textContent = "";
    $("pinBox").classList.add("hidden");
    $("pinCancelBtn").classList.add("hidden");
    $("pinLoginBtn").disabled = false;
    $("signOutBtn").classList.toggle("hidden", !config.plexToken);

    populateServerSelect(config.plexServerId, config.plexServerName);
    if (plexState === "connected" && plexConnection) {
      modalVerifiedSig = getPlexTestSignature();
      modalVerifiedMessage = t("dialog.test_already_connected", { name: plexConnection.name });
      modalTestState = "ok";
      modalTestMessage = modalVerifiedMessage;
    } else {
      modalVerifiedSig = null;
      modalVerifiedMessage = "";
      modalTestState = "idle";
      modalTestMessage = "";
    }
    renderModalTexts();
    $("settingsModal").classList.remove("hidden");
  }

  function closeSettingsModal(revertLang = true) {
    stopPinPoll();
    if (revertLang && getLanguage() !== modalDraftLang) {
      setLanguage(modalDraftLang, false);
    }
    $("settingsModal").classList.add("hidden");
    render();
  }

  function handleLocalFileList(fileList, isFolderPick) {
    const picked = Array.from(fileList || []).filter(Tags.isSupportedAudioFile);
    if (picked.length === 0) {
      addLog(t("log.no_supported_files"));
      $("startErrorBanner").textContent = t("log.no_supported_files");
      $("startErrorBanner").classList.remove("hidden");
      return;
    }
    $("startErrorBanner").classList.add("hidden");
    localFiles = picked;
    if (isFolderPick && picked[0].webkitRelativePath) {
      localSourceName = picked[0].webkitRelativePath.split("/")[0] || t("settings.tab.local");
    } else {
      localSourceName = `${picked.length} file(s)`;
    }
    config.sourceMode = "local";
    saveConfig();
    addLog(t("log.local_selected", { count: picked.length, name: localSourceName }));
    render();
  }

  function bindEvents() {
    $("openSettingsBtn").addEventListener("click", openSettingsModal);

    $("tabLocalBtn").addEventListener("click", () => {
      config.sourceMode = "local";
      saveConfig();
      render();
    });

    $("tabPlexBtn").addEventListener("click", () => {
      if (!config.plexEnabled) {
        openSettingsModal();
        return;
      }
      config.sourceMode = "plex";
      saveConfig();
      render();
    });

    $("chooseFolderBtn").addEventListener("click", () => {
      $("folderInput").value = "";
      $("folderInput").click();
    });

    $("chooseFilesBtn").addEventListener("click", () => {
      $("filesInput").value = "";
      $("filesInput").click();
    });

    $("folderInput").addEventListener("change", (e) => handleLocalFileList(e.target.files, true));
    $("filesInput").addEventListener("change", (e) => handleLocalFileList(e.target.files, false));

    $("connectStatusBtn").addEventListener("click", () => {
      if (plexState === "error" || !hasPlexCreds()) {
        openSettingsModal();
        return;
      }
      connectPlex();
    });

    $("refreshListsBtn").addEventListener("click", () => {
      if (plexConnection) loadPlexLibraries();
      else connectPlex();
    });

    $("librarySelect").addEventListener("change", (e) => {
      selectedLibraryId = e.target.value;
    });

    const handleClearLogs = (e) => {
      e.preventDefault();
      e.stopPropagation();
      logs = [];
      renderLogs();
    };
    $("clearLogBtn").addEventListener("click", handleClearLogs);
    $("gameClearLogBtn").addEventListener("click", handleClearLogs);

    $("startQuizBtn").addEventListener("click", startQuiz);
    $("nextSongBtn").addEventListener("click", playNextSong);
    $("pauseBtn").addEventListener("click", togglePause);
    $("revealBtn").addEventListener("click", revealTrack);
    $("backBtn").addEventListener("click", stopQuiz);

    // Sync pause button with native audio controls
    $("audioPlayer").addEventListener("play", () => {
      $("autoplayHint").classList.add("hidden");
      if (gameActive && paused) {
        paused = false;
        statusKey = "game.status.playing";
        renderGameView();
      }
    });

    $("audioPlayer").addEventListener("pause", () => {
      const audio = $("audioPlayer");
      if (gameActive && !paused && !audio.ended && currentTrack) {
        paused = true;
        statusKey = "game.status.paused";
        renderGameView();
      }
    });

    // Settings modal events
    $("dialogLangSelect").addEventListener("change", (e) => {
      setLanguage(e.target.value, false);
      renderModalTexts();
      populateServerSelect(
        $("dialogServerSelect").value,
        $("dialogServerSelect").selectedOptions[0]?.dataset?.serverName || ""
      );
    });

    $("dialogPlexEnabled").addEventListener("change", (e) => {
      $("dialogPlexFields").classList.toggle("hidden", !e.target.checked);
    });

    $("plexTabAccountBtn")?.addEventListener("click", () => {
      setModalPlexMode("account");
      syncModalTestStateWithInputs();
    });
    $("plexTabManualBtn")?.addEventListener("click", () => {
      setModalPlexMode("manual");
      syncModalTestStateWithInputs();
    });
    $("dialogServerSelect").addEventListener("change", syncModalTestStateWithInputs);
    $("dialogUrlInput").addEventListener("input", syncModalTestStateWithInputs);
    $("dialogTokenInput").addEventListener("input", syncModalTestStateWithInputs);

    $("toggleTokenBtn").addEventListener("click", () => {
      const input = $("dialogTokenInput");
      input.type = input.type === "password" ? "text" : "password";
      $("toggleTokenBtn").textContent = input.type === "password" ? t("dialog.token_show") : t("dialog.token_hide");
    });

    $("helpToggleBtn").addEventListener("click", () => {
      helpExpanded = !helpExpanded;
      const prefix = helpExpanded ? "▾" : "▸";
      $("helpToggleBtn").textContent = t("dialog.help_toggle", { prefix });
      $("helpBox").classList.toggle("hidden", !helpExpanded);
    });

    $("signOutBtn").addEventListener("click", () => {
      config.plexToken = "";
      config.plexServerId = "";
      config.plexServerName = "";
      accountServers = [];
      modalServers = [];
      plexConnection = null;
      plexLibraries = [];
      plexState = "idle";
      saveConfig();
      $("signOutBtn").classList.add("hidden");
      $("dialogTokenInput").value = "";
      populateServerSelect("", "");
      modalVerifiedSig = null;
      modalVerifiedMessage = "";
      modalTestState = "idle";
      modalTestMessage = "";
      renderModalTexts();
      addLog(t("log.plex_signed_out"));
    });

    $("pinLoginBtn").addEventListener("click", async () => {
      stopPinPoll();
      pinActive = true;
      $("pinLoginBtn").disabled = true;
      $("pinCancelBtn").classList.remove("hidden");
      $("pinBox").classList.remove("hidden");
      $("pinCodeValue").classList.add("hidden");
      $("pinActions").classList.add("hidden");
      $("pinMessage").textContent = t("dialog.pin.requesting");

      try {
        const pin = await Plex.startPinLogin();
        if (!pinActive) return;
        $("pinMessage").textContent = t("dialog.pin.instructions");
        $("pinCodeValue").textContent = pin.code;
        $("pinCodeValue").classList.remove("hidden");
        $("pinOpenLink").href = pin.linkUrl;
        $("pinActions").classList.remove("hidden");

        const deadline = Date.now() + 180000;
        const poll = async () => {
          if (!pinActive) return;
          if (Date.now() > deadline) {
            stopPinPoll();
            $("pinMessage").textContent = t("dialog.pin.error_expired");
            $("pinCodeValue").classList.add("hidden");
            $("pinActions").classList.add("hidden");
            $("pinCancelBtn").classList.add("hidden");
            $("pinLoginBtn").disabled = false;
            return;
          }
          try {
            const st = await Plex.pollPin(pin.id);
            if (!pinActive) return;
            if (st.authToken) {
              stopPinPoll();
              config.plexToken = st.authToken;
              config.plexEnabled = true;
              saveConfig();
              $("signOutBtn").classList.remove("hidden");
              $("pinCodeValue").classList.add("hidden");
              $("pinActions").classList.add("hidden");
              $("pinCancelBtn").classList.add("hidden");
              $("pinLoginBtn").disabled = false;
              $("pinMessage").textContent = t("dialog.pin.success_loading");

              accountServers = await Plex.listAccountServers(st.authToken);
              modalServers = [...accountServers];
              if (modalServers.length > 0) {
                populateServerSelect(modalServers[0].id, modalServers[0].name);
                $("pinMessage").textContent = t("dialog.servers_found", { count: modalServers.length });
              } else {
                populateServerSelect("", "");
                $("pinMessage").textContent = t("dialog.servers_none");
              }
              syncModalTestStateWithInputs();
              renderModalTexts();
              return;
            }
            if (st.expired) {
              stopPinPoll();
              $("pinMessage").textContent = t("dialog.pin.error_expired");
              $("pinCodeValue").classList.add("hidden");
              $("pinActions").classList.add("hidden");
              $("pinCancelBtn").classList.add("hidden");
              $("pinLoginBtn").disabled = false;
              return;
            }
          } catch (_) {}
          pinTimer = setTimeout(poll, 2000);
        };
        pinTimer = setTimeout(poll, 2000);
      } catch (err) {
        stopPinPoll();
        $("pinMessage").textContent = t("dialog.pin.error_generic", { error: err.message || err });
        $("pinCancelBtn").classList.add("hidden");
        $("pinLoginBtn").disabled = false;
      }
    });

    $("pinCancelBtn").addEventListener("click", () => {
      stopPinPoll();
      $("pinBox").classList.add("hidden");
      $("pinCancelBtn").classList.add("hidden");
      $("pinLoginBtn").disabled = false;
    });

    $("pinCopyBtn").addEventListener("click", async () => {
      const code = $("pinCodeValue").textContent.trim();
      if (!code) return;
      try {
        await navigator.clipboard.writeText(code);
        $("pinMessage").textContent = t("dialog.pin.copied", { code });
      } catch (_) {}
    });

    $("loadServersBtn").addEventListener("click", async () => {
      const token = $("dialogTokenInput").value.trim() || config.plexToken;
      if (!token) {
        $("serversStatusText").textContent = t("dialog.test_missing_token");
        return;
      }
      $("serversStatusText").textContent = t("dialog.servers_loading");
      try {
        accountServers = await Plex.listAccountServers(token);
        modalServers = [...accountServers];
        populateServerSelect(config.plexServerId, config.plexServerName);
        $("serversStatusText").textContent = modalServers.length > 0
          ? t("dialog.servers_found", { count: modalServers.length })
          : t("dialog.servers_none");
      } catch (err) {
        $("serversStatusText").textContent = t("dialog.servers_error_msg", { error: err.message || err });
      }
    });

    $("testConnBtn").addEventListener("click", async () => {
      if (modalTestState === "ok") return;
      const token = $("dialogTokenInput").value.trim() || config.plexToken;
      const url = $("dialogUrlInput").value.trim();
      const sel = $("dialogServerSelect");
      const serverId = modalPlexMode === "account" ? (sel.value || "") : "";

      if (!token) {
        modalTestState = "error";
        modalTestMessage = t("dialog.test_missing_token");
        renderTestConnUi();
        return;
      }
      if (modalPlexMode === "account" && !serverId) {
        modalTestState = "error";
        modalTestMessage = t("dialog.test_missing_target");
        renderTestConnUi();
        return;
      }
      if (modalPlexMode === "manual" && !url) {
        modalTestState = "error";
        modalTestMessage = t("dialog.test_missing_target");
        renderTestConnUi();
        return;
      }

      const testedSig = getPlexTestSignature();
      modalTestState = "testing";
      modalTestMessage = t("dialog.test_connecting");
      renderTestConnUi();
      try {
        let conn = null;
        if (modalPlexMode === "account") {
          const srv = modalServers.find((s) => s.id === serverId || s.name === serverId);
          if (!srv) throw new Error(t("error.plex_no_reachable"));
          conn = await Plex.connectToServer(srv, token);
        } else {
          conn = await Plex.connectManual(url, token);
        }
        const suffix = conn.viaAccount ? t("dialog.test_ok_account") : "";
        const okMsg = t("dialog.test_ok", { name: conn.name, suffix });
        modalVerifiedSig = testedSig;
        modalVerifiedMessage = okMsg;
        if (getPlexTestSignature() === testedSig) {
          modalTestState = "ok";
          modalTestMessage = okMsg;
          renderTestConnUi();
        } else {
          modalTestState = "idle";
          syncModalTestStateWithInputs();
        }
      } catch (err) {
        modalTestState = "error";
        modalTestMessage = t("dialog.test_error", { error: err.message || err });
        renderTestConnUi();
      }
    });

    $("dialogCancelBtn").addEventListener("click", () => closeSettingsModal(true));

    $("dialogSaveBtn").addEventListener("click", () => {
      stopPinPoll();
      const chosenLang = $("dialogLangSelect").value;
      if (chosenLang !== modalDraftLang) {
        setLanguage(chosenLang, true);
        addLog(t("log.language_changed", { language: chosenLang === "de" ? "Deutsch" : "English" }));
      } else {
        setLanguage(chosenLang, true);
      }

      const oldEnabled = config.plexEnabled;
      const oldUrl = config.plexUrl;
      const oldToken = config.plexToken;
      const oldServerId = config.plexServerId;

      config.plexEnabled = $("dialogPlexEnabled").checked;
      if (!config.plexEnabled) {
        config.sourceMode = "local";
        if (oldEnabled) addLog(t("log.plex_disabled"));
        plexConnection = null;
        plexLibraries = [];
        plexState = "idle";
      } else if (!oldEnabled) {
        addLog(t("log.plex_enabled"));
      }

      config.plexUrl = $("dialogUrlInput").value.trim();
      const typedToken = $("dialogTokenInput").value.trim();
      if (typedToken) config.plexToken = typedToken;

      const sel = $("dialogServerSelect");
      if (modalPlexMode === "account") {
        config.plexServerId = sel.value || "";
        config.plexServerName = config.plexServerId ? (sel.selectedOptions[0]?.dataset?.serverName || "") : "";
      } else {
        config.plexServerId = "";
        config.plexServerName = "";
      }
      accountServers = [...modalServers];

      saveConfig();
      $("settingsModal").classList.add("hidden");

      const credsChanged =
        oldUrl !== config.plexUrl ||
        oldToken !== config.plexToken ||
        oldServerId !== config.plexServerId ||
        (!oldEnabled && config.plexEnabled);
      if (config.plexEnabled && credsChanged && hasPlexCreds()) {
        connectPlex();
      } else {
        render();
      }
    });
  }

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    registerServiceWorker();
    render();
    if (config.plexEnabled && hasPlexCreds() && config.sourceMode === "plex") {
      connectPlex();
    }
  });
})();
