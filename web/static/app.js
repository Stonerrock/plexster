(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  let state = null;
  let strings = {};
  let pollTimer = null;
  let pinPollTimer = null;
  let lastAudioUrl = "";
  let helpExpanded = false;
  let modalDraftLang = "en";
  let modalPlexMode = "account"; // "account" | "manual"
  let modalServers = [];
  let folderBrowserCurrent = "";
  let modalTestState = "idle"; // "idle" | "testing" | "ok" | "error"
  let modalTestMessage = "";
  let modalVerifiedSig = null;
  let modalVerifiedMessage = "";

  function tr(key, vars = {}) {
    let text = strings[key] !== undefined ? String(strings[key]) : key;
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, String(v));
    }
    return text.replaceAll("&&", "&");
  }

  function decodeHtmlEntities(raw) {
    const el = document.createElement("textarea");
    el.innerHTML = raw;
    return el.value;
  }

  function isPollingNeeded() {
    if (!state) return false;
    return Boolean(
      state.game.active ||
      state.plex.state === "connecting" ||
      state.plex.loading_libraries ||
      state.plex.loading_devices
    );
  }

  function schedulePoll() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    const delay = isPollingNeeded() ? 1000 : 4000;
    pollTimer = setTimeout(() => fetchState(false), delay);
  }

  async function apiJson(url, options = {}) {
    const opts = {
      headers: { "Content-Type": "application/json" },
      ...options,
    };
    const res = await fetch(url, opts);
    let data = null;
    try {
      data = await res.json();
    } catch (_) {
      data = null;
    }
    if (!res.ok) {
      const msg = (data && (data.message || data.detail)) || `HTTP ${res.status}`;
      const err = new Error(msg);
      err.data = data;
      throw err;
    }
    return data;
  }

  async function fetchState(forceAudioSync = false) {
    try {
      const next = await apiJson("/api/state", { headers: {} });
      state = next;
      strings = next.strings || {};
      document.documentElement.lang = next.lang || "en";
      render(forceAudioSync);
    } catch (err) {
      console.error("Failed to fetch state:", err);
    } finally {
      schedulePoll();
    }
  }

  function renderStaticTexts() {
    const cfg = state.config;
    document.title = tr("app.window_title");
    const verFooter = $("appVersionFooter");
    if (verFooter) verFooter.textContent = state.version ? `Plexster v${state.version}` : "";
    const starLink = $("githubStarLink");
    if (starLink) starLink.textContent = tr("footer.github_star");
    $("appSubtitle").textContent = cfg.plex_enabled ? tr("app.subtitle") : tr("app.subtitle_local");
    $("openSettingsBtn").textContent = tr("settings.open_btn");
    $("sectionSourceTitle").textContent = tr("settings.section.source");
    $("tabPlexBtn").textContent = tr("settings.tab.plex");
    $("tabLocalBtn").textContent = tr("settings.tab.local");

    $("localFolderLabel").textContent = tr("settings.local.folder_label");
    $("localFolderInput").placeholder = tr("settings.local.folder_placeholder");
    $("browseFolderBtn").textContent = tr("settings.local.browse_btn");
    $("localHintText").textContent = tr("settings.local.hint");

    $("sectionQuizTitle").textContent = tr("settings.section.quiz");
    $("libraryLabel").textContent = tr("settings.library_label");
    $("clientLabel").textContent = tr("settings.client_label");
    $("onlineCheckLabel").textContent = tr("settings.online_check");
    $("onlineCheckLabel").title = tr("settings.online_check_tip");

    $("sectionLogTitle").textContent = tr("settings.section.log");
    $("clearLogBtn").textContent = tr("settings.clear_log");
    $("gameSectionLogTitle").textContent = tr("settings.section.log");
    $("gameClearLogBtn").textContent = tr("settings.clear_log");
    $("startQuizBtn").textContent = tr("settings.start_btn");
    $("pwaHintText").textContent = tr("web.pwa_hint");

    // Game view
    $("heroIdleText").textContent = tr("game.card.idle");
    $("heroMysteryTitle").textContent = decodeHtmlEntities(tr("game.card.mystery_title"));
    $("heroMysteryHint").textContent = tr("game.card.mystery_hint");
    $("revealBandLabel").textContent = tr("game.reveal.label_band");
    $("revealAlbumLabel").textContent = tr("game.reveal.label_album");
    $("revealTrackLabel").textContent = tr("game.reveal.label_track");
    $("nextSongBtn").textContent = tr("game.btn.next");
    $("revealBtn").textContent = tr("game.btn.reveal");
    $("backBtn").textContent = tr("game.btn.back");
    $("autoplayHint").textContent = tr("web.audio_autoplay_hint");

    // Folder modal
    $("folderModalTitle").textContent = tr("web.folder_browse_title");
    $("folderParentBtn").textContent = tr("web.folder_parent");
    $("folderCloseBtn").textContent = tr("web.close_btn");
    $("folderSelectBtn").textContent = tr("web.folder_select_current");
  }

  function renderStartView() {
    const cfg = state.config;
    const plex = state.plex;
    const isLocal = cfg.source_mode !== "plex" || !cfg.plex_enabled;

    // Header status pill
    const pill = $("statusPill");
    pill.className = "pill";
    if (isLocal) {
      if (cfg.local_folder) {
        const folderName = cfg.local_folder.split(/[\\/]/).filter(Boolean).pop() || cfg.local_folder;
        pill.textContent = tr("settings.status.folder", { name: folderName });
        pill.classList.add("pill-ok");
      } else {
        pill.textContent = tr("settings.status.no_folder");
        pill.classList.add("pill-neutral");
      }
    } else if (plex.state === "connected") {
      pill.textContent = tr("settings.status.connected_server", { name: plex.server_name });
      pill.classList.add("pill-ok");
    } else if (plex.state === "connecting") {
      pill.textContent = tr("settings.status.connecting");
      pill.classList.add("pill-busy");
    } else if (plex.state === "error") {
      pill.textContent = tr("settings.status.connection_failed");
      pill.classList.add("pill-err");
    } else {
      pill.textContent = tr("settings.status.idle");
      pill.classList.add("pill-neutral");
    }

    // Source tabs
    const tabPlex = $("tabPlexBtn");
    const tabLocal = $("tabLocalBtn");
    tabPlex.className = "source-tab";
    tabLocal.className = "source-tab";
    if (!cfg.plex_enabled) {
      tabPlex.classList.add("disabled-plex");
      tabPlex.title = tr("settings.tab.plex_disabled_tip");
      tabLocal.classList.add("active");
    } else if (isLocal) {
      tabPlex.title = "";
      tabLocal.classList.add("active");
    } else {
      tabPlex.title = "";
      tabPlex.classList.add("active");
    }

    $("plexSourcePanel").classList.toggle("hidden", isLocal || !cfg.plex_enabled);
    $("localSourcePanel").classList.toggle("hidden", !isLocal);
    $("libraryRow").classList.toggle("hidden", isLocal);
    $("deviceRow").classList.toggle("hidden", isLocal);
    $("refreshListsBtn").classList.toggle("hidden", isLocal);

    // Plex summary & status button
    const summary = $("plexSummaryText");
    const connBtn = $("connectStatusBtn");
    connBtn.className = "btn btn-sm";
    if (plex.state === "connected") {
      const mode = plex.via_account ? tr("settings.plex.summary_account_mode") : cfg.url;
      summary.textContent = tr("settings.plex.summary_connected", { name: plex.server_name, mode });
      connBtn.textContent = tr("settings.connect.connected");
      connBtn.classList.add("btn-status-ok");
      connBtn.disabled = false;
    } else if (plex.state === "connecting") {
      summary.textContent = tr("settings.connect.connecting");
      connBtn.textContent = tr("settings.connect.connecting");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = true;
    } else if (plex.state === "error") {
      summary.textContent = plex.error || tr("settings.plex.summary_missing");
      connBtn.textContent = tr("settings.connect.error");
      connBtn.classList.add("btn-status-err");
      connBtn.disabled = false;
    } else if (cfg.plex_server_name) {
      summary.textContent = tr("settings.plex.summary_account", { name: cfg.plex_server_name });
      connBtn.textContent = tr("settings.connect.idle");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = false;
    } else if (cfg.has_token && cfg.url) {
      summary.textContent = tr("settings.plex.summary_url", { url: cfg.url });
      connBtn.textContent = tr("settings.connect.idle");
      connBtn.classList.add("btn-secondary");
      connBtn.disabled = false;
    } else {
      summary.textContent = tr("settings.plex.summary_missing");
      connBtn.textContent = tr("settings.connect.error");
      connBtn.classList.add("btn-status-err");
      connBtn.disabled = false;
    }

    // Local folder input
    $("localFolderInput").value = cfg.local_folder || "";

    // Loading badges & refresh button
    const loadingLibs = Boolean(plex.loading_libraries);
    const loadingDevs = Boolean(plex.loading_devices);
    $("libraryLoadingBadge").classList.toggle("hidden", !loadingLibs);
    $("libraryLoadingBadge").textContent = tr("common.loading_badge");
    $("deviceLoadingBadge").classList.toggle("hidden", !loadingDevs);
    $("deviceLoadingBadge").textContent = tr("common.loading_badge");

    const refreshBtn = $("refreshListsBtn");
    refreshBtn.disabled = loadingLibs || loadingDevs;
    refreshBtn.textContent = (loadingLibs || loadingDevs)
      ? tr("settings.refresh_btn_loading")
      : tr("settings.refresh_btn");

    // Library select
    const libSelect = $("librarySelect");
    const libs = state.libraries || [];
    const currentLibVal = state.selected_library_id || "";
    libSelect.innerHTML = "";
    if (libs.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = loadingLibs
        ? tr("settings.library_placeholder_loading")
        : plex.state === "connected"
          ? tr("settings.library_placeholder_empty")
          : tr("settings.library_placeholder_idle");
      libSelect.appendChild(opt);
      libSelect.disabled = true;
    } else {
      for (const lib of libs) {
        const opt = document.createElement("option");
        opt.value = lib.id;
        opt.textContent = lib.title;
        libSelect.appendChild(opt);
      }
      libSelect.disabled = false;
      if (currentLibVal && libs.some((l) => l.id === currentLibVal)) {
        libSelect.value = currentLibVal;
      }
    }

    // Device select
    const devSelect = $("deviceSelect");
    const devs = state.devices || [];
    const currentDevVal = state.selected_device_id || "browser";
    devSelect.innerHTML = "";
    for (const dev of devs) {
      const opt = document.createElement("option");
      opt.value = dev.id;
      opt.textContent = dev.label;
      devSelect.appendChild(opt);
    }
    if (devs.some((d) => d.id === currentDevVal)) {
      devSelect.value = currentDevVal;
    }

    // Online check
    $("onlineCheckInput").checked = Boolean(cfg.online_year_check);

    renderLogs();
  }

  function renderLogs() {
    const entries = state && Array.isArray(state.logs) ? state.logs : [];
    for (const cid of ["logContainer", "gameLogContainer"]) {
      const container = $(cid);
      if (!container) continue;
      container.innerHTML = "";
      for (const entry of entries) {
        const line = document.createElement("div");
        line.className = "log-line";
        const ts = document.createElement("span");
        ts.className = "log-time";
        ts.textContent = entry.time;
        line.appendChild(ts);
        line.appendChild(document.createTextNode(entry.text));
        container.appendChild(line);
      }
      container.scrollTop = container.scrollHeight;
    }
  }

  function renderGameView(forceAudioSync) {
    const g = state.game;
    $("roundBadge").textContent = tr("game.round", { count: g.round || 0 });
    $("bufferBadge").textContent = tr("game.buffer", { count: g.queue_count || 0, total: g.queue_size || 3 });
    $("gamePlayerInfo").textContent = tr("game.player_info", {
      device: g.active_device || "-",
      source: g.active_source || "-",
    });
    $("gameStatusText").textContent = g.status || "";

    const hero = $("heroCard");
    hero.classList.toggle("revealed", Boolean(g.revealed));
    $("heroIdleState").classList.toggle("hidden", g.has_track);
    $("heroMysteryState").classList.toggle("hidden", !g.has_track || g.revealed);
    $("heroRevealState").classList.toggle("hidden", !g.revealed);

    if (g.revealed && g.reveal) {
      $("revealYear").textContent = g.reveal.year || "—";
      $("revealYearSource").textContent = g.reveal.year_source_text || "";
      $("revealBandValue").textContent = g.reveal.band || "—";
      $("revealAlbumValue").textContent = g.reveal.album || "—";
      $("revealTrackValue").textContent = g.reveal.track || "—";
    }

    renderLogs();

    $("nextSongBtn").disabled = g.queue_count <= 0;
    $("revealBtn").disabled = !g.has_track || g.revealed;

    const pauseBtn = $("pauseBtn");
    pauseBtn.disabled = !g.has_track;
    pauseBtn.classList.toggle("is-paused", Boolean(g.paused));
    pauseBtn.textContent = g.paused ? tr("game.btn.resume") : tr("game.btn.pause");

    // Browser audio playback
    const audioPanel = $("audioPanel");
    const audio = $("audioPlayer");
    const showAudio = Boolean(g.is_browser_playback && g.audio_url);
    audioPanel.classList.toggle("hidden", !showAudio);

    if (showAudio) {
      if (g.audio_url !== lastAudioUrl || forceAudioSync) {
        lastAudioUrl = g.audio_url;
        audio.src = g.audio_url;
        $("autoplayHint").classList.add("hidden");
        if (!g.paused) {
          audio.play().catch(() => {
            $("autoplayHint").classList.remove("hidden");
          });
        }
      } else {
        if (g.paused && !audio.paused) {
          audio.pause();
        } else if (!g.paused && audio.paused && audio.readyState > 0 && !audio.ended) {
          audio.play().catch(() => {
            $("autoplayHint").classList.remove("hidden");
          });
        }
      }
    } else if (lastAudioUrl) {
      lastAudioUrl = "";
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      $("autoplayHint").classList.add("hidden");
    }
  }

  function render(forceAudioSync = false) {
    if (!state) return;
    renderStaticTexts();
    const inGame = Boolean(state.game.active);
    $("startView").classList.toggle("hidden", inGame);
    $("gameView").classList.toggle("hidden", !inGame);
    if (inGame) {
      renderGameView(forceAudioSync);
    } else {
      if (lastAudioUrl) {
        const audio = $("audioPlayer");
        audio.pause();
        audio.removeAttribute("src");
        audio.load();
        lastAudioUrl = "";
      }
      renderStartView();
    }
  }

  // ==================== SETTINGS MODAL ====================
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
      btn.textContent = tr("dialog.test_btn_busy");
      status.textContent = modalTestMessage || tr("dialog.test_connecting");
    } else if (modalTestState === "ok") {
      btn.classList.add("btn-status-ok");
      btn.disabled = true;
      btn.textContent = tr("dialog.test_btn_ok");
      status.className = "status-text-ok";
      status.textContent = modalTestMessage;
    } else if (modalTestState === "error") {
      btn.classList.add("btn-status-err");
      btn.disabled = false;
      btn.textContent = tr("dialog.test_btn");
      status.className = "status-text-err";
      status.textContent = modalTestMessage;
    } else {
      btn.classList.add("btn-secondary");
      btn.disabled = false;
      btn.textContent = tr("dialog.test_btn");
      status.textContent = tr("dialog.test_idle");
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

  function renderSettingsModalTexts() {
    $("dialogHeader").textContent = tr("dialog.header");
    const dialogVer = $("dialogVersionBadge");
    if (dialogVer) dialogVer.textContent = state && state.version ? `v${state.version}` : "";
    $("dialogSubtitle").textContent = tr("dialog.subtitle");
    $("dialogLangSection").textContent = tr("dialog.section.language");
    $("dialogLangLabel").textContent = tr("dialog.language_label");

    $("dialogPlexEnabledLabel").textContent = tr("dialog.plex_enabled");
    $("dialogPlexSection").textContent = tr("dialog.section.plex");
    const tabAccountBtn = $("plexTabAccountBtn");
    if (tabAccountBtn) tabAccountBtn.textContent = tr("dialog.plex_mode.account");
    const tabManualBtn = $("plexTabManualBtn");
    if (tabManualBtn) tabManualBtn.textContent = tr("dialog.plex_mode.manual");
    $("pinLoginBtn").textContent = tr("dialog.pin_login_btn");
    $("pinCancelBtn").textContent = tr("dialog.pin_cancel_btn");
    $("pinOpenLink").textContent = tr("dialog.pin.open_link");
    $("pinCopyBtn").textContent = tr("dialog.pin.copy_code");

    $("dialogServerLabel").textContent = tr("dialog.server_label");
    $("loadServersBtn").textContent = tr("dialog.load_servers_btn");
    $("dialogUrlLabel").textContent = tr("dialog.url_label");
    $("dialogUrlInput").placeholder = tr("dialog.url_placeholder");
    $("dialogTokenLabel").textContent = tr("dialog.token_label");
    $("dialogTokenInput").placeholder = state && state.config.has_token
      ? tr("web.token_saved_placeholder")
      : tr("dialog.token_placeholder");
    $("toggleTokenBtn").textContent = $("dialogTokenInput").type === "password"
      ? tr("dialog.token_show")
      : tr("dialog.token_hide");

    renderTestConnUi();
    const prefix = helpExpanded ? "▾" : "▸";
    $("helpToggleBtn").textContent = tr("dialog.help_toggle", { prefix });
    // Static trusted HTML from our own core/locales catalogs.
    $("helpBox").innerHTML = tr("dialog.help_html");
    $("helpBox").classList.toggle("hidden", !helpExpanded);

    $("dialogStorageHint").textContent = tr("dialog.storage_hint");
    $("dialogCancelBtn").textContent = tr("dialog.cancel_btn");
    $("dialogSaveBtn").textContent = tr("dialog.save_btn");
  }

  function populateServerSelect(selectedId = "", selectedName = "") {
    const sel = $("dialogServerSelect");
    sel.innerHTML = "";

    let matched = false;
    for (const s of modalServers) {
      const opt = document.createElement("option");
      opt.value = s.id || s.name;
      opt.dataset.serverName = s.name || "";
      opt.textContent = s.label || s.name;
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
      opt.textContent = tr("server.saved", { name: selectedName || selectedId });
      sel.appendChild(opt);
      sel.value = opt.value;
      matched = true;
    }

    if (sel.options.length === 0) {
      const ph = document.createElement("option");
      ph.value = "";
      ph.textContent = tr("dialog.server_placeholder");
      sel.appendChild(ph);
      sel.disabled = true;
    } else {
      sel.disabled = false;
      if (!matched) sel.selectedIndex = 0;
    }
  }

  function openSettingsModal() {
    if (!state) return;
    const cfg = state.config;
    modalDraftLang = state.lang;
    modalServers = [...(state.plex.servers || [])];
    helpExpanded = false;

    const defaultMode = (!cfg.plex_server_id && !cfg.plex_server_name && cfg.url && cfg.has_token)
      ? "manual"
      : "account";
    setModalPlexMode(defaultMode);

    $("dialogLangSelect").value = state.lang;
    $("dialogPlexEnabled").checked = Boolean(cfg.plex_enabled);
    $("dialogPlexFields").classList.toggle("hidden", !cfg.plex_enabled);
    $("dialogUrlInput").value = cfg.url || "";
    $("dialogTokenInput").value = "";
    $("dialogTokenInput").type = "password";
    $("testConnStatus").textContent = tr("dialog.test_idle");
    $("serversStatusText").textContent = "";
    $("pinBox").classList.add("hidden");
    $("pinCancelBtn").classList.add("hidden");
    $("pinLoginBtn").disabled = false;

    populateServerSelect(cfg.plex_server_id, cfg.plex_server_name);
    if (state.plex.state === "connected" && state.plex.server_name) {
      modalVerifiedSig = getPlexTestSignature();
      modalVerifiedMessage = tr("dialog.test_already_connected", { name: state.plex.server_name });
      modalTestState = "ok";
      modalTestMessage = modalVerifiedMessage;
    } else {
      modalVerifiedSig = null;
      modalVerifiedMessage = "";
      modalTestState = "idle";
      modalTestMessage = "";
    }
    renderSettingsModalTexts();
    $("settingsModal").classList.remove("hidden");
  }

  function closeSettingsModal(restoreLang = true) {
    stopPinPoll();
    apiJson("/api/plex/pin/cancel", { method: "POST" }).catch(() => {});
    $("settingsModal").classList.add("hidden");
    if (restoreLang && state && modalDraftLang !== state.lang) {
      strings = state.strings || strings;
      render(false);
    }
  }

  function stopPinPoll() {
    if (pinPollTimer) {
      clearTimeout(pinPollTimer);
      pinPollTimer = null;
    }
  }

  async function pollPinStatus() {
    try {
      const res = await apiJson("/api/plex/pin/status", { headers: {} });
      $("pinBox").classList.remove("hidden");
      $("pinMessage").textContent = res.message || "";

      if (res.status === "waiting" && res.pin) {
        $("pinCodeValue").textContent = res.pin;
        $("pinCodeValue").classList.remove("hidden");
        $("pinActions").classList.remove("hidden");
        $("pinOpenLink").href = res.url || "https://plex.tv/link";
        pinPollTimer = setTimeout(pollPinStatus, 1500);
      } else if (res.status === "requesting") {
        $("pinCodeValue").classList.add("hidden");
        $("pinActions").classList.add("hidden");
        pinPollTimer = setTimeout(pollPinStatus, 800);
      } else if (res.status === "success") {
        $("pinCodeValue").classList.add("hidden");
        $("pinActions").classList.add("hidden");
        $("pinCancelBtn").classList.add("hidden");
        $("pinLoginBtn").disabled = false;
        if (Array.isArray(res.servers) && res.servers.length > 0) {
          modalServers = res.servers;
          populateServerSelect(res.servers[0].id, res.servers[0].name);
        }
        syncModalTestStateWithInputs();
        await fetchState(false);
        $("dialogTokenInput").placeholder = tr("web.token_saved_placeholder");
      } else if (res.status === "error") {
        $("pinCodeValue").classList.add("hidden");
        $("pinActions").classList.add("hidden");
        $("pinCancelBtn").classList.add("hidden");
        $("pinLoginBtn").disabled = false;
      }
    } catch (err) {
      console.error("PIN poll failed:", err);
      $("pinCancelBtn").classList.add("hidden");
      $("pinLoginBtn").disabled = false;
    }
  }

  // ==================== FOLDER BROWSER MODAL ====================
  async function loadFolderBrowser(path = "") {
    const query = path ? `?path=${encodeURIComponent(path)}` : "";
    const data = await apiJson(`/api/fs/browse${query}`, { headers: {} });
    folderBrowserCurrent = data.current || "";
    $("folderCurrentPath").textContent = `${data.current} (${data.audio_count})`;

    const parentBtn = $("folderParentBtn");
    if (data.parent) {
      parentBtn.classList.remove("hidden");
      parentBtn.dataset.path = data.parent;
    } else {
      parentBtn.classList.add("hidden");
    }

    const list = $("folderList");
    list.innerHTML = "";
    if (!data.dirs || data.dirs.length === 0) {
      const empty = document.createElement("p");
      empty.className = "hint-text";
      empty.textContent = tr("web.folder_empty");
      list.appendChild(empty);
      return;
    }
    for (const dir of data.dirs) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "folder-item";
      btn.textContent = `📁 ${dir.name}`;
      btn.addEventListener("click", () => loadFolderBrowser(dir.path));
      list.appendChild(btn);
    }
  }

  // ==================== EVENT HANDLERS ====================
  function bindEvents() {
    $("openSettingsBtn").addEventListener("click", openSettingsModal);

    $("tabPlexBtn").addEventListener("click", async () => {
      if (!state) return;
      if (!state.config.plex_enabled) {
        openSettingsModal();
        return;
      }
      state = await apiJson("/api/settings", {
        method: "POST",
        body: JSON.stringify({ source_mode: "plex" }),
      });
      render(false);
    });

    $("tabLocalBtn").addEventListener("click", async () => {
      if (!state) return;
      state = await apiJson("/api/settings", {
        method: "POST",
        body: JSON.stringify({ source_mode: "local" }),
      });
      render(false);
    });

    $("connectStatusBtn").addEventListener("click", async () => {
      if (!state) return;
      if (state.plex.state === "error" || !state.config.has_token) {
        openSettingsModal();
        return;
      }
      state = await apiJson("/api/plex/connect", { method: "POST" });
      render(false);
      schedulePoll();
    });

    $("refreshListsBtn").addEventListener("click", async () => {
      state = await apiJson("/api/plex/refresh", { method: "POST" });
      render(false);
      schedulePoll();
    });

    $("browseFolderBtn").addEventListener("click", async () => {
      $("folderModal").classList.remove("hidden");
      await loadFolderBrowser(state && state.config.local_folder ? state.config.local_folder : "");
    });

    $("folderParentBtn").addEventListener("click", (e) => {
      const parentPath = e.currentTarget.dataset.path;
      if (parentPath) loadFolderBrowser(parentPath);
    });

    $("folderCloseBtn").addEventListener("click", () => {
      $("folderModal").classList.add("hidden");
    });

    $("folderSelectBtn").addEventListener("click", async () => {
      if (!folderBrowserCurrent) return;
      state = await apiJson("/api/settings", {
        method: "POST",
        body: JSON.stringify({ local_folder: folderBrowserCurrent, source_mode: "local" }),
      });
      $("folderModal").classList.add("hidden");
      render(false);
    });

    $("onlineCheckInput").addEventListener("change", async (e) => {
      state = await apiJson("/api/settings", {
        method: "POST",
        body: JSON.stringify({ online_year_check: Boolean(e.target.checked) }),
      });
      render(false);
    });

    const handleClearLogs = async (e) => {
      e.preventDefault();
      e.stopPropagation();
      state = await apiJson("/api/logs/clear", { method: "POST" });
      render(false);
    };
    $("clearLogBtn").addEventListener("click", handleClearLogs);
    $("gameClearLogBtn").addEventListener("click", handleClearLogs);

    $("startQuizBtn").addEventListener("click", async () => {
      $("startErrorBanner").classList.add("hidden");
      try {
        const res = await apiJson("/api/quiz/start", {
          method: "POST",
          body: JSON.stringify({
            source_mode: state.config.source_mode,
            library_id: $("librarySelect").value,
            device_id: $("deviceSelect").value || "browser",
            online_year_check: $("onlineCheckInput").checked,
            local_folder: state.config.local_folder,
          }),
        });
        state = res.state;
        render(true);
        schedulePoll();
      } catch (err) {
        $("startErrorBanner").textContent = err.message;
        $("startErrorBanner").classList.remove("hidden");
      }
    });

    // Game controls
    $("nextSongBtn").addEventListener("click", async () => {
      state = await apiJson("/api/quiz/next", { method: "POST" });
      render(true);
      schedulePoll();
    });

    $("pauseBtn").addEventListener("click", async () => {
      state = await apiJson("/api/quiz/pause", { method: "POST" });
      render(false);
    });

    $("revealBtn").addEventListener("click", async () => {
      state = await apiJson("/api/quiz/reveal", { method: "POST" });
      render(false);
    });

    $("backBtn").addEventListener("click", async () => {
      state = await apiJson("/api/quiz/stop", { method: "POST" });
      render(false);
      schedulePoll();
    });

    // Sync pause button if user taps native audio controls directly
    $("audioPlayer").addEventListener("play", () => {
      $("autoplayHint").classList.add("hidden");
      if (state && state.game.active && state.game.paused && state.game.is_browser_playback) {
        apiJson("/api/quiz/pause", { method: "POST" }).then((next) => {
          state = next;
          render(false);
        }).catch(() => {});
      }
    });

    $("audioPlayer").addEventListener("pause", () => {
      const audio = $("audioPlayer");
      if (audio.ended) return;
      if (state && state.game.active && !state.game.paused && state.game.is_browser_playback) {
        apiJson("/api/quiz/pause", { method: "POST" }).then((next) => {
          state = next;
          render(false);
        }).catch(() => {});
      }
    });

    // Settings modal interactions
    $("dialogLangSelect").addEventListener("change", async (e) => {
      const lang = e.target.value;
      try {
        const res = await apiJson(`/api/i18n/${encodeURIComponent(lang)}`, { headers: {} });
        modalDraftLang = res.lang;
        strings = res.strings;
        renderSettingsModalTexts();
        populateServerSelect(
          $("dialogServerSelect").value,
          $("dialogServerSelect").selectedOptions[0]?.dataset?.serverName || ""
        );
      } catch (err) {
        console.error(err);
      }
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
      $("toggleTokenBtn").textContent = input.type === "password"
        ? tr("dialog.token_show")
        : tr("dialog.token_hide");
    });

    $("helpToggleBtn").addEventListener("click", () => {
      helpExpanded = !helpExpanded;
      const prefix = helpExpanded ? "▾" : "▸";
      $("helpToggleBtn").textContent = tr("dialog.help_toggle", { prefix });
      $("helpBox").classList.toggle("hidden", !helpExpanded);
    });

    $("pinLoginBtn").addEventListener("click", async () => {
      $("pinLoginBtn").disabled = true;
      $("pinCancelBtn").classList.remove("hidden");
      $("pinBox").classList.remove("hidden");
      $("pinMessage").textContent = tr("dialog.pin.requesting");
      await apiJson("/api/plex/pin/start", { method: "POST" });
      pollPinStatus();
    });

    $("pinCancelBtn").addEventListener("click", async () => {
      stopPinPoll();
      await apiJson("/api/plex/pin/cancel", { method: "POST" });
      $("pinBox").classList.add("hidden");
      $("pinCancelBtn").classList.add("hidden");
      $("pinLoginBtn").disabled = false;
    });

    $("pinCopyBtn").addEventListener("click", async () => {
      const code = $("pinCodeValue").textContent.trim();
      if (!code) return;
      try {
        await navigator.clipboard.writeText(code);
        $("pinMessage").textContent = tr("dialog.pin.copied", { code });
      } catch (_) {}
    });

    $("loadServersBtn").addEventListener("click", async () => {
      $("serversStatusText").textContent = tr("dialog.servers_loading");
      const token = $("dialogTokenInput").value.trim();
      const res = await apiJson("/api/plex/servers", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      $("serversStatusText").textContent = res.message || "";
      if (Array.isArray(res.servers)) {
        modalServers = res.servers;
        populateServerSelect(state.config.plex_server_id, state.config.plex_server_name);
      }
    });

    $("testConnBtn").addEventListener("click", async () => {
      if (modalTestState === "ok") return;
      const testedSig = getPlexTestSignature();
      modalTestState = "testing";
      modalTestMessage = tr("dialog.test_connecting");
      renderTestConnUi();
      const sel = $("dialogServerSelect");
      const isManual = modalPlexMode === "manual";
      const serverId = isManual ? "" : (sel.value || "");
      const serverName = isManual ? "" : (sel.selectedOptions[0]?.dataset?.serverName || "");
      try {
        const res = await apiJson("/api/plex/test", {
          method: "POST",
          body: JSON.stringify({
            url: $("dialogUrlInput").value.trim(),
            token: $("dialogTokenInput").value.trim(),
            plex_server_id: serverId,
            plex_server_name: serverName,
            use_manual: isManual,
          }),
        });
        if (res.ok) {
          modalVerifiedSig = testedSig;
          modalVerifiedMessage = res.message || "";
          if (getPlexTestSignature() === testedSig) {
            modalTestState = "ok";
            modalTestMessage = modalVerifiedMessage;
            renderTestConnUi();
          } else {
            modalTestState = "idle";
            syncModalTestStateWithInputs();
          }
        } else {
          modalTestState = "error";
          modalTestMessage = res.message || "";
          renderTestConnUi();
        }
      } catch (err) {
        modalTestState = "error";
        modalTestMessage = err.message || String(err);
        renderTestConnUi();
      }
    });

    $("dialogCancelBtn").addEventListener("click", () => closeSettingsModal(true));

    $("dialogSaveBtn").addEventListener("click", async () => {
      stopPinPoll();
      const sel = $("dialogServerSelect");
      const isManual = modalPlexMode === "manual";
      const serverId = isManual ? "" : (sel.value || "");
      const serverName = (!isManual && serverId) ? (sel.selectedOptions[0]?.dataset?.serverName || "") : "";
      const payload = {
        language: $("dialogLangSelect").value,
        plex_enabled: $("dialogPlexEnabled").checked,
        url: $("dialogUrlInput").value.trim(),
        plex_server_id: serverId,
        plex_server_name: serverName,
      };
      const typedToken = $("dialogTokenInput").value.trim();
      if (typedToken) {
        payload.token = typedToken;
      }

      state = await apiJson("/api/settings", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      strings = state.strings || {};
      modalDraftLang = state.lang;
      closeSettingsModal(false);
      render(false);
      schedulePoll();
    });
  }

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    registerServiceWorker();
    fetchState(false);
  });
})();
