if (sharedPlayNowBtn) {
  sharedPlayNowBtn.addEventListener("click", function () {
    if (!pendingSharedLink || !pendingSharedLink.url) return;
    var mt = detectDirectMediaType(pendingSharedLink.url);
    sendToRoom(
      {
        url: pendingSharedLink.url,
        title: pendingSharedLink.title || "",
        artist: "",
        mediaType: mt,
        duration: 0,
        thumbnailUrl: ""
      },
      sharedPlayNowBtn,
      remoteMsg,
      true
    );
  });
}

if (sharedQueueBtn) {
  sharedQueueBtn.addEventListener("click", function () {
    if (!pendingSharedLink || !pendingSharedLink.url) return;
    var mt = detectDirectMediaType(pendingSharedLink.url);
    sendToRoom(
      {
        url: pendingSharedLink.url,
        title: pendingSharedLink.title || "",
        artist: "",
        mediaType: mt,
        duration: 0,
        thumbnailUrl: ""
      },
      sharedQueueBtn,
      remoteMsg,
      false
    );
  });
}

if (sharedDismissBtn) {
  sharedDismissBtn.addEventListener("click", function () {
    pendingSharedLink = null;
    updateSharedLinkBanner();
  });
}

function syncCardRoomTitles() {
  var rLabel = formatRoomLabel(getSelectedRoom());
  var playBtns = searchResults.querySelectorAll("button[data-role='play-now-room']");
  for (var p = 0; p < playBtns.length; p++) {
    if (!playBtns[p].disabled) {
      playBtns[p].textContent = t("btnPlayNow");
    }
    playBtns[p].title = t("titlePlayNowInRoom", { room: rLabel });
  }
  var sendBtns = searchResults.querySelectorAll("button[data-role='send-room']");
  for (var i = 0; i < sendBtns.length; i++) {
    if (!sendBtns[i].disabled) {
      sendBtns[i].textContent = t("btnQueue");
    }
    sendBtns[i].title = t("titleQueueInRoom", { room: rLabel });
  }
  var spQueueAllBtns = searchResults.querySelectorAll("button[data-role='spotify-queue-all']");
  for (var s = 0; s < spQueueAllBtns.length; s++) {
    if (!spQueueAllBtns[s].disabled) {
      spQueueAllBtns[s].textContent = t("btnQueueAllInRoom", { room: rLabel });
    }
  }
  for (var pq = 0; pq < activePlaylistQueueAllBtns.length; pq++) {
    if (!activePlaylistQueueAllBtns[pq].disabled) {
      activePlaylistQueueAllBtns[pq].textContent = t("btnQueueAllInRoom", { room: rLabel });
    }
  }
}

function filterParams(filterName) {
  if (filterName === "movies") return { source: "all", mediaType: "movie" };
  if (filterName === "series") return { source: "all", mediaType: "episode" };
  if (filterName === "music") return { source: "all", mediaType: "audio" };
  if (filterName === "youtube") return { source: "youtube", mediaType: "all" };
  if (filterName === "twitch") return { source: "twitch", mediaType: "all" };
  if (filterName === "soundcloud") return { source: "soundcloud", mediaType: "all" };
  if (filterName === "karaoke") return { source: "karaoke", mediaType: "all" };
  if (filterName === "karamoe") return { source: "karamoe", mediaType: "all" };
  if (filterName === "radio") return { source: "radio", mediaType: "all" };
  return { source: "all", mediaType: "all" };
}

function shouldApplyVocalReduce(entry, normalizedType) {
  if (!vocalReductionAvailable || (!roomGuestDspAllowed && !hostUnlocked) || !vocalReduceToggle || !vocalReduceToggle.checked) {
    return false;
  }
  if (normalizedType === "live") return false;
  return normalizedType === "audio"
    || Boolean(entry && entry.isKaraoke)
    || activeFilter === "karaoke"
    || activeFilter === "karamoe"
    || activeFilter === "music"
    || activeFilter === "soundcloud";
}

function applyDspOptionsToPayload(payload, normalizedType) {
  if (!audioDspAvailable || (!roomGuestDspAllowed && !hostUnlocked) || normalizedType === "live") return;
  if (dspPitchSelect) {
    var pitchNum = parseInt(dspPitchSelect.value, 10);
    if (!isNaN(pitchNum) && pitchNum >= -4 && pitchNum <= 4 && pitchNum !== 0) {
      payload.pitchSemitones = pitchNum;
    }
  }
  if (dspSpeedSelect) {
    var speedNum = parseFloat(dspSpeedSelect.value);
    if (speedNum === 0.75 || speedNum === 1.25 || speedNum === 1.5) {
      payload.playbackSpeed = speedNum;
    }
  }
  if (dspNormalizeToggle && dspNormalizeToggle.checked) {
    payload.normalizeAudio = true;
  }
}

function sendToRoom(entry, triggerBtn, feedbackEl, playNow, opts) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var outEl = feedbackEl || remoteMsg;
  var immediate = Boolean(playNow);
  var allowDuplicate = Boolean(opts && opts.allowDuplicate);
  if (!roomsEnabled) {
    clearNode(outEl);
    outEl.className = "msg err";
    outEl.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    clearNode(outEl);
    outEl.className = "msg err";
    outEl.textContent = t("errRoomShutdown");
    return;
  }
  var targetUrl = String(entry.url || "").trim();
  if (!targetUrl) {
    clearNode(outEl);
    outEl.className = "msg err";
    outEl.textContent = t("errNoPlayableUrl");
    return;
  }

  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = immediate ? t("btnStarting") : t("btnSending");
  }
  clearNode(outEl);
  outEl.className = "msg info";
  outEl.textContent = immediate
    ? t("msgStartingNow", { room: rLabel })
    : t("msgAddingToQueue", { room: rLabel });

  var rawThumb = String(entry.thumbnailUrl || "").trim();
  var safeRemoteThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";

  var normMt = normalizeMediaType(entry.mediaType);
  var dedicationVal = String((entry && entry.dedication) || (typeof getActiveDedication === "function" ? getActiveDedication() : "") || "").trim().slice(0, 80);
  var payload = {
    url: targetUrl,
    title: String(entry.title || "").slice(0, 160),
    artist: String(entry.artist || "").slice(0, 120),
    mediaType: normMt,
    pin: getCleanPin(),
    duration: Number(entry.duration || 0) || 0,
    thumbnailUrl: safeRemoteThumb,
    submittedBy: getActiveSubmittedBy(),
    sourceId: String(entry.sourceId || "").slice(0, 64),
    jellyfinItemId: String(entry.jellyfinItemId || "").slice(0, 128),
    playNow: immediate,
    allowDuplicate: allowDuplicate
  };
  if (dedicationVal) {
    payload.dedication = dedicationVal;
  }
  if (shouldApplyVocalReduce(entry, normMt)) {
    payload.vocalReduce = true;
  }
  applyDspOptionsToPayload(payload, normMt);

  function restoreTriggerBtn() {
    if (!triggerBtn) return;
    triggerBtn.disabled = false;
    var curRoomLabel = formatRoomLabel(getSelectedRoom());
    var role = triggerBtn.getAttribute ? triggerBtn.getAttribute("data-role") : "";
    if (triggerBtn === directPlayNowBtn || triggerBtn === sharedPlayNowBtn) {
      triggerBtn.textContent = t("btnPlayNowInRoom", { room: curRoomLabel });
    } else if (triggerBtn === sharedQueueBtn) {
      triggerBtn.textContent = t("btnQueueInRoom", { room: curRoomLabel });
    } else if (role === "live-send-room") {
      triggerBtn.textContent = t("btnSendLiveToRoom", { room: curRoomLabel });
    } else if (role === "catalog-play-now") {
      triggerBtn.textContent = t("btnPlayNowRoomShort", { room: curRoomLabel });
    } else if (role === "radio-play-now") {
      triggerBtn.textContent = "\u25b6 " + t("btnPlayNow");
    } else {
      triggerBtn.textContent = immediate ? t("btnPlayNow") : t("btnQueue");
    }
  }

  fetch("/api/v1/rooms/" + roomId + "/enqueue", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        if (payload.pin && payload.pin.length >= 4) {
          activeRoomPin = payload.pin;
          if (stageRoomPinInput && !stageRoomPinInput.value) stageRoomPinInput.value = payload.pin;
          if (typeof updateStagePinBarUi === "function") updateStagePinBarUi();
        }
        clearNode(outEl);
        outEl.className = "msg ok";
        var slotInfo = (res.body && typeof res.body.slot === "number")
          ? t("slotSuffix", { slot: res.body.slot })
          : "";
        var okMsg = immediate
          ? t("msgStartedNow", { room: rLabel, slot: slotInfo })
          : t("msgQueued", { room: rLabel, slot: slotInfo });
        outEl.textContent = okMsg;
        triggerHaptic(18);
        if (typeof clearActiveDedication === "function") clearActiveDedication();
        showPortalToast(okMsg, { durationMs: 3200, kind: "ok" });
        if (triggerBtn) {
          triggerBtn.textContent = immediate ? t("btnStartedOk") : t("btnQueuedOk");
          setTimeout(restoreTriggerBtn, 1600);
        }
        recordHistoryEntry({
          url: targetUrl,
          title: String((res.body && res.body.item && res.body.item.title) || entry.title || targetUrl),
          artist: String((res.body && res.body.item && res.body.item.artist) || entry.artist || ""),
          mediaType: normMt,
          duration: Number(entry.duration || 0) || 0,
          thumbnailUrl: safeRemoteThumb
        });
        loadRoomState();
      } else if (res.status === 409) {
        restoreTriggerBtn();
        var dupDetails = (res.body && res.body.error && res.body.error.details && typeof res.body.error.details === "object")
          ? res.body.error.details
          : ((res.body && res.body.details && typeof res.body.details === "object") ? res.body.details : null);
        var isDupQueue = Boolean(dupDetails && String(dupDetails.reasonCode || "").toUpperCase() === "DUPLICATE_IN_QUEUE");
        if (isDupQueue) {
          var existingSeq = (typeof dupDetails.existingSeq === "number") ? dupDetails.existingSeq : -1;
          var existingPos = (typeof dupDetails.existingPosition === "number" && dupDetails.existingPosition > 0)
            ? dupDetails.existingPosition
            : ((typeof dupDetails.existingSlot === "number" && dupDetails.existingSlot >= 0) ? (dupDetails.existingSlot + 1) : 1);
          var dupText = t("dupAlreadyInQueue", { pos: existingPos });
          clearNode(outEl);
          outEl.className = "msg info dup-feedback-bar";
          if (outEl.classList) outEl.classList.remove("hidden");

          var dupMsgSpan = document.createElement("span");
          dupMsgSpan.textContent = dupText;
          outEl.appendChild(dupMsgSpan);

          var dupActWrap = document.createElement("span");
          dupActWrap.className = "dup-feedback-actions";
          if (existingSeq >= 0) {
            var dupUpBtn = document.createElement("button");
            dupUpBtn.type = "button";
            dupUpBtn.className = "sec sm";
            dupUpBtn.setAttribute("data-role", "dup-upvote-btn");
            dupUpBtn.textContent = t("btnUpvoteExisting", { pos: existingPos });
            dupUpBtn.addEventListener("click", function () {
              hidePortalToast();
              toggleItemVote(existingSeq, dupUpBtn);
            });
            dupActWrap.appendChild(dupUpBtn);
          }

          var dupAddBtn = document.createElement("button");
          dupAddBtn.type = "button";
          dupAddBtn.className = "primary sm";
          dupAddBtn.setAttribute("data-role", "dup-add-anyway-btn");
          dupAddBtn.textContent = t("btnAddAnyway");
          dupAddBtn.addEventListener("click", function () {
            hidePortalToast();
            sendToRoom(entry, triggerBtn, feedbackEl, playNow, { allowDuplicate: true });
          });
          dupActWrap.appendChild(dupAddBtn);
          outEl.appendChild(dupActWrap);

          showPortalToast(dupText, {
            durationMs: 6500,
            kind: "warn",
            actionLabel: existingSeq >= 0 ? t("btnUpvoteExisting", { pos: existingPos }) : "",
            onAction: existingSeq >= 0 ? function () { toggleItemVote(existingSeq); } : null,
            secondaryLabel: t("btnAddAnyway"),
            onSecondary: function () {
              sendToRoom(entry, triggerBtn, feedbackEl, playNow, { allowDuplicate: true });
            }
          });
        } else {
          clearNode(outEl);
          outEl.className = "msg err";
          outEl.textContent = extractErrorMsg(
            res.body,
            t("errSendRoomFallback", { room: rLabel, status: res.status })
          );
        }
      } else {
        restoreTriggerBtn();
        clearNode(outEl);
        outEl.className = "msg err";
        var sendErrMsg = extractErrorMsg(
          res.body,
          t("errSendRoomFallback", { room: rLabel, status: res.status })
        );
        outEl.textContent = sendErrMsg;
        showPortalToast(sendErrMsg, { kind: "err" });
        if (res.status === 403 && roomPinProtected && stageRoomPinInput && typeof stageRoomPinInput.focus === "function") {
          stageRoomPinInput.focus();
        }
      }
    })
    .catch(function () {
      restoreTriggerBtn();
      clearNode(outEl);
      outEl.className = "msg err";
      outEl.textContent = t("errSendRoomNetwork", { room: rLabel });
    });
}

function addSearchEntryToCatalog(entry, triggerBtn) {
  var targetUrl = String(entry.url || "").trim();
  if (!targetUrl) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errCatalogNoUrl");
    return;
  }
  var passcodeEl = document.getElementById("subPasscode");
  if (communityPasscodeRequired && !(passcodeEl.value || "").trim()) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errCatalogPasscodeFirst");
    return;
  }

  function restoreCatalogBtn() {
    if (!triggerBtn) return;
    triggerBtn.disabled = false;
    triggerBtn.textContent = triggerBtn === directAddCatalogBtn
      ? t("btnAddCatalog")
      : t("btnGlobalCatalog");
  }

  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = t("btnSaving");
  }
  remoteMsg.className = "msg info";
  remoteMsg.textContent = t("msgAddingCatalog");

  var payload = {
    url: targetUrl,
    title: String(entry.title || "").slice(0, 120),
    artist: String(entry.artist || "").slice(0, 80),
    mediaType: normalizeMediaType(entry.mediaType),
    submittedBy: getActiveSubmittedBy(),
    passcode: passcodeEl.value || ""
  };

  fetch("/api/v1/community/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        var slotTxt = (res.body && typeof res.body.slot === "number" && res.body.slot >= 0)
          ? t("slotSuffix", { slot: res.body.slot })
          : "";
        remoteMsg.className = "msg ok";
        remoteMsg.textContent = t("msgAddedCatalog", { slot: slotTxt });
        if (triggerBtn) {
          triggerBtn.textContent = t("btnInCatalogOk");
          setTimeout(restoreCatalogBtn, 1600);
        }
        loadCommunity();
        loadHealth();
      } else {
        restoreCatalogBtn();
        remoteMsg.className = "msg err";
        remoteMsg.textContent = extractErrorMsg(res.body, t("errAddCatalogFallback"));
      }
    })
    .catch(function () {
      restoreCatalogBtn();
      remoteMsg.className = "msg err";
      remoteMsg.textContent = t("errAddCatalogNetwork");
    });
}

function parseSeriesEpisodeFromTitle(title) {
  var s = String(title || "").trim();
  var m = /^(.*?)\s+S(\d{1,2})E(\d{1,3})\b/i.exec(s);
  if (!m) return { seriesName: "", seasonNumber: 0, episodeNumber: 0 };
  var name = String(m[1] || "").trim().replace(/[-\u2013\u2014]+$/, "").trim();
  if (!name) return { seriesName: "", seasonNumber: 0, episodeNumber: 0 };
  return {
    seriesName: name,
    seasonNumber: parseInt(m[2], 10) || 0,
    episodeNumber: parseInt(m[3], 10) || 0
  };
}

function formatEpisodeCode(seasonNum, epNum) {
  var sn = Math.max(0, Number(seasonNum) || 0);
  var en = Math.max(0, Number(epNum) || 0);
  if (sn > 0 && en > 0) return "S" + pad2(sn) + "E" + pad2(en);
  if (en > 0) return "E" + pad2(en);
  return "";
}

function formatSeasonLabel(seasonNum) {
  var sn = Math.max(0, Number(seasonNum) || 0);
  return sn > 0 ? t("seasonLabel", { n: sn }) : t("seasonSpecials");
}

function formatSeriesCountSummary(seasonCount, episodeCount) {
  var sc = Math.max(1, Number(seasonCount) || 1);
  var ec = Math.max(0, Number(episodeCount) || 0);
  var sLbl = sc === 1 ? t("seasonCountOne") : t("seasonCountMany", { n: sc });
  var eLbl = ec === 1 ? t("episodeCountOne") : t("episodeCountMany", { n: ec });
  return sLbl + " \u00b7 " + eLbl;
}

function stripEpisodeTitlePrefix(fullTitle, seriesName) {
  var txt = String(fullTitle || "").trim();
  if (!txt) return t("defaultEpisodeTitle");
  var m = /\bS\d{1,2}E\d{1,3}\b\s*[-\u2013\u2014:]?\s*(.*)$/i.exec(txt);
  if (m && m[1] && m[1].trim()) {
    return m[1].trim();
  }
  var sn = String(seriesName || "").trim();
  if (sn && txt.toLowerCase().indexOf(sn.toLowerCase()) === 0) {
    var rest = txt.slice(sn.length).replace(/^[\s\-\u2013\u2014:]+/, "").trim();
    if (rest) return rest;
  }
  return txt;
}

function sortEpisodesAsc(a, b) {
  var sa = Number(a.seasonNumber || 0) || 0;
  var sb = Number(b.seasonNumber || 0) || 0;
  if (sa !== sb) return sa - sb;
  var ea = Number(a.episodeNumber || 0) || 0;
  var eb = Number(b.episodeNumber || 0) || 0;
  if (ea !== eb) return ea - eb;
  var ta = String(a.title || "").toLowerCase();
  var tb = String(b.title || "").toLowerCase();
  if (ta < tb) return -1;
  if (ta > tb) return 1;
  return (Number(a.slot || 0) || 0) - (Number(b.slot || 0) || 0);
}

function buildEpisodeRowElement(ep, seriesName) {
  var rLabel = formatRoomLabel(getSelectedRoom());
  var row = document.createElement("div");
  row.className = "episode-row";

  var info = document.createElement("div");
  info.className = "episode-info";

  var titleLine = document.createElement("div");
  titleLine.className = "episode-title";

  var code = formatEpisodeCode(ep.seasonNumber, ep.episodeNumber);
  if (code) {
    var codePill = document.createElement("span");
    codePill.className = "pill slot";
    codePill.textContent = code;
    titleLine.appendChild(codePill);
  }

  var fullTitle = String(ep.title || ep.url || t("defaultEpisodeTitle"));
  var displayTitle = code ? stripEpisodeTitlePrefix(fullTitle, seriesName) : fullTitle;
  titleLine.title = fullTitle;
  titleLine.appendChild(document.createTextNode(displayTitle));
  var epTestPill = buildSourceTestPillElement(ep);
  if (epTestPill) {
    titleLine.appendChild(document.createTextNode(" "));
    titleLine.appendChild(epTestPill);
  }
  info.appendChild(titleLine);

  var metaParts = [];
  var durStr = formatDuration(ep.duration);
  if (durStr) metaParts.push(durStr);
  if (ep.subtitle) metaParts.push(String(ep.subtitle));
  if (metaParts.length) {
    var metaEl = document.createElement("div");
    metaEl.className = "episode-meta";
    metaEl.textContent = metaParts.join(" \u00b7 ");
    info.appendChild(metaEl);
  }
  row.appendChild(info);

  var actions = document.createElement("div");
  actions.className = "episode-actions";

  var epEntry = {
    url: ep.url || ep.sourceUrl || "",
    title: fullTitle,
    artist: seriesName || ep.artist || "",
    mediaType: String(ep.mediaType || "video").toLowerCase(),
    duration: Number(ep.duration || 0) || 0,
    thumbnailUrl: ep.thumbnailUrl || "",
    sourceId: ep.sourceId || ep.listId || "",
    jellyfinItemId: ep.jellyfinItemId || ""
  };

  actions.appendChild(createPreviewMediaButton(epEntry));

  var playBtn = document.createElement("button");
  playBtn.type = "button";
  playBtn.className = "play-now sm";
  playBtn.setAttribute("data-role", "play-now-room");
  playBtn.textContent = t("btnPlayNow");
  playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
  playBtn.disabled = isRoomControlBlocked();
  playBtn.addEventListener("click", function () {
    sendToRoom(epEntry, playBtn, remoteMsg, true);
  });
  actions.appendChild(playBtn);

  var queueBtn = document.createElement("button");
  queueBtn.type = "button";
  queueBtn.className = "primary sm";
  queueBtn.setAttribute("data-role", "send-room");
  queueBtn.textContent = t("btnQueue");
  queueBtn.title = t("titleQueueInRoom", { room: rLabel });
  queueBtn.disabled = isRoomControlBlocked();
  queueBtn.addEventListener("click", function () {
    sendToRoom(epEntry, queueBtn, remoteMsg, false);
  });
  actions.appendChild(queueBtn);

  row.appendChild(actions);
  return row;
}

function buildSeriesCardElement(seriesObj, autoExpand, lazyBody) {
  var seriesName = String(seriesObj.name || t("defaultSeriesName"));
  var rawSeasons = Array.isArray(seriesObj.seasons) ? seriesObj.seasons.slice() : [];
  rawSeasons.sort(function (a, b) {
    return (Number(a.seasonNumber || 0) || 0) - (Number(b.seasonNumber || 0) || 0);
  });

  var normalizedSeasons = [];
  var allEpisodes = [];
  var coverThumb = String(seriesObj.thumbnailUrl || "");

  for (var si = 0; si < rawSeasons.length; si++) {
    var sObj = rawSeasons[si];
    var sNum = Math.max(0, Number(sObj.seasonNumber || 0) || 0);
    var sEps = Array.isArray(sObj.episodes) ? sObj.episodes.slice() : [];
    sEps.sort(sortEpisodesAsc);
    if (!sEps.length) continue;
    for (var ei = 0; ei < sEps.length; ei++) {
      if (!coverThumb && sEps[ei].thumbnailUrl && isSafeImageUrl(sEps[ei].thumbnailUrl)) {
        coverThumb = String(sEps[ei].thumbnailUrl);
      }
      allEpisodes.push(sEps[ei]);
    }
    normalizedSeasons.push({ seasonNumber: sNum, episodes: sEps });
  }

  var seasonCount = Math.max(1, normalizedSeasons.length);
  var episodeCount = allEpisodes.length;

  var card = document.createElement("article");
  card.className = "series-card";
  card.setAttribute("data-series-name", seriesName);

  var headBtn = document.createElement("button");
  headBtn.type = "button";
  headBtn.className = "series-head";
  headBtn.setAttribute("aria-expanded", autoExpand ? "true" : "false");

  var thumbBox = document.createElement("div");
  thumbBox.className = "result-thumb thumb-series";
  var seriesBadgeTxt = t("pillSeries");
  if (isSafeImageUrl(coverThumb)) {
    var img = document.createElement("img");
    img.src = coverThumb;
    img.alt = "";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", function () {
      clearNode(thumbBox);
      thumbBox.textContent = t("pillSeries");
    });
    thumbBox.appendChild(img);
  } else {
    thumbBox.textContent = seriesBadgeTxt;
  }
  headBtn.appendChild(thumbBox);

  var headBody = document.createElement("div");
  headBody.className = "result-body";

  var titleEl = document.createElement("div");
  titleEl.className = "result-title";
  titleEl.textContent = seriesName;
  headBody.appendChild(titleEl);

  var subEl = document.createElement("div");
  subEl.className = "result-sub";
  subEl.textContent = formatSeriesCountSummary(seasonCount, episodeCount);
  headBody.appendChild(subEl);

  var badges = document.createElement("div");
  badges.className = "result-badges";
  var sPill = document.createElement("span");
  sPill.className = "pill jellyfin";
  sPill.textContent = seriesBadgeTxt;
  badges.appendChild(sPill);
  headBody.appendChild(badges);

  headBtn.appendChild(headBody);

  var chevron = document.createElement("span");
  chevron.className = "series-chevron";
  chevron.setAttribute("aria-hidden", "true");
  chevron.textContent = autoExpand ? "\u25be" : "\u25b8";
  headBtn.appendChild(chevron);

  card.appendChild(headBtn);

  var bodyWrap = document.createElement("div");
  bodyWrap.className = "series-body";
  if (!autoExpand) {
    bodyWrap.classList.add("hidden");
  }

  var SERIES_EP_PAGE_SIZE = 60;
  var bodyRendered = false;

  function ensureSeriesBodyRendered() {
    if (bodyRendered) return;
    bodyRendered = true;
    var epListEl = document.createElement("div");
    epListEl.className = "episode-list";
    var selectedSeason = "all";
    var visibleEpLimit = SERIES_EP_PAGE_SIZE;

    function renderEpisodesForSeason() {
      clearNode(epListEl);
      var listToShow = allEpisodes;
      if (selectedSeason !== "all") {
        listToShow = [];
        for (var k = 0; k < normalizedSeasons.length; k++) {
          if (normalizedSeasons[k].seasonNumber === selectedSeason) {
            listToShow = normalizedSeasons[k].episodes;
            break;
          }
        }
      }
      var shownLimit = Math.min(listToShow.length, visibleEpLimit);
      for (var j = 0; j < shownLimit; j++) {
        epListEl.appendChild(buildEpisodeRowElement(listToShow[j], seriesName));
      }
      if (listToShow.length > shownLimit) {
        epListEl.appendChild(
          createLoadMoreWrap(listToShow.length - shownLimit, function () {
            visibleEpLimit += SERIES_EP_PAGE_SIZE;
            renderEpisodesForSeason();
          }, "series-ep-load-more")
        );
      }
    }

    if (normalizedSeasons.length > 1) {
      var seasonTabs = document.createElement("div");
      seasonTabs.className = "season-tabs";
      seasonTabs.setAttribute("role", "group");
      seasonTabs.setAttribute("aria-label", t("seasonsAria"));

      var tabButtons = [];

      function updateSeasonTabsUI() {
        for (var tb = 0; tb < tabButtons.length; tb++) {
          var isAct = tabButtons[tb].key === selectedSeason;
          tabButtons[tb].el.classList.toggle("active", isAct);
          tabButtons[tb].el.setAttribute("aria-pressed", isAct ? "true" : "false");
        }
        renderEpisodesForSeason();
      }

      var allBtn = document.createElement("button");
      allBtn.type = "button";
      allBtn.className = "season-pill active";
      allBtn.setAttribute("data-season-num", "all");
      allBtn.setAttribute("aria-pressed", "true");
      allBtn.textContent = t("seasonAll");
      allBtn.addEventListener("click", function () {
        selectedSeason = "all";
        visibleEpLimit = SERIES_EP_PAGE_SIZE;
        updateSeasonTabsUI();
      });
      seasonTabs.appendChild(allBtn);
      tabButtons.push({ key: "all", el: allBtn });

      for (var snIdx = 0; snIdx < normalizedSeasons.length; snIdx++) {
        (function (seasonEntry) {
          var pill = document.createElement("button");
          pill.type = "button";
          pill.className = "season-pill";
          pill.setAttribute("data-season-num", String(seasonEntry.seasonNumber));
          pill.setAttribute("aria-pressed", "false");
          pill.textContent = formatSeasonLabel(seasonEntry.seasonNumber);
          pill.addEventListener("click", function () {
            selectedSeason = seasonEntry.seasonNumber;
            visibleEpLimit = SERIES_EP_PAGE_SIZE;
            updateSeasonTabsUI();
          });
          seasonTabs.appendChild(pill);
          tabButtons.push({ key: seasonEntry.seasonNumber, el: pill });
        })(normalizedSeasons[snIdx]);
      }

      bodyWrap.appendChild(seasonTabs);
    }

    renderEpisodesForSeason();
    bodyWrap.appendChild(epListEl);
  }

  if (autoExpand || !lazyBody) {
    ensureSeriesBodyRendered();
  }
  card.appendChild(bodyWrap);

  var isExpanded = Boolean(autoExpand);
  headBtn.addEventListener("click", function () {
    isExpanded = !isExpanded;
    if (isExpanded) {
      ensureSeriesBodyRendered();
    }
    headBtn.setAttribute("aria-expanded", isExpanded ? "true" : "false");
    bodyWrap.classList.toggle("hidden", !isExpanded);
    chevron.textContent = isExpanded ? "\u25be" : "\u25b8";
  });

  return card;
}

function renderLoadingSkeleton() {
  clearNode(searchResults);
  for (var k = 0; k < 3; k++) {
    var sk = document.createElement("div");
    sk.className = "skeleton-card";
    sk.setAttribute("aria-hidden", "true");
    var skThumb = document.createElement("div");
    skThumb.className = "skel-box skel-thumb";
    var skLines = document.createElement("div");
    skLines.className = "skel-lines";
    var skL1 = document.createElement("div");
    skL1.className = "skel-box skel-line";
    var skL2 = document.createElement("div");
    skL2.className = "skel-box skel-line short";
    skLines.appendChild(skL1);
    skLines.appendChild(skL2);
    sk.appendChild(skThumb);
    sk.appendChild(skLines);
    searchResults.appendChild(sk);
  }
}

var SERIES_PAGE_SIZE = 30;

function renderSeriesCards(seriesList, queryText) {
  lastSearchState = { mode: "series", items: [], series: seriesList, spotify: null, playlist: null, query: queryText || "" };
  clearNode(searchResults);
  activeSearchFavBtns = [];
  activePlaylistQueueAllBtns = [];
  if (!seriesList.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = queryText
      ? t("seriesEmptyQuery", { query: queryText })
      : t("seriesEmptyAll");
    searchResults.appendChild(empty);
    return;
  }
  var autoExpand = seriesList.length === 1;
  var lazyBody = seriesList.length > 12;
  var visibleSeriesLimit = SERIES_PAGE_SIZE;

  function renderSeriesPage() {
    clearNode(searchResults);
    var limit = Math.min(seriesList.length, visibleSeriesLimit);
    for (var i = 0; i < limit; i++) {
      searchResults.appendChild(buildSeriesCardElement(seriesList[i], autoExpand, lazyBody));
    }
    if (seriesList.length > limit) {
      searchResults.appendChild(
        createLoadMoreWrap(seriesList.length - limit, function () {
          visibleSeriesLimit += SERIES_PAGE_SIZE;
          renderSeriesPage();
        }, "series-load-more")
      );
    }
  }
  renderSeriesPage();
}

function buildSourceTestPillElement(raw) {
  if (!raw || !raw.validationStatus) return null;
  var st = String(raw.validationStatus).toLowerCase();
  var cls = "pill source-test ";
  var label = "";
  if (st === "passed") {
    cls += "source-test-passed";
    label = "Passed Source Testing";
  } else if (st === "failed") {
    cls += "source-test-failed";
    label = "Failed Source Testing";
  } else if (st === "waiting") {
    cls += "source-test-waiting";
    label = "Waiting for Source Testing";
  } else {
    return null;
  }
  var pill = document.createElement("span");
  pill.className = cls;
  pill.textContent = label;
  var tip = label;
  var codecs = [];
  if (raw.validationVideoCodec) codecs.push(String(raw.validationVideoCodec));
  if (raw.validationAudioCodec) codecs.push(String(raw.validationAudioCodec));
  if (codecs.length) {
    tip += " (" + codecs.join(" / ") + ")";
  }
  if (st === "failed" && raw.validationReason) {
    tip += ": " + String(raw.validationReason);
  }
  pill.title = tip;
  return pill;
}

function buildFlatResultCardElement(raw, rLabel, feedbackEl) {
  var cardFeedbackEl = feedbackEl || remoteMsg;
  var itemUrl = raw.url || raw.streamUrl || raw.sourceUrl || "";
  var itemTitle = raw.title || raw.name || itemUrl || t("defaultUnknownTitle");
  var itemSub = raw.subtitle || raw.artist || raw.channel || raw.seriesName || "";
  var itemType = String(raw.mediaType || "video").toLowerCase();
  var displayType = String(raw.itemType || raw.mediaType || "video").toLowerCase();
  var itemSource = String(raw.source || "").toLowerCase();
  var sourceLabel = String(raw.sourceName || raw.source || "").trim();
  var itemThumb = raw.thumbnailUrl || raw.thumbUrl || raw.thumbnail || raw.imageUrl || "";
  var itemDuration = Number(raw.duration || 0) || 0;

  var card = document.createElement("article");
  card.className = "result-card";

  var isKaraokeItem = itemSource === "karaoke" || Boolean(raw.isKaraoke) || activeFilter === "karaoke";
  var thumbBox = document.createElement("div");
  var thumbVariant = itemSource === "radio"
    ? " thumb-radio"
    : (itemSource === "soundcloud"
      ? " thumb-soundcloud"
      : (itemSource === "spotify"
        ? " thumb-spotify"
        : (isKaraokeItem
          ? " thumb-karaoke"
          : (itemType === "audio"
            ? " thumb-audio"
            : (itemSource === "twitch" ? " thumb-twitch" : (itemSource === "youtube" ? " thumb-youtube" : ""))))));
  thumbBox.className = "result-thumb" + thumbVariant;
  var fallbackLabel = itemSource === "radio"
    ? "RADIO"
    : (itemSource === "soundcloud"
      ? "SOUNDCLOUD"
      : (itemSource === "spotify"
        ? "SPOTIFY"
        : (isKaraokeItem
          ? "KARAOKE"
          : (itemType === "audio"
            ? "AUDIO"
            : (itemSource === "twitch" ? "TWITCH" : (itemSource === "youtube" ? "YOUTUBE" : "VIDEO"))))));
  if (isSafeImageUrl(itemThumb)) {
    var img = document.createElement("img");
    img.src = itemThumb;
    img.alt = "";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", function () {
      clearNode(thumbBox);
      thumbBox.textContent = fallbackLabel;
    });
    thumbBox.appendChild(img);
  } else {
    thumbBox.textContent = fallbackLabel;
  }
  card.appendChild(thumbBox);

  var body = document.createElement("div");
  body.className = "result-body";

  var titleEl = document.createElement("div");
  titleEl.className = "result-title";
  titleEl.textContent = itemTitle;
  body.appendChild(titleEl);

  if (itemSub) {
    var subEl = document.createElement("div");
    subEl.className = "result-sub";
    subEl.textContent = itemSub;
    body.appendChild(subEl);
  }

  var badges = document.createElement("div");
  badges.className = "result-badges";

  if (sourceLabel) {
    var srcPill = document.createElement("span");
    srcPill.className = "pill " + (
      itemSource === "radio"
        ? "radio"
        : (itemSource === "youtube"
          ? "youtube"
          : (itemSource === "twitch"
            ? "twitch"
            : (itemSource === "soundcloud"
              ? "soundcloud"
              : (itemSource === "spotify"
                ? "spotify"
                : (itemSource === "karaoke"
                  ? "karaoke"
                  : (itemSource === "jellyfin" ? "jellyfin" : ""))))))
    );
    srcPill.textContent = sourceLabel.toUpperCase();
    badges.appendChild(srcPill);
  }

  if (isKaraokeItem && sourceLabel.toLowerCase() !== "karaoke") {
    var karPill = document.createElement("span");
    karPill.className = "pill karaoke";
    karPill.textContent = "KARAOKE";
    badges.appendChild(karPill);
  }

  var typePill = document.createElement("span");
  typePill.className = "pill " + (itemType === "audio" ? "audio" : (itemType === "live" ? "live" : ""));
  typePill.textContent = displayType.toUpperCase();
  badges.appendChild(typePill);

  var durStr = formatDuration(itemDuration);
  if (durStr) {
    var durPill = document.createElement("span");
    durPill.className = "pill duration";
    durPill.textContent = durStr;
    badges.appendChild(durPill);
  }

  var sourceTestPill = buildSourceTestPillElement(raw);
  if (sourceTestPill) {
    badges.appendChild(sourceTestPill);
  }

  body.appendChild(badges);
  card.appendChild(body);

  var actions = document.createElement("div");
  actions.className = "result-actions";

  var entryObj = {
    url: itemUrl,
    title: itemTitle,
    artist: raw.artist || itemSub,
    mediaType: itemType,
    duration: itemDuration,
    thumbnailUrl: itemThumb,
    sourceId: raw.sourceId || "",
    jellyfinItemId: raw.jellyfinItemId || "",
    isKaraoke: isKaraokeItem
  };

  var playNowBtn = document.createElement("button");
  playNowBtn.type = "button";
  playNowBtn.className = "play-now sm";
  playNowBtn.setAttribute("data-role", "play-now-room");
  playNowBtn.textContent = t("btnPlayNow");
  playNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
  playNowBtn.disabled = isRoomControlBlocked();
  playNowBtn.addEventListener("click", function () {
    sendToRoom(entryObj, playNowBtn, cardFeedbackEl, true);
  });
  actions.appendChild(playNowBtn);

  var sendBtn = document.createElement("button");
  sendBtn.type = "button";
  sendBtn.className = "primary sm";
  sendBtn.setAttribute("data-role", "send-room");
  sendBtn.textContent = t("btnQueue");
  sendBtn.title = t("titleQueueInRoom", { room: rLabel });
  sendBtn.disabled = isRoomControlBlocked();
  sendBtn.addEventListener("click", function () {
    sendToRoom(entryObj, sendBtn, cardFeedbackEl, false);
  });
  actions.appendChild(sendBtn);

  var subActRow = document.createElement("div");
  subActRow.className = "result-actions-subrow";

  subActRow.appendChild(createPreviewMediaButton(entryObj));

  var catBtn = document.createElement("button");
  catBtn.type = "button";
  catBtn.className = "sec sm";
  catBtn.textContent = t("btnGlobalCatalog");
  catBtn.addEventListener("click", function () {
    addSearchEntryToCatalog(entryObj, catBtn);
  });
  subActRow.appendChild(catBtn);

  subActRow.appendChild(createFavoriteToggleButton(entryObj, "search"));
  actions.appendChild(subActRow);

  card.appendChild(actions);
  return card;
}

function renderSearchResults(items, queryText) {
  lastSearchState = { mode: "flat", items: items, series: [], spotify: null, playlist: null, query: queryText || "" };
  clearNode(searchResults);
  activeSearchFavBtns = [];
  activePlaylistQueueAllBtns = [];
  if (!items.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = queryText
      ? t("searchEmptyQuery", { query: queryText })
      : t("searchEmptyHint");
    searchResults.appendChild(empty);
    return;
  }

  var rLabel = formatRoomLabel(getSelectedRoom());
  var entries = [];
  var seriesByKey = {};

  for (var i = 0; i < items.length; i++) {
    var raw = items[i];
    var rawSeries = String(raw.seriesName || "").trim();
    var rawSeason = Math.max(0, Number(raw.seasonNumber || 0) || 0);
    var rawEp = Math.max(0, Number(raw.episodeNumber || 0) || 0);
    var isEpType = String(raw.itemType || "").toLowerCase() === "episode";

    if (!rawSeries && (isEpType || /\bS\d{1,2}E\d{1,3}\b/i.test(String(raw.title || "")))) {
      var parsed = parseSeriesEpisodeFromTitle(raw.title || raw.name || "");
      if (parsed.seriesName) {
        rawSeries = parsed.seriesName;
        if (!rawSeason) rawSeason = parsed.seasonNumber;
        if (!rawEp) rawEp = parsed.episodeNumber;
      }
    }

    if (rawSeries) {
      var sKey = rawSeries.toLowerCase();
      var grp = seriesByKey[sKey];
      if (!grp) {
        grp = {
          name: rawSeries,
          thumbnailUrl: "",
          seasonsMap: {}
        };
        seriesByKey[sKey] = grp;
        entries.push({ kind: "series", group: grp });
      }
      var epThumb = raw.thumbnailUrl || raw.thumbUrl || raw.thumbnail || raw.imageUrl || "";
      if (!grp.thumbnailUrl && isSafeImageUrl(epThumb)) {
        grp.thumbnailUrl = epThumb;
      }
      var seasonKey = String(rawSeason);
      if (!grp.seasonsMap[seasonKey]) {
        grp.seasonsMap[seasonKey] = { seasonNumber: rawSeason, episodes: [] };
      }
      grp.seasonsMap[seasonKey].episodes.push({
        slot: typeof raw.slot === "number" ? raw.slot : 0,
        title: raw.title || raw.name || raw.url || t("defaultEpisodeTitle"),
        subtitle: raw.subtitle || "",
        artist: raw.artist || rawSeries,
        duration: Number(raw.duration || 0) || 0,
        mediaType: String(raw.mediaType || "video").toLowerCase(),
        seasonNumber: rawSeason,
        episodeNumber: rawEp,
        url: raw.url || raw.streamUrl || raw.sourceUrl || "",
        thumbnailUrl: epThumb,
        sourceId: raw.sourceId || "",
        jellyfinItemId: raw.jellyfinItemId || "",
        validationStatus: raw.validationStatus || "",
        validationCheckedAt: Number(raw.validationCheckedAt || 0) || 0,
        validationHasVideo: raw.validationHasVideo,
        validationHasAudio: raw.validationHasAudio,
        validationVideoCodec: raw.validationVideoCodec || "",
        validationAudioCodec: raw.validationAudioCodec || "",
        validationReason: raw.validationReason || ""
      });
    } else {
      entries.push({ kind: "item", raw: raw });
    }
  }

  var autoExpandSingleSeries = entries.length === 1 && entries[0].kind === "series";
  for (var eIdx = 0; eIdx < entries.length; eIdx++) {
    var entry = entries[eIdx];
    if (entry.kind === "series") {
      var seasonKeys = Object.keys(entry.group.seasonsMap);
      var seasonsArr = [];
      for (var sk = 0; sk < seasonKeys.length; sk++) {
        seasonsArr.push(entry.group.seasonsMap[seasonKeys[sk]]);
      }
      searchResults.appendChild(
        buildSeriesCardElement(
          {
            name: entry.group.name,
            thumbnailUrl: entry.group.thumbnailUrl,
            seasons: seasonsArr
          },
          autoExpandSingleSeries,
          entries.length > 12
        )
      );
    } else {
      searchResults.appendChild(buildFlatResultCardElement(entry.raw, rLabel));
    }
  }
}

function queueAllSpotifyTracks(tracks, triggerBtn) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errRoomShutdown");
    return;
  }
  var playable = [];
  for (var i = 0; i < tracks.length; i++) {
    var tr = tracks[i];
    var u = String((tr && (tr.matchedUrl || tr.spotifyUrl)) || "").trim();
    if (u) playable.push({ track: tr, url: u });
  }
  if (!playable.length) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errSpotifyQueueAllNone");
    return;
  }
  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = t("btnSending");
  }
  var pinVal = getCleanPin();
  var singerVal = getActiveSubmittedBy();
  var queuedCount = 0;
  var idx = 0;

  function finishQueueAll(hadErrorMsg) {
    if (triggerBtn) {
      triggerBtn.disabled = false;
      triggerBtn.textContent = t("btnQueueAllInRoom", { room: formatRoomLabel(getSelectedRoom()) });
    }
    if (queuedCount > 0) {
      remoteMsg.className = "msg ok";
      remoteMsg.textContent = t("msgSpotifyQueuedAll", { count: queuedCount, room: rLabel });
      loadRoomState();
    } else if (hadErrorMsg) {
      remoteMsg.className = "msg err";
      remoteMsg.textContent = hadErrorMsg;
    }
  }

  function nextStep() {
    if (idx >= playable.length) {
      finishQueueAll("");
      return;
    }
    var cur = playable[idx];
    idx += 1;
    remoteMsg.className = "msg info";
    remoteMsg.textContent = t("msgSpotifyQueueingAll", { done: idx, total: playable.length });
    var rawThumb = String(cur.track.thumbnailUrl || "").trim();
    var safeThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";
    var trMt = normalizeMediaType(cur.track.mediaType || "audio");
    var payload = {
      url: cur.url,
      title: String(cur.track.title || "").slice(0, 160),
      artist: String(cur.track.artist || "").slice(0, 120),
      mediaType: trMt,
      pin: pinVal,
      duration: Number(cur.track.duration || 0) || 0,
      thumbnailUrl: safeThumb,
      submittedBy: singerVal,
      sourceId: "",
      jellyfinItemId: "",
      playNow: false
    };
    if (shouldApplyVocalReduce(cur.track, trMt)) {
      payload.vocalReduce = true;
    }
    applyDspOptionsToPayload(payload, trMt);
    fetch("/api/v1/rooms/" + roomId + "/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(readJsonSafe)
      .then(function (res) {
        if (res.status >= 200 && res.status < 300) {
          queuedCount += 1;
          nextStep();
        } else if (res.status === 403 || res.status === 429) {
          finishQueueAll(
            extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status }))
          );
        } else {
          nextStep();
        }
      })
      .catch(function () {
        finishQueueAll(t("errSendRoomNetwork", { room: rLabel }));
      });
  }
  nextStep();
}

function renderSpotifyImport(spotifyData, rawUrl) {
  lastSearchState = { mode: "spotify", items: [], series: [], spotify: spotifyData, playlist: null, query: rawUrl || "" };
  clearNode(searchResults);
  activeSearchFavBtns = [];
  activePlaylistQueueAllBtns = [];
  var tracks = Array.isArray(spotifyData && spotifyData.tracks) ? spotifyData.tracks : [];
  var rLabel = formatRoomLabel(getSelectedRoom());
  var kindStr = String((spotifyData && spotifyData.kind) || "track").toLowerCase();

  var hdr = document.createElement("article");
  hdr.className = "spotify-header-card";

  var thumbBox = document.createElement("div");
  thumbBox.className = "result-thumb thumb-spotify";
  var hdrThumb = String((spotifyData && spotifyData.thumbnailUrl) || "");
  if (isSafeImageUrl(hdrThumb)) {
    var img = document.createElement("img");
    img.src = hdrThumb;
    img.alt = "";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", function () {
      clearNode(thumbBox);
      thumbBox.textContent = "SPOTIFY";
    });
    thumbBox.appendChild(img);
  } else {
    thumbBox.textContent = "SPOTIFY";
  }
  hdr.appendChild(thumbBox);

  var body = document.createElement("div");
  body.className = "result-body";

  var titleEl = document.createElement("div");
  titleEl.className = "result-title";
  titleEl.textContent = String((spotifyData && spotifyData.title) || t("defaultUnknownTitle"));
  body.appendChild(titleEl);

  if (spotifyData && spotifyData.artist) {
    var subEl = document.createElement("div");
    subEl.className = "result-sub";
    subEl.textContent = String(spotifyData.artist);
    body.appendChild(subEl);
  }

  var badges = document.createElement("div");
  badges.className = "result-badges";
  var spPill = document.createElement("span");
  spPill.className = "pill spotify";
  spPill.textContent = "SPOTIFY " + kindStr.toUpperCase();
  badges.appendChild(spPill);

  var cntPill = document.createElement("span");
  cntPill.className = "pill duration";
  cntPill.textContent = tracks.length === 1
    ? t("spotifyTrackCountOne")
    : t("spotifyTrackCountMany", { count: tracks.length });
  badges.appendChild(cntPill);
  body.appendChild(badges);
  hdr.appendChild(body);

  if (kindStr === "playlist" || kindStr === "album" || tracks.length > 1) {
    var hdrActions = document.createElement("div");
    hdrActions.className = "result-actions";
    var queueAllBtn = document.createElement("button");
    queueAllBtn.type = "button";
    queueAllBtn.className = "play-now sm";
    queueAllBtn.setAttribute("data-role", "spotify-queue-all");
    queueAllBtn.textContent = t("btnQueueAllInRoom", { room: rLabel });
    queueAllBtn.disabled = isRoomControlBlocked();
    queueAllBtn.addEventListener("click", function () {
      queueAllSpotifyTracks(tracks, queueAllBtn);
    });
    hdrActions.appendChild(queueAllBtn);
    hdr.appendChild(hdrActions);
  }

  searchResults.appendChild(hdr);

  if (!tracks.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = t("spotifyEmptyTracks");
    searchResults.appendChild(empty);
    return;
  }

  for (var i = 0; i < tracks.length; i++) {
    (function (tr) {
      var matchedUrl = String(tr.matchedUrl || "").trim();
      var fallbackUrl = matchedUrl || String(tr.spotifyUrl || "").trim();
      var matchSrc = String(tr.matchSource || "").toLowerCase();
      var trThumb = String(tr.thumbnailUrl || hdrThumb || "");
      var trTitle = String(tr.title || t("defaultUnknownTitle"));
      var trArtist = String(tr.artist || "");
      var trDur = Number(tr.duration || 0) || 0;
      var trMediaType = normalizeMediaType(tr.mediaType || "audio");

      var card = document.createElement("article");
      card.className = "result-card";

      var tb = document.createElement("div");
      tb.className = "result-thumb thumb-spotify";
      if (isSafeImageUrl(trThumb)) {
        var tImg = document.createElement("img");
        tImg.src = trThumb;
        tImg.alt = "";
        tImg.loading = "lazy";
        tImg.referrerPolicy = "no-referrer";
        tImg.addEventListener("error", function () {
          clearNode(tb);
          tb.textContent = "SPOTIFY";
        });
        tb.appendChild(tImg);
      } else {
        tb.textContent = "SPOTIFY";
      }
      card.appendChild(tb);

      var tbBody = document.createElement("div");
      tbBody.className = "result-body";

      var tTitleEl = document.createElement("div");
      tTitleEl.className = "result-title";
      tTitleEl.textContent = trTitle;
      tbBody.appendChild(tTitleEl);

      if (trArtist) {
        var tSubEl = document.createElement("div");
        tSubEl.className = "result-sub";
        tSubEl.textContent = trArtist;
        tbBody.appendChild(tSubEl);
      }

      var tBadges = document.createElement("div");
      tBadges.className = "result-badges";

      var sPill = document.createElement("span");
      sPill.className = "pill spotify";
      sPill.textContent = "SPOTIFY";
      tBadges.appendChild(sPill);

      if (matchedUrl && matchSrc) {
        var mPill = document.createElement("span");
        mPill.className = "pill " + (
          matchSrc === "youtube" ? "youtube" : (matchSrc === "soundcloud" ? "soundcloud" : "")
        );
        mPill.textContent = matchSrc.toUpperCase();
        tBadges.appendChild(mPill);
      } else if (!matchedUrl) {
        var noPill = document.createElement("span");
        noPill.className = "pill";
        noPill.textContent = t("spotifyNoMatch");
        tBadges.appendChild(noPill);
      }

      var aPill = document.createElement("span");
      aPill.className = "pill " + (trMediaType === "audio" ? "audio" : "");
      aPill.textContent = trMediaType.toUpperCase();
      tBadges.appendChild(aPill);

      var dStr = formatDuration(trDur);
      if (dStr) {
        var dPill = document.createElement("span");
        dPill.className = "pill duration";
        dPill.textContent = dStr;
        tBadges.appendChild(dPill);
      }

      tbBody.appendChild(tBadges);
      card.appendChild(tbBody);

      var actions = document.createElement("div");
      actions.className = "result-actions";

      var entryObj = {
        url: fallbackUrl,
        title: trTitle,
        artist: trArtist,
        mediaType: trMediaType,
        duration: trDur,
        thumbnailUrl: trThumb,
        sourceId: "",
        jellyfinItemId: ""
      };

      var playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "play-now sm";
      playBtn.setAttribute("data-role", "play-now-room");
      playBtn.textContent = t("btnPlayNow");
      playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
      playBtn.disabled = !fallbackUrl || isRoomControlBlocked();
      playBtn.addEventListener("click", function () {
        sendToRoom(entryObj, playBtn, remoteMsg, true);
      });
      actions.appendChild(playBtn);

      var qBtn = document.createElement("button");
      qBtn.type = "button";
      qBtn.className = "primary sm";
      qBtn.setAttribute("data-role", "send-room");
      qBtn.textContent = t("btnQueue");
      qBtn.title = t("titleQueueInRoom", { room: rLabel });
      qBtn.disabled = !fallbackUrl || isRoomControlBlocked();
      qBtn.addEventListener("click", function () {
        sendToRoom(entryObj, qBtn, remoteMsg, false);
      });
      actions.appendChild(qBtn);

      var spSubRow = document.createElement("div");
      spSubRow.className = "result-actions-subrow";

      spSubRow.appendChild(createPreviewMediaButton(entryObj));

      var cBtn = document.createElement("button");
      cBtn.type = "button";
      cBtn.className = "sec sm";
      cBtn.textContent = t("btnGlobalCatalog");
      cBtn.disabled = !fallbackUrl;
      cBtn.addEventListener("click", function () {
        addSearchEntryToCatalog(entryObj, cBtn);
      });
      spSubRow.appendChild(cBtn);

      spSubRow.appendChild(createFavoriteToggleButton(entryObj, "search"));
      actions.appendChild(spSubRow);

      card.appendChild(actions);
      searchResults.appendChild(card);
    })(tracks[i]);
  }
}

function queueAllPlaylistTracks(tracks, triggerBtn) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errRoomsDisabled");
    return;
  }
  if (roomShutdown) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errRoomShutdown");
    return;
  }
  var playable = [];
  for (var i = 0; i < tracks.length; i++) {
    var tr = tracks[i];
    var u = String((tr && tr.url) || "").trim();
    if (u) playable.push({ track: tr, url: u });
  }
  if (!playable.length) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errPlaylistQueueAllNone");
    return;
  }
  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = t("btnSending");
  }
  var pinVal = getCleanPin();
  var singerVal = getActiveSubmittedBy();
  var queuedCount = 0;
  var idx = 0;

  function finishPlaylistQueue(hadErrorMsg) {
    if (triggerBtn) {
      triggerBtn.disabled = false;
      triggerBtn.textContent = t("btnQueueAllInRoom", { room: formatRoomLabel(getSelectedRoom()) });
    }
    if (queuedCount > 0) {
      remoteMsg.className = "msg ok";
      remoteMsg.textContent = t("msgSpotifyQueuedAll", { count: queuedCount, room: rLabel });
      loadRoomState();
    } else if (hadErrorMsg) {
      remoteMsg.className = "msg err";
      remoteMsg.textContent = hadErrorMsg;
    }
  }

  function nextStep() {
    if (idx >= playable.length) {
      finishPlaylistQueue("");
      return;
    }
    var cur = playable[idx];
    idx += 1;
    remoteMsg.className = "msg info";
    remoteMsg.textContent = t("msgPlaylistQueueingAll", { done: idx, total: playable.length });
    var rawThumb = String(cur.track.thumbnailUrl || "").trim();
    var safeThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";
    var trMt = normalizeMediaType(cur.track.mediaType || "auto");
    var payload = {
      url: cur.url,
      title: String(cur.track.title || "").slice(0, 160),
      artist: String(cur.track.artist || "").slice(0, 120),
      mediaType: trMt,
      pin: pinVal,
      duration: Number(cur.track.duration || 0) || 0,
      thumbnailUrl: safeThumb,
      submittedBy: singerVal,
      sourceId: "",
      jellyfinItemId: "",
      playNow: false
    };
    if (shouldApplyVocalReduce(cur.track, trMt)) {
      payload.vocalReduce = true;
    }
    applyDspOptionsToPayload(payload, trMt);
    fetch("/api/v1/rooms/" + roomId + "/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(readJsonSafe)
      .then(function (res) {
        if (res.status >= 200 && res.status < 300) {
          queuedCount += 1;
          nextStep();
        } else if (res.status === 403 || res.status === 429) {
          finishPlaylistQueue(
            extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status }))
          );
        } else {
          nextStep();
        }
      })
      .catch(function () {
        finishPlaylistQueue(t("errSendRoomNetwork", { room: rLabel }));
      });
  }
  nextStep();
}

function renderPlaylistImport(playlistData, rawUrl) {
  lastSearchState = { mode: "playlist", items: [], series: [], spotify: null, playlist: playlistData, query: rawUrl || "" };
  clearNode(searchResults);
  activeSearchFavBtns = [];
  activePlaylistQueueAllBtns = [];
  var tracks = Array.isArray(playlistData && playlistData.tracks) ? playlistData.tracks : [];
  var rLabel = formatRoomLabel(getSelectedRoom());
  var isSc = isSoundCloudUrl(rawUrl || "");
  var st = playlistData && playlistData.sourceType ? String(playlistData.sourceType).toLowerCase() : "";
  var isM3u = Boolean(
    (st === "m3u" || st === "pls" || st === "xspf" || st === "asx") ||
    isM3uPlaylistUrl(rawUrl || "") ||
    isWrapperPlaylistUrl(rawUrl || "") ||
    isM3u8Url(rawUrl || "") ||
    String(rawUrl || "").indexOf("#EXTM3U") === 0
  );

  var hdr = document.createElement("article");
  hdr.className = "spotify-header-card";

  var thumbBox = document.createElement("div");
  thumbBox.className = "result-thumb " + (isSc ? "thumb-soundcloud" : (isM3u ? "thumb-radio" : "thumb-youtube"));
  var firstThumb = tracks.length && tracks[0] ? String(tracks[0].thumbnailUrl || "") : "";
  if (isSafeImageUrl(firstThumb)) {
    var img = document.createElement("img");
    img.src = firstThumb;
    img.alt = "";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", function () {
      clearNode(thumbBox);
      thumbBox.textContent = t("pillPlaylist");
    });
    thumbBox.appendChild(img);
  } else {
    thumbBox.textContent = isM3u ? "M3U" : t("pillPlaylist");
  }
  hdr.appendChild(thumbBox);

  var body = document.createElement("div");
  body.className = "result-body";

  var titleEl = document.createElement("div");
  titleEl.className = "result-title";
  titleEl.textContent = String((playlistData && playlistData.title) || rawUrl || t("pillPlaylist"));
  body.appendChild(titleEl);

  var badges = document.createElement("div");
  badges.className = "result-badges";
  var srcPill = document.createElement("span");
  srcPill.className = "pill " + (isSc ? "soundcloud" : (isM3u ? "m3u" : "youtube"));
  srcPill.textContent = (isSc ? "SOUNDCLOUD " : (isM3u ? "M3U " : "YOUTUBE ")) + t("pillPlaylist");
  badges.appendChild(srcPill);

  var cntPill = document.createElement("span");
  cntPill.className = "pill duration";
  cntPill.textContent = tracks.length === 1
    ? t("spotifyTrackCountOne")
    : t("spotifyTrackCountMany", { count: tracks.length });
  badges.appendChild(cntPill);
  body.appendChild(badges);
  hdr.appendChild(body);

  var visibleTracks = tracks.slice();
  if (tracks.length > 0) {
    var hdrActions = document.createElement("div");
    hdrActions.className = "result-actions";
    var queueAllBtn = document.createElement("button");
    queueAllBtn.type = "button";
    queueAllBtn.className = "play-now sm";
    queueAllBtn.setAttribute("data-role", "playlist-queue-all");
    queueAllBtn.textContent = t("btnQueueAllInRoom", { room: rLabel });
    queueAllBtn.disabled = isRoomControlBlocked();
    queueAllBtn.addEventListener("click", function () {
      queueAllPlaylistTracks(visibleTracks, queueAllBtn);
    });
    hdrActions.appendChild(queueAllBtn);
    activePlaylistQueueAllBtns.push(queueAllBtn);
    hdr.appendChild(hdrActions);
  }

  searchResults.appendChild(hdr);

  if (!tracks.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = t("playlistEmptyTracks");
    searchResults.appendChild(empty);
    return;
  }

  var groups = [];
  var seenGroups = {};
  for (var g = 0; g < tracks.length; g++) {
    var gName = String((tracks[g] && (tracks[g].channelGroup || tracks[g].artist)) || "").trim();
    if (gName && !Object.prototype.hasOwnProperty.call(seenGroups, gName)) {
      seenGroups[gName] = true;
      groups.push(gName);
    }
  }

  var trackListWrap = document.createElement("div");
  trackListWrap.className = "results-grid";
  if (trackListWrap.style) trackListWrap.style.marginTop = "0";

  var PLAYLIST_PAGE_SIZE = 60;
  var selectedGroup = "";
  var filterQuery = "";
  var visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
  var playlistFilterDebounceTimer = null;

  function renderFilteredPlaylistTracks() {
    clearNode(trackListWrap);
    visibleTracks = [];
    var qLow = filterQuery.toLowerCase();
    for (var i = 0; i < tracks.length; i++) {
      var tr = tracks[i] || {};
      var trGroup = String(tr.channelGroup || tr.artist || "").trim();
      var trTitle = String(tr.title || tr.url || "");
      if (selectedGroup && trGroup !== selectedGroup) continue;
      if (qLow && trTitle.toLowerCase().indexOf(qLow) === -1 && trGroup.toLowerCase().indexOf(qLow) === -1) continue;
      visibleTracks.push(tr);
    }
    var renderLimit = Math.min(visibleTracks.length, visiblePlaylistLimit);
    for (var vi = 0; vi < renderLimit; vi++) {
      var vtr = visibleTracks[vi] || {};
      var vGroup = String(vtr.channelGroup || vtr.artist || "").trim();
      var vTitle = String(vtr.title || vtr.url || "");
      var rawDur = vtr.durationSeconds !== undefined ? vtr.durationSeconds : vtr.duration;
      var mapped = {
        url: vtr.url || "",
        title: vTitle || t("defaultUnknownTitle"),
        artist: vGroup,
        subtitle: vGroup,
        mediaType: vtr.mediaType || (isSc ? "audio" : (isM3u ? "live" : "video")),
        itemType: vtr.mediaType || (isSc ? "audio" : (isM3u ? "live" : "video")),
        duration: Number(rawDur || 0) || 0,
        thumbnailUrl: vtr.thumbnailUrl || "",
        source: isSc ? "soundcloud" : (isM3u ? "m3u" : "youtube"),
        sourceName: isSc ? "SoundCloud" : (isM3u ? (vGroup || "M3U") : "YouTube")
      };
      trackListWrap.appendChild(buildFlatResultCardElement(mapped, rLabel));
    }
    if (visibleTracks.length > renderLimit) {
      trackListWrap.appendChild(
        createLoadMoreWrap(visibleTracks.length - renderLimit, function () {
          visiblePlaylistLimit += PLAYLIST_PAGE_SIZE;
          renderFilteredPlaylistTracks();
        }, "playlist-load-more")
      );
    }
    cntPill.textContent = visibleTracks.length === 1
      ? t("spotifyTrackCountOne")
      : t("spotifyTrackCountMany", { count: visibleTracks.length });
    if (!visibleTracks.length) {
      var noMatch = document.createElement("p");
      noMatch.className = "empty-state";
      noMatch.textContent = t("m3uNoMatchingChannels");
      trackListWrap.appendChild(noMatch);
    }
  }

  if (isM3u || groups.length > 0 || tracks.length > 6) {
    var filterBar = document.createElement("div");
    filterBar.className = "playlist-filter-bar";

    var filterInput = document.createElement("input");
    filterInput.type = "search";
    filterInput.setAttribute("data-role", "playlist-filter-input");
    filterInput.placeholder = t("m3uFilterPlaceholder");
    filterInput.addEventListener("input", function () {
      filterQuery = String(filterInput.value || "").trim();
      visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
      if (playlistFilterDebounceTimer) clearTimeout(playlistFilterDebounceTimer);
      playlistFilterDebounceTimer = setTimeout(function () {
        playlistFilterDebounceTimer = null;
        renderFilteredPlaylistTracks();
      }, 120);
    });
    filterBar.appendChild(filterInput);

    if (groups.length > 0) {
      var chipWrap = document.createElement("div");
      chipWrap.className = "chips";
      chipWrap.style.marginTop = "0";
      var groupBtns = [];

      function makeGroupChip(label, val) {
        var cBtn = document.createElement("button");
        cBtn.type = "button";
        cBtn.className = "chip" + (val === "" ? " active" : "");
        cBtn.textContent = label;
        cBtn.addEventListener("click", function () {
          selectedGroup = val;
          visiblePlaylistLimit = PLAYLIST_PAGE_SIZE;
          for (var b = 0; b < groupBtns.length; b++) {
            groupBtns[b].classList.toggle("active", groupBtns[b].getAttribute("data-group") === val);
          }
          renderFilteredPlaylistTracks();
        });
        cBtn.setAttribute("data-group", val);
        groupBtns.push(cBtn);
        chipWrap.appendChild(cBtn);
      }

      makeGroupChip(t("m3uGroupAll"), "");
      for (var gi = 0; gi < Math.min(groups.length, 24); gi++) {
        makeGroupChip(groups[gi], groups[gi]);
      }
      filterBar.appendChild(chipWrap);
    }

    searchResults.appendChild(filterBar);
  }

  searchResults.appendChild(trackListWrap);
  renderFilteredPlaylistTracks();
}

function executePlaylistResolveRequest(reqBody, displayLabel) {
  var seq = ++lastSearchSeq;
  if (directPlaylistResolveBtn) {
    directPlaylistResolveBtn.disabled = true;
    directPlaylistResolveBtn.textContent = t("btnResolving");
  }
  if (m3uResolveTextBtn) {
    m3uResolveTextBtn.disabled = true;
    m3uResolveTextBtn.textContent = t("btnResolving");
  }
  liveSearchBtn.disabled = true;
  lastSearchSummary = { kind: "none", count: 0, warnings: [] };
  remoteMsg.className = "msg info";
  remoteMsg.textContent = t("msgResolvingPlaylist");
  renderLoadingSkeleton();

  fetch("/api/v1/playlist/resolve", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(reqBody)
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      if (directPlaylistResolveBtn) {
        directPlaylistResolveBtn.disabled = false;
        directPlaylistResolveBtn.textContent = t("btnImportPlaylist");
      }
      if (m3uResolveTextBtn) {
        m3uResolveTextBtn.disabled = false;
        m3uResolveTextBtn.textContent = t("btnImportM3uText");
      }
      if (res.status >= 200 && res.status < 300 && res.body) {
        var trList = Array.isArray(res.body.tracks) ? res.body.tracks : [];
        lastSearchSummary = { kind: "playlist", count: trList.length, warnings: [] };
        updateSearchSummaryMsg();
        renderPlaylistImport(res.body, displayLabel);
      } else {
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg err";
        remoteMsg.textContent = extractErrorMsg(
          res.body,
          t("errPlaylistResolveFallback", { status: res.status })
        );
        clearNode(searchResults);
      }
    })
    .catch(function () {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      if (directPlaylistResolveBtn) {
        directPlaylistResolveBtn.disabled = false;
        directPlaylistResolveBtn.textContent = t("btnImportPlaylist");
      }
      if (m3uResolveTextBtn) {
        m3uResolveTextBtn.disabled = false;
        m3uResolveTextBtn.textContent = t("btnImportM3uText");
      }
      lastSearchSummary = { kind: "none", count: 0, warnings: [] };
      remoteMsg.className = "msg err";
      remoteMsg.textContent = t("errPlaylistResolveNetwork");
    });
}

function resolvePlaylistUrl(playlistUrl) {
  executePlaylistResolveRequest({ url: playlistUrl }, playlistUrl);
}

function resolveM3uText(m3uText, sourceLabel) {
  var cleanText = String(m3uText || "").trim();
  if (!cleanText) {
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errM3uEmpty");
    return;
  }
  executePlaylistResolveRequest({ m3uText: cleanText }, sourceLabel || "#EXTM3U");
}

function resolveSpotifyUrl(spotifyUrl) {
  var seq = ++lastSearchSeq;
  if (directSpotifyResolveBtn) {
    directSpotifyResolveBtn.disabled = true;
    directSpotifyResolveBtn.textContent = t("btnResolving");
  }
  liveSearchBtn.disabled = true;
  lastSearchSummary = { kind: "none", count: 0, warnings: [] };
  remoteMsg.className = "msg info";
  remoteMsg.textContent = t("msgResolvingSpotify");
  renderLoadingSkeleton();

  fetch("/api/v1/spotify/resolve", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url: spotifyUrl })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      if (directSpotifyResolveBtn) {
        directSpotifyResolveBtn.disabled = false;
        directSpotifyResolveBtn.textContent = t("btnResolveSpotify");
      }
      if (res.status >= 200 && res.status < 300 && res.body) {
        var trList = Array.isArray(res.body.tracks) ? res.body.tracks : [];
        lastSearchSummary = { kind: "spotify", count: trList.length, warnings: [] };
        updateSearchSummaryMsg();
        renderSpotifyImport(res.body, spotifyUrl);
      } else {
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg err";
        remoteMsg.textContent = extractErrorMsg(
          res.body,
          t("errSpotifyResolveFallback", { status: res.status })
        );
        clearNode(searchResults);
      }
    })
    .catch(function () {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      if (directSpotifyResolveBtn) {
        directSpotifyResolveBtn.disabled = false;
        directSpotifyResolveBtn.textContent = t("btnResolveSpotify");
      }
      lastSearchSummary = { kind: "none", count: 0, warnings: [] };
      remoteMsg.className = "msg err";
      remoteMsg.textContent = t("errSpotifyResolveNetwork");
    });
}

function updateSearchSummaryMsg() {
  if (lastSearchSummary.kind === "series") {
    remoteMsg.className = "msg";
    remoteMsg.textContent = lastSearchSummary.count
      ? (lastSearchSummary.count === 1
          ? t("msgSeriesFoundOne")
          : t("msgSeriesFoundMany", { count: lastSearchSummary.count }))
      : "";
  } else if (lastSearchSummary.kind === "spotify") {
    remoteMsg.className = "msg ok";
    remoteMsg.textContent = lastSearchSummary.count === 1
      ? t("msgSpotifyResolvedOne")
      : t("msgSpotifyResolvedMany", { count: lastSearchSummary.count });
  } else if (lastSearchSummary.kind === "playlist") {
    remoteMsg.className = "msg ok";
    remoteMsg.textContent = lastSearchSummary.count === 1
      ? t("msgPlaylistResolvedOne")
      : t("msgPlaylistResolvedMany", { count: lastSearchSummary.count });
  } else if (lastSearchSummary.kind === "results") {
    var warns = lastSearchSummary.warnings || [];
    remoteMsg.className = warns.length ? "msg info" : "msg";
    var summary = lastSearchSummary.count
      ? (lastSearchSummary.count === 1
          ? t("msgResultsFoundOne")
          : t("msgResultsFoundMany", { count: lastSearchSummary.count }))
      : "";
    if (warns.length) {
      summary = (summary ? summary + " " : "") + "(" + warns.join("; ") + ")";
    }
    remoteMsg.textContent = summary;
  }
}

function reRenderSearchState() {
  if (!lastSearchState) return;
  if (lastSearchState.mode === "series") {
    renderSeriesCards(lastSearchState.series || [], lastSearchState.query || "");
  } else if (lastSearchState.mode === "spotify" && lastSearchState.spotify) {
    renderSpotifyImport(lastSearchState.spotify, lastSearchState.query || "");
  } else if (lastSearchState.mode === "playlist" && lastSearchState.playlist) {
    renderPlaylistImport(lastSearchState.playlist, lastSearchState.query || "");
  } else {
    renderSearchResults(lastSearchState.items || [], lastSearchState.query || "");
  }
  updateSearchSummaryMsg();
}

function executeSeriesBrowse() {
  var q = (liveQuery.value || "").trim();
  updateDirectUrlBar();
  if (!searchEnabled) {
    lastSearchSummary = { kind: "none", count: 0, warnings: [] };
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errSearchDisabled");
    return;
  }

  var seq = ++lastSearchSeq;
  var pageLimit = 500;
  var allSeries = [];

  function buildSeriesEndpoint(offsetVal) {
    var params = [];
    if (q) params.push("q=" + encodeURIComponent(q));
    params.push("limit=" + pageLimit);
    if (offsetVal > 0) params.push("offset=" + offsetVal);
    return "/api/v1/series?" + params.join("&");
  }

  liveSearchBtn.disabled = true;
  lastSearchSummary = { kind: "none", count: 0, warnings: [] };
  remoteMsg.className = "msg info";
  remoteMsg.textContent = q ? t("msgLoadingSeriesQuery", { query: q }) : t("msgLoadingSeriesAll");
  renderLoadingSkeleton();

  function fetchSeriesPage(offsetVal) {
    return fetch(buildSeriesEndpoint(offsetVal))
      .then(readJsonSafe)
      .then(function (res) {
        if (seq !== lastSearchSeq) return;
        if (res.status === 403) {
          liveSearchBtn.disabled = false;
          searchEnabled = false;
          searchDisabledNotice.classList.remove("hidden");
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg err";
          remoteMsg.textContent = extractErrorMsg(res.body, t("errSeriesDisabledFallback"));
          renderSeriesCards([], q);
          return;
        }
        if (res.status >= 200 && res.status < 300) {
          var body = res.body || {};
          var chunk = Array.isArray(body.series) ? body.series : [];
          for (var i = 0; i < chunk.length; i++) {
            allSeries.push(chunk[i]);
          }
          var hasMore = Boolean(body.hasMore) && chunk.length > 0 && allSeries.length < 10000;
          if (hasMore) {
            var nextOffset = (typeof body.offset === "number" ? body.offset : offsetVal) + chunk.length;
            return fetchSeriesPage(nextOffset);
          }
          liveSearchBtn.disabled = false;
          lastSearchSummary = { kind: "series", count: allSeries.length, warnings: [] };
          updateSearchSummaryMsg();
          renderSeriesCards(allSeries, q);
        } else {
          liveSearchBtn.disabled = false;
          lastSearchSummary = { kind: "none", count: 0, warnings: [] };
          remoteMsg.className = "msg err";
          remoteMsg.textContent = extractErrorMsg(
            res.body,
            t("errSeriesLoadFallback", { status: res.status })
          );
          clearNode(searchResults);
        }
      });
  }

  fetchSeriesPage(0).catch(function () {
    if (seq !== lastSearchSeq) return;
    liveSearchBtn.disabled = false;
    lastSearchSummary = { kind: "none", count: 0, warnings: [] };
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errSeriesNetwork");
  });
}

function detectDirectMediaType(normUrl) {
  if (
    isTwitchLiveUrl(normUrl) ||
    isLiveProtocolUrl(normUrl) ||
    isMpegTsUrl(normUrl) ||
    isM3u8Url(normUrl) ||
    isDashUrl(normUrl)
  ) {
    return "live";
  }
  if (
    isSoundCloudUrl(normUrl) ||
    isSpotifyUrl(normUrl) ||
    /\.(?:mp3|ogg|wav|flac|aac|m4a|opus|wma|alac|aiff|aif|mka)(?:[?#]|$)/i.test(String(normUrl || ""))
  ) {
    return "audio";
  }
  return "auto";
}

function inspectPastedUrlHint(rawUrl) {
  var raw = String(rawUrl || "").trim();
  if (!raw || /\s/.test(raw)) return null;
  var candidate = normalizeMediaUrl(raw);
  if (!candidate) {
    if (/^(?:www\.|m\.|tv\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:\/\S*)?$/i.test(raw)) {
      candidate = "https://" + raw;
    } else {
      return null;
    }
  }
  if (/^(?:rtsps?|rtmps?|srt|udp|rtp|mmsh?):\/\//i.test(candidate)) {
    return { platformLabel: "HLS / Direct Stream", isKnownDrm: false };
  }
  var host = "";
  var pathname = "";
  try {
    var parsed = new URL(candidate);
    host = String(parsed.hostname || "").toLowerCase().replace(/\.$/, "");
    pathname = String(parsed.pathname || "").toLowerCase();
  } catch (_uErr) {
    return null;
  }
  if (!host) return null;

  function hostMatches(domain) {
    return host === domain || host.slice(-(domain.length + 1)) === ("." + domain);
  }

  var drmDomains = [
    { domain: "netflix.com", label: "Netflix" },
    { domain: "disneyplus.com", label: "Disney+" },
    { domain: "primevideo.com", label: "Prime Video" },
    { domain: "tv.blue.ch", label: "blue TV" },
    { domain: "dazn.com", label: "DAZN" },
    { domain: "wowtv.de", label: "WOW" },
    { domain: "rtlplus.com", label: "RTL+" },
    { domain: "crunchyroll.com", label: "Crunchyroll" },
    { domain: "max.com", label: "Max" },
    { domain: "hulu.com", label: "Hulu" }
  ];
  for (var i = 0; i < drmDomains.length; i++) {
    if (hostMatches(drmDomains[i].domain)) {
      return { platformLabel: drmDomains[i].label, isKnownDrm: true };
    }
  }
  if (/^(?:[a-z0-9-]+\.)*skygo\.(?:[a-z0-9-]+\.)*[a-z]{2,}$/i.test(host)) {
    return { platformLabel: "Sky Go", isKnownDrm: true };
  }
  if (/^(?:[a-z0-9-]+\.)*joyn\.(?:[a-z0-9-]+\.)*[a-z]{2,}$/i.test(host)) {
    return { platformLabel: "Joyn", isKnownDrm: true };
  }
  if (host === "tv.apple.com" || (hostMatches("apple.com") && /^\/(?:[a-z]{2}\/)?tv(?:\/|$)/i.test(pathname))) {
    return { platformLabel: "Apple TV+", isKnownDrm: true };
  }

  if (hostMatches("youtube.com") || host === "youtu.be" || host === "www.youtu.be") {
    return { platformLabel: "YouTube", isKnownDrm: false };
  }
  if (hostMatches("twitch.tv")) {
    return { platformLabel: "Twitch", isKnownDrm: false };
  }
  if (hostMatches("tiktok.com")) {
    return { platformLabel: "TikTok", isKnownDrm: false };
  }
  if (hostMatches("soundcloud.com")) {
    return { platformLabel: "SoundCloud", isKnownDrm: false };
  }
  if (hostMatches("spotify.com")) {
    return { platformLabel: "Spotify", isKnownDrm: false };
  }
  if (
    host.indexOf("peertube") >= 0
    || /^\/w\/[a-z0-9_-]+/i.test(pathname)
    || /^\/videos\/watch\/[a-z0-9_-]+/i.test(pathname)
  ) {
    return { platformLabel: "PeerTube", isKnownDrm: false };
  }
  if (
    /\.(?:m3u8|mpd|ts|m2ts|mts|mp4|m4v|webm|mkv|mov|mp3|ogg|wav|flac|aac|m4a|opus)(?:[?#]|$)/i.test(candidate)
    || isDashUrl(candidate)
  ) {
    return { platformLabel: "HLS / Direct Stream", isKnownDrm: false };
  }
  return null;
}

function renderUrlHintBar(barEl, rawVal) {
  if (!barEl) return;
  var info = inspectPastedUrlHint(rawVal);
  if (!info || !info.platformLabel) {
    barEl.textContent = "";
    barEl.className = "url-hint-bar hidden";
    if (barEl.classList) {
      barEl.classList.add("hidden");
      barEl.classList.remove("is-drm");
    }
    return;
  }
  if (info.isKnownDrm) {
    barEl.className = "url-hint-bar is-drm";
    if (barEl.classList) {
      barEl.classList.remove("hidden");
      barEl.classList.add("is-drm");
    }
    barEl.textContent = "\u26A0 " + t("pasteDrmWarning", { platform: info.platformLabel });
  } else {
    barEl.className = "url-hint-bar";
    if (barEl.classList) {
      barEl.classList.remove("hidden");
      barEl.classList.remove("is-drm");
    }
    barEl.textContent = t("pastePlatformLabel", { platform: info.platformLabel });
  }
}

function updateDirectUrlBar() {
  renderUrlHintBar(liveUrlHintBar, liveQuery ? liveQuery.value : "");
  var norm = normalizeMediaUrl(liveQuery.value);
  if (norm) {
    var twitchLive = isTwitchLiveUrl(norm);
    var soundcloud = isSoundCloudUrl(norm);
    var spotify = isSpotifyUrl(norm);
    var rtsp = isRtspUrl(norm);
    var rtmp = isRtmpUrl(norm);
    var mpegts = isMpegTsUrl(norm);
    var m3u = isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm);
    var webPreview = isWebStreamPreviewUrl(norm);
    var importablePlaylist = isImportablePlaylistUrl(norm);
    directTwitchBadge.classList.toggle("hidden", !twitchLive);
    if (directSoundcloudBadge) directSoundcloudBadge.classList.toggle("hidden", !soundcloud);
    if (directSpotifyBadge) directSpotifyBadge.classList.toggle("hidden", !spotify);
    if (directRtspBadge) directRtspBadge.classList.toggle("hidden", !rtsp);
    if (directRtmpBadge) directRtmpBadge.classList.toggle("hidden", !rtmp);
    if (directTsBadge) directTsBadge.classList.toggle("hidden", !mpegts);
    if (directM3uBadge) directM3uBadge.classList.toggle("hidden", !m3u);
    if (directWebBadge) directWebBadge.classList.toggle("hidden", !webPreview);
    if (directPlaylistBadge) directPlaylistBadge.classList.toggle("hidden", !importablePlaylist || m3u);
    if (directSpotifyResolveBtn) directSpotifyResolveBtn.classList.toggle("hidden", !spotify);
    if (directPlaylistResolveBtn) directPlaylistResolveBtn.classList.toggle("hidden", !importablePlaylist);
    directUrlPreview.textContent = norm;
    directUrlBar.classList.remove("hidden");
  } else {
    directTwitchBadge.classList.add("hidden");
    if (directSoundcloudBadge) directSoundcloudBadge.classList.add("hidden");
    if (directSpotifyBadge) directSpotifyBadge.classList.add("hidden");
    if (directRtspBadge) directRtspBadge.classList.add("hidden");
    if (directRtmpBadge) directRtmpBadge.classList.add("hidden");
    if (directTsBadge) directTsBadge.classList.add("hidden");
    if (directM3uBadge) directM3uBadge.classList.add("hidden");
    if (directWebBadge) directWebBadge.classList.add("hidden");
    if (directPlaylistBadge) directPlaylistBadge.classList.add("hidden");
    if (directSpotifyResolveBtn) directSpotifyResolveBtn.classList.add("hidden");
    if (directPlaylistResolveBtn) directPlaylistResolveBtn.classList.add("hidden");
    directUrlBar.classList.add("hidden");
  }
}

if (m3uImportToggleBtn && m3uImportPanel) {
  m3uImportToggleBtn.addEventListener("click", function () {
    var willShow = m3uImportPanel.classList.contains("hidden");
    m3uImportPanel.classList.toggle("hidden", !willShow);
    m3uImportToggleBtn.classList.toggle("active", willShow);
    m3uImportToggleBtn.setAttribute("aria-expanded", willShow ? "true" : "false");
  });
}

if (m3uFileBtn && m3uFileInput) {
  m3uFileBtn.addEventListener("click", function () {
    m3uFileInput.click();
  });
  m3uFileInput.addEventListener("change", function () {
    var file = m3uFileInput.files && m3uFileInput.files[0];
    if (!file || typeof FileReader === "undefined") return;
    var reader = new FileReader();
    reader.onload = function () {
      var content = String(reader.result || "");
      if (m3uTextInput) m3uTextInput.value = content;
      resolveM3uText(content, file.name || "#EXTM3U");
    };
    reader.onerror = function () {
      remoteMsg.className = "msg err";
      remoteMsg.textContent = t("errM3uFileRead");
    };
    reader.readAsText(file);
  });
}

if (m3uResolveTextBtn) {
  m3uResolveTextBtn.addEventListener("click", function () {
    resolveM3uText(m3uTextInput ? m3uTextInput.value : "", "#EXTM3U");
  });
}

if (m3uClearTextBtn) {
  m3uClearTextBtn.addEventListener("click", function () {
    if (m3uTextInput) m3uTextInput.value = "";
    if (m3uFileInput) m3uFileInput.value = "";
  });
}

if (directSpotifyResolveBtn) {
  directSpotifyResolveBtn.addEventListener("click", function () {
    var norm = normalizeMediaUrl(liveQuery.value);
    if (!norm || !isSpotifyUrl(norm)) return;
    resolveSpotifyUrl(norm);
  });
}

if (directPlaylistResolveBtn) {
  directPlaylistResolveBtn.addEventListener("click", function () {
    var norm = normalizeMediaUrl(liveQuery.value);
    if (!norm || !isImportablePlaylistUrl(norm)) return;
    resolvePlaylistUrl(norm);
  });
}

directPlayNowBtn.addEventListener("click", function () {
  var norm = normalizeMediaUrl(liveQuery.value);
  if (!norm) return;
  if (isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm)) {
    resolvePlaylistUrl(norm);
    return;
  }
  var mt = detectDirectMediaType(norm);
  sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directPlayNowBtn, remoteMsg, true);
});

directSendRoomBtn.addEventListener("click", function () {
  var norm = normalizeMediaUrl(liveQuery.value);
  if (!norm) return;
  if (isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm)) {
    resolvePlaylistUrl(norm);
    return;
  }
  var mt = detectDirectMediaType(norm);
  sendToRoom({ url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" }, directSendRoomBtn, remoteMsg, false);
});

liveQuery.addEventListener("paste", function (ev) {
  var clip = ev && ev.clipboardData && typeof ev.clipboardData.getData === "function"
    ? String(ev.clipboardData.getData("text/plain") || "")
    : "";
  if (!clip) return;
  if (
    /^#EXTM3U\b/im.test(clip) ||
    (/^#EXTINF:/im.test(clip) && clip.indexOf("\n") !== -1) ||
    /^\s*\[playlist\]/im.test(clip) ||
    /<asx\b/i.test(clip) ||
    (/<playlist\b/i.test(clip) && /<tracklist\b/i.test(clip))
  ) {
    if (typeof ev.preventDefault === "function") ev.preventDefault();
    if (m3uImportPanel) m3uImportPanel.classList.remove("hidden");
    if (m3uImportToggleBtn) {
      m3uImportToggleBtn.classList.add("active");
      m3uImportToggleBtn.setAttribute("aria-expanded", "true");
    }
    if (m3uTextInput) m3uTextInput.value = clip;
    resolveM3uText(clip, "#EXTM3U");
  }
});

directAddCatalogBtn.addEventListener("click", function () {
  var norm = normalizeMediaUrl(liveQuery.value);
  if (!norm) return;
  var mt = detectDirectMediaType(norm);
  addSearchEntryToCatalog({ url: norm, title: "", artist: "", mediaType: mt }, directAddCatalogBtn);
});

function executeLiveSearch(forceImmediate) {
  var q = (liveQuery.value || "").trim();
  var normDirect = normalizeMediaUrl(q);
  updateDirectUrlBar();
  var isRadioBrowse = activeFilter === "radio";
  var hasStatusFilter = activeSearchStatus && activeSearchStatus !== "all";
  if (!q && !isRadioBrowse && !hasStatusFilter) {
    lastSearchSummary = { kind: "none", count: 0, warnings: [] };
    remoteMsg.className = "msg";
    remoteMsg.textContent = "";
    renderSearchResults([], "");
    return;
  }
  if (normDirect && !forceImmediate) {
    return;
  }
  if (!searchEnabled) {
    lastSearchSummary = { kind: "none", count: 0, warnings: [] };
    remoteMsg.className = "msg err";
    remoteMsg.textContent = t("errSearchDisabled");
    return;
  }

  var seq = ++lastSearchSeq;
  var fp = filterParams(activeFilter);
  var endpoint = "/api/v1/search?q=" + encodeURIComponent(q)
    + "&source=" + encodeURIComponent(fp.source)
    + "&mediaType=" + encodeURIComponent(fp.mediaType)
    + "&status=" + encodeURIComponent(activeSearchStatus || "all");

  liveSearchBtn.disabled = true;
  lastSearchSummary = { kind: "none", count: 0, warnings: [] };
  remoteMsg.className = "msg info";
  remoteMsg.textContent = (!q && isRadioBrowse)
    ? t("msgLoadingRadioStations")
    : t("msgSearchingQuery", { query: q });
  renderLoadingSkeleton();

  fetch(endpoint)
    .then(readJsonSafe)
    .then(function (res) {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      if (res.status === 403) {
        searchEnabled = false;
        searchDisabledNotice.classList.remove("hidden");
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg err";
        remoteMsg.textContent = extractErrorMsg(res.body, t("errSearchDisabledFallback"));
        renderSearchResults([], q);
        return;
      }
      if (res.status >= 200 && res.status < 300) {
        var list = Array.isArray(res.body && res.body.items)
          ? res.body.items
          : (Array.isArray(res.body && res.body.results) ? res.body.results : []);
        var warns = Array.isArray(res.body && res.body.warnings) ? res.body.warnings.filter(Boolean) : [];
        lastSearchSummary = { kind: "results", count: list.length, warnings: warns };
        updateSearchSummaryMsg();
        renderSearchResults(list, q);
      } else {
        lastSearchSummary = { kind: "none", count: 0, warnings: [] };
        remoteMsg.className = "msg err";
        remoteMsg.textContent = extractErrorMsg(
          res.body,
          t("errSearchFallback", { status: res.status })
        );
        clearNode(searchResults);
      }
    })
    .catch(function () {
      if (seq !== lastSearchSeq) return;
      liveSearchBtn.disabled = false;
      lastSearchSummary = { kind: "none", count: 0, warnings: [] };
      remoteMsg.className = "msg err";
      remoteMsg.textContent = t("errSearchNetwork");
    });
}

liveSearchForm.addEventListener("submit", function (ev) {
  ev.preventDefault();
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = null;
  }
  var normDirect = normalizeMediaUrl((liveQuery.value || "").trim());
  if (normDirect && isSpotifyUrl(normDirect)) {
    updateDirectUrlBar();
    resolveSpotifyUrl(normDirect);
  } else if (normDirect && isImportablePlaylistUrl(normDirect)) {
    updateDirectUrlBar();
    resolvePlaylistUrl(normDirect);
  } else if (activeFilter === "series" && !normDirect) {
    executeSeriesBrowse();
  } else {
    executeLiveSearch(true);
  }
});

liveQuery.addEventListener("input", function () {
  updateDirectUrlBar();
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
  var val = (liveQuery.value || "").trim();
  if (activeFilter === "series") {
    if (normalizeMediaUrl(val)) return;
    if (!val) {
      executeSeriesBrowse();
      return;
    }
    searchDebounceTimer = setTimeout(function () {
      executeSeriesBrowse();
    }, 350);
    return;
  }
  if (activeFilter === "radio") {
    if (normalizeMediaUrl(val)) return;
    if (!val) {
      executeLiveSearch(true);
      return;
    }
    searchDebounceTimer = setTimeout(function () {
      executeLiveSearch(false);
    }, 400);
    return;
  }
  if (!val) {
    executeLiveSearch(false);
    return;
  }
  if (normalizeMediaUrl(val) || val.length < 2) return;
  searchDebounceTimer = setTimeout(function () {
    executeLiveSearch(false);
  }, 450);
});

filterChips.addEventListener("click", function (ev) {
  var btn = ev.target;
  if (!btn || !btn.getAttribute) return;
  var f = btn.getAttribute("data-filter");
  if (!f) return;
  activeFilter = f;
  var allBtns = filterChips.querySelectorAll("button[data-filter]");
  for (var i = 0; i < allBtns.length; i++) {
    var isAct = allBtns[i].getAttribute("data-filter") === activeFilter;
    allBtns[i].classList.toggle("active", isAct);
    allBtns[i].setAttribute("aria-pressed", isAct ? "true" : "false");
  }
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = null;
  }
  if (activeFilter === "series") {
    executeSeriesBrowse();
  } else if (activeFilter === "radio" || activeSearchStatus !== "all") {
    executeLiveSearch(true);
  } else if ((liveQuery.value || "").trim().length >= 2) {
    executeLiveSearch(true);
  } else {
    lastSearchSummary = { kind: "none", count: 0, warnings: [] };
    remoteMsg.className = "msg";
    remoteMsg.textContent = "";
    renderSearchResults([], "");
  }
});

bindStatusChipGroup(searchValidationChips, "data-search-status", function (stVal) {
  activeSearchStatus = stVal;
  if (activeFilter === "series") {
    executeSeriesBrowse();
  } else {
    executeLiveSearch(true);
  }
});

// ---- Tab 2: Community Catalog Logic (XSS-safe DOM creation via textContent only) ----
var CATALOG_PAGE_SIZE = 50;
var visibleCatalogLimit = CATALOG_PAGE_SIZE;
var catalogSort = "recent";
var lastCommunityMeta = null;
var allItems = [];
var itemsContainer = document.getElementById("itemsContainer");
var catalogSafetyInfo = document.getElementById("catalogSafetyInfo");
var catalogSortSelect = document.getElementById("catalogSortSelect");
var searchBox = document.getElementById("searchBox");
var subForm = document.getElementById("submitForm");
var subUrl = document.getElementById("subUrl");
var subTitle = document.getElementById("subTitle");
var subArtist = document.getElementById("subArtist");
var subMedia = document.getElementById("subMedia");
var subBy = document.getElementById("subBy");
var subPasscode = document.getElementById("subPasscode");
var passcodeWrap = document.getElementById("passcodeWrap");
var disabledNotice = document.getElementById("disabledNotice");
var submitBtn = document.getElementById("submitBtn");
var subMsg = document.getElementById("subMsg");
var plTitleSpan = document.getElementById("plTitleSpan");
var countSpan = document.getElementById("countSpan");
var maxSpan = document.getElementById("maxSpan");

function renderCatalogSafetyInfo() {
  if (!catalogSafetyInfo) return;
  if (!lastCommunityMeta || !lastCommunityMeta.burst || !lastCommunityMeta.perHour) {
    catalogSafetyInfo.classList.add("hidden");
    catalogSafetyInfo.textContent = "";
    return;
  }
  catalogSafetyInfo.textContent = t("catalogSafetyMeta", {
    burst: lastCommunityMeta.burst,
    perHour: lastCommunityMeta.perHour,
    globalPerHour: lastCommunityMeta.globalPerHour,
    inWorldSlots: lastCommunityMeta.inWorldSlots
  });
  catalogSafetyInfo.classList.remove("hidden");
}

function renderItems() {
  var q = (searchBox.value || "").trim().toLowerCase();
  clearNode(itemsContainer);
  activeCatalogFavBtns = [];
  var filtered = allItems.filter(function (it) {
    if (!q) return true;
    return ((it.title || "") + " " + (it.artist || "") + " " + (it.submittedBy || "")).toLowerCase().indexOf(q) >= 0;
  });
  if (!filtered.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = allItems.length ? t("catalogEmptyFiltered") : t("catalogEmptyAll");
    itemsContainer.appendChild(empty);
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  var visible = filtered.slice(0, visibleCatalogLimit);
  visible.forEach(function (it) {
    var row = document.createElement("div");
    row.className = "item";

    var main = document.createElement("div");
    main.className = "item-main";

    var titleRow = document.createElement("div");
    titleRow.className = "item-title";

    if (typeof it.slot === "number" && it.slot >= 0) {
      var slotPill = document.createElement("span");
      slotPill.className = "pill slot";
      slotPill.textContent = t("slotPill", { slot: it.slot });
      titleRow.appendChild(slotPill);
    }

    var typePill = document.createElement("span");
    var mt = it.mediaType || "video";
    typePill.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
    typePill.textContent = mt.toUpperCase();
    titleRow.appendChild(typePill);

    if (typeof it.playCount === "number" && it.playCount > 0) {
      var pcPill = document.createElement("span");
      pcPill.className = "pill play-count";
      pcPill.textContent = "\u25b6 " + String(it.playCount);
      pcPill.title = t("playCountTitle", { count: it.playCount });
      titleRow.appendChild(pcPill);
    }

    var titleTxt = document.createTextNode(it.title || it.url);
    titleRow.appendChild(titleTxt);
    main.appendChild(titleRow);

    var meta = document.createElement("div");
    meta.className = "item-meta";
    var parts = [];
    if (it.artist) parts.push(it.artist);
    if (it.submittedBy) parts.push(t("submittedBy", { name: it.submittedBy }));
    if (it.submittedAt) parts.push(it.submittedAt.replace("T", " ").replace("Z", " UTC"));
    meta.textContent = parts.join(" \u00b7 ");
    main.appendChild(meta);

    row.appendChild(main);

    var btnGroup = document.createElement("div");
    btnGroup.className = "item-actions";

    var catalogEntryObj = {
      url: it.url || "",
      title: it.title || "",
      artist: it.artist || "",
      mediaType: it.mediaType || "video",
      duration: 0,
      thumbnailUrl: ""
    };

    btnGroup.appendChild(createPreviewMediaButton(catalogEntryObj));

    var playNowCatBtn = document.createElement("button");
    playNowCatBtn.type = "button";
    playNowCatBtn.className = "play-now sm";
    playNowCatBtn.setAttribute("data-role", "catalog-play-now");
    playNowCatBtn.textContent = t("btnPlayNowRoomShort", { room: rLabel });
    playNowCatBtn.disabled = isRoomControlBlocked();
    playNowCatBtn.addEventListener("click", function () {
      sendToRoom(catalogEntryObj, playNowCatBtn, subMsg, true);
    });
    btnGroup.appendChild(playNowCatBtn);

    var roomBtn = document.createElement("button");
    roomBtn.type = "button";
    roomBtn.className = "primary sm";
    roomBtn.textContent = t("btnQueue");
    roomBtn.disabled = isRoomControlBlocked();
    roomBtn.addEventListener("click", function () {
      sendToRoom(catalogEntryObj, roomBtn, subMsg, false);
    });
    btnGroup.appendChild(roomBtn);

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sec sm";
    btn.textContent = t("btnCopyUrl");
    btn.addEventListener("click", function () {
      var targetUrl = (typeof it.slot === "number" && it.slot >= 0)
        ? (window.location.origin + "/api/v1/m/pc/" + it.slot)
        : (it.url || "");
      copyText(targetUrl, subMsg, t("msgSlotLinkCopied", { url: targetUrl }));
    });
    btnGroup.appendChild(btn);

    btnGroup.appendChild(createFavoriteToggleButton(catalogEntryObj, "catalog"));

    row.appendChild(btnGroup);
    itemsContainer.appendChild(row);
  });
  if (filtered.length > visible.length) {
    var remaining = filtered.length - visible.length;
    var moreWrap = document.createElement("div");
    moreWrap.className = "load-more-wrap";
    var moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.className = "sec";
    moreBtn.setAttribute("data-role", "catalog-load-more");
    moreBtn.textContent = t("btnLoadMoreCatalog", { remaining: remaining });
    moreBtn.addEventListener("click", function () {
      visibleCatalogLimit += CATALOG_PAGE_SIZE;
      renderItems();
    });
    moreWrap.appendChild(moreBtn);
    itemsContainer.appendChild(moreWrap);
  }
}

function loadCommunity() {
  fetch("/api/v1/community?sort=" + encodeURIComponent(catalogSort))
    .then(function (r) { return r.json(); })
    .then(function (data) {
      plTitleSpan.textContent = data.playlistTitle || "Community (Global)";
      var totalVal = typeof data.totalCount === "number" ? data.totalCount : (data.count || 0);
      var maxVal = typeof data.maxEntries === "number" ? data.maxEntries : 0;
      var isUnlimited = Boolean(data.unlimited) || maxVal <= 0;
      countSpan.textContent = String(totalVal);
      maxSpan.textContent = isUnlimited ? "\u221e" : String(maxVal);
      if (typeof data.burstLimitPerMinute === "number" && typeof data.rateLimitPerHour === "number") {
        lastCommunityMeta = {
          burst: data.burstLimitPerMinute,
          perHour: data.rateLimitPerHour,
          globalPerHour: typeof data.globalRateLimitPerHour === "number" ? data.globalRateLimitPerHour : 120,
          inWorldSlots: typeof data.inWorldSlotLimit === "number" ? data.inWorldSlotLimit : 100
        };
      } else {
        lastCommunityMeta = null;
      }
      renderCatalogSafetyInfo();
      allItems = Array.isArray(data.items) ? data.items : [];
      visibleCatalogLimit = CATALOG_PAGE_SIZE;
      communityPasscodeRequired = Boolean(data.passcodeRequired);
      passcodeWrap.classList.toggle("hidden", !communityPasscodeRequired);
      subPasscode.required = communityPasscodeRequired;
      var enabled = Boolean(data.enabled);
      disabledNotice.classList.toggle("hidden", enabled);
      submitBtn.disabled = !enabled;
      renderItems();
    })
    .catch(function () {
      subMsg.className = "msg err";
      subMsg.textContent = t("errCatalogLoad");
    });
}

var catalogSearchDebounceTimer = null;
searchBox.addEventListener("input", function () {
  visibleCatalogLimit = CATALOG_PAGE_SIZE;
  if (catalogSearchDebounceTimer) clearTimeout(catalogSearchDebounceTimer);
  catalogSearchDebounceTimer = setTimeout(function () {
    catalogSearchDebounceTimer = null;
    renderItems();
  }, 120);
});
if (catalogSortSelect) {
  catalogSortSelect.addEventListener("change", function () {
    catalogSort = catalogSortSelect.value === "popular" ? "popular" : "recent";
    loadCommunity();
  });
}
document.getElementById("refreshBtn").addEventListener("click", loadCommunity);

subForm.addEventListener("submit", function (ev) {
  ev.preventDefault();
  var normUrl = normalizeMediaUrl(subUrl.value);
  if (!normUrl) {
    subMsg.className = "msg err";
    subMsg.textContent = t("errInvalidMediaUrl");
    return;
  }
  subUrl.value = normUrl;
  subMsg.className = "msg";
  subMsg.textContent = t("msgCheckingSavingUrl");
  submitBtn.disabled = true;

  var chosenMedia = subMedia.value || "auto";
  if (chosenMedia === "auto") {
    chosenMedia = detectDirectMediaType(normUrl);
  }
  var payload = {
    url: normUrl,
    title: (subTitle.value || "").trim(),
    artist: (subArtist.value || "").trim(),
    mediaType: chosenMedia,
    submittedBy: (subBy.value || "").trim(),
    passcode: subPasscode.value || ""
  };

  fetch("/api/v1/community/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      submitBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        subMsg.className = "msg ok";
        var slotTxt = typeof res.body.slot === "number" && res.body.slot >= 0
          ? t("slotSuffix", { slot: res.body.slot })
          : "";
        subMsg.textContent = res.body.alreadyExisted
          ? t("msgCatalogAlreadyExisted", { slot: slotTxt })
          : t("msgCatalogSaved", { slot: slotTxt });
        subUrl.value = "";
        subTitle.value = "";
        subArtist.value = "";
        loadCommunity();
        loadHealth();
      } else {
        subMsg.className = "msg err";
        subMsg.textContent = extractErrorMsg(res.body, t("errSaveFallback"));
      }
    })
    .catch(function () {
      submitBtn.disabled = false;
      subMsg.className = "msg err";
      subMsg.textContent = t("errSubmitNetwork");
    });
});

// ---- Tab 2: Dedicated 24/7 Web Radio Browser ----
function renderRadioInWorldBadge() {
  if (!radioInWorldBadge) return;
  if (globalPublishRadioCatalog) {
    radioInWorldBadge.className = "pill radio";
    radioInWorldBadge.textContent = t("radioInWorldPublished", { count: globalRadioCatalogCount });
  } else {
    radioInWorldBadge.className = "pill branding-none";
    radioInWorldBadge.textContent = t("radioInWorldOff");
  }
}

function renderRadioSummaryMsg() {
  if (!radioMsg) return;
  if (radioLastSummaryKind === "loaded") {
    var cnt = radioStationsData.length;
    var base = cnt === 1 ? t("msgRadioFoundOne") : t("msgRadioFoundMany", { count: cnt });
    if (!radioLastLiveAvailable) {
      radioMsg.className = "msg info";
      radioMsg.textContent = base + " " + t("msgRadioCuratedFallback");
    } else {
      radioMsg.className = "msg";
      radioMsg.textContent = cnt > 0 ? base : "";
    }
  }
}

function buildRadioStationCard(st, rLabel) {
  var stUrl = String((st && st.url) || "").trim();
  var stName = String((st && (st.name || st.title)) || stUrl || t("defaultUnknownTitle")).trim();
  var stCountry = String((st && st.country) || "").trim();
  var stGenre = String((st && (st.genre || st.tags)) || "").trim();
  var stBitrate = Number((st && st.bitrate) || 0) || 0;
  var stCodec = String((st && st.codec) || "").trim();
  var stFavicon = String((st && (st.favicon || st.thumbnailUrl)) || "").trim();
  var stSubtitle = String((st && st.subtitle) || "").trim();
  if (!stSubtitle) {
    var subParts = [];
    if (stGenre) subParts.push(stGenre);
    if (stCountry) subParts.push(stCountry);
    if (stBitrate > 0) subParts.push(String(stBitrate) + " kbps");
    if (stCodec) subParts.push(stCodec.toUpperCase());
    stSubtitle = subParts.join(" \u00b7 ");
  }

  var card = document.createElement("article");
  card.className = "result-card";

  var thumbBox = document.createElement("div");
  thumbBox.className = "result-thumb thumb-radio";
  if (isSafeImageUrl(stFavicon)) {
    var img = document.createElement("img");
    img.src = stFavicon;
    img.alt = "";
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("error", function () {
      clearNode(thumbBox);
      thumbBox.textContent = "RADIO";
    });
    thumbBox.appendChild(img);
  } else {
    thumbBox.textContent = "RADIO";
  }
  card.appendChild(thumbBox);

  var body = document.createElement("div");
  body.className = "result-body";

  var titleEl = document.createElement("div");
  titleEl.className = "result-title";
  titleEl.textContent = stName;
  body.appendChild(titleEl);

  if (stSubtitle) {
    var subEl = document.createElement("div");
    subEl.className = "result-sub";
    subEl.textContent = stSubtitle;
    body.appendChild(subEl);
  }

  var badges = document.createElement("div");
  badges.className = "result-badges";

  var radPill = document.createElement("span");
  radPill.className = "pill radio";
  radPill.textContent = "RADIO";
  badges.appendChild(radPill);

  var audPill = document.createElement("span");
  audPill.className = "pill audio";
  audPill.textContent = "AUDIO";
  badges.appendChild(audPill);

  if (stBitrate > 0 || stCodec) {
    var brPill = document.createElement("span");
    brPill.className = "pill duration";
    brPill.textContent = stBitrate > 0 ? (String(stBitrate) + " kbps") : stCodec.toUpperCase();
    badges.appendChild(brPill);
  }
  if (stCountry) {
    var cPill = document.createElement("span");
    cPill.className = "pill";
    cPill.textContent = stCountry;
    badges.appendChild(cPill);
  }

  var stTestPill = buildSourceTestPillElement(st);
  if (stTestPill) {
    badges.appendChild(stTestPill);
  }

  body.appendChild(badges);
  card.appendChild(body);

  var actions = document.createElement("div");
  actions.className = "result-actions";

  var radioEntry = {
    url: stUrl,
    title: stName,
    artist: stSubtitle,
    mediaType: "audio",
    duration: 0,
    thumbnailUrl: stFavicon,
    sourceId: "",
    jellyfinItemId: ""
  };

  var playBtn = document.createElement("button");
  playBtn.type = "button";
  playBtn.className = "play-now sm";
  playBtn.setAttribute("data-role", "radio-play-now");
  playBtn.textContent = "\u25b6 " + t("btnPlayNow");
  playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
  playBtn.disabled = !stUrl || isRoomControlBlocked();
  playBtn.addEventListener("click", function () {
    sendToRoom(radioEntry, playBtn, radioMsg, true);
  });
  actions.appendChild(playBtn);

  var queueBtn = document.createElement("button");
  queueBtn.type = "button";
  queueBtn.className = "primary sm";
  queueBtn.setAttribute("data-role", "radio-queue");
  queueBtn.textContent = t("btnQueue");
  queueBtn.title = t("titleQueueInRoom", { room: rLabel });
  queueBtn.disabled = !stUrl || isRoomControlBlocked();
  queueBtn.addEventListener("click", function () {
    sendToRoom(radioEntry, queueBtn, radioMsg, false);
  });
  actions.appendChild(queueBtn);

  var radioSubRow = document.createElement("div");
  radioSubRow.className = "result-actions-subrow";
  radioSubRow.appendChild(createPreviewMediaButton(radioEntry));

  var autoDjBtn = document.createElement("button");
  autoDjBtn.type = "button";
  autoDjBtn.className = "sec sm radio-autodj-btn";
  autoDjBtn.setAttribute("data-role", "radio-set-autodj");
  autoDjBtn.textContent = t("btnSetAutoDj");
  autoDjBtn.title = t("titleSetAutoDjInRoom", { room: rLabel });
  autoDjBtn.disabled = !stUrl || isRoomControlBlocked();
  autoDjBtn.addEventListener("click", function () {
    applyAutoDjMetaUpdate({
      mode: "custom",
      url: stUrl,
      title: stName,
      startNow: true,
      feedbackEl: radioMsg,
      triggerBtn: autoDjBtn
    });
  });
  radioSubRow.appendChild(autoDjBtn);
  actions.appendChild(radioSubRow);

  card.appendChild(actions);
  return card;
}

function renderRadioStations() {
  if (!radioResults) return;
  clearNode(radioResults);
  if (!radioStationsData.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = t("radioEmpty");
    radioResults.appendChild(empty);
    if (radioPager) radioPager.classList.add("hidden");
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  for (var i = 0; i < radioStationsData.length; i++) {
    radioResults.appendChild(buildRadioStationCard(radioStationsData[i], rLabel));
  }
  if (radioPager) {
    if (radioLastPageTotal <= 1) {
      radioPager.classList.add("hidden");
    } else {
      radioPager.classList.remove("hidden");
      if (radioPageInfo) {
        radioPageInfo.textContent = t("listsPageOf", { page: radioLastPageIndex, total: radioLastPageTotal });
      }
      if (radioPrevBtn) radioPrevBtn.disabled = radioLastPageIndex <= 1;
      if (radioNextBtn) radioNextBtn.disabled = radioLastPageIndex >= radioLastPageTotal;
    }
  }
}

function renderRadioLoadingSkeleton() {
  if (!radioResults) return;
  clearNode(radioResults);
  for (var k = 0; k < 3; k++) {
    var sk = document.createElement("div");
    sk.className = "skeleton-card";
    sk.setAttribute("aria-hidden", "true");
    var skThumb = document.createElement("div");
    skThumb.className = "skel-box skel-thumb";
    var skLines = document.createElement("div");
    skLines.className = "skel-lines";
    var skL1 = document.createElement("div");
    skL1.className = "skel-box skel-line";
    var skL2 = document.createElement("div");
    skL2.className = "skel-box skel-line short";
    skLines.appendChild(skL1);
    skLines.appendChild(skL2);
    sk.appendChild(skThumb);
    sk.appendChild(skLines);
    radioResults.appendChild(sk);
  }
}

function loadRadioStations(genre, query, presetsOnly) {
  var g = String(genre || "top").trim().toLowerCase() || "top";
  var q = String(query || "").trim();
  var reqStatus = presetsOnly ? "all" : (activeRadioStatus || "all");
  var reqPage = presetsOnly ? 0 : Math.max(0, radioCurrentPage);
  var endpoint = "/api/v1/radio/stations?genre=" + encodeURIComponent(g)
    + "&q=" + encodeURIComponent(q)
    + "&status=" + encodeURIComponent(reqStatus)
    + "&page=" + String(reqPage)
    + "&limit=24";

  var seq = presetsOnly ? 0 : ++radioSearchSeq;
  if (!presetsOnly) {
    radioLastSummaryKind = "none";
    if (radioSearchBtn) radioSearchBtn.disabled = true;
    if (radioMsg) {
      radioMsg.className = "msg info";
      radioMsg.textContent = t("msgLoadingRadioStations");
    }
    renderRadioLoadingSkeleton();
  }

  fetch(endpoint)
    .then(readJsonSafe)
    .then(function (res) {
      if (!presetsOnly && seq !== radioSearchSeq) return;
      if (!presetsOnly && radioSearchBtn) radioSearchBtn.disabled = false;
      if (res.status >= 200 && res.status < 300 && res.body && typeof res.body === "object") {
        if (Array.isArray(res.body.curated) && res.body.curated.length && ((g === "top" && !q) || !radioCuratedPresets.length)) {
          radioCuratedPresets = res.body.curated;
          populateAutoDjPresets();
        }
        if (typeof res.body.publishInWorldCatalog === "boolean") {
          globalPublishRadioCatalog = res.body.publishInWorldCatalog;
          if (!globalRadioCatalogCount && Array.isArray(res.body.curated)) {
            globalRadioCatalogCount = res.body.curated.length;
          }
          renderRadioInWorldBadge();
renderListsSummaryBadge();
        }
        if (res.body.validationSummary && typeof res.body.validationSummary === "object") {
          radioValidationSummary = res.body.validationSummary;
          renderValidationSummaryBadge(radioValidationBadge, radioValidationSummary);
        }
        if (!presetsOnly) {
          radioTabLoaded = true;
          radioStationsData = Array.isArray(res.body.stations)
            ? res.body.stations
            : (Array.isArray(res.body.curated) ? res.body.curated : []);
          var rTotPages = typeof res.body.totalPages === "number" ? Math.max(0, res.body.totalPages) : 0;
          var rCurPage = typeof res.body.page === "number" ? Math.max(0, res.body.page) : 0;
          radioCurrentPage = rCurPage;
          radioLastPageIndex = rTotPages > 0 ? (rCurPage + 1) : 1;
          radioLastPageTotal = Math.max(1, rTotPages);
          radioLastLiveAvailable = res.body.liveAvailable !== false;
          radioLastSummaryKind = "loaded";
          renderRadioSummaryMsg();
          renderRadioStations();
        }
      } else if (!presetsOnly) {
        radioLastSummaryKind = "none";
        if (radioMsg) {
          radioMsg.className = "msg err";
          radioMsg.textContent = extractErrorMsg(res.body, t("errRadioLoadFallback", { status: res.status }));
        }
        if (radioResults) clearNode(radioResults);
      }
    })
    .catch(function () {
      if (!presetsOnly && seq !== radioSearchSeq) return;
      if (!presetsOnly && radioSearchBtn) radioSearchBtn.disabled = false;
      if (!presetsOnly) {
        radioLastSummaryKind = "none";
        if (radioMsg) {
          radioMsg.className = "msg err";
          radioMsg.textContent = t("errRadioNetwork");
        }
      }
    });
}

if (radioGenreChips) {
  radioGenreChips.addEventListener("click", function (ev) {
    var btn = ev.target;
    if (!btn || !btn.getAttribute) return;
    var g = btn.getAttribute("data-radio-genre");
    if (!g) return;
    activeRadioGenre = g;
    var chips = radioGenreChips.querySelectorAll("button[data-radio-genre]");
    for (var i = 0; i < chips.length; i++) {
      var isAct = chips[i].getAttribute("data-radio-genre") === activeRadioGenre;
      chips[i].classList.toggle("active", isAct);
      chips[i].setAttribute("aria-pressed", isAct ? "true" : "false");
    }
    if (radioSearchDebounceTimer) {
      clearTimeout(radioSearchDebounceTimer);
      radioSearchDebounceTimer = null;
    }
    radioCurrentPage = 0;
    loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
  });
}
bindStatusChipGroup(radioValidationChips, "data-radio-status", function (stVal) {
  activeRadioStatus = stVal;
  radioCurrentPage = 0;
  loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
});
if (radioPrevBtn) {
  radioPrevBtn.addEventListener("click", function () {
    if (radioCurrentPage > 0) {
      radioCurrentPage -= 1;
      loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
    }
  });
}
if (radioNextBtn) {
  radioNextBtn.addEventListener("click", function () {
    if (radioCurrentPage + 1 < radioLastPageTotal) {
      radioCurrentPage += 1;
      loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
    }
  });
}
if (radioSearchForm) {
  radioSearchForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (radioSearchDebounceTimer) {
      clearTimeout(radioSearchDebounceTimer);
      radioSearchDebounceTimer = null;
    }
    radioCurrentPage = 0;
    loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
  });
}
if (radioSearchInput) {
  radioSearchInput.addEventListener("input", function () {
    if (radioSearchDebounceTimer) clearTimeout(radioSearchDebounceTimer);
    var qVal = (radioSearchInput.value || "").trim();
    radioSearchDebounceTimer = setTimeout(function () {
      radioCurrentPage = 0;
      loadRadioStations(activeRadioGenre, qVal, false);
    }, 400);
  });
}

function bindStatusChipGroup(containerEl, attrName, onSelect) {
  if (!containerEl) return;
  containerEl.addEventListener("click", function (ev) {
    var btn = ev.target;
    if (!btn || !btn.getAttribute) return;
    var val = btn.getAttribute(attrName);
    if (!val) return;
    var btns = containerEl.querySelectorAll("button[" + attrName + "]");
    for (var i = 0; i < btns.length; i++) {
      var isAct = btns[i].getAttribute(attrName) === val;
      btns[i].classList.toggle("active", isAct);
      btns[i].setAttribute("aria-pressed", isAct ? "true" : "false");
    }
    onSelect(val);
  });
}

function renderValidationSummaryBadge(badgeEl, vs) {
  if (!badgeEl) return;
  if (vs && typeof vs.total === "number" && vs.total > 0) {
    badgeEl.classList.remove("hidden", "source-test-passed", "source-test-failed", "source-test-waiting");
    if (vs.waiting === 0 && vs.failed === 0) {
      badgeEl.classList.add("source-test-passed");
    } else if (vs.failed > 0 && vs.passed === 0 && vs.waiting === 0) {
      badgeEl.classList.add("source-test-failed");
    } else {
      badgeEl.classList.add("source-test-waiting");
    }
    badgeEl.textContent = t("listsValidationSummary", {
      passed: Number(vs.passed || 0),
      failed: Number(vs.failed || 0),
      waiting: Number(vs.waiting || 0)
    });
  } else {
    badgeEl.classList.add("hidden");
  }
}

function getCatalogTotalCount() {
  if (!listsIndexData) return 0;
  if (typeof listsIndexData.totalCatalogItems === "number") return listsIndexData.totalCatalogItems;
  if (typeof listsIndexData.totalItems === "number") return listsIndexData.totalItems;
  return 0;
}

function renderListsSummaryBadge() {
  var total = getCatalogTotalCount();
  if (listsCountBadge) {
    listsCountBadge.textContent = t("listsCountBadge", { count: total });
  }
  renderValidationSummaryBadge(listsValidationBadge, listsIndexData && listsIndexData.validationSummary);
}

function renderListsSummaryMsg() {
  if (!listsMsg) return;
  if (listsLastSummaryKind === "page") {
    var total = listsLastMatchedTotal || getCatalogTotalCount();
    listsMsg.className = "msg ok";
    listsMsg.textContent = t("listsSummaryPage", { count: listsLastSummaryCount, total: total });
  } else if (listsLastSummaryKind === "search") {
    listsMsg.className = "msg ok";
    listsMsg.textContent = t("listsSummarySearch", { count: listsLastSummaryCount });
  }
}

function getSelectedListMeta() {
  if (!listsIndexData || !Array.isArray(listsIndexData.lists) || activeListId === "all") return null;
  for (var i = 0; i < listsIndexData.lists.length; i++) {
    if (listsIndexData.lists[i] && listsIndexData.lists[i].id === activeListId) {
      return listsIndexData.lists[i];
    }
  }
  return null;
}

function hasKaramoeCatalog() {
  if (!listsIndexData || !Array.isArray(listsIndexData.lists)) return false;
  for (var i = 0; i < listsIndexData.lists.length; i++) {
    var row = listsIndexData.lists[i];
    if (row && row.id && String(row.id).indexOf("karamoe") === 0) return true;
  }
  return false;
}

function renderListsChips() {
  if (!listsSourceChips) return;
  clearNode(listsSourceChips);
  var lists = (listsIndexData && Array.isArray(listsIndexData.lists)) ? listsIndexData.lists : [];
  var total = getCatalogTotalCount();

  var allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = "chip" + (activeListId === "all" ? " active" : "");
  allBtn.setAttribute("data-server-list-id", "all");
  allBtn.setAttribute("aria-pressed", activeListId === "all" ? "true" : "false");
  allBtn.textContent = t("listsAllChip", { count: total });
  listsSourceChips.appendChild(allBtn);

  for (var i = 0; i < lists.length; i++) {
    var lst = lists[i];
    if (!lst || !lst.id) continue;
    var btn = document.createElement("button");
    btn.type = "button";
    var isAct = activeListId === lst.id;
    btn.className = "chip" + (isAct ? " active" : "");
    btn.setAttribute("data-server-list-id", lst.id);
    btn.setAttribute("aria-pressed", isAct ? "true" : "false");
    btn.textContent = String(lst.title || lst.id) + " (" + String(lst.itemCount || 0) + ")";
    listsSourceChips.appendChild(btn);
  }
}

function renderListsResultsGrid(items, isSearchMode) {
  if (!listsResults) return;
  clearNode(listsResults);
  if (!items.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    var total = getCatalogTotalCount();
    empty.textContent = (total <= 0 && !isSearchMode) ? t("listsEmptyNoCatalogs") : t("listsEmptyFilter");
    listsResults.appendChild(empty);
    if (listsPager) listsPager.classList.add("hidden");
    return;
  }
  var metaMap = {};
  var lists = (listsIndexData && Array.isArray(listsIndexData.lists)) ? listsIndexData.lists : [];
  for (var i = 0; i < lists.length; i++) {
    if (lists[i] && lists[i].id) metaMap[lists[i].id] = lists[i];
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  for (var j = 0; j < items.length; j++) {
    var it = items[j];
    if (!it) continue;
    var lstMeta = metaMap[it.listId || it.sourceId] || null;
    var isKm = (it.listId && String(it.listId).indexOf("karamoe") === 0)
      || (it.sourceId && String(it.sourceId).indexOf("karamoe") === 0)
      || String(it.subtitle || "").toLowerCase().indexOf("karaoke") >= 0
      || Boolean(it.isKaraoke);
    var mapped = it.url
      ? it
      : {
        url: it.sourceUrl || "",
        title: it.title || it.sourceUrl || t("defaultUnknownTitle"),
        subtitle: it.subtitle || "",
        mediaType: it.mediaType || "video",
        itemType: it.mediaType || "video",
        duration: Number(it.duration || 0) || 0,
        source: isKm ? "karaoke" : (lstMeta ? lstMeta.kind : "catalog"),
        sourceId: it.listId || "",
        sourceName: lstMeta ? lstMeta.title : (it.listId || "Catalog"),
        thumbnailUrl: it.thumbnailUrl || ((it.hasThumbnail && typeof it.slot === "number" && it.slot >= 0) ? ("/api/v1/server-lists/thumb/" + String(it.slot) + ".jpg") : ""),
        isKaraoke: isKm,
        validationStatus: it.validationStatus || "waiting",
        validationCheckedAt: Number(it.validationCheckedAt || 0) || 0,
        validationHasVideo: it.validationHasVideo,
        validationHasAudio: it.validationHasAudio,
        validationVideoCodec: it.validationVideoCodec || "",
        validationAudioCodec: it.validationAudioCodec || "",
        validationReason: it.validationReason || ""
      };
    listsResults.appendChild(buildFlatResultCardElement(mapped, rLabel, listsMsg));
  }
  if (listsPager) {
    if (listsLastPageTotal <= 1) {
      listsPager.classList.add("hidden");
    } else {
      listsPager.classList.remove("hidden");
      if (listsPageInfo) {
        listsPageInfo.textContent = t("listsPageOf", { page: listsLastPageIndex, total: listsLastPageTotal });
      }
      if (listsPrevBtn) listsPrevBtn.disabled = listsLastPageIndex <= 1;
      if (listsNextBtn) listsNextBtn.disabled = listsLastPageIndex >= listsLastPageTotal;
    }
  }
}

function applyCatalogPayload(body, q, seq) {
  if (seq !== listsSearchSeq) return;
  listsTabLoaded = true;
  listsIndexData = body;
  if (activeListId !== "all" && !getSelectedListMeta()) {
    activeListId = "all";
  }
  renderListsSummaryBadge();
  renderListsChips();

  var pageItems = Array.isArray(body && body.items) ? body.items : [];
  var totalPages = typeof body.totalPages === "number" ? Math.max(0, body.totalPages) : 0;
  var curPage = typeof body.page === "number" ? Math.max(0, body.page) : 0;
  var matchedTotal = typeof body.totalItems === "number" ? Math.max(0, body.totalItems) : pageItems.length;
  listsCurrentPage = curPage;
  listsLastPageIndex = totalPages > 0 ? (curPage + 1) : 1;
  listsLastPageTotal = Math.max(1, totalPages);
  listsLastMatchedTotal = matchedTotal;

  var finishRender = function (finalItems, isSearchMode) {
    if (seq !== listsSearchSeq) return;
    listsLastItems = finalItems;
    listsLastSummaryKind = isSearchMode ? "search" : (finalItems.length > 0 ? "page" : "none");
    listsLastSummaryCount = isSearchMode ? Math.max(matchedTotal, finalItems.length) : finalItems.length;
    if (!finalItems.length && listsMsg) {
      listsMsg.className = "msg";
      listsMsg.textContent = "";
    } else {
      renderListsSummaryMsg();
    }
    renderListsResultsGrid(finalItems, isSearchMode);
  };

  // When searching inside Karaoke Mugen (or All when Karaoke Mugen is configured) and local
  // cache has fewer than 12 hits, supplement from live kara.moe API (all 24k+ songs).
  if (
    q.length > 0
    && activeListValidation === "all"
    && pageItems.length < 12
    && curPage === 0
    && hasKaramoeCatalog()
    && (activeListId === "all" || activeListId.indexOf("karamoe") === 0)
  ) {
    fetch("/api/v1/search?q=" + encodeURIComponent(q) + "&source=karamoe&limit=36")
      .then(readJsonSafe)
      .then(function (liveRes) {
        if (seq !== listsSearchSeq) return;
        var merged = pageItems.slice();
        var seen = {};
        for (var s = 0; s < merged.length; s++) {
          var u = merged[s] && (merged[s].url || merged[s].sourceUrl);
          if (u) seen[u] = true;
        }
        if (liveRes.status >= 200 && liveRes.status < 300 && liveRes.body && Array.isArray(liveRes.body.results)) {
          var extra = liveRes.body.results;
          for (var k = 0; k < extra.length; k++) {
            var row = extra[k];
            if (row && row.url && !seen[row.url]) {
              seen[row.url] = true;
              merged.push(row);
            }
          }
        }
        finishRender(merged, true);
      })
      .catch(function () {
        finishRender(pageItems, true);
      });
    return;
  }

  finishRender(pageItems, q.length > 0);
}

function loadServerListsContent() {
  var q = (listsSearchInput && listsSearchInput.value || "").trim();
  var seq = ++listsSearchSeq;
  var stFilter = activeListValidation || "all";
  var cacheKey = activeListId + "|" + stFilter + "|" + q + "|" + String(listsCurrentPage);
  if (listsMsg) {
    listsMsg.className = "msg info";
    listsMsg.textContent = t("listsLoading");
  }
  var cachedPage = listsPageCache[cacheKey];
  if (cachedPage && cachedPage.body && (Date.now() - cachedPage.ts) < 15000) {
    applyCatalogPayload(cachedPage.body, q, seq);
    return;
  }
  var url = "/api/v1/server-lists/catalog?listId=" + encodeURIComponent(activeListId)
    + "&q=" + encodeURIComponent(q)
    + "&status=" + encodeURIComponent(stFilter)
    + "&page=" + String(Math.max(0, listsCurrentPage))
    + "&limit=36";
  fetch(url)
    .then(readJsonSafe)
    .then(function (res) {
      if (seq !== listsSearchSeq) return;
      if (res.status >= 200 && res.status < 300 && res.body) {
        listsPageCache[cacheKey] = { ts: Date.now(), body: res.body };
        applyCatalogPayload(res.body, q, seq);
      } else {
        listsLastSummaryKind = "none";
        if (listsMsg) {
          listsMsg.className = "msg err";
          listsMsg.textContent = extractErrorMsg(res.body, t("errListsLoadFallback", { status: res.status }));
        }
        if (listsResults) clearNode(listsResults);
      }
    })
    .catch(function () {
      if (seq !== listsSearchSeq) return;
      listsLastSummaryKind = "none";
      if (listsMsg) {
        listsMsg.className = "msg err";
        listsMsg.textContent = t("errListsNetwork");
      }
    });
}

function loadServerListsIndex(forceRefresh) {
  if (forceRefresh) {
    listsPageCache = {};
  }
  listsCurrentPage = 0;
  loadServerListsContent();
}

if (listsSourceChips) {
  listsSourceChips.addEventListener("click", function (ev) {
    var btn = ev.target;
    if (!btn || !btn.getAttribute) return;
    var lid = btn.getAttribute("data-server-list-id");
    if (!lid) return;
    activeListId = lid;
    listsCurrentPage = 0;
    renderListsChips();
    loadServerListsContent();
  });
}
bindStatusChipGroup(listsValidationChips, "data-list-status", function (stVal) {
  activeListValidation = stVal;
  listsCurrentPage = 0;
  loadServerListsContent();
});
if (listsSearchForm) {
  listsSearchForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (listsSearchDebounceTimer) {
      clearTimeout(listsSearchDebounceTimer);
      listsSearchDebounceTimer = null;
    }
    listsCurrentPage = 0;
    loadServerListsContent();
  });
}
if (listsSearchInput) {
  listsSearchInput.addEventListener("input", function () {
    if (listsSearchDebounceTimer) clearTimeout(listsSearchDebounceTimer);
    listsSearchDebounceTimer = setTimeout(function () {
      listsCurrentPage = 0;
      loadServerListsContent();
    }, 350);
  });
}
if (listsRefreshBtn) {
  listsRefreshBtn.addEventListener("click", function () {
    loadServerListsIndex(true);
  });
}
if (listsPrevBtn) {
  listsPrevBtn.addEventListener("click", function () {
    if (listsCurrentPage > 0) {
      listsCurrentPage -= 1;
      loadServerListsContent();
    }
  });
}
if (listsNextBtn) {
  listsNextBtn.addEventListener("click", function () {
    if (listsCurrentPage + 1 < listsLastPageTotal) {
      listsCurrentPage += 1;
      loadServerListsContent();
    }
  });
}


// ---- Discover Quick Source Pills ----
if (discoverQuickPills) {
  discoverQuickPills.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== discoverQuickPills && (!btn.getAttribute || !btn.getAttribute("data-qsrc"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === discoverQuickPills || !btn.getAttribute) return;
    var qsrc = btn.getAttribute("data-qsrc");
    var allQ = discoverQuickPills.querySelectorAll("button[data-qsrc]");
    for (var i = 0; i < allQ.length; i++) {
      allQ[i].classList.toggle("active", allQ[i].getAttribute("data-qsrc") === qsrc);
    }
    if (qsrc === "radio") {
      setTab("radio");
    } else if (qsrc === "lists") {
      setTab("lists");
    } else if (qsrc === "karaoke") {
      setTab("remote");
      activeFilter = "karaoke";
      if (filterChips) {
        var fBtns = filterChips.querySelectorAll("button[data-filter]");
        for (var j = 0; j < fBtns.length; j++) {
          var isK = fBtns[j].getAttribute("data-filter") === "karaoke";
          fBtns[j].classList.toggle("active", isK);
          fBtns[j].setAttribute("aria-pressed", isK ? "true" : "false");
        }
      }
      if ((liveQuery && liveQuery.value || "").trim().length >= 2) {
        executeLiveSearch(true);
      }
    } else if (qsrc === "import") {
      setTab("remote");
      if (m3uImportPanel) m3uImportPanel.classList.remove("hidden");
      if (m3uImportToggleBtn) {
        m3uImportToggleBtn.classList.add("active");
        m3uImportToggleBtn.setAttribute("aria-expanded", "true");
      }
    } else if (qsrc === "favs") {
      setTab("remote");
      if (personalLibraryDetails) {
        personalLibraryDetails.open = true;
      }
      if (personalLibraryDetails && typeof personalLibraryDetails.scrollIntoView === "function") {
        personalLibraryDetails.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    } else {
      setTab("remote");
      activeFilter = "all";
      if (filterChips) {
        var aBtns = filterChips.querySelectorAll("button[data-filter]");
        for (var k = 0; k < aBtns.length; k++) {
          var isAll = aBtns[k].getAttribute("data-filter") === "all";
          aBtns[k].classList.toggle("active", isAll);
          aBtns[k].setAttribute("aria-pressed", isAll ? "true" : "false");
        }
      }
    }
  });
}

// ---- 1-Tap Visual Quick-Start Carousel ----
function getQuickStartItemsForTab(tabKey) {
  if (tabKey === "recentPlayed") {
    return Array.isArray(roomRecentPlayed) ? roomRecentPlayed : [];
  }
  if (!quickStartData || typeof quickStartData !== "object") return [];
  var arr = quickStartData[tabKey];
  return Array.isArray(arr) ? arr : [];
}

function renderQuickStartStrip() {
  if (!quickStartStrip || !quickStartCards) return;
  if (quickStartTabs && typeof quickStartTabs.querySelectorAll === "function") {
    var tabBtns = quickStartTabs.querySelectorAll("button[data-qs-tab]");
    for (var i = 0; i < tabBtns.length; i++) {
      var isAct = tabBtns[i].getAttribute("data-qs-tab") === activeQuickStartTab;
      tabBtns[i].classList.toggle("active", isAct);
      tabBtns[i].setAttribute("aria-pressed", isAct ? "true" : "false");
    }
  }
  clearNode(quickStartCards);
  var items = getQuickStartItemsForTab(activeQuickStartTab);
  if (!items.length) {
    var empty = document.createElement("div");
    empty.className = "quick-start-empty";
    empty.textContent = activeQuickStartTab === "recentPlayed" ? t("quickStartRecentEmpty") : t("quickStartEmpty");
    quickStartCards.appendChild(empty);
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  var limit = Math.min(items.length, 16);
  for (var j = 0; j < limit; j++) {
    (function (it) {
      if (!it || typeof it !== "object") return;
      var itemUrl = String(it.url || "").trim();
      if (!itemUrl) return;
      var itemTitle = String(it.title || itemUrl).trim();
      var itemArtist = String(it.artist || "").trim();
      var itemMt = normalizeMediaType(it.mediaType || "auto");
      var itemDur = Math.max(0, Number(it.duration || 0) || 0);
      var itemThumb = String(it.thumbnailUrl || "").trim();

      var card = document.createElement("div");
      card.className = "quick-start-card";

      var thumb = document.createElement("div");
      thumb.className = "quick-start-thumb";
      var fallbackLbl = itemMt === "audio" ? "AUDIO" : (itemMt === "live" ? "LIVE" : "VIDEO");
      if (isSafeImageUrl(itemThumb)) {
        var img = document.createElement("img");
        img.src = itemThumb;
        img.alt = "";
        img.loading = "lazy";
        img.referrerPolicy = "no-referrer";
        img.addEventListener("error", function () {
          clearNode(thumb);
          thumb.textContent = fallbackLbl;
        });
        thumb.appendChild(img);
      } else {
        thumb.textContent = fallbackLbl;
      }
      card.appendChild(thumb);

      var titleEl = document.createElement("div");
      titleEl.className = "quick-start-card-title";
      titleEl.textContent = itemTitle;
      titleEl.title = itemTitle;
      card.appendChild(titleEl);

      if (itemArtist) {
        var subEl = document.createElement("div");
        subEl.className = "quick-start-card-sub";
        subEl.textContent = itemArtist;
        card.appendChild(subEl);
      }

      var qsEntry = {
        url: itemUrl,
        title: itemTitle,
        artist: itemArtist,
        mediaType: itemMt,
        duration: itemDur,
        thumbnailUrl: itemThumb
      };

      var acts = document.createElement("div");
      acts.className = "quick-start-card-actions";

      var playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "play-now sm";
      playBtn.setAttribute("data-role", "qs-play-now");
      playBtn.textContent = "\u25B6 " + t("btnPlayNow");
      playBtn.title = t("titlePlayNowInRoom", { room: rLabel });
      playBtn.disabled = isRoomControlBlocked();
      playBtn.addEventListener("click", function () {
        sendToRoom(qsEntry, playBtn, remoteMsg, true);
      });
      acts.appendChild(playBtn);

      acts.appendChild(createPreviewMediaButton(qsEntry));
      card.appendChild(acts);
      quickStartCards.appendChild(card);
    })(items[j]);
  }
}

function loadQuickStart() {
  if (!quickStartStrip) return;
  fetch("/api/v1/quick-start")
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300 && res.body && typeof res.body === "object") {
        quickStartData = {
          topCharts: Array.isArray(res.body.topCharts) ? res.body.topCharts : [],
          radios: Array.isArray(res.body.radios) ? res.body.radios : [],
          karaoke: Array.isArray(res.body.karaoke) ? res.body.karaoke : [],
          catalogHighlights: Array.isArray(res.body.catalogHighlights) ? res.body.catalogHighlights : []
        };
        quickStartLoaded = true;
        if (!getQuickStartItemsForTab(activeQuickStartTab).length) {
          var fallbackOrder = ["topCharts", "radios", "karaoke", "catalogHighlights", "recentPlayed"];
          for (var f = 0; f < fallbackOrder.length; f++) {
            if (getQuickStartItemsForTab(fallbackOrder[f]).length > 0) {
              activeQuickStartTab = fallbackOrder[f];
              break;
            }
          }
        }
        renderQuickStartStrip();
      }
    })
    .catch(function () {});
}

if (quickStartTabs) {
  quickStartTabs.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== quickStartTabs && (!btn.getAttribute || !btn.getAttribute("data-qs-tab"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === quickStartTabs || !btn.getAttribute) return;
    var nextTab = btn.getAttribute("data-qs-tab");
    if (!nextTab) return;
    activeQuickStartTab = nextTab;
    renderQuickStartStrip();
  });
}
