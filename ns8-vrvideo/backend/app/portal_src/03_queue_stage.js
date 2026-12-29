// ---- Tab 1: Queue & Stage, Now Playing, Reactions, Setlist Export, Live Channels ----

if (headerRoomBtn && roomQuickPopover) {
  headerRoomBtn.addEventListener("click", function () {
    var willOpen = roomQuickPopover.classList.contains("hidden");
    roomQuickPopover.classList.toggle("hidden", !willOpen);
    headerRoomBtn.setAttribute("aria-expanded", willOpen ? "true" : "false");
    if (willOpen && roomQuickInput) {
      roomQuickInput.value = String(getSelectedRoom() + 1);
      if (typeof roomQuickInput.focus === "function") roomQuickInput.focus();
    }
  });
  var quickPresets = roomQuickPopover.querySelectorAll("button[data-quick-room]");
  for (var qp = 0; qp < quickPresets.length; qp++) {
    quickPresets[qp].addEventListener("click", function () {
      var targetNum = parseInt(this.getAttribute("data-quick-room") || "1", 10);
      if (!isNaN(targetNum) && targetNum >= 1 && targetNum <= MAX_ROOMS) {
        applyRoomSelection(targetNum - 1);
        roomQuickPopover.classList.add("hidden");
        headerRoomBtn.setAttribute("aria-expanded", "false");
      }
    });
  }
}

if (roomQuickGoBtn && roomQuickInput) {
  roomQuickGoBtn.addEventListener("click", function () {
    var val = parseInt(roomQuickInput.value || "1", 10);
    if (!isNaN(val)) {
      var clamped = Math.max(1, Math.min(MAX_ROOMS, val));
      applyRoomSelection(clamped - 1);
      if (roomQuickPopover) roomQuickPopover.classList.add("hidden");
      if (headerRoomBtn) headerRoomBtn.setAttribute("aria-expanded", "false");
    }
  });
}

if (roomPrevBtn) {
  roomPrevBtn.addEventListener("click", function () {
    applyRoomSelection((getSelectedRoom() - 1 + MAX_ROOMS) % MAX_ROOMS);
  });
}
if (roomNextBtn) {
  roomNextBtn.addEventListener("click", function () {
    applyRoomSelection((getSelectedRoom() + 1) % MAX_ROOMS);
  });
}
if (roomNumberInput) {
  roomNumberInput.addEventListener("input", function () {
    var parsed = parseInt(roomNumberInput.value, 10);
    if (!isNaN(parsed) && parsed >= 1 && parsed <= MAX_ROOMS) {
      updateRoomLabels();
    }
  });
  roomNumberInput.addEventListener("change", function () {
    applyRoomSelection(getSelectedRoom());
  });
}
if (refreshRoomBtn) {
  refreshRoomBtn.addEventListener("click", loadRoomState);
}

function renderLiveChannels() {
  if (!liveChannelsCard || !liveChannelsList) return;
  if (!liveIngestEnabled || !Array.isArray(liveChannelsData) || !liveChannelsData.length) {
    liveChannelsCard.classList.add("hidden");
    clearNode(liveChannelsList);
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  clearNode(liveChannelsList);
  for (var i = 0; i < liveChannelsData.length; i++) {
    (function (ch) {
      if (!ch || typeof ch !== "object") return;
      var isLive = Boolean(ch.isLive);
      var rawPlayback = String(ch.playbackUrl || "").trim();
      var fullPlaybackUrl = rawPlayback;
      if (rawPlayback && rawPlayback.indexOf("/") === 0 && typeof window !== "undefined" && window.location && window.location.origin) {
        fullPlaybackUrl = window.location.origin + rawPlayback;
      }
      var chip = document.createElement("div");
      chip.className = "live-channel-chip" + (isLive ? " is-live" : "");

      var top = document.createElement("div");
      top.className = "live-channel-top";

      var titleEl = document.createElement("div");
      titleEl.className = "live-channel-title";
      titleEl.textContent = String(ch.title || ch.slug || "Live DJ");
      top.appendChild(titleEl);

      var statusPill = document.createElement("span");
      statusPill.className = "pill " + (isLive ? "live-on-air" : "live-offline");
      statusPill.textContent = isLive ? t("liveStatusOnAir") : t("liveStatusOffline");
      top.appendChild(statusPill);
      chip.appendChild(top);

      var sendLiveBtn = document.createElement("button");
      sendLiveBtn.type = "button";
      sendLiveBtn.className = (isLive ? "play-now" : "sec") + " sm";
      sendLiveBtn.setAttribute("data-role", "live-send-room");
      sendLiveBtn.textContent = t("btnSendLiveToRoom", { room: rLabel });
      sendLiveBtn.disabled = isRoomControlBlocked() || !fullPlaybackUrl;
      sendLiveBtn.addEventListener("click", function () {
        if (!fullPlaybackUrl) return;
        sendToRoom(
          {
            url: fullPlaybackUrl,
            title: String(ch.title || ch.slug || "Live DJ"),
            artist: "",
            mediaType: "live",
            duration: 0,
            thumbnailUrl: ""
          },
          sendLiveBtn,
          remoteMsg,
          true
        );
      });
      chip.appendChild(sendLiveBtn);
      liveChannelsList.appendChild(chip);
    })(liveChannelsData[i]);
  }
  liveChannelsCard.classList.remove("hidden");
}

function loadLiveChannels() {
  if (!liveIngestEnabled) {
    liveChannelsData = [];
    renderLiveChannels();
    return;
  }
  fetch("/api/v1/live/channels")
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300 && res.body && res.body.enabled !== false && Array.isArray(res.body.channels)) {
        liveChannelsData = res.body.channels;
      } else {
        liveChannelsData = [];
      }
      renderLiveChannels();
    })
    .catch(function () {
      liveChannelsData = [];
      renderLiveChannels();
    });
}

if (refreshLiveChannelsBtn) {
  refreshLiveChannelsBtn.addEventListener("click", loadLiveChannels);
}

function renderRoomLivePill(data) {
  if (!roomLivePill) return;
  var connected = Boolean(data && data.worldConnected);
  var ago = (data && typeof data.lastPollAgoSeconds === "number" && isFinite(data.lastPollAgoSeconds))
    ? Math.max(0, Math.round(data.lastPollAgoSeconds))
    : null;
  if (connected) {
    roomLivePill.className = "live-pill connected";
    roomLivePill.textContent = ago !== null
      ? t("roomLiveActiveAgo", { seconds: ago })
      : t("roomLiveActive");
  } else {
    roomLivePill.className = "live-pill offline";
    roomLivePill.textContent = t("roomLiveOffline");
  }
}

// ---- Dynamic Ambient Cover-Glow (8x8 Canvas Color Sampler) ----
function resetStageAmbientGlow() {
  if (!nowPlayingCard) return;
  if (nowPlayingCard.classList) nowPlayingCard.classList.remove("has-ambient-glow");
  if (nowPlayingCard.style) {
    try {
      if (typeof nowPlayingCard.style.removeProperty === "function") {
        nowPlayingCard.style.removeProperty("--stage-glow-rgb");
      } else {
        delete nowPlayingCard.style["--stage-glow-rgb"];
      }
    } catch (_rErr) {}
  }
}

function sampleStageAmbientGlow(imgEl) {
  if (!nowPlayingCard || !imgEl || typeof document === "undefined" || !document || typeof document.createElement !== "function") {
    return;
  }
  try {
    var canvas = document.createElement("canvas");
    if (!canvas || typeof canvas.getContext !== "function") return;
    canvas.width = 8;
    canvas.height = 8;
    var ctx = canvas.getContext("2d");
    if (!ctx || typeof ctx.drawImage !== "function" || typeof ctx.getImageData !== "function") return;
    ctx.drawImage(imgEl, 0, 0, 8, 8);
    var imgData = ctx.getImageData(0, 0, 8, 8);
    var pixels = imgData && imgData.data;
    if (!pixels || pixels.length < 4) return;
    var sumR = 0;
    var sumG = 0;
    var sumB = 0;
    var sumW = 0;
    for (var p = 0; p < pixels.length; p += 4) {
      var a = pixels[p + 3];
      if (a < 64) continue;
      var r = pixels[p];
      var g = pixels[p + 1];
      var b = pixels[p + 2];
      var maxC = Math.max(r, g, b);
      var minC = Math.min(r, g, b);
      var sat = maxC > 0 ? ((maxC - minC) / maxC) : 0;
      var lum = (r + g + b) / 3;
      var w = 0.25 + (sat * 1.6) + (lum > 35 && lum < 230 ? 0.45 : 0.05);
      sumR += r * w;
      sumG += g * w;
      sumB += b * w;
      sumW += w;
    }
    if (sumW <= 0) return;
    var avgR = Math.max(24, Math.min(245, Math.round(sumR / sumW)));
    var avgG = Math.max(24, Math.min(245, Math.round(sumG / sumW)));
    var avgB = Math.max(24, Math.min(245, Math.round(sumB / sumW)));
    var rgbVal = String(avgR) + ", " + String(avgG) + ", " + String(avgB);
    if (nowPlayingCard.style) {
      if (typeof nowPlayingCard.style.setProperty === "function") {
        nowPlayingCard.style.setProperty("--stage-glow-rgb", rgbVal);
      } else {
        nowPlayingCard.style["--stage-glow-rgb"] = rgbVal;
      }
    }
    if (nowPlayingCard.classList) nowPlayingCard.classList.add("has-ambient-glow");
  } catch (_glowErr) {
    resetStageAmbientGlow();
  }
}

// ---- Spotify-Connect Live Transport Deck & Lyrics Sync ----
function getLiveTransportPositionSec() {
  var pos = Math.max(0, Number(roomTransportState.positionSec) || 0);
  if (!roomTransportState.paused && roomTransportState.updatedAtUnix > 0) {
    var nowUnix = (Date.now() + serverClockOffsetMs) / 1000;
    var elapsed = Math.max(0, nowUnix - roomTransportState.updatedAtUnix);
    pos += elapsed;
  }
  if (roomTransportState.durationSec > 0 && isFinite(roomTransportState.durationSec)) {
    pos = Math.min(roomTransportState.durationSec, pos);
  }
  return Math.max(0, pos);
}

function normalizeLyricsCue(rawCue) {
  if (!rawCue) return null;
  var startT = 0;
  var endT = 0;
  var text = "";
  if (Array.isArray(rawCue)) {
    if (rawCue.length < 3) return null;
    startT = Number(rawCue[0]);
    endT = Number(rawCue[1]);
    text = String(rawCue[2] || "").trim();
  } else if (typeof rawCue === "object") {
    startT = Number(rawCue.t !== undefined ? rawCue.t : rawCue.start);
    if (rawCue.end !== undefined && isFinite(Number(rawCue.end))) {
      endT = Number(rawCue.end);
    } else if (rawCue.d !== undefined && isFinite(Number(rawCue.d)) && Number(rawCue.d) > 0) {
      endT = (isFinite(startT) ? Math.max(0, startT) : 0) + Number(rawCue.d);
    }
    text = String(rawCue.text || "").trim();
  } else {
    return null;
  }
  if (!text) return null;
  if (!isFinite(startT) || startT < 0) startT = 0;
  if (!isFinite(endT) || endT < startT) endT = 0;
  return { t: startT, end: endT, d: endT > startT ? (endT - startT) : 0, text: text };
}

function highlightActiveLyricsCue(currentSec) {
  if (!activeLyricsOpen || !nowPlayingLyricsBody || !activeLyricsCues.length) return;
  var sec = Math.max(0, Number(currentSec) || 0);
  var matchedIdx = -1;
  for (var i = 0; i < activeLyricsCues.length; i++) {
    var cue = activeLyricsCues[i];
    if (!cue) continue;
    var startT = Math.max(0, Number(cue.t) || 0);
    var explicitEnd = (typeof cue.end === "number" && isFinite(cue.end) && cue.end > startT) ? cue.end : 0;
    var durT = Number(cue.d) || 0;
    var nextT = (i + 1 < activeLyricsCues.length && activeLyricsCues[i + 1])
      ? Math.max(startT, Number(activeLyricsCues[i + 1].t) || 0)
      : (explicitEnd > 0 ? explicitEnd : (durT > 0 ? (startT + durT) : (startT + 8)));
    var endT = explicitEnd > 0 ? explicitEnd : (durT > 0 ? Math.max(startT + durT, nextT) : nextT);
    if (sec >= startT && sec < endT + 0.25) {
      matchedIdx = i;
      break;
    }
    if (sec >= startT) {
      matchedIdx = i;
    }
  }
  if (matchedIdx === activeLyricsCueIndex) return;
  activeLyricsCueIndex = matchedIdx;
  var rows = nowPlayingLyricsBody.children || [];
  for (var r = 0; r < rows.length; r++) {
    var isAct = r === matchedIdx;
    if (rows[r] && rows[r].classList) {
      rows[r].classList.toggle("is-active", isAct);
    }
    if (isAct && rows[r] && typeof rows[r].scrollIntoView === "function") {
      try { rows[r].scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (_sErr) {}
    }
  }
}

function updateStageTransportDeckClock() {
  var dur = Math.max(0, Number(roomTransportState.durationSec) || 0);
  var isLive = Boolean(roomTransportState.isLive);
  var cur = getLiveTransportPositionSec();
  if (transportTimeCur) {
    transportTimeCur.textContent = formatTransportTime(cur);
  }
  if (transportTimeDur) {
    transportTimeDur.textContent = isLive ? "LIVE" : (dur > 0 ? formatTransportTime(dur) : "--:--");
  }
  if (transportSeekRange && !transportSeekDragging) {
    var maxSec = dur > 0 ? Math.max(1, Math.floor(dur)) : 100;
    if (typeof transportSeekRange.setAttribute === "function") {
      transportSeekRange.setAttribute("max", String(maxSec));
    }
    transportSeekRange.max = String(maxSec);
    transportSeekRange.value = dur > 0 ? String(Math.min(maxSec, Math.floor(cur))) : "0";
  }
  highlightActiveLyricsCue(cur);
}

function stopStageTransportClock() {
  if (stageTransportClockTimer && typeof clearInterval === "function") {
    clearInterval(stageTransportClockTimer);
    stageTransportClockTimer = null;
  }
}

function startStageTransportClock() {
  stopStageTransportClock();
  updateStageTransportDeckClock();
  if (currentActiveStageSeq < 0 || roomTransportState.paused) return;
  if (typeof setInterval === "function") {
    stageTransportClockTimer = setInterval(function () {
      if (currentActiveStageSeq < 0 || roomTransportState.paused) {
        stopStageTransportClock();
        return;
      }
      updateStageTransportDeckClock();
    }, 1000);
  }
}

function sendStageTransportCommand(cmdPayload, okToast) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  var body = Object.assign({ pin: getCleanPin() }, cmdPayload || {});
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/transport", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        if (okToast) {
          showPortalToast(okToast, { kind: "ok", durationMs: 2400 });
        }
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        showPortalToast(extractErrorMsg(res.body, t("errTransportFallback", { status: res.status })), { kind: "err" });
      }
    })
    .catch(function () {
      showPortalToast(t("errTransportNetwork"), { kind: "err" });
    });
}

function advanceRoomQueue(triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  if (triggerBtn) triggerBtn.disabled = true;
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/advance", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        showPortalToast(t("msgAdvanceDone"), { kind: "ok", durationMs: 2600 });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        showPortalToast(extractErrorMsg(res.body, t("errAdvanceFallback", { status: res.status })), { kind: "err" });
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      showPortalToast(t("errAdvanceFallback", { status: 0 }), { kind: "err" });
    });
}

function submitVoteToSkip(triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  if (triggerBtn) triggerBtn.disabled = true;
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/skip-vote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({})
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300 && res.body) {
        var key = String(roomId) + ":" + String(currentActiveStageSeq);
        votedSkipByRoomSeq[key] = Boolean(res.body.voted);
        if (res.body.triggered) {
          showPortalToast(t("msgVoteSkipTriggered"), { kind: "ok" });
        } else {
          showPortalToast(
            t("msgVoteSkipUpdated", {
              votes: Number(res.body.skipVotes || 0),
              threshold: Number(res.body.threshold || roomVoteSkipThreshold || 2)
            }),
            { kind: "info" }
          );
        }
        if (res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        showPortalToast(extractErrorMsg(res.body, t("errVoteSkipFallback", { status: res.status })), { kind: "err" });
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      showPortalToast(t("errVoteSkipFallback", { status: 0 }), { kind: "err" });
    });
}

function renderLyricsCues(cues) {
  if (!nowPlayingLyricsBody) return;
  clearNode(nowPlayingLyricsBody);
  var rawList = Array.isArray(cues) ? cues : [];
  var normalized = [];
  for (var k = 0; k < rawList.length; k++) {
    var normCue = normalizeLyricsCue(rawList[k]);
    if (normCue) normalized.push(normCue);
  }
  activeLyricsCues = normalized;
  activeLyricsCueIndex = -1;
  if (!activeLyricsCues.length) {
    var emptyEl = document.createElement("div");
    emptyEl.className = "lyrics-empty";
    emptyEl.textContent = t("lyricsEmptyUnavailable");
    nowPlayingLyricsBody.appendChild(emptyEl);
    return;
  }
  for (var i = 0; i < activeLyricsCues.length; i++) {
    (function (cue) {
      var cueT = cue.t;
      var row = document.createElement("div");
      row.className = "lyrics-cue-row";
      row.setAttribute("data-cue-t", String(cueT));
      if (cue.end > cueT) {
        row.setAttribute("data-cue-end", String(cue.end));
      }
      var timeSpan = document.createElement("span");
      timeSpan.className = "lyrics-cue-time";
      timeSpan.textContent = formatTransportTime(cueT);
      row.appendChild(timeSpan);
      var txtSpan = document.createElement("span");
      txtSpan.className = "lyrics-cue-text";
      txtSpan.textContent = cue.text;
      row.appendChild(txtSpan);
      row.addEventListener("click", function () {
        var locked = isStageControlLockedByPin();
        if (!isRoomControlBlocked() && !locked) {
          sendStageTransportCommand({ action: "seek", positionSec: cueT });
        }
      });
      nowPlayingLyricsBody.appendChild(row);
    })(activeLyricsCues[i]);
  }
  highlightActiveLyricsCue(getLiveTransportPositionSec());
}

function loadStageLyrics(dynSlot, lang) {
  if (!nowPlayingLyricsBody) return;
  if (typeof dynSlot !== "number" || dynSlot < 0) {
    renderLyricsCues([]);
    return;
  }
  activeLyricsDynSlot = dynSlot;
  var reqSeq = ++lyricsFetchSeq;
  clearNode(nowPlayingLyricsBody);
  var loadingEl = document.createElement("div");
  loadingEl.className = "lyrics-empty";
  loadingEl.textContent = t("lyricsLoading");
  nowPlayingLyricsBody.appendChild(loadingEl);

  var chosenLang = String(lang || (lyricsLangSelect && lyricsLangSelect.value) || "auto").trim() || "auto";
  fetch("/api/v1/dyn/subs/" + encodeURIComponent(String(dynSlot)) + ".json?lang=" + encodeURIComponent(chosenLang), { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      if (reqSeq !== lyricsFetchSeq) return;
      if (res.status >= 200 && res.status < 300 && res.body && Array.isArray(res.body.cues) && res.body.cues.length > 0) {
        renderLyricsCues(res.body.cues);
      } else {
        renderLyricsCues([]);
      }
    })
    .catch(function () {
      if (reqSeq !== lyricsFetchSeq) return;
      renderLyricsCues([]);
    });
}

if (transportRestartBtn) {
  transportRestartBtn.addEventListener("click", function () {
    sendStageTransportCommand({ action: "restart" }, t("stageTransportSent", { action: "RESTART" }));
  });
}
if (transportPlayPauseBtn) {
  transportPlayPauseBtn.addEventListener("click", function () {
    sendStageTransportCommand({ action: "toggle" });
  });
}
if (transportNextBtn) {
  transportNextBtn.addEventListener("click", function () {
    advanceRoomQueue(transportNextBtn);
  });
}
var transportSeekDebounceTimer = null;
var transportSeekLastSentPos = -1;
var transportSeekLastSentAt = 0;
var transportVolDebounceTimer = null;
var lastSentTransportVol = -1;

if (transportSeekRange) {
  transportSeekRange.addEventListener("input", function () {
    transportSeekDragging = true;
    var targetPos = Math.max(0, Number(transportSeekRange.value) || 0);
    if (transportTimeCur) transportTimeCur.textContent = formatTransportTime(targetPos);
  });
  transportSeekRange.addEventListener("change", function () {
    transportSeekDragging = false;
    var targetPos = Math.max(0, Number(transportSeekRange.value) || 0);
    if (transportSeekDebounceTimer) {
      clearTimeout(transportSeekDebounceTimer);
      transportSeekDebounceTimer = null;
    }
    var nowMs = Date.now();
    if (targetPos === transportSeekLastSentPos && (nowMs - transportSeekLastSentAt) < 180) {
      return;
    }
    transportSeekLastSentPos = targetPos;
    transportSeekLastSentAt = nowMs;
    sendStageTransportCommand({ action: "seek", positionSec: targetPos });
  });
}
if (transportVolumeRange) {
  transportVolumeRange.addEventListener("input", function () {
    var pct = Math.max(0, Math.min(100, Number(transportVolumeRange.value) || 0));
    var vol = Math.round(pct) / 100;
    if (transportVolDebounceTimer) clearTimeout(transportVolDebounceTimer);
    transportVolDebounceTimer = setTimeout(function () {
      transportVolDebounceTimer = null;
      if (vol !== lastSentTransportVol) {
        lastSentTransportVol = vol;
        sendStageTransportCommand({ action: "volume", volume: vol });
      }
    }, 150);
  });
  transportVolumeRange.addEventListener("change", function () {
    var pct = Math.max(0, Math.min(100, Number(transportVolumeRange.value) || 0));
    var vol = Math.round(pct) / 100;
    if (transportVolDebounceTimer) {
      clearTimeout(transportVolDebounceTimer);
      transportVolDebounceTimer = null;
    }
    if (vol !== lastSentTransportVol) {
      lastSentTransportVol = vol;
      sendStageTransportCommand({ action: "volume", volume: vol });
    }
  });
}
if (voteSkipBtn) {
  voteSkipBtn.addEventListener("click", function () {
    submitVoteToSkip(voteSkipBtn);
  });
}
if (nowPlayingLyricsBtn) {
  nowPlayingLyricsBtn.addEventListener("click", function () {
    activeLyricsOpen = !activeLyricsOpen;
    if (nowPlayingLyricsPanel) nowPlayingLyricsPanel.classList.toggle("hidden", !activeLyricsOpen);
    nowPlayingLyricsBtn.classList.toggle("is-open", activeLyricsOpen);
    if (typeof nowPlayingLyricsBtn.setAttribute === "function") {
      nowPlayingLyricsBtn.setAttribute("aria-expanded", activeLyricsOpen ? "true" : "false");
    }
    if (activeLyricsOpen && currentActiveDynSlot >= 0) {
      loadStageLyrics(currentActiveDynSlot, lyricsLangSelect ? lyricsLangSelect.value : "auto");
    }
  });
}
if (lyricsLangSelect) {
  lyricsLangSelect.addEventListener("change", function () {
    if (activeLyricsOpen && currentActiveDynSlot >= 0) {
      loadStageLyrics(currentActiveDynSlot, lyricsLangSelect.value);
    }
  });
}

function pickActiveStageItem(items) {
  if (!Array.isArray(items) || !items.length) return null;
  var bestPlayNow = null;
  var bestSeq = -Infinity;
  for (var i = 0; i < items.length; i++) {
    var it = items[i];
    if (!it || !it.playNow) continue;
    var seqVal = (typeof it.seq === "number" && isFinite(it.seq)) ? it.seq : i;
    if (bestPlayNow === null || seqVal >= bestSeq) {
      bestPlayNow = it;
      bestSeq = seqVal;
    }
  }
  return bestPlayNow || items[0] || null;
}

function renderNowPlayingStage(data) {
  var items = Array.isArray(data && data.items) ? data.items : [];
  var activeItem = pickActiveStageItem(items);

  var prevDynSlot = currentActiveDynSlot;
  currentActiveStageSeq = activeItem
    ? ((typeof activeItem.seq === "number")
      ? activeItem.seq
      : (typeof activeItem.slot === "number" ? activeItem.slot : -1))
    : -1;
  currentActiveDynSlot = (activeItem && typeof activeItem.dynSlot === "number" && activeItem.dynSlot >= 0)
    ? activeItem.dynSlot
    : -1;

  var activeStatus = activeItem ? String(activeItem.playbackStatus || "ready").toLowerCase() : "ready";
  var isStageError = Boolean(activeItem && activeStatus === "error");
  var isStagePending = Boolean(activeItem && activeStatus === "pending");

  if (nowPlayingCard) {
    nowPlayingCard.classList.toggle("has-error", isStageError);
  }
  if (nowPlayingThumbImg) {
    var hasDynThumb = Boolean(
      activeItem && activeItem.hasThumbnail && typeof activeItem.dynSlot === "number" && activeItem.dynSlot >= 0
    );
    if (hasDynThumb) {
      var thumbUrl = "/api/v1/dyn/thumb/" + String(activeItem.dynSlot) + ".jpg";
      if (thumbUrl !== stageBrokenThumbUrl) {
        setPreviewImgSrc(nowPlayingThumbImg, thumbUrl);
        nowPlayingThumbImg.classList.remove("hidden");
      } else {
        nowPlayingThumbImg.classList.add("hidden");
        resetStageAmbientGlow();
      }
    } else {
      stageBrokenThumbUrl = "";
      setPreviewImgSrc(nowPlayingThumbImg, "");
      nowPlayingThumbImg.classList.add("hidden");
      resetStageAmbientGlow();
    }
  } else if (!activeItem) {
    resetStageAmbientGlow();
  }
  if (nowPlayingTitle) {
    if (activeItem) {
      nowPlayingTitle.textContent = String(activeItem.title || activeItem.sourceUrl || activeItem.url || t("defaultMediaTitle"));
    } else if (computeEffectiveAutoDjActive()) {
      nowPlayingTitle.textContent = roomAutoDjEffectiveTitle || globalAutoDjDefaultTitle || "24/7 Auto-DJ";
    } else {
      nowPlayingTitle.textContent = t("nowPlayingIdle");
    }
  }
  if (nowPlayingStatusBadge) {
    if (!activeItem) {
      nowPlayingStatusBadge.className = "pill play-now hidden";
      nowPlayingStatusBadge.classList.add("hidden");
      nowPlayingStatusBadge.classList.add("play-now");
      nowPlayingStatusBadge.classList.remove("status-error");
      nowPlayingStatusBadge.textContent = t("pillPlayNow");
    } else if (isStageError) {
      nowPlayingStatusBadge.className = "pill status-error";
      nowPlayingStatusBadge.classList.remove("hidden");
      nowPlayingStatusBadge.classList.remove("play-now");
      nowPlayingStatusBadge.classList.add("status-error");
      nowPlayingStatusBadge.textContent = "\u26A0 " + t("pillStatusError");
    } else {
      nowPlayingStatusBadge.className = "pill play-now";
      nowPlayingStatusBadge.classList.remove("hidden");
      nowPlayingStatusBadge.classList.add("play-now");
      nowPlayingStatusBadge.classList.remove("status-error");
      nowPlayingStatusBadge.textContent = t("pillPlayNow");
    }
  }
  if (nowPlayingMeta) {
    clearNode(nowPlayingMeta);
    if (activeItem) {
      var mt = String(activeItem.mediaType || "video").toLowerCase();
      var tp = document.createElement("span");
      tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
      tp.textContent = mt.toUpperCase();
      nowPlayingMeta.appendChild(tp);

      if (isStagePending) {
        var pendPill = document.createElement("span");
        pendPill.className = "pill status-pending";
        pendPill.textContent = t("pillStatusChecking");
        nowPlayingMeta.appendChild(pendPill);
      }

      var singerName = String(activeItem.submittedBy || "").trim();
      if (singerName) {
        var sp = document.createElement("span");
        sp.className = "pill singer";
        sp.textContent = "\uD83C\uDFA4 " + singerName;
        nowPlayingMeta.appendChild(sp);
      }
      if (typeof activeItem.pitchSemitones === "number" && activeItem.pitchSemitones !== 0) {
        var pp = document.createElement("span");
        pp.className = "pill dsp-pitch";
        pp.textContent = (activeItem.pitchSemitones > 0 ? "+" : "") + String(activeItem.pitchSemitones) + "st";
        nowPlayingMeta.appendChild(pp);
      }
      if (typeof activeItem.playbackSpeed === "number" && isFinite(activeItem.playbackSpeed) && Math.abs(activeItem.playbackSpeed - 1) > 0.01) {
        var spd = document.createElement("span");
        spd.className = "pill dsp-speed";
        spd.textContent = String(activeItem.playbackSpeed) + "x";
        nowPlayingMeta.appendChild(spd);
      }
      if (activeItem.normalizeAudio) {
        var np = document.createElement("span");
        np.className = "pill dsp-norm";
        np.textContent = t("pillDspNorm");
        nowPlayingMeta.appendChild(np);
      }
    }
  }

  // Dedication strip inside Now Playing Card
  if (nowPlayingDedication) {
    var dedText = activeItem ? String(activeItem.dedication || "").trim() : "";
    if (dedText) {
      nowPlayingDedication.textContent = "\uD83D\uDC8C " + dedText;
      nowPlayingDedication.classList.remove("hidden");
    } else {
      nowPlayingDedication.textContent = "";
      nowPlayingDedication.classList.add("hidden");
    }
  }

  var lockedByHostMode = isStageControlLockedByPin();

  // Spotify-Connect Transport Deck
  var hasActiveTrack = Boolean(activeItem);
  var activeMt = activeItem ? String(activeItem.mediaType || "video").toLowerCase() : "video";
  roomTransportState.durationSec = activeItem ? Math.max(0, Number(activeItem.duration || 0) || 0) : 0;
  var isAutoDjRadio = Boolean(
    activeItem &&
    activeMt === "audio" &&
    roomTransportState.durationSec <= 0 &&
    String(activeItem.submittedBy || "").trim().toLowerCase() === "auto-dj"
  );
  roomTransportState.isLive = activeMt === "live" || isAutoDjRadio;
  if (data && typeof data === "object") {
    if (typeof data.transportSeq === "number" && isFinite(data.transportSeq)) {
      roomTransportState.seq = Math.max(0, Math.floor(data.transportSeq));
    }
    if (typeof data.transportPaused === "boolean") {
      roomTransportState.paused = data.transportPaused;
    } else if (Object.prototype.hasOwnProperty.call(data, "playbackTransport")) {
      roomTransportState.paused = String(data.playbackTransport || "").toLowerCase() === "paused";
    }
    if (typeof data.transportPositionSec === "number" && isFinite(data.transportPositionSec)) {
      roomTransportState.positionSec = Math.max(0, data.transportPositionSec);
    }
    if (typeof data.transportUpdatedAtUnix === "number" && isFinite(data.transportUpdatedAtUnix)) {
      roomTransportState.updatedAtUnix = Math.max(0, data.transportUpdatedAtUnix);
    }
    if (typeof data.transportSeekSeq === "number" && isFinite(data.transportSeekSeq)) {
      roomTransportState.seekSeq = Math.max(0, Math.floor(data.transportSeekSeq));
    }
    if (typeof data.transportVolume === "number" && isFinite(data.transportVolume)) {
      roomTransportState.volume = data.transportVolume;
    }
  }
  if (stageTransportDeck) {
    stageTransportDeck.classList.toggle("hidden", !hasActiveTrack);
  }
  var transportLocked = !hasActiveTrack || isRoomControlBlocked() || lockedByHostMode;
  if (transportRestartBtn) transportRestartBtn.disabled = transportLocked;
  if (transportPlayPauseBtn) {
    transportPlayPauseBtn.disabled = transportLocked;
    transportPlayPauseBtn.textContent = roomTransportState.paused ? "\u25B6" : "\u23F8";
    if (typeof transportPlayPauseBtn.setAttribute === "function") {
      transportPlayPauseBtn.setAttribute("aria-pressed", roomTransportState.paused ? "true" : "false");
    }
  }
  if (transportNextBtn) transportNextBtn.disabled = transportLocked;
  if (transportSeekRange) {
    transportSeekRange.disabled = transportLocked || roomTransportState.isLive || roomTransportState.durationSec <= 0;
  }
  if (transportVolumeRange) {
    transportVolumeRange.disabled = transportLocked;
    if (!document.activeElement || document.activeElement !== transportVolumeRange) {
      var volPct = (roomTransportState.volume >= 0 && roomTransportState.volume <= 1)
        ? Math.round(roomTransportState.volume * 100)
        : 100;
      transportVolumeRange.value = String(volPct);
    }
  }
  if (voteSkipBtn) {
    var showVoteSkip = Boolean(hasActiveTrack && roomVoteSkipThreshold >= 2);
    voteSkipBtn.classList.toggle("hidden", !showVoteSkip);
    if (showVoteSkip) {
      var skipVotesCount = Math.max(0, Math.floor(Number(activeItem.skipVotes || 0) || 0));
      var skipKey = String(getSelectedRoom()) + ":" + String(currentActiveStageSeq);
      voteSkipBtn.textContent = "\uD83D\uDC4E " + t("btnVoteSkipCount", {
        votes: skipVotesCount,
        threshold: roomVoteSkipThreshold
      });
      voteSkipBtn.classList.toggle("voted", Boolean(votedSkipByRoomSeq[skipKey]));
      voteSkipBtn.disabled = isRoomControlBlocked();
    }
  }
  if (nowPlayingLyricsBtn) {
    var canShowLyrics = Boolean(hasActiveTrack && currentActiveDynSlot >= 0);
    nowPlayingLyricsBtn.classList.toggle("hidden", !canShowLyrics);
    nowPlayingLyricsBtn.classList.toggle("has-subs", Boolean(activeItem && activeItem.hasSubtitles));
    nowPlayingLyricsBtn.disabled = !canShowLyrics;
  }
  if (!hasActiveTrack || currentActiveDynSlot < 0) {
    activeLyricsDynSlot = -1;
    activeLyricsCues = [];
    activeLyricsOpen = false;
    activeLyricsCueIndex = -1;
    if (nowPlayingLyricsPanel) nowPlayingLyricsPanel.classList.add("hidden");
    if (nowPlayingLyricsBtn) {
      nowPlayingLyricsBtn.classList.remove("is-open");
      if (typeof nowPlayingLyricsBtn.setAttribute === "function") {
        nowPlayingLyricsBtn.setAttribute("aria-expanded", "false");
      }
    }
  } else if (activeLyricsOpen && currentActiveDynSlot !== prevDynSlot) {
    loadStageLyrics(currentActiveDynSlot, lyricsLangSelect ? lyricsLangSelect.value : "auto");
  }
  if (hasActiveTrack) {
    startStageTransportClock();
  } else {
    stopStageTransportClock();
    updateStageTransportDeckClock();
  }

  if (nowPlayingChaptersWrap) {
    clearNode(nowPlayingChaptersWrap);
    var chapters = (activeItem && Array.isArray(activeItem.chapters)) ? activeItem.chapters : [];
    var validChapters = [];
    for (var ci = 0; ci < chapters.length && validChapters.length < 24; ci++) {
      var ch = chapters[ci];
      if (!ch || typeof ch !== "object") continue;
      var chTitle = String(ch.title || "").trim();
      var chTime = Number(ch.t);
      if (!isFinite(chTime) || chTime < 0) chTime = 0;
      if (!chTitle && chTime <= 0) continue;
      validChapters.push({ t: chTime, title: chTitle });
    }
    if (validChapters.length > 0) {
      var chLbl = document.createElement("div");
      chLbl.className = "now-playing-chapters-label";
      chLbl.textContent = t("stageChaptersLabel");
      nowPlayingChaptersWrap.appendChild(chLbl);

      var chList = document.createElement("div");
      chList.className = "now-playing-chapters-list";
      for (var cj = 0; cj < validChapters.length; cj++) {
        (function (chapterObj) {
          var chip = document.createElement("button");
          chip.type = "button";
          chip.className = "chapter-chip";
          chip.setAttribute("data-chapter-t", String(chapterObj.t));
          var tStr = formatChapterTime(chapterObj.t);
          chip.textContent = chapterObj.title ? (tStr + " " + chapterObj.title) : tStr;
          chip.title = t("chapterSeekTitle", { time: tStr });
          chip.disabled = transportLocked;
          chip.addEventListener("click", function () {
            sendStageTransportCommand({ action: "seek", positionSec: chapterObj.t });
          });
          chList.appendChild(chip);
        })(validChapters[cj]);
      }
      nowPlayingChaptersWrap.appendChild(chList);
      nowPlayingChaptersWrap.classList.remove("hidden");
    } else {
      nowPlayingChaptersWrap.classList.add("hidden");
    }
  }
  var disableStageActions = !isStageError || isRoomControlBlocked() || currentActiveStageSeq < 0 || lockedByHostMode;
  if (nowPlayingErrorBanner) {
    nowPlayingErrorBanner.classList.toggle("hidden", !isStageError);
  }
  if (nowPlayingErrorTitle) {
    nowPlayingErrorTitle.textContent = t("stagePlaybackErrorTitle");
  }
  if (nowPlayingErrorDetail) {
    nowPlayingErrorDetail.textContent = isStageError
      ? formatReasonCodeMessage(activeItem.errorCode, activeItem.errorMessage || t("errReasonGeneric"))
      : "";
  }
  if (nowPlayingRetryBtn) {
    nowPlayingRetryBtn.disabled = disableStageActions || stageRetryInFlight;
  }
  if (nowPlayingSkipBtn) {
    nowPlayingSkipBtn.disabled = disableStageActions;
  }

  var noticeKey = roomLastAutoSkipAt || roomLastAutoSkipNotice;
  if (roomLastAutoSkipNotice && noticeKey !== lastAutoSkipKeySeen) {
    lastAutoSkipKeySeen = noticeKey;
    autoSkipShownOnSeq = currentActiveStageSeq;
  } else if (roomLastAutoSkipNotice && autoSkipShownOnSeq >= 0 && currentActiveStageSeq >= 0 && currentActiveStageSeq !== autoSkipShownOnSeq) {
    dismissedAutoSkipKey = noticeKey;
  }
  var showAutoSkip = Boolean(roomLastAutoSkipNotice && noticeKey && noticeKey !== dismissedAutoSkipKey);
  if (roomAutoSkipNotice) {
    roomAutoSkipNotice.classList.toggle("hidden", !showAutoSkip);
  }
  if (roomAutoSkipNoticeText) {
    roomAutoSkipNoticeText.textContent = showAutoSkip
      ? t("autoSkipNoticePrefix", { notice: roomLastAutoSkipNotice })
      : "";
  }
}

if (nowPlayingThumbImg) {
  nowPlayingThumbImg.addEventListener("load", function () {
    sampleStageAmbientGlow(nowPlayingThumbImg);
  });
  nowPlayingThumbImg.addEventListener("error", function () {
    var failedSrc = (nowPlayingThumbImg.getAttribute && nowPlayingThumbImg.getAttribute("data-preview-src")) || nowPlayingThumbImg.src || "";
    if (failedSrc) stageBrokenThumbUrl = failedSrc;
    nowPlayingThumbImg.classList.add("hidden");
    resetStageAmbientGlow();
  });
}

if (roomAutoSkipDismissBtn) {
  roomAutoSkipDismissBtn.addEventListener("click", function () {
    dismissedAutoSkipKey = roomLastAutoSkipAt || roomLastAutoSkipNotice || "dismissed";
    if (roomAutoSkipNotice) roomAutoSkipNotice.classList.add("hidden");
  });
}

function retryRoomItem(seqNum, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    if (pinActionMsg) {
      pinActionMsg.className = "msg err";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("errRoomsDisabled");
    }
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    if (pinActionMsg) {
      pinActionMsg.className = "msg err";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("errRoomShutdown");
    }
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  if (seqNum < 0) return;
  stageRetryInFlight = true;
  if (triggerBtn) triggerBtn.disabled = true;
  if (pinActionMsg) {
    pinActionMsg.className = "msg info";
    pinActionMsg.classList.remove("hidden");
    pinActionMsg.textContent = t("msgRetryingTrack");
  }
  fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/retry", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      stageRetryInFlight = false;
      if (res.status >= 200 && res.status < 300) {
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = t("msgRetryingTrack");
        }
        showPortalToast(t("msgRetryingTrack"), { kind: "ok" });
        triggerHaptic(15);
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        if (triggerBtn) triggerBtn.disabled = false;
        var errTxt = extractErrorMsg(res.body, t("errRetryTrackFallback", { status: res.status }));
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
      }
    })
    .catch(function () {
      stageRetryInFlight = false;
      if (triggerBtn) triggerBtn.disabled = false;
      var netErr = t("errRetryTrackFallback", { status: 0 });
      if (pinActionMsg) {
        pinActionMsg.className = "msg err";
        pinActionMsg.classList.remove("hidden");
        pinActionMsg.textContent = netErr;
      }
      showPortalToast(netErr, { kind: "err" });
    });
}

if (nowPlayingRetryBtn) {
  nowPlayingRetryBtn.addEventListener("click", function () {
    if (currentActiveStageSeq >= 0) retryRoomItem(currentActiveStageSeq, nowPlayingRetryBtn);
  });
}

if (nowPlayingSkipBtn) {
  nowPlayingSkipBtn.addEventListener("click", function () {
    if (currentActiveStageSeq >= 0) removeRoomItem(currentActiveStageSeq, nowPlayingSkipBtn);
  });
}

// ---- Audience Reactions Bar ----
function translateReactionLabel(kind) {
  var k = String(kind || "").toLowerCase();
  if (k === "heart") return t("reactHeart");
  if (k === "star") return t("reactStar");
  if (k === "fire") return t("reactFire");
  if (k === "cheer") return t("reactCheer");
  return t("reactApplause");
}

function reactionEmojiChar(kind) {
  var k = String(kind || "").toLowerCase();
  if (k === "heart") return "\u2764\uFE0F";
  if (k === "star") return "\u2B50";
  if (k === "fire") return "\uD83D\uDD25";
  if (k === "cheer") return "\uD83C\uDF89";
  return "\uD83D\uDC4F";
}

function spawnFloatingReactions(kind) {
  if (!floatingReactionsLayer) return;
  try {
    if (typeof window !== "undefined" && window && typeof window.matchMedia === "function") {
      var mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      if (mq && mq.matches) return;
    }
  } catch (_mqErr) {}
  var glyph = reactionEmojiChar(kind);
  var offsets = [22, 40, 62, 78];
  var drifts = [-18, 14, -12, 20];
  for (var i = 0; i < 4; i++) {
    (function (idx) {
      var particle = document.createElement("span");
      particle.className = "floating-emoji";
      particle.textContent = glyph;
      if (particle.style) {
        particle.style.left = String(offsets[idx]) + "%";
        particle.style.animationDelay = String(idx * 95) + "ms";
        particle.style.animationDuration = String(2100 + idx * 180) + "ms";
        if (typeof particle.style.setProperty === "function") {
          particle.style.setProperty("--drift-x", String(drifts[idx]) + "px");
        }
      }
      floatingReactionsLayer.appendChild(particle);
      if (typeof setTimeout === "function") {
        setTimeout(function () {
          if (particle.parentNode && typeof particle.parentNode.removeChild === "function") {
            particle.parentNode.removeChild(particle);
          }
        }, 3200);
      }
    })(i);
  }
}

function showReactionBurst(kind, byName) {
  spawnFloatingReactions(kind);
  if (!reactionBurstBanner) return;
  var label = translateReactionLabel(kind);
  var sender = String(byName || "").trim() || t("hostRoleGuest");
  reactionBurstBanner.textContent = t("reactionBurstToast", { by: sender, kind: label });
  reactionBurstBanner.classList.remove("hidden");
  if (reactionBurstTimer && typeof clearTimeout === "function") {
    clearTimeout(reactionBurstTimer);
  }
  if (typeof setTimeout === "function") {
    reactionBurstTimer = setTimeout(function () {
      if (reactionBurstBanner) reactionBurstBanner.classList.add("hidden");
    }, 4500);
  }
}

// ---- Live Audience Quick Poll Card ----
function submitPollVote(optionIndex, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown) return;
  if (triggerBtn) triggerBtn.disabled = true;
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/poll/vote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ optionIndex: Number(optionIndex) || 0 })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        var pollObj = (res.body && res.body.poll) || roomActivePoll;
        var pId = (pollObj && pollObj.id) ? String(pollObj.id) : "active";
        votedPollByRoom[roomId] = pId + ":" + String(optionIndex);
        if (roomPollMsg) {
          roomPollMsg.className = "msg ok";
          roomPollMsg.classList.remove("hidden");
          roomPollMsg.textContent = t("msgPollVoted");
        }
        showPortalToast(t("msgPollVoted"), { kind: "ok", durationMs: 2400 });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else if (res.body && res.body.poll) {
          roomActivePoll = res.body.poll;
          renderRoomPoll(roomActivePoll);
        } else {
          loadRoomState();
        }
      } else {
        var errTxt = extractErrorMsg(res.body, t("errPollVoteFallback", { status: res.status }));
        if (roomPollMsg) {
          roomPollMsg.className = "msg err";
          roomPollMsg.classList.remove("hidden");
          roomPollMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      showPortalToast(t("errPollVoteFallback", { status: 0 }), { kind: "err" });
    });
}

function renderRoomPoll(pollData) {
  if (!roomPollCard) return;
  if (!pollData || typeof pollData !== "object" || !pollData.question || !Array.isArray(pollData.options) || !pollData.options.length) {
    roomPollCard.classList.add("hidden");
    if (roomPollOptions) clearNode(roomPollOptions);
    if (roomPollMsg) {
      roomPollMsg.className = "msg hidden";
      roomPollMsg.textContent = "";
    }
    return;
  }
  roomPollCard.classList.remove("hidden");
  var totalVotes = Math.max(0, Math.floor(Number(pollData.totalVotes || 0) || 0));
  if (roomPollQuestion) roomPollQuestion.textContent = String(pollData.question);
  if (roomPollTotal) roomPollTotal.textContent = t("pollTotalVotes", { count: totalVotes });
  if (!roomPollOptions) return;
  clearNode(roomPollOptions);
  var curRoomId = getSelectedRoom();
  var pollIdStr = String(pollData.id || "active");
  for (var i = 0; i < pollData.options.length; i++) {
    (function (opt, fallbackIdx) {
      if (!opt || typeof opt !== "object") return;
      var optIdx = typeof opt.index === "number" ? opt.index : fallbackIdx;
      var optLabel = String(opt.label || "").trim();
      var optVotes = Math.max(0, Math.floor(Number(opt.votes || 0) || 0));
      var pct = totalVotes > 0 ? Math.round((optVotes / totalVotes) * 100) : 0;
      var isChosen = votedPollByRoom[curRoomId] === (pollIdStr + ":" + String(optIdx));

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "poll-option-btn" + (isChosen ? " is-voted" : "");
      btn.setAttribute("data-role", "poll-vote-option");
      btn.setAttribute("data-poll-index", String(optIdx));
      btn.disabled = isRoomControlBlocked();

      var fill = document.createElement("span");
      fill.className = "poll-option-fill";
      if (fill.style) fill.style.width = String(pct) + "%";
      btn.appendChild(fill);

      var row = document.createElement("span");
      row.className = "poll-option-row";
      var lbl = document.createElement("span");
      lbl.className = "poll-option-label";
      lbl.textContent = optLabel;
      row.appendChild(lbl);
      var stat = document.createElement("span");
      stat.className = "poll-option-stat";
      stat.textContent = String(pct) + "% (" + String(optVotes) + ")";
      row.appendChild(stat);
      btn.appendChild(row);

      btn.addEventListener("click", function () {
        submitPollVote(optIdx, btn);
      });
      roomPollOptions.appendChild(btn);
    })(pollData.options[i], i);
  }
}

// ---- Shuffle Queue & Clear Broken Tracks ----
function shuffleRoomQueue(triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  if (triggerBtn) triggerBtn.disabled = true;
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/shuffle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        var count = (res.body && typeof res.body.shuffled === "number") ? res.body.shuffled : 0;
        var okTxt = t("msgQueueShuffled", { count: count });
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = okTxt;
        }
        showPortalToast(okTxt, { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        var errTxt = extractErrorMsg(res.body, t("errQueueShuffleFallback", { status: res.status }));
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      showPortalToast(t("errQueueShuffleFallback", { status: 0 }), { kind: "err" });
    });
}

function clearRoomErrorItems(triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  if (triggerBtn) triggerBtn.disabled = true;
  triggerHaptic(15);
  fetch("/api/v1/rooms/" + roomId + "/clear-errors", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        var removed = (res.body && typeof res.body.removed === "number") ? res.body.removed : 0;
        var okTxt = t("msgErrorsCleared", { count: removed });
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = okTxt;
        }
        showPortalToast(okTxt, { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        var errTxt = extractErrorMsg(res.body, t("errClearErrorsFallback", { status: res.status }));
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      showPortalToast(t("errClearErrorsFallback", { status: 0 }), { kind: "err" });
    });
}

if (shuffleQueueBtn) {
  shuffleQueueBtn.addEventListener("click", function () {
    shuffleRoomQueue(shuffleQueueBtn);
  });
}
if (clearErrorItemsBtn) {
  clearErrorItemsBtn.addEventListener("click", function () {
    clearRoomErrorItems(clearErrorItemsBtn);
  });
}

function renderReactionsState() {
  var allowed = Boolean(enableAudienceReactions && roomReactionsEnabled && roomsEnabled);
  if (reactionsBarWrap) {
    reactionsBarWrap.classList.toggle("hidden", !allowed);
  }
  var nowMs = Date.now();
  var cooling = nowMs < reactionCooldownUntilMs;
  if (reactionCooldownText) {
    if (cooling) {
      var secs = Math.max(1, Math.ceil((reactionCooldownUntilMs - nowMs) / 1000));
      reactionCooldownText.textContent = t("errReactionCooldown", { seconds: secs });
      reactionCooldownText.classList.remove("hidden");
    } else {
      reactionCooldownText.classList.add("hidden");
    }
  }
  if (reactionsBar) {
    var btns = reactionsBar.querySelectorAll("button[data-reaction]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].disabled = !allowed || roomShutdown || cooling || isFullRoomLockedByPin();
    }
  }
}

function startReactionCooldown() {
  reactionCooldownUntilMs = Date.now() + REACTION_COOLDOWN_MS;
  renderReactionsState();
  if (reactionCooldownTimer && typeof clearInterval === "function") {
    clearInterval(reactionCooldownTimer);
  }
  if (typeof setInterval === "function") {
    reactionCooldownTimer = setInterval(function () {
      if (Date.now() >= reactionCooldownUntilMs) {
        clearInterval(reactionCooldownTimer);
        reactionCooldownTimer = null;
      }
      renderReactionsState();
    }, 400);
  }
}

function sendReaction(kind) {
  var roomId = getSelectedRoom();
  if (!enableAudienceReactions || !roomReactionsEnabled) {
    if (reactionMsg) {
      reactionMsg.className = "msg err";
      reactionMsg.classList.remove("hidden");
      reactionMsg.textContent = t("errReactionDisabled");
    }
    return;
  }
  if (isRoomControlBlocked()) return;
  if (Date.now() < reactionCooldownUntilMs) return;

  if (isFullRoomLockedByPin()) {
    if (reactionMsg) {
      reactionMsg.className = "msg err";
      reactionMsg.classList.remove("hidden");
      reactionMsg.textContent = t("errPinRequiredAction", { room: formatRoomLabel(roomId) });
    }
    if (stageRoomPinInput && typeof stageRoomPinInput.focus === "function") stageRoomPinInput.focus();
    return;
  }
  triggerHaptic(15);
  startReactionCooldown();
  var reactHeaders = { "Content-Type": "application/json" };
  var reactPin = getCleanPin();
  if (reactPin) reactHeaders["X-Vrvideo-Room-Pin"] = reactPin;
  fetch("/api/v1/rooms/" + roomId + "/react", {
    method: "POST",
    headers: reactHeaders,
    body: JSON.stringify({
      kind: String(kind || "applause").toLowerCase(),
      by: getActiveSubmittedBy(),
      pin: reactPin
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        if (reactionMsg) {
          reactionMsg.className = "msg ok";
          reactionMsg.classList.remove("hidden");
          reactionMsg.textContent = t("reactionSentToast", { kind: translateReactionLabel(kind) });
        }
      } else if (reactionMsg) {
        reactionMsg.className = "msg err";
        reactionMsg.classList.remove("hidden");
        reactionMsg.textContent = extractErrorMsg(res.body, t("errReactionDisabled"));
      }
    })
    .catch(function () {});
}

if (reactionsBar) {
  reactionsBar.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== reactionsBar && (!btn.getAttribute || !btn.getAttribute("data-reaction"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === reactionsBar || !btn.getAttribute) return;
    var kind = btn.getAttribute("data-reaction");
    if (kind) sendReaction(kind);
  });
}

// ---- 1-Click Session Setlist .m3u Export ----
function exportRoomSetlistM3u() {
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown) return;
  var pinVal = getCleanPin();
  var headers = {};
  if (pinVal) {
    headers["X-Vrvideo-Room-Pin"] = pinVal;
  }
  var url = "/api/v1/rooms/" + roomId + "/setlist.m3u";
  fetch(url, { headers: headers, cache: "no-store" })
    .then(function (resp) {
      if (!resp.ok) {
        return resp.text().then(function () {
          if (pinActionMsg) {
            pinActionMsg.className = "msg err";
            pinActionMsg.classList.remove("hidden");
            pinActionMsg.textContent = t("errSetlistExport", { status: resp.status });
          }
        });
      }
      return resp.text().then(function (m3uBody) {
        if (typeof Blob === "function" && typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
          var blob = new Blob([m3uBody], { type: "audio/x-mpegurl;charset=utf-8" });
          var objUrl = URL.createObjectURL(blob);
          var link = document.createElement("a");
          link.href = objUrl;
          link.download = "vrvideo-room-" + String(roomId + 1) + "-setlist.m3u";
          if (document.body && typeof document.body.appendChild === "function") {
            document.body.appendChild(link);
            if (typeof link.click === "function") link.click();
            document.body.removeChild(link);
          } else if (typeof link.click === "function") {
            link.click();
          }
          if (typeof URL.revokeObjectURL === "function") {
            setTimeout(function () { URL.revokeObjectURL(objUrl); }, 1000);
          }
        }
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = t("msgSetlistExported");
        }
      });
    })
    .catch(function () {});
}

if (exportSetlistBtn) {
  exportSetlistBtn.addEventListener("click", exportRoomSetlistM3u);
}

// ---- Queue Item Actions ----
function moveRoomItem(seqNum, direction, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomShutdown");
    return;
  }
  if (triggerBtn) triggerBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ direction: direction, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = t("msgItemMovedNext");
        loadRoomState();
      } else {
        if (triggerBtn) triggerBtn.disabled = false;
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errItemMoveFallback", { status: res.status })
        );
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errItemMoveNetwork");
    });
}

function findQueuedItemSnapshot(seqNum) {
  var items = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items : [];
  for (var i = 0; i < items.length; i++) {
    var it = items[i];
    if (!it || typeof it !== "object") continue;
    var itSeq = (typeof it.seq === "number") ? it.seq : (typeof it.slot === "number" ? it.slot : -1);
    if (itSeq === seqNum) {
      var snapUrl = String(it.sourceUrl || it.url || "").trim();
      return {
        url: snapUrl,
        title: String(it.title || it.sourceUrl || it.url || t("defaultMediaTitle")).slice(0, 160),
        artist: String(it.artist || "").slice(0, 120),
        mediaType: normalizeMediaType(it.mediaType || "auto"),
        duration: Number(it.duration || 0) || 0,
        thumbnailUrl: "",
        submittedBy: String(it.submittedBy || "").slice(0, 40),
        playNow: Boolean(it.playNow)
      };
    }
  }
  return null;
}

function restoreRemovedQueueItem(snapshot, targetRoomId) {
  if (!snapshot || !snapshot.url) return;
  var roomId = (typeof targetRoomId === "number" && targetRoomId >= 0) ? targetRoomId : getSelectedRoom();
  fetch("/api/v1/rooms/" + roomId + "/enqueue", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      url: snapshot.url,
      title: snapshot.title,
      artist: snapshot.artist,
      mediaType: snapshot.mediaType,
      pin: getCleanPin(),
      duration: snapshot.duration,
      thumbnailUrl: snapshot.thumbnailUrl,
      submittedBy: snapshot.submittedBy || getActiveSubmittedBy(),
      sourceId: "",
      jellyfinItemId: "",
      playNow: Boolean(snapshot.playNow),
      allowDuplicate: true
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        showPortalToast(t("toastUndoRestored", { title: snapshot.title }), { kind: "ok" });
        triggerHaptic(18);
        loadRoomState();
      } else {
        showPortalToast(extractErrorMsg(res.body, t("errUndoFailed")), { kind: "err" });
      }
    })
    .catch(function () {
      showPortalToast(t("errUndoFailed"), { kind: "err" });
    });
}

function removeRoomItem(seqNum, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomShutdown");
    return;
  }
  var removedSnapshot = findQueuedItemSnapshot(seqNum);
  if (triggerBtn) triggerBtn.disabled = true;
  var pinVal = getCleanPin();
  var url = "/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum))
    + "?pin=" + encodeURIComponent(pinVal);
  fetch(url, { method: "DELETE" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = t("msgItemRemoved");
        if (removedSnapshot && removedSnapshot.url) {
          showPortalToast(
            t("toastItemRemoved", { title: removedSnapshot.title }),
            {
              durationMs: 5000,
              kind: "info",
              actionLabel: t("btnUndo"),
              onAction: function () {
                restoreRemovedQueueItem(removedSnapshot, roomId);
              }
            }
          );
        }
        loadRoomState();
      } else {
        if (triggerBtn) triggerBtn.disabled = false;
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errItemRemoveFallback", { status: res.status })
        );
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errItemRemoveNetwork");
    });
}

function toggleItemVote(seqNum, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errRoomShutdown");
    return;
  }
  var roomMap = votedSeqsByRoom[roomId] || {};
  var currentlyVoted = Boolean(roomMap[seqNum]);
  var nextVote = currentlyVoted ? 0 : 1;
  triggerHaptic(15);
  if (triggerBtn) triggerBtn.disabled = true;
  var voteHeaders = { "Content-Type": "application/json" };
  var votePin = getCleanPin();
  if (votePin) voteHeaders["X-Vrvideo-Room-Pin"] = votePin;
  fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/vote", {
    method: "POST",
    headers: voteHeaders,
    body: JSON.stringify({ vote: nextVote, pin: votePin })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        if (!votedSeqsByRoom[roomId]) votedSeqsByRoom[roomId] = {};
        var isNowVoted = (res.body && typeof res.body.voted === "boolean")
          ? res.body.voted
          : (nextVote === 1);
        votedSeqsByRoom[roomId][seqNum] = isNowVoted;
        var votesCount = (res.body && typeof res.body.votes === "number") ? res.body.votes : 0;
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = t("msgVoteUpdated", { votes: votesCount });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        if (triggerBtn) triggerBtn.disabled = false;
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errVoteFallback", { status: res.status })
        );
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errVoteNetwork");
    });
}

function buildRoomStateFingerprint(data) {
  if (!data || typeof data !== "object") return "";
  var items = Array.isArray(data.items) ? data.items : [];
  var itemSigs = [];
  for (var i = 0; i < items.length; i++) {
    var it = items[i] || {};
    itemSigs.push([
      it.seq !== undefined ? it.seq : i,
      it.slot !== undefined ? it.slot : "",
      it.votes !== undefined ? it.votes : 0,
      it.playNow ? 1 : 0,
      String(it.mediaType || ""),
      String(it.title || it.sourceUrl || it.url || ""),
      it.vocalReduce ? 1 : 0,
      it.pitchSemitones || 0,
      it.playbackSpeed !== undefined ? it.playbackSpeed : 1,
      it.normalizeAudio ? 1 : 0,
      String(it.submittedBy || ""),
      String(it.playbackStatus || ""),
      String(it.errorCode || ""),
      String(it.errorMessage || ""),
      it.hasThumbnail ? 1 : 0,
      typeof it.dynSlot === "number" ? it.dynSlot : -1,
      (it.chapters && it.chapters.length) || 0,
      String(it.dedication || ""),
      Number(it.skipVotes || 0) || 0,
      Number(it.duration || 0) || 0,
      it.hasSubtitles ? 1 : 0
    ].join(":"));
  }
  var pollObj = data.activePoll && typeof data.activePoll === "object" ? data.activePoll : null;
  var pollSig = pollObj
    ? (String(pollObj.id || "") + ":" + String(pollObj.totalVotes || 0) + ":" + (Array.isArray(pollObj.options) ? pollObj.options.map(function (o) { return String((o && o.votes) || 0); }).join(",") : ""))
    : "";
  var setlistSig = Array.isArray(data.savedSetlists)
    ? data.savedSetlists.map(function (s) { return String((s && s.id) || "") + ":" + String((s && s.count) || 0); }).join(",")
    : "";
  var recentArr = Array.isArray(data.recentPlayed) ? data.recentPlayed : [];
  return JSON.stringify({
    r: data.revision || 0,
    ds: data.displaySeq || 0,
    ms: data.moderationSeq || 0,
    bs: data.roomBroadcastSeq || 0,
    bt: data.roomBroadcastText || "",
    sd: Boolean(data.roomShutdown),
    sdr: data.roomShutdownReason || "",
    ma: Boolean(data.maintenanceActive),
    mm: data.maintenanceMessage || "",
    pr: Boolean(data.pinProtected || data.pinRequired),
    rl: data.roomLabel || "",
    ho: Boolean(data.hostOnlyControl),
    es: Boolean(data.eventSyncEnabled),
    uq: Boolean(data.upvoteQueueEnabled),
    ase: Boolean(data.autoSkipOnError),
    asn: String(data.lastAutoSkipNotice || ""),
    asa: String(data.lastAutoSkipAt || ""),
    gm: data.guestMaxItems || 2,
    re: data.reactionsEnabled !== false,
    gd: data.guestDspAllowed !== false,
    alst: Number(data.activeListeners || 0) || 0,
    vst: Number(data.voteSkipThreshold || 0) || 0,
    rq: Boolean(data.repeatQueue),
    dnp: Boolean(data.discordNotifyNowPlaying),
    ssl: setlistSig,
    apoll: pollSig,
    rcnt: recentArr.length,
    tseq: Number(data.transportSeq || 0) || 0,
    tpsd: Boolean(data.transportPaused),
    tpos: Math.floor(Number(data.transportPositionSec || 0) || 0),
    tupd: Math.floor(Number(data.transportUpdatedAtUnix || 0) || 0),
    tssk: Number(data.transportSeekSeq || 0) || 0,
    tvol: typeof data.transportVolume === "number" ? Math.round(data.transportVolume * 100) : -100,
    bm: data.brandingMode || "",
    bl: data.brandingLayout || "",
    bv: data.brandingVersion || "",
    vm: data.venueMode || "",
    ca: data.brandColorA || "",
    cb: data.brandColorB || "",
    et: data.eventTitle || "",
    ek: data.eventTicker || "",
    am: data.autoDjMode || "",
    au: data.autoDjUrl || "",
    at: data.autoDjTitle || "",
    aa: Boolean(data.autoDjActive),
    aet: data.autoDjEffectiveTitle || "",
    vi: data.visualizerMode || "",
    ls: data.lightshowPreset || "",
    st: data.stereoMode || "",
    ap: data.aspectMode || "",
    al: data.ambilightPreset || "",
    gc: data.roomGroupControlMode || "",
    sp: data.roomSpawnProtection || "",
    cbk: data.roomControlBoothLock || "",
    pl: data.roomPanicLockdown || "",
    mdm: data.moderationMatchMode || "",
    rs: Array.isArray(data.roomStaff) ? data.roomStaff.join(",") : "",
    rv: Array.isArray(data.roomVipAutoApprove) ? data.roomVipAutoApprove.join(",") : "",
    rb: Array.isArray(data.roomBlockedUsers) ? data.roomBlockedUsers.join(",") : "",
    wc: Boolean(data.worldConnected),
    items: itemSigs
  });
}

function renderRoomQueue(data, opts) {
  var silent = Boolean(opts && opts.silent);
  lastRoomStateData = data;
  lastRoomStateStatus = "loaded";
  lastRoomStateFingerprint = buildRoomStateFingerprint(data);
  if (roomQueueItems) clearNode(roomQueueItems);
  activeQueueActionBtns = [];
  var rLabel = formatRoomLabel(getSelectedRoom());
  var items = Array.isArray(data && data.items) ? data.items : [];
  var rev = typeof (data && data.revision) === "number" ? data.revision : 0;
  var pinReq = Boolean(data && (data.pinProtected || data.pinRequired));
  roomPinProtected = pinReq;
  if (pinRequiredNote) pinRequiredNote.classList.toggle("hidden", !pinReq);

  roomHostOnlyControl = Boolean(data && data.hostOnlyControl);
  roomEventSyncEnabled = Boolean(data && data.eventSyncEnabled);
  roomUpvoteQueueEnabled = Boolean(data && data.upvoteQueueEnabled);
  roomAutoSkipOnError = Boolean(data && data.autoSkipOnError);
  roomLastAutoSkipNotice = String((data && data.lastAutoSkipNotice) || "").trim();
  roomLastAutoSkipAt = String((data && data.lastAutoSkipAt) || "").trim();
  roomReactionsEnabled = !data || data.reactionsEnabled !== false;
  roomGuestDspAllowed = !data || data.guestDspAllowed !== false;
  roomActiveListeners = (data && typeof data.activeListeners === "number" && isFinite(data.activeListeners))
    ? Math.max(0, Math.floor(data.activeListeners))
    : 0;
  roomVoteSkipThreshold = (data && typeof data.voteSkipThreshold === "number" && isFinite(data.voteSkipThreshold))
    ? Math.max(0, Math.floor(data.voteSkipThreshold))
    : 0;
  roomRepeatQueue = Boolean(data && data.repeatQueue);
  roomDiscordNowPlaying = Boolean(data && data.discordNotifyNowPlaying);
  roomSavedSetlists = Array.isArray(data && data.savedSetlists) ? data.savedSetlists : [];
  roomActivePoll = (data && data.activePoll && typeof data.activePoll === "object") ? data.activePoll : null;
  roomRecentPlayed = Array.isArray(data && data.recentPlayed) ? data.recentPlayed : [];
  if (data && typeof data.serverNowUnix === "number" && isFinite(data.serverNowUnix) && data.serverNowUnix > 0) {
    serverClockOffsetMs = (data.serverNowUnix * 1000) - Date.now();
  }

  if (reactionsEnabledToggle) reactionsEnabledToggle.checked = roomReactionsEnabled;
  if (guestDspAllowedToggle) guestDspAllowedToggle.checked = roomGuestDspAllowed;

  if (roomListenersPill) {
    if (roomActiveListeners > 0) {
      roomListenersPill.textContent = "\uD83D\uDC65 " + t("roomListenersLive", { count: roomActiveListeners });
      roomListenersPill.classList.remove("hidden");
    } else {
      roomListenersPill.textContent = "";
      roomListenersPill.classList.add("hidden");
    }
  }
  if (roomHostBadge) roomHostBadge.classList.toggle("hidden", !roomHostOnlyControl);
  if (roomEventSyncBadge) roomEventSyncBadge.classList.toggle("hidden", !roomEventSyncEnabled);
  if (roomUpvoteBadge) roomUpvoteBadge.classList.toggle("hidden", !roomUpvoteQueueEnabled);
  if (roomAutoSkipBadge) roomAutoSkipBadge.classList.toggle("hidden", !roomAutoSkipOnError);
  if (roomRepeatBadge) roomRepeatBadge.classList.toggle("hidden", !roomRepeatQueue);
  if (hostOnlyToggle) hostOnlyToggle.checked = roomHostOnlyControl;
  if (eventSyncToggle) eventSyncToggle.checked = roomEventSyncEnabled;
  if (upvoteQueueToggle) upvoteQueueToggle.checked = roomUpvoteQueueEnabled;
  if (roomAutoSkipToggle) roomAutoSkipToggle.checked = roomAutoSkipOnError;
  if (roomRepeatQueueToggle) roomRepeatQueueToggle.checked = roomRepeatQueue;
  if (roomDiscordNowPlayingToggle) roomDiscordNowPlayingToggle.checked = roomDiscordNowPlaying;
  if (roomVoteSkipSelect && (!document.activeElement || document.activeElement !== roomVoteSkipSelect)) {
    roomVoteSkipSelect.value = String(roomVoteSkipThreshold || 0);
  }
  if (guestMaxInput && (!document.activeElement || document.activeElement !== guestMaxInput)) {
    var gm = Number(data && data.guestMaxItems);
    guestMaxInput.value = String((!isNaN(gm) && gm >= 1 && gm <= 16) ? Math.floor(gm) : 2);
  }

  activeRoomLabel = String((data && data.roomLabel) || "").trim();
  if (roomLabelInput && (!document.activeElement || document.activeElement !== roomLabelInput)) {
    roomLabelInput.value = activeRoomLabel;
  }
  var prevBrandingVersion = roomBrandingVersion;
  roomBrandingMode = normalizeBrandingMode(data && data.brandingMode);
  roomBrandingLayout = normalizeBrandingLayout(data && data.brandingLayout);
  roomBrandingVersion = String((data && data.brandingVersion) || "").trim();
  if (roomBrandingVersion !== prevBrandingVersion) {
    studioSlotBroken = { logo: false, poster: false, banner: false };
  }
  roomHasCustomBranding = Boolean(
    data && (data.hasRoomBranding || (roomBrandingMode === "custom" && roomBrandingVersion))
  );
  if (!silent || !studioThemeTouched) {
    studioVenueMode = normalizeVenueMode(data && data.venueMode);
    studioBrandColorA = normalizeHexColor(data && data.brandColorA);
    studioBrandColorB = normalizeHexColor(data && data.brandColorB);
    studioEventTitle = String((data && data.eventTitle) || "").slice(0, 80);
    studioEventTicker = String((data && data.eventTicker) || "").slice(0, 160);
  }
  roomAutoDjMode = normalizeAutoDjMode(data && data.autoDjMode);
  roomAutoDjUrl = String((data && data.autoDjUrl) || "").trim();
  roomAutoDjTitle = String((data && data.autoDjTitle) || "").trim();
  roomAutoDjActive = Boolean(data && data.autoDjActive);
  roomAutoDjEffectiveTitle = String((data && data.autoDjEffectiveTitle) || "").trim();
  roomDisplayState.visualizerMode = normalizeDisplayEnum("visualizerMode", data && data.visualizerMode);
  roomDisplayState.lightshowPreset = normalizeDisplayEnum("lightshowPreset", data && data.lightshowPreset);
  roomDisplayState.stereoMode = normalizeDisplayEnum("stereoMode", data && data.stereoMode);
  roomDisplayState.aspectMode = normalizeDisplayEnum("aspectMode", data && data.aspectMode);
  roomDisplayState.ambilightPreset = normalizeDisplayEnum("ambilightPreset", data && data.ambilightPreset);
  roomDisplaySeq = (data && typeof data.displaySeq === "number" && isFinite(data.displaySeq))
    ? Math.max(0, Math.floor(data.displaySeq))
    : 0;
  var prevRoomShutdown = roomShutdown;
  roomShutdown = Boolean(data && data.roomShutdown);
  roomShutdownReason = String((data && data.roomShutdownReason) || "").trim().slice(0, 160);
  roomModerationSeq = (data && typeof data.moderationSeq === "number" && isFinite(data.moderationSeq))
    ? Math.max(0, Math.floor(data.moderationSeq))
    : 0;
  roomModMatchMode = String((data && data.moderationMatchMode) || "hash").trim().toLowerCase() === "plain" ? "plain" : "hash";
  roomGroupControlMode = normalizeGroupControlMode(data && data.roomGroupControlMode);
  roomSpawnProtection = normalizeModToggle(data && data.roomSpawnProtection);
  roomControlBoothLock = normalizeModToggle(data && data.roomControlBoothLock);
  roomPanicLockdown = normalizeModToggle(data && data.roomPanicLockdown);
  var modStaffArr = Array.isArray(data && data.roomStaff) ? data.roomStaff : [];
  var modVipArr = Array.isArray(data && data.roomVipAutoApprove) ? data.roomVipAutoApprove : [];
  var modBlockedArr = Array.isArray(data && data.roomBlockedUsers) ? data.roomBlockedUsers : [];
  roomStaffCount = modStaffArr.length;
  roomVipCount = modVipArr.length;
  roomBlockedCount = modBlockedArr.length;
  if (roomModMatchMode === "plain") {
    if (modStaffInput && !modListTouched.staff && (!document.activeElement || document.activeElement !== modStaffInput)) {
      modStaffInput.value = modStaffArr.join("\n");
    }
    if (modVipInput && !modListTouched.vip && (!document.activeElement || document.activeElement !== modVipInput)) {
      modVipInput.value = modVipArr.join("\n");
    }
    if (modBlockedInput && !modListTouched.blocked && (!document.activeElement || document.activeElement !== modBlockedInput)) {
      modBlockedInput.value = modBlockedArr.join("\n");
    }
  }
  roomBroadcastSeq = (data && typeof data.roomBroadcastSeq === "number" && isFinite(data.roomBroadcastSeq))
    ? Math.max(0, Math.floor(data.roomBroadcastSeq))
    : 0;
  roomBroadcastText = String((data && data.roomBroadcastText) || "").trim().slice(0, 120);
  if (lastSeenPushToastSeq < 0) {
    lastSeenPushToastSeq = roomBroadcastSeq;
  } else if (roomBroadcastSeq > lastSeenPushToastSeq && roomBroadcastText) {
    lastSeenPushToastSeq = roomBroadcastSeq;
    showPortalPushToast(roomBroadcastSeq, roomBroadcastText);
  }
  updateHostGateUi();
  updateDspLockUi();
  updateStagePinBarUi();
  updateRoomLabels();
  renderRoomLivePill(data);
  renderNowPlayingStage(data);
  renderReactionsState();
  renderRoomPoll(roomActivePoll);
  if (typeof renderQuickStartStrip === "function") renderQuickStartStrip();
  if (typeof renderHostSetlists === "function") renderHostSetlists();
  if (typeof renderHostPollControls === "function") renderHostPollControls();
  applyMaintenanceFromPayload(data);
  renderMaintenanceBanner();
  renderRoomShutdownState();
  renderRoomAutoDjState();
  renderRoomBrandingState();
  renderRoomDisplayControls();
  renderRoomModerationControls();
  if (roomShutdown !== prevRoomShutdown) {
    if (typeof reRenderSearchState === "function") reRenderSearchState();
    if (radioTabLoaded && typeof renderRadioStations === "function") renderRadioStations();
    renderPersonalLibrary();
    if (typeof renderItems === "function") renderItems();
  }
  var totalQueueDurSec = 0;
  var knownDurCount = 0;
  var errorItemCount = 0;
  for (var qi = 0; qi < items.length; qi++) {
    var qIt = items[qi];
    if (!qIt || typeof qIt !== "object") continue;
    var qDur = Number(qIt.duration || 0) || 0;
    if (qDur > 0 && isFinite(qDur)) {
      totalQueueDurSec += qDur;
      knownDurCount += 1;
    }
    if (String(qIt.playbackStatus || "ready").toLowerCase() === "error") {
      errorItemCount += 1;
    }
  }
  var lockedByHostHead = isStageControlLockedByPin();
  if (roomQueueDuration) {
    if (knownDurCount > 0 && totalQueueDurSec > 0) {
      var totalMins = Math.max(1, Math.round(totalQueueDurSec / 60));
      roomQueueDuration.textContent = items.length === 1
        ? t("queueTotalDurationOne", { mins: totalMins })
        : t("queueTotalDurationMany", { count: items.length, mins: totalMins });
      roomQueueDuration.classList.remove("hidden");
    } else {
      roomQueueDuration.textContent = "";
      roomQueueDuration.classList.add("hidden");
    }
  }
  if (shuffleQueueBtn) {
    shuffleQueueBtn.disabled = isRoomControlBlocked() || lockedByHostHead || items.length < 2;
  }
  if (clearErrorItemsBtn) {
    clearErrorItemsBtn.classList.toggle("hidden", errorItemCount < 1);
    clearErrorItemsBtn.disabled = isRoomControlBlocked() || lockedByHostHead || errorItemCount < 1;
  }
  if (clearRoomBtn) {
    clearRoomBtn.disabled = isRoomControlBlocked() || lockedByHostHead || !items.length;
  }
  if (exportSetlistBtn) {
    exportSetlistBtn.disabled = isRoomControlBlocked();
  }

  var displayRoom = activeRoomLabel ? (rLabel + " (" + activeRoomLabel + ")") : rLabel;
  if (roomStatusText) {
    roomStatusText.textContent = items.length === 1
      ? t("roomStatusCountOne", { room: displayRoom })
      : t("roomStatusCountMany", { room: displayRoom, count: items.length });
  }
  if (roomRevText) {
    roomRevText.textContent = t("roomRev", { rev: rev });
  }

  if (!roomQueueItems) return;
  if (!items.length) {
    var empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("roomQueueEmpty");
    roomQueueItems.appendChild(empty);
    return;
  }

  var shown = items.slice(0, 16);
  var activeStageItem = pickActiveStageItem(items);
  var activeStageSeq = activeStageItem
    ? ((typeof activeStageItem.seq === "number")
      ? activeStageItem.seq
      : (typeof activeStageItem.slot === "number" ? activeStageItem.slot : -1))
    : -1;
  var lockedByHostMode = isStageControlLockedByPin();
  var cumWaitSec = 0;
  var activeElapsedSec = getLiveTransportPositionSec();
  shown.forEach(function (it, idx) {
    var itemStatus = String(it.playbackStatus || "ready").toLowerCase();
    var isItemError = itemStatus === "error";
    var isItemPending = itemStatus === "pending";
    var itemDurSec = Math.max(0, Number(it.duration || 0) || 0);
    var rowSeq = (typeof it.seq === "number") ? it.seq : (typeof it.slot === "number" ? it.slot : -1);
    var isActiveRow = Boolean(activeStageItem && (it === activeStageItem || (activeStageSeq >= 0 && rowSeq === activeStageSeq)));
    var etaSecForRow = idx > 0 ? cumWaitSec : 0;
    if (idx === 0) {
      cumWaitSec += itemDurSec > 0 ? Math.max(0, itemDurSec - activeElapsedSec) : 0;
    } else {
      cumWaitSec += itemDurSec;
    }

    var row = document.createElement("div");
    row.className = "queue-item" + (isActiveRow ? " is-active" : "") + (isItemError ? " is-error" : "");

    if (it.hasThumbnail && typeof it.dynSlot === "number" && it.dynSlot >= 0) {
      var qThumb = document.createElement("img");
      qThumb.className = "queue-item-thumb";
      qThumb.alt = "";
      qThumb.loading = "lazy";
      qThumb.src = "/api/v1/dyn/thumb/" + String(it.dynSlot) + ".jpg";
      qThumb.addEventListener("error", function () {
        qThumb.classList.add("hidden");
      });
      row.appendChild(qThumb);
    }

    var left = document.createElement("span");
    left.className = "queue-item-left";
    if (typeof it.slot === "number") {
      var sp = document.createElement("span");
      sp.className = "pill slot";
      sp.textContent = "#" + it.slot;
      left.appendChild(sp);
    }
    if (it.playNow) {
      var pn = document.createElement("span");
      pn.className = "pill play-now";
      pn.textContent = t("pillPlayNow");
      left.appendChild(pn);
    }
    var tp = document.createElement("span");
    var mt = String(it.mediaType || "video").toLowerCase();
    tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
    tp.textContent = mt.toUpperCase();
    left.appendChild(tp);
    if (idx > 0 && etaSecForRow >= 30) {
      var etaPill = document.createElement("span");
      etaPill.className = "pill queue-eta-pill";
      etaPill.textContent = t("queueEtaMins", { mins: Math.max(1, Math.round(etaSecForRow / 60)) });
      left.appendChild(etaPill);
    }
    if (isItemError) {
      var errStatusPill = document.createElement("span");
      errStatusPill.className = "pill status-error";
      errStatusPill.textContent = "\u26A0 " + t("pillStatusError");
      left.appendChild(errStatusPill);
    } else if (isItemPending) {
      var pendStatusPill = document.createElement("span");
      pendStatusPill.className = "pill status-pending";
      pendStatusPill.textContent = t("pillStatusChecking");
      left.appendChild(pendStatusPill);
    }
    if (it.vocalReduce) {
      var vrPill = document.createElement("span");
      vrPill.className = "pill vocal-reduce";
      vrPill.textContent = t("pillVocalReduce");
      left.appendChild(vrPill);
    }
    if (typeof it.pitchSemitones === "number" && it.pitchSemitones !== 0) {
      var pitchPill = document.createElement("span");
      pitchPill.className = "pill dsp-pitch";
      pitchPill.textContent = (it.pitchSemitones > 0 ? "+" : "") + String(it.pitchSemitones) + "st";
      left.appendChild(pitchPill);
    }
    if (typeof it.playbackSpeed === "number" && isFinite(it.playbackSpeed) && Math.abs(activeItemSpeed(it.playbackSpeed) - 1) > 0.01) {
      var speedPill = document.createElement("span");
      speedPill.className = "pill dsp-speed";
      speedPill.textContent = String(it.playbackSpeed) + "x";
      left.appendChild(speedPill);
    }
    if (it.normalizeAudio) {
      var normPill = document.createElement("span");
      normPill.className = "pill dsp-norm";
      normPill.textContent = t("pillDspNorm");
      left.appendChild(normPill);
    }
    var singerName = String(it.submittedBy || "").trim();
    if (singerName) {
      var singerPill = document.createElement("span");
      singerPill.className = "pill singer";
      singerPill.textContent = "\uD83C\uDFA4 " + singerName;
      left.appendChild(singerPill);
    }
    if (itemDurSec > 0 && mt !== "live") {
      var durPill = document.createElement("span");
      durPill.className = "pill queue-dur-pill";
      durPill.textContent = formatTransportTime(itemDurSec);
      left.appendChild(durPill);
    }
    var dedQuote = String(it.dedication || "").trim();
    if (dedQuote) {
      var dedPill = document.createElement("span");
      dedPill.className = "pill dedication-pill";
      dedPill.textContent = "\uD83D\uDC8C " + dedQuote;
      left.appendChild(dedPill);
    }
    var titleSpan = document.createElement("span");
    titleSpan.className = "queue-item-title";
    titleSpan.textContent = it.title || it.sourceUrl || it.url || t("defaultMediaTitle");
    left.appendChild(titleSpan);
    if (isItemError) {
      var errNote = document.createElement("span");
      errNote.className = "queue-item-error-note";
      errNote.textContent = formatReasonCodeMessage(it.errorCode, it.errorMessage || t("errReasonGeneric"));
      left.appendChild(errNote);
    }
    row.appendChild(left);

    var itemSeq = (typeof it.seq === "number")
      ? it.seq
      : (typeof it.slot === "number" ? it.slot : -1);
    var actWrap = document.createElement("span");
    actWrap.className = "queue-item-actions";

    var qPreviewEntry = {
      url: String(it.sourceUrl || it.url || "").trim(),
      title: String(it.title || it.sourceUrl || it.url || t("defaultMediaTitle")),
      artist: String(it.artist || ""),
      mediaType: mt,
      duration: itemDurSec,
      thumbnailUrl: ""
    };
    actWrap.appendChild(createPreviewMediaButton(qPreviewEntry));

    var curRoomId = getSelectedRoom();
    var votesCount = (typeof it.votes === "number" && isFinite(it.votes)) ? Math.max(0, Math.floor(it.votes)) : 0;
    var isVoted = Boolean(votedSeqsByRoom[curRoomId] && votedSeqsByRoom[curRoomId][itemSeq]);
    var voteBtn = document.createElement("button");
    voteBtn.type = "button";
    voteBtn.className = "sec queue-act-btn upvote-btn" + (isVoted ? " voted" : "");
    voteBtn.setAttribute("data-role", "queue-vote");
    voteBtn.textContent = "\uD83D\uDC4D " + String(votesCount);
    var voteTitle = isVoted ? t("btnUnvoteItemTitle") : t("btnUpvoteItemTitle");
    voteBtn.title = voteTitle;
    voteBtn.setAttribute("aria-label", voteTitle);
    voteBtn.setAttribute("aria-pressed", isVoted ? "true" : "false");
    voteBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || isFullRoomLockedByPin();
    voteBtn.addEventListener("click", function () {
      if (itemSeq >= 0) toggleItemVote(itemSeq, voteBtn);
    });
    actWrap.appendChild(voteBtn);

    var upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "sec queue-act-btn";
    upBtn.setAttribute("data-role", "queue-move-up");
    upBtn.textContent = "\u25B2";
    upBtn.title = t("btnMoveUpTitle");
    upBtn.setAttribute("aria-label", t("btnMoveUpTitle"));
    upBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode || idx === 0;
    upBtn.addEventListener("click", function () {
      if (itemSeq >= 0) moveRoomItem(itemSeq, "up", upBtn);
    });
    actWrap.appendChild(upBtn);
    activeQueueActionBtns.push({ btn: upBtn, seq: itemSeq, edgeDisabled: idx === 0 });

    var downBtn = document.createElement("button");
    downBtn.type = "button";
    downBtn.className = "sec queue-act-btn";
    downBtn.setAttribute("data-role", "queue-move-down");
    downBtn.textContent = "\u25BC";
    downBtn.title = t("btnMoveDownTitle");
    downBtn.setAttribute("aria-label", t("btnMoveDownTitle"));
    downBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode || idx === shown.length - 1;
    downBtn.addEventListener("click", function () {
      if (itemSeq >= 0) moveRoomItem(itemSeq, "down", downBtn);
    });
    actWrap.appendChild(downBtn);
    activeQueueActionBtns.push({ btn: downBtn, seq: itemSeq, edgeDisabled: idx === shown.length - 1 });

    var moveBtn = document.createElement("button");
    moveBtn.type = "button";
    moveBtn.className = "sec queue-act-btn";
    moveBtn.setAttribute("data-role", "queue-move-next");
    moveBtn.textContent = "\u2912";
    moveBtn.title = t("btnPlayNextTitle");
    moveBtn.setAttribute("aria-label", t("btnPlayNextTitle"));
    moveBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode || idx === 0;
    moveBtn.addEventListener("click", function () {
      if (itemSeq >= 0) moveRoomItem(itemSeq, "next", moveBtn);
    });
    actWrap.appendChild(moveBtn);
    activeQueueActionBtns.push({ btn: moveBtn, seq: itemSeq, edgeDisabled: idx === 0 });

    var remBtn = document.createElement("button");
    remBtn.type = "button";
    remBtn.className = "sec danger queue-act-btn";
    remBtn.setAttribute("data-role", "queue-remove");
    remBtn.textContent = "\u2715";
    remBtn.title = t("btnRemoveItemTitle");
    remBtn.setAttribute("aria-label", t("btnRemoveItemTitle"));
    remBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode;
    remBtn.addEventListener("click", function () {
      if (itemSeq >= 0) removeRoomItem(itemSeq, remBtn);
    });
    actWrap.appendChild(remBtn);
    activeQueueActionBtns.push({ btn: remBtn, seq: itemSeq, edgeDisabled: false });

    row.appendChild(actWrap);
    roomQueueItems.appendChild(row);
  });
}

function activeItemSpeed(rawSpeed) {
  return Number(rawSpeed) || 1;
}

function applyStageRoomPin() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var cleanPin = getStagePinInputClean();
  if (!cleanPin) {
    clearActivePinSession();
    if (pinActionMsg) {
      pinActionMsg.className = "msg info";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("msgPinCleared");
    }
    return;
  }
  if (!/^[A-Za-z0-9]{4,8}$/.test(cleanPin)) {
    if (pinActionMsg) {
      pinActionMsg.className = "msg err";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("errPinInvalid");
    }
    return;
  }
  if (roomPinProtected) {
    if (stagePinApplyBtn) stagePinApplyBtn.disabled = true;
    fetch("/api/v1/rooms/" + roomId + "/unlock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin: cleanPin })
    })
      .then(readJsonSafe)
      .then(function (res) {
        if (stagePinApplyBtn) stagePinApplyBtn.disabled = false;
        if (res.status >= 200 && res.status < 300 && res.body && res.body.hostUnlocked) {
          hostUnlocked = true;
          activeRoomPin = cleanPin;
          if (roomPin) roomPin.value = cleanPin;
          if (stageRoomPinInput) stageRoomPinInput.value = cleanPin;
          if (pinActionMsg) {
            pinActionMsg.className = "msg ok";
            pinActionMsg.classList.remove("hidden");
            pinActionMsg.textContent = t("pinActive");
          }
          updateHostGateUi();
          updateDspLockUi();
          updateStagePinBarUi();
          updateQueueActionLockState();
          renderNowPlayingStage(lastRoomStateData);
          renderReactionsState();
          if (typeof renderRoomBrandingState === "function") renderRoomBrandingState();
          if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
          if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
          if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
          if (typeof renderStageMonitorBar === "function") renderStageMonitorBar();
          if (typeof renderProgramMixerState === "function") renderProgramMixerState();
          if (lastRoomStateData) renderRoomQueue(lastRoomStateData, { silent: true });
        } else if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = extractErrorMsg(res.body, t("errHostUnlockFallback", { status: res.status }));
        }
      })
      .catch(function () {
        if (stagePinApplyBtn) stagePinApplyBtn.disabled = false;
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.classList.remove("hidden");
          pinActionMsg.textContent = t("errHostUnlockNetwork");
        }
      });
  } else {
    // In-World World PIN mode (PIN never leaves VRChat; sign every request with non-reversible pinTag)
    activeRoomPin = cleanPin;
    if (roomPin) roomPin.value = cleanPin;
    if (stageRoomPinInput) stageRoomPinInput.value = cleanPin;
    if (pinActionMsg) {
      pinActionMsg.className = "msg ok";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("msgWorldPinActive", { room: rLabel });
    }
    updateStagePinBarUi();
    updateQueueActionLockState();
    renderNowPlayingStage(lastRoomStateData);
    renderReactionsState();
    if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
    if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
    if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
    if (typeof renderProgramMixerState === "function") renderProgramMixerState();
  }
}

if (stageRoomPinInput) {
  stageRoomPinInput.addEventListener("input", function () {
    var cleaned = getStagePinInputClean();
    if (stageRoomPinInput.value !== cleaned) stageRoomPinInput.value = cleaned;
    if (roomPin && roomPin.value !== cleaned) roomPin.value = cleaned;
    if (!roomPinProtected) {
      activeRoomPin = cleaned.length >= 4 ? cleaned : "";
    } else if (!cleaned) {
      activeRoomPin = "";
    }
    updateStagePinBarUi();
    updateQueueActionLockState();
    renderNowPlayingStage(lastRoomStateData);
    renderReactionsState();
    if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
    if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
    if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
    if (typeof renderProgramMixerState === "function") renderProgramMixerState();
  });
  stageRoomPinInput.addEventListener("keydown", function (ev) {
    if (ev && ev.key === "Enter") {
      if (typeof ev.preventDefault === "function") ev.preventDefault();
      applyStageRoomPin();
    }
  });
}
if (stagePinApplyBtn) {
  stagePinApplyBtn.addEventListener("click", applyStageRoomPin);
}
if (stagePinClearBtn) {
  stagePinClearBtn.addEventListener("click", function () {
    clearActivePinSession();
    if (pinActionMsg) {
      pinActionMsg.className = "msg info";
      pinActionMsg.classList.remove("hidden");
      pinActionMsg.textContent = t("msgPinCleared");
    }
  });
}

function reRenderRoomState() {
  var rLabel = formatRoomLabel(getSelectedRoom());
  if (lastRoomStateStatus === "loaded" && lastRoomStateData) {
    renderRoomQueue(lastRoomStateData);
  } else {
    renderRoomLivePill(null);
    renderNowPlayingStage(null);
    renderReactionsState();
    renderRoomPoll(null);
    if (typeof renderQuickStartStrip === "function") renderQuickStartStrip();
    if (typeof renderHostSetlists === "function") renderHostSetlists();
    if (typeof renderHostPollControls === "function") renderHostPollControls();
    renderMaintenanceBanner();
    renderRoomShutdownState();
    renderRoomAutoDjState();
    renderRoomBrandingState();
    renderRoomDisplayControls();
    renderRoomModerationControls();
    if (roomStatusText) {
      if (lastRoomStateStatus === "loading") {
        roomStatusText.textContent = t("roomStatusLoading", { room: rLabel });
      } else if (lastRoomStateStatus === "disabled") {
        roomStatusText.textContent = t("roomStatusDisabled", { room: rLabel });
      } else if (lastRoomStateStatus === "ready") {
        roomStatusText.textContent = t("roomStatusReady", { room: rLabel });
      } else if (lastRoomStateStatus === "unavailable") {
        roomStatusText.textContent = t("roomStatusUnavailable", { room: rLabel });
      } else {
        roomStatusText.textContent = t("roomStatusChecking");
      }
    }
  }
}
