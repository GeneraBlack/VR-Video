// ---- Tab 3: Direct Stream (Single & Multi-Link Bulk-Paste), Fallback Link, Lobby QR + OBS Share & App Boot ----
var MAX_BULK_DIRECT_URLS = 20;

function extractBulkMediaUrls(rawText) {
  var txt = String(rawText || "");
  if (!txt) return [];
  var lines = txt.split(/\r?\n/);
  var out = [];
  for (var i = 0; i < lines.length && out.length < MAX_BULK_DIRECT_URLS; i++) {
    var trimmed = String(lines[i] || "").trim();
    if (!trimmed) continue;
    var norm = normalizeMediaUrl(trimmed);
    if (norm) out.push(norm);
  }
  return out;
}

function updateDirectBulkBadge() {
  if (!directTabUrlInput) return;
  var raw = String(directTabUrlInput.value || "");
  var bulkUrls = extractBulkMediaUrls(raw);
  var lineCount = raw ? raw.split(/\r?\n/).length : 1;
  if (typeof directTabUrlInput.rows === "number" || directTabUrlInput.setAttribute) {
    var nextRows = Math.max(2, Math.min(6, lineCount));
    directTabUrlInput.rows = nextRows;
  }
  if (bulkUrls.length >= 2) {
    if (directBulkBadge) {
      directBulkBadge.textContent = t("bulkUrlsDetected", { count: bulkUrls.length });
      directBulkBadge.classList.remove("hidden");
    }
    if (directTabUrlHint) {
      directTabUrlHint.textContent = "";
      directTabUrlHint.classList.add("hidden");
    }
  } else {
    if (directBulkBadge) {
      directBulkBadge.textContent = "";
      directBulkBadge.classList.add("hidden");
    }
    if (typeof renderUrlHintBar === "function") {
      renderUrlHintBar(directTabUrlHint, raw);
    }
  }
}

function enqueueBulkDirectUrls(urls, playFirstNow) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    if (directTabMsg) {
      directTabMsg.className = "msg err";
      directTabMsg.textContent = t("errRoomsDisabled");
    }
    return;
  }
  if (roomShutdown) {
    if (directTabMsg) {
      directTabMsg.className = "msg err";
      directTabMsg.textContent = t("errRoomShutdown");
    }
    return;
  }
  if (directTabPlayNowBtn) directTabPlayNowBtn.disabled = true;
  if (directTabQueueBtn) directTabQueueBtn.disabled = true;
  var pinVal = getCleanPin();
  var singerVal = getActiveSubmittedBy();
  var dedVal = typeof getActiveDedication === "function" ? getActiveDedication() : "";
  var queuedCount = 0;
  var idx = 0;

  function finishBulk(errMsg) {
    if (directTabPlayNowBtn) directTabPlayNowBtn.disabled = false;
    if (directTabQueueBtn) directTabQueueBtn.disabled = false;
    if (queuedCount > 0) {
      if (directTabUrlInput) directTabUrlInput.value = "";
      updateDirectBulkBadge();
      if (typeof clearActiveDedication === "function") clearActiveDedication();
      var okTxt = t("msgBulkQueuedDone", { count: queuedCount, room: rLabel });
      if (directTabMsg) {
        directTabMsg.className = "msg ok";
        directTabMsg.textContent = okTxt;
      }
      showPortalToast(okTxt, { kind: "ok" });
      triggerHaptic(18);
      loadRoomState();
    } else if (errMsg && directTabMsg) {
      directTabMsg.className = "msg err";
      directTabMsg.textContent = errMsg;
    }
  }

  function nextUrlStep() {
    if (idx >= urls.length) {
      finishBulk("");
      return;
    }
    var targetUrl = urls[idx];
    var isFirst = idx === 0;
    idx += 1;
    if (directTabMsg) {
      directTabMsg.className = "msg info";
      directTabMsg.textContent = t("msgBulkQueueing", { done: idx, total: urls.length });
    }
    var mt = detectDirectMediaType(targetUrl);
    var payload = {
      url: targetUrl,
      title: "",
      artist: "",
      mediaType: mt,
      pin: pinVal,
      duration: 0,
      thumbnailUrl: "",
      submittedBy: singerVal,
      sourceId: "",
      jellyfinItemId: "",
      playNow: Boolean(playFirstNow && isFirst),
      allowDuplicate: true
    };
    if (isFirst && dedVal) payload.dedication = dedVal;
    if (typeof shouldApplyVocalReduce === "function" && shouldApplyVocalReduce({ url: targetUrl }, mt)) {
      payload.vocalReduce = true;
    }
    if (typeof applyDspOptionsToPayload === "function") {
      applyDspOptionsToPayload(payload, mt);
    }
    fetch("/api/v1/rooms/" + roomId + "/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(readJsonSafe)
      .then(function (res) {
        if (res.status >= 200 && res.status < 300) {
          queuedCount += 1;
          nextUrlStep();
        } else if (res.status === 403 || res.status === 429) {
          finishBulk(extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status })));
        } else {
          nextUrlStep();
        }
      })
      .catch(function () {
        finishBulk(t("errSendRoomNetwork", { room: rLabel }));
      });
  }
  nextUrlStep();
}

function sendDirectTabUrl(playNow) {
  var raw = String((directTabUrlInput && directTabUrlInput.value) || "").trim();
  var bulkUrls = extractBulkMediaUrls(raw);
  if (bulkUrls.length >= 2) {
    enqueueBulkDirectUrls(bulkUrls, playNow);
    return;
  }
  var norm = normalizeMediaUrl(raw);
  if (!norm) {
    if (directTabMsg) {
      directTabMsg.className = "msg err";
      directTabMsg.textContent = t("errInvalidMediaUrl");
    }
    return;
  }
  if (isM3uPlaylistUrl(norm) || isWrapperPlaylistUrl(norm)) {
    setNav("discover");
    setTab("remote");
    if (liveQuery) liveQuery.value = norm;
    updateDirectUrlBar();
    resolvePlaylistUrl(norm);
    return;
  }
  var mt = detectDirectMediaType(norm);
  sendToRoom(
    { url: norm, title: "", artist: "", mediaType: mt, duration: 0, thumbnailUrl: "" },
    playNow ? directTabPlayNowBtn : directTabQueueBtn,
    directTabMsg,
    playNow
  );
}

if (directTabUrlInput) {
  directTabUrlInput.addEventListener("input", updateDirectBulkBadge);
  directTabUrlInput.addEventListener("keydown", function (ev) {
    if (ev && ev.key === "Enter" && !ev.shiftKey) {
      var val = String(directTabUrlInput.value || "");
      if (val.indexOf("\n") === -1 && extractBulkMediaUrls(val).length <= 1) {
        if (typeof ev.preventDefault === "function") ev.preventDefault();
        sendDirectTabUrl(true);
      }
    }
  });
}
if (directTabPlayNowBtn) {
  directTabPlayNowBtn.addEventListener("click", function () { sendDirectTabUrl(true); });
}
if (directTabQueueBtn) {
  directTabQueueBtn.addEventListener("click", function () { sendDirectTabUrl(false); });
}

var srcEl = document.getElementById("srcUrl");
var platEl = document.getElementById("platform");
var mediaEl = document.getElementById("media");
var outEl = document.getElementById("outUrl");
var msgEl = document.getElementById("msg");
var copyBtnEl = document.getElementById("copyBtn");
var clearBtnEl = document.getElementById("clearBtn");

function rebuild() {
  if (!msgEl || !srcEl || !outEl || !platEl || !mediaEl) return;
  msgEl.textContent = "";
  var raw = (srcEl.value || "").trim();
  if (!raw) { outEl.value = ""; return; }
  var norm = normalizeMediaUrl(raw);
  if (!norm) {
    outEl.value = "";
    msgEl.className = "msg err";
    msgEl.textContent = t("errRelayInvalidUrl");
    return;
  }
  var origin = (typeof window !== "undefined" && window.location && window.location.origin) ? window.location.origin : "";
  var base = origin + "/api/v1/r/" + encodeURIComponent(platEl.value) + "?u=" + encodeURIComponent(norm);
  if (mediaEl.value === "audio") { base += "&media=audio"; }
  outEl.value = base;
}

if (srcEl) srcEl.addEventListener("input", rebuild);
if (platEl) platEl.addEventListener("change", rebuild);
if (mediaEl) mediaEl.addEventListener("change", rebuild);
if (copyBtnEl) {
  copyBtnEl.addEventListener("click", function () {
    rebuild();
    if (!outEl || !outEl.value) return;
    copyText(outEl.value, msgEl, t("msgFallbackLinkCopied"));
  });
}
if (clearBtnEl) {
  clearBtnEl.addEventListener("click", function () {
    if (srcEl) srcEl.value = "";
    if (outEl) outEl.value = "";
    if (msgEl) msgEl.textContent = "";
  });
}

function updateRoomQrShareCard() {
  var roomId = getSelectedRoom();
  var origin = (typeof window !== "undefined" && window.location && window.location.origin) ? window.location.origin : "";
  if (roomQrImg) {
    setPreviewImgSrc(roomQrImg, "/api/v1/rooms/" + roomId + "/qr.png");
  }
  if (roomShareUrlInput) {
    roomShareUrlInput.value = origin + "/r/" + String(roomId + 1);
  }
  if (roomOverlayUrlInput) {
    roomOverlayUrlInput.value = origin + "/overlay/" + String(roomId + 1);
  }
  if (shareRoomLinkBtn) {
    var canNativeShare = typeof navigator !== "undefined" && navigator && typeof navigator.share === "function";
    shareRoomLinkBtn.classList.toggle("hidden", !canNativeShare);
  }
}

if (copyRoomShareLinkBtn) {
  copyRoomShareLinkBtn.addEventListener("click", function () {
    if (!roomShareUrlInput || !roomShareUrlInput.value) return;
    copyText(roomShareUrlInput.value, qrShareMsg, t("msgSlotLinkCopied", { url: roomShareUrlInput.value }));
  });
}

if (copyRoomOverlayLinkBtn) {
  copyRoomOverlayLinkBtn.addEventListener("click", function () {
    if (!roomOverlayUrlInput || !roomOverlayUrlInput.value) return;
    var okTxt = t("msgOverlayLinkCopied", { url: roomOverlayUrlInput.value });
    copyText(roomOverlayUrlInput.value, qrShareMsg, okTxt);
    showPortalToast(okTxt, { kind: "ok" });
  });
}

if (shareRoomLinkBtn) {
  shareRoomLinkBtn.addEventListener("click", function () {
    if (typeof navigator === "undefined" || !navigator || typeof navigator.share !== "function") return;
    var shareUrl = (roomShareUrlInput && roomShareUrlInput.value) || "";
    if (!shareUrl) return;
    var rLabel = formatRoomLabel(getSelectedRoom());
    var shareTitle = activeRoomLabel
      ? ("VR-Video \u00b7 " + rLabel + " (" + activeRoomLabel + ")")
      : ("VR-Video \u00b7 " + rLabel);
    try {
      Promise.resolve(navigator.share({ title: shareTitle, url: shareUrl }))
        .then(function () {
          if (qrShareMsg) {
            qrShareMsg.className = "msg ok";
            qrShareMsg.classList.remove("hidden");
            qrShareMsg.textContent = t("msgRoomShared");
          }
          showPortalToast(t("msgRoomShared"), { kind: "ok" });
        })
        .catch(function () {});
    } catch (_shErr) {}
  });
}

// ---- Desktop Keyboard Shortcuts ('/' -> Discover search, 'Escape' -> dismiss toast / blur) ----
function isEditableKeyboardTarget(el) {
  if (!el) return false;
  var tag = String(el.tagName || "").toUpperCase();
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  if (el.isContentEditable) return true;
  return false;
}

if (typeof document !== "undefined" && document && typeof document.addEventListener === "function") {
  document.addEventListener("keydown", function (ev) {
    if (!ev) return;
    var key = String(ev.key || "");
    if (key === "/" && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      var target = ev.target || document.activeElement;
      if (isEditableKeyboardTarget(target)) return;
      if (typeof ev.preventDefault === "function") ev.preventDefault();
      setNav("discover");
      setTab("remote", { keepNav: true });
      if (liveQuery && typeof liveQuery.focus === "function") {
        liveQuery.focus();
      }
    } else if (key === "Escape") {
      var dismissedOverlay = false;
      if (portalToast && portalToast.classList && !portalToast.classList.contains("hidden")) {
        hidePortalToast();
        dismissedOverlay = true;
      }
      if (previewDrawer && previewDrawer.classList && !previewDrawer.classList.contains("hidden")) {
        closeMediaPreview();
        dismissedOverlay = true;
      }
      if (!dismissedOverlay && roomQuickPopover && roomQuickPopover.classList && !roomQuickPopover.classList.contains("hidden")) {
        roomQuickPopover.classList.add("hidden");
        if (headerRoomBtn && typeof headerRoomBtn.setAttribute === "function") {
          headerRoomBtn.setAttribute("aria-expanded", "false");
        }
      } else if (!dismissedOverlay && liveQuery && document.activeElement === liveQuery && typeof liveQuery.blur === "function") {
        liveQuery.blur();
      }
    }
  });
}

// ---- Language Switcher & App Boot ----
function setLanguage(lang, persist) {
  var norm = normalizeLangCode(lang) || "en";
  currentLang = norm;
  if (persist) {
    writeStoredLang(norm);
  }
  applyTranslations();
  updateHostGateUi();
  updateSsePill();
  updateRoomLabels();
  populateAutoDjPresets();
  renderRadioInWorldBadge();
  renderValidationSummaryBadge(radioValidationBadge, radioValidationSummary);
  renderRadioSummaryMsg();
  if (radioTabLoaded) renderRadioStations();
  renderListsSummaryBadge();
  renderListsSummaryMsg();
  if (listsTabLoaded) {
    renderListsChips();
    renderListsResultsGrid(listsLastItems, listsLastSummaryKind === "search");
  }
  reRenderRoomState();
  reRenderSearchState();
  if (typeof renderQuickStartStrip === "function") renderQuickStartStrip();
  if (typeof renderUrlHintBar === "function") {
    if (liveQuery) renderUrlHintBar(liveUrlHintBar, liveQuery.value);
    updateDirectBulkBadge();
  }
  renderPersonalLibrary();
  renderCatalogSafetyInfo();
  renderItems();
  renderHealthFooter();
}

currentLang = detectInitialLang();
if (langSelect) {
  langSelect.value = currentLang;
  if (typeof langSelect.addEventListener === "function") {
    langSelect.addEventListener("change", function () {
      var next = normalizeLangCode(langSelect.value);
      if (next) {
        setLanguage(next, true);
      }
    });
  }
}

applyTranslations();
initRouteBinding();
updateHostGateUi();
updateDspLockUi();
setHostSubTab("room");
renderRadioInWorldBadge();
renderListsSummaryBadge();
renderMaintenanceBanner();
renderRoomShutdownState();
renderRoomAutoDjState();
renderRoomBrandingState();
renderRoomDisplayControls();
renderRoomModerationControls();
renderNowPlayingStage(null);
renderReactionsState();
renderRoomPoll(null);
renderQuickStartStrip();
renderSearchResults([], "");
renderPersonalLibrary();
renderHealthFooter();
updateRoomQrShareCard();
loadHealth();
loadRoomState();
loadQuickStart();
startRoomLiveSync();
connectRoomEvents();
loadCommunity();
loadRadioStations("top", "", true);

try {
  if (typeof navigator !== "undefined" && navigator && "serviceWorker" in navigator && navigator.serviceWorker && typeof navigator.serviceWorker.register === "function") {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
  }
} catch (_swErr) {}
})();
