// ---- Tab 3: Direct Stream, Fallback Link, Lobby QR Share & App Boot ----

function sendDirectTabUrl(playNow) {
  var raw = String((directTabUrlInput && directTabUrlInput.value) || "").trim();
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
}

if (copyRoomShareLinkBtn) {
  copyRoomShareLinkBtn.addEventListener("click", function () {
    if (!roomShareUrlInput || !roomShareUrlInput.value) return;
    copyText(roomShareUrlInput.value, qrShareMsg, t("msgSlotLinkCopied", { url: roomShareUrlInput.value }));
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
renderSearchResults([], "");
renderPersonalLibrary();
renderHealthFooter();
updateRoomQrShareCard();
loadHealth();
loadRoomState();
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
