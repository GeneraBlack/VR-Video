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

function renderNowPlayingStage(data) {
  var items = Array.isArray(data && data.items) ? data.items : [];
  var activeItem = null;
  for (var i = 0; i < items.length; i++) {
    if (items[i] && items[i].playNow) {
      activeItem = items[i];
      break;
    }
  }
  if (!activeItem && items.length > 0) {
    activeItem = items[0];
  }

  var activeStatus = activeItem ? String(activeItem.playbackStatus || "ready").toLowerCase() : "ready";
  var isStageError = Boolean(activeItem && activeStatus === "error");
  var isStagePending = Boolean(activeItem && activeStatus === "pending");

  if (nowPlayingCard) {
    nowPlayingCard.classList.toggle("has-error", isStageError);
  }
  if (nowPlayingTitle) {
    if (activeItem) {
      nowPlayingTitle.textContent = String(activeItem.title || activeItem.url || t("defaultMediaTitle"));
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

function showReactionBurst(kind, byName) {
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
      btns[i].disabled = !allowed || roomShutdown || cooling;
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

  startReactionCooldown();
  fetch("/api/v1/rooms/" + roomId + "/react", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      kind: String(kind || "applause").toLowerCase(),
      by: getActiveSubmittedBy()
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
  if (triggerBtn) triggerBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/items/" + encodeURIComponent(String(seqNum)) + "/vote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ vote: nextVote })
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
      String(it.title || it.url || ""),
      it.vocalReduce ? 1 : 0,
      it.pitchSemitones || 0,
      it.playbackSpeed !== undefined ? it.playbackSpeed : 1,
      it.normalizeAudio ? 1 : 0,
      String(it.submittedBy || ""),
      String(it.playbackStatus || ""),
      String(it.errorCode || ""),
      String(it.errorMessage || "")
    ].join(":"));
  }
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
    gm: data.guestMaxItems || 2,
    re: data.reactionsEnabled !== false,
    gd: data.guestDspAllowed !== false,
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
  if (!pinReq) {
    activeRoomPin = "";
  }
  if (pinRequiredNote) pinRequiredNote.classList.toggle("hidden", !pinReq);

  roomHostOnlyControl = Boolean(data && data.hostOnlyControl);
  roomEventSyncEnabled = Boolean(data && data.eventSyncEnabled);
  roomUpvoteQueueEnabled = Boolean(data && data.upvoteQueueEnabled);
  roomReactionsEnabled = !data || data.reactionsEnabled !== false;
  roomGuestDspAllowed = !data || data.guestDspAllowed !== false;

  if (reactionsEnabledToggle) reactionsEnabledToggle.checked = roomReactionsEnabled;
  if (guestDspAllowedToggle) guestDspAllowedToggle.checked = roomGuestDspAllowed;

  if (roomHostBadge) roomHostBadge.classList.toggle("hidden", !roomHostOnlyControl);
  if (roomEventSyncBadge) roomEventSyncBadge.classList.toggle("hidden", !roomEventSyncEnabled);
  if (roomUpvoteBadge) roomUpvoteBadge.classList.toggle("hidden", !roomUpvoteQueueEnabled);
  if (hostOnlyToggle) hostOnlyToggle.checked = roomHostOnlyControl;
  if (eventSyncToggle) eventSyncToggle.checked = roomEventSyncEnabled;
  if (upvoteQueueToggle) upvoteQueueToggle.checked = roomUpvoteQueueEnabled;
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
  updateRoomLabels();
  renderRoomLivePill(data);
  renderNowPlayingStage(data);
  renderReactionsState();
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
  if (clearRoomBtn) {
    clearRoomBtn.disabled = isRoomControlBlocked() || !items.length;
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
  var lockedByHostMode = roomHostOnlyControl && getCleanPin().length < 4;
  shown.forEach(function (it) {
    var itemStatus = String(it.playbackStatus || "ready").toLowerCase();
    var isItemError = itemStatus === "error";
    var isItemPending = itemStatus === "pending";

    var row = document.createElement("div");
    row.className = "queue-item" + (isItemError ? " is-error" : "");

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
    left.appendChild(document.createTextNode(it.title || it.url || t("defaultMediaTitle")));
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
    voteBtn.disabled = isRoomControlBlocked() || itemSeq < 0;
    voteBtn.addEventListener("click", function () {
      if (itemSeq >= 0) toggleItemVote(itemSeq, voteBtn);
    });
    actWrap.appendChild(voteBtn);

    var moveBtn = document.createElement("button");
    moveBtn.type = "button";
    moveBtn.className = "sec queue-act-btn";
    moveBtn.setAttribute("data-role", "queue-move-next");
    moveBtn.textContent = "\u2191";
    moveBtn.title = t("btnPlayNextTitle");
    moveBtn.setAttribute("aria-label", t("btnPlayNextTitle"));
    moveBtn.disabled = isRoomControlBlocked() || itemSeq < 0 || lockedByHostMode;
    moveBtn.addEventListener("click", function () {
      if (itemSeq >= 0) moveRoomItem(itemSeq, "next", moveBtn);
    });
    actWrap.appendChild(moveBtn);
    activeQueueActionBtns.push({ btn: moveBtn, seq: itemSeq });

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
    activeQueueActionBtns.push({ btn: remBtn, seq: itemSeq });

    row.appendChild(actWrap);
    roomQueueItems.appendChild(row);
  });
}

function activeItemSpeed(rawSpeed) {
  return Number(rawSpeed) || 1;
}

function reRenderRoomState() {
  var rLabel = formatRoomLabel(getSelectedRoom());
  if (lastRoomStateStatus === "loaded" && lastRoomStateData) {
    renderRoomQueue(lastRoomStateData);
  } else {
    renderRoomLivePill(null);
    renderNowPlayingStage(null);
    renderReactionsState();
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
