
// ---- Host Security Gate, Channel 2, & Show Safety ----
function setHostGateMessage(kind, text) {
  if (!hostGateMsg) return;
  if (!text) {
    hostGateMsg.className = "msg hidden";
    hostGateMsg.textContent = "";
    return;
  }
  hostGateMsg.className = "msg " + (kind || "info");
  hostGateMsg.classList.remove("hidden");
  hostGateMsg.textContent = text;
}

function submitHostUnlock(pinValue) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var cleanPin = String(pinValue || "").replace(/[^A-Za-z0-9]+/g, "").slice(0, 8);
  if (cleanPin && !/^[A-Za-z0-9]{4,8}$/.test(cleanPin)) {
    setHostGateMessage("err", t("errHostPinFormat"));
    return;
  }
  if (hostUnlockBtn) hostUnlockBtn.disabled = true;
  if (hostClaimBtn) hostClaimBtn.disabled = true;
  setHostGateMessage("info", t("hostUnlocking", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/unlock", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: cleanPin })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (hostUnlockBtn) hostUnlockBtn.disabled = false;
      if (hostClaimBtn) hostClaimBtn.disabled = false;
      if (res.status >= 200 && res.status < 300 && res.body && res.body.hostUnlocked) {
        hostUnlocked = true;
        if (cleanPin) {
          activeRoomPin = cleanPin;
          if (roomPin) roomPin.value = cleanPin;
        }
        setHostGateMessage("ok", t("hostUnlockedOk"));
        updateHostGateUi();
        updateDspLockUi();
        updateQueueActionLockState();
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
      } else {
        setHostGateMessage("err", extractErrorMsg(res.body, t("errHostUnlockFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (hostUnlockBtn) hostUnlockBtn.disabled = false;
      if (hostClaimBtn) hostClaimBtn.disabled = false;
      setHostGateMessage("err", t("errHostUnlockNetwork"));
    });
}

if (hostUnlockBtn) {
  hostUnlockBtn.addEventListener("click", function () {
    submitHostUnlock(hostUnlockPinInput ? hostUnlockPinInput.value : "");
  });
}
if (hostUnlockPinInput) {
  hostUnlockPinInput.addEventListener("keydown", function (ev) {
    if (ev && ev.key === "Enter") {
      ev.preventDefault();
      submitHostUnlock(hostUnlockPinInput.value);
    }
  });
}
if (hostClaimBtn) {
  hostClaimBtn.addEventListener("click", function () {
    submitHostUnlock("");
  });
}
if (hostGateSetPinBtn && hostGateNewPinInput) {
  hostGateSetPinBtn.addEventListener("click", function () {
    var desired = String(hostGateNewPinInput.value || "").replace(/[^A-Za-z0-9]+/g, "").slice(0, 8);
    if (!/^[A-Za-z0-9]{4,8}$/.test(desired)) {
      setHostGateMessage("err", t("errHostPinFormat"));
      return;
    }
    var roomId = getSelectedRoom();
    hostGateSetPinBtn.disabled = true;
    fetch("/api/v1/rooms/" + roomId + "/pin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin: desired, currentPin: activeRoomPin })
    })
      .then(readJsonSafe)
      .then(function (res) {
        hostGateSetPinBtn.disabled = false;
        if (res.status >= 200 && res.status < 300) {
          roomPinProtected = Boolean(res.body && res.body.pinProtected);
          activeRoomPin = desired;
          if (roomPin) roomPin.value = desired;
          submitHostUnlock(desired);
        } else {
          setHostGateMessage("err", extractErrorMsg(res.body, t("errHostUnlockFallback", { status: res.status })));
        }
      })
      .catch(function () {
        hostGateSetPinBtn.disabled = false;
        setHostGateMessage("err", t("errHostUnlockNetwork"));
      });
  });
}
if (hostLockOutBtn) {
  hostLockOutBtn.addEventListener("click", function () {
    hostUnlocked = false;
    updateHostGateUi();
    updateDspLockUi();
  });
}

function submitChannel2Settings() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (isRoomControlBlocked()) return;
  var ch2Url = String((channel2UrlInput && channel2UrlInput.value) || "").trim();
  var ch2Title = String((channel2TitleInput && channel2TitleInput.value) || "").trim().slice(0, 120);
  if (saveChannel2Btn) saveChannel2Btn.disabled = true;
  if (channel2Msg) {
    channel2Msg.className = "msg info";
    channel2Msg.classList.remove("hidden");
    channel2Msg.textContent = t("channel2Saving", { room: rLabel });
  }
  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      channel2Url: ch2Url,
      channel2Title: ch2Title,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (saveChannel2Btn) saveChannel2Btn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        if (channel2Msg) {
          channel2Msg.className = "msg ok";
          channel2Msg.textContent = t("channel2SavedOk");
        }
        loadRoomState();
      } else if (channel2Msg) {
        channel2Msg.className = "msg err";
        channel2Msg.textContent = extractErrorMsg(res.body, t("errChannel2Fallback", { status: res.status }));
      }
    })
    .catch(function () {
      if (saveChannel2Btn) saveChannel2Btn.disabled = false;
      if (channel2Msg) {
        channel2Msg.className = "msg err";
        channel2Msg.textContent = t("errChannel2Network");
      }
    });
}

if (saveChannel2Btn) {
  saveChannel2Btn.addEventListener("click", submitChannel2Settings);
}

function submitShowSafetySettings() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (isRoomControlBlocked()) return;
  if (saveShowSafetyBtn) saveShowSafetyBtn.disabled = true;
  if (showSafetyMsg) {
    showSafetyMsg.className = "msg info";
    showSafetyMsg.classList.remove("hidden");
    showSafetyMsg.textContent = t("showSafetySaving", { room: rLabel });
  }
  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      reactionsEnabled: Boolean(!reactionsEnabledToggle || reactionsEnabledToggle.checked),
      guestDspAllowed: Boolean(!guestDspAllowedToggle || guestDspAllowedToggle.checked),
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (saveShowSafetyBtn) saveShowSafetyBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        if (showSafetyMsg) {
          showSafetyMsg.className = "msg ok";
          showSafetyMsg.textContent = t("showSafetySavedOk");
        }
        loadRoomState();
      } else if (showSafetyMsg) {
        showSafetyMsg.className = "msg err";
        showSafetyMsg.textContent = extractErrorMsg(res.body, t("errShowSafetyFallback", { status: res.status }));
      }
    })
    .catch(function () {
      if (saveShowSafetyBtn) saveShowSafetyBtn.disabled = false;
      if (showSafetyMsg) {
        showSafetyMsg.className = "msg err";
        showSafetyMsg.textContent = t("errShowSafetyNetwork");
      }
    });
}

if (saveShowSafetyBtn) {
  saveShowSafetyBtn.addEventListener("click", submitShowSafetySettings);
}


function submitRoomPin() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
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
  var desiredPin = getPinInputClean();
  if (desiredPin && !/^[A-Za-z0-9]{4,8}$/.test(desiredPin)) {
    pinActionMsg.className = "msg err";
    pinActionMsg.textContent = t("errPinInvalid");
    return;
  }
  setPinBtn.disabled = true;
  setPinBtn.textContent = t("btnSaving");
  pinActionMsg.className = "msg info";
  pinActionMsg.textContent = desiredPin
    ? t("pinSetting", { room: rLabel })
    : t("pinRemoving", { room: rLabel });

  fetch("/api/v1/rooms/" + roomId + "/pin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pin: desiredPin,
      currentPin: activeRoomPin
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      setPinBtn.disabled = false;
      setPinBtn.textContent = t("setPinBtn");
      if (res.status >= 200 && res.status < 300) {
        var isActive = Boolean(res.body && res.body.pinProtected);
        roomPinProtected = isActive;
        activeRoomPin = isActive ? desiredPin : "";
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = isActive
          ? t("pinActive")
          : t("pinRemoved");
        pinRequiredNote.classList.toggle("hidden", !isActive);
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
        loadRoomState();
      } else {
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errPinSaveFallback", { room: rLabel, status: res.status })
        );
      }
    })
    .catch(function () {
      setPinBtn.disabled = false;
      setPinBtn.textContent = t("setPinBtn");
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errPinNetwork");
    });
}

function submitRoomLabel() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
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
  var desiredLabel = ((roomLabelInput && roomLabelInput.value) || "").trim().slice(0, 60);
  if (saveRoomLabelBtn) {
    saveRoomLabelBtn.disabled = true;
    saveRoomLabelBtn.textContent = t("btnSaving");
  }
  pinActionMsg.className = "msg info";
  pinActionMsg.textContent = t("roomLabelSaving", { room: rLabel });

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      label: desiredLabel,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (saveRoomLabelBtn) {
        saveRoomLabelBtn.disabled = false;
        saveRoomLabelBtn.textContent = t("saveRoomLabelBtn");
      }
      if (res.status >= 200 && res.status < 300) {
        activeRoomLabel = String((res.body && res.body.roomLabel) || "").trim();
        if (roomLabelInput) roomLabelInput.value = activeRoomLabel;
        updateRoomLabels();
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = activeRoomLabel
          ? t("roomLabelSaved")
          : t("roomLabelCleared");
        loadRoomState();
      } else {
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errRoomLabelSaveFallback", { room: rLabel, status: res.status })
        );
      }
    })
    .catch(function () {
      if (saveRoomLabelBtn) {
        saveRoomLabelBtn.disabled = false;
        saveRoomLabelBtn.textContent = t("saveRoomLabelBtn");
      }
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errRoomLabelNetwork");
    });
}

function clearRoomQueue() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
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
  if (typeof window !== "undefined" && typeof window.confirm === "function") {
    if (!window.confirm(t("confirmClearRoom", { room: rLabel }))) {
      return;
    }
  }
  if (clearRoomBtn) {
    clearRoomBtn.disabled = true;
  }
  pinActionMsg.className = "msg info";
  pinActionMsg.textContent = t("roomClearing", { room: rLabel });

  var pinVal = getCleanPin();
  var delUrl = "/api/v1/rooms/" + roomId + "?pin=" + encodeURIComponent(pinVal);
  fetch(delUrl, { method: "DELETE" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        var clearedNum = (res.body && typeof res.body.cleared === "number") ? res.body.cleared : 0;
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = t("msgRoomCleared", { room: rLabel, count: clearedNum });
        loadRoomState();
      } else {
        if (clearRoomBtn) {
          var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
          clearRoomBtn.disabled = !roomsEnabled || !curCount;
        }
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errRoomClearFallback", { room: rLabel, status: res.status })
        );
      }
    })
    .catch(function () {
      if (clearRoomBtn) {
        var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
        clearRoomBtn.disabled = !roomsEnabled || !curCount;
      }
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errRoomClearNetwork");
    });
}

setPinBtn.addEventListener("click", submitRoomPin);
if (saveRoomLabelBtn) saveRoomLabelBtn.addEventListener("click", submitRoomLabel);
if (saveHostPolicyBtn) saveHostPolicyBtn.addEventListener("click", submitHostPolicy);
if (clearRoomBtn) clearRoomBtn.addEventListener("click", clearRoomQueue);
refreshRoomBtn.addEventListener("click", loadRoomState);

function submitHostPolicy() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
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
  var rawLimit = parseInt((guestMaxInput && guestMaxInput.value) || "2", 10);
  var guestLimit = isNaN(rawLimit) ? 2 : Math.max(1, Math.min(16, rawLimit));
  if (guestMaxInput) guestMaxInput.value = String(guestLimit);
  if (saveHostPolicyBtn) {
    saveHostPolicyBtn.disabled = true;
    saveHostPolicyBtn.textContent = t("btnSaving");
  }
  pinActionMsg.className = "msg info";
  pinActionMsg.textContent = t("hostPolicySaving", { room: rLabel });

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      hostOnlyControl: Boolean(hostOnlyToggle && hostOnlyToggle.checked),
      guestMaxItems: guestLimit,
      eventSyncEnabled: Boolean(eventSyncToggle && eventSyncToggle.checked),
      upvoteQueueEnabled: Boolean(upvoteQueueToggle && upvoteQueueToggle.checked),
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (saveHostPolicyBtn) {
        saveHostPolicyBtn.disabled = false;
        saveHostPolicyBtn.textContent = t("saveHostPolicyBtn");
      }
      if (res.status >= 200 && res.status < 300) {
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = t("hostPolicySaved");
        loadRoomState();
      } else {
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = extractErrorMsg(
          res.body,
          t("errHostPolicyFallback", { room: rLabel, status: res.status })
        );
      }
    })
    .catch(function () {
      if (saveHostPolicyBtn) {
        saveHostPolicyBtn.disabled = false;
        saveHostPolicyBtn.textContent = t("saveHostPolicyBtn");
      }
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errHostPolicyNetwork");
    });
}

function normalizeAutoDjMode(raw) {
  var m = String(raw || "").toLowerCase().trim();
  if (m === "custom" || m === "off") return m;
  return "global";
}

function setRoomAutoDjMessage(kind, text) {
  if (!roomAutoDjMsg) return;
  if (!text) {
    roomAutoDjMsg.className = "msg hidden";
    roomAutoDjMsg.classList.add("hidden");
    roomAutoDjMsg.textContent = "";
    return;
  }
  roomAutoDjMsg.className = "msg " + (kind || "info");
  roomAutoDjMsg.classList.remove("hidden");
  roomAutoDjMsg.textContent = text;
}

function syncRoomAutoDjCustomVisibility() {
  if (!roomAutoDjCustomFields) return;
  var selectedMode = roomAutoDjModeSelect ? normalizeAutoDjMode(roomAutoDjModeSelect.value) : roomAutoDjMode;
  roomAutoDjCustomFields.classList.toggle("hidden", selectedMode !== "custom");
}

function populateAutoDjPresets() {
  if (!roomAutoDjPresetSelect) return;
  var prevVal = String(roomAutoDjPresetSelect.value || "");
  clearNode(roomAutoDjPresetSelect);
  var opt0 = document.createElement("option");
  opt0.value = "";
  opt0.textContent = t("roomAutoDjPresetPlaceholder");
  roomAutoDjPresetSelect.appendChild(opt0);
  for (var i = 0; i < radioCuratedPresets.length; i++) {
    var st = radioCuratedPresets[i];
    var stUrl = String((st && st.url) || "").trim();
    var stName = String((st && (st.name || st.title)) || "").trim();
    if (!stUrl || !stName) continue;
    var opt = document.createElement("option");
    opt.value = stUrl;
    var extra = String((st.genre || st.tags || "")).trim();
    opt.textContent = extra ? (stName + " (" + extra + ")") : stName;
    roomAutoDjPresetSelect.appendChild(opt);
  }
  if (prevVal) {
    roomAutoDjPresetSelect.value = prevVal;
  }
}

function computeEffectiveAutoDjActive() {
  if (roomAutoDjMode === "off") return false;
  if (roomAutoDjMode === "custom") return Boolean(roomAutoDjUrl);
  return Boolean(roomAutoDjActive || globalAutoDjEnabled);
}

function renderRoomAutoDjState() {
  var mode = normalizeAutoDjMode(roomAutoDjMode);
  var isActive = computeEffectiveAutoDjActive();
  var effectiveTitle = String(
    roomAutoDjEffectiveTitle
    || (mode === "custom" ? (roomAutoDjTitle || roomAutoDjUrl) : globalAutoDjDefaultTitle)
    || "24/7 Auto-DJ"
  ).trim();

  if (roomAutoDjBadge) {
    if (isActive) {
      roomAutoDjBadge.className = "room-label-tag room-autodj-badge";
      roomAutoDjBadge.classList.remove("hidden");
      roomAutoDjBadge.classList.remove("is-off");
      roomAutoDjBadge.textContent = t("roomAutoDjBadgeActive", { title: effectiveTitle });
    } else if (mode === "off") {
      roomAutoDjBadge.className = "room-label-tag room-autodj-badge is-off";
      roomAutoDjBadge.classList.remove("hidden");
      roomAutoDjBadge.classList.add("is-off");
      roomAutoDjBadge.textContent = t("roomAutoDjBadgeOff");
    } else {
      roomAutoDjBadge.className = "room-label-tag room-autodj-badge hidden";
      roomAutoDjBadge.classList.add("hidden");
      roomAutoDjBadge.classList.remove("is-off");
      roomAutoDjBadge.textContent = "";
    }
  }

  if (roomAutoDjStatePill) {
    if (isActive) {
      roomAutoDjStatePill.className = "pill radio";
      roomAutoDjStatePill.textContent = t("roomAutoDjStateActive");
    } else if (mode === "off") {
      roomAutoDjStatePill.className = "pill branding-none";
      roomAutoDjStatePill.textContent = t("roomAutoDjStateOff");
    } else {
      roomAutoDjStatePill.className = "pill";
      roomAutoDjStatePill.textContent = t("roomAutoDjStateStandby");
    }
  }

  if (roomAutoDjWrap) {
    roomAutoDjWrap.classList.toggle("hidden", !roomsEnabled);
  }
  var blocked = isRoomControlBlocked();
  if (roomAutoDjModeSelect && (!document.activeElement || document.activeElement !== roomAutoDjModeSelect)) {
    roomAutoDjModeSelect.value = mode;
  }
  if (roomAutoDjModeSelect) {
    roomAutoDjModeSelect.disabled = blocked || roomAutoDjBusy;
  }
  if (roomAutoDjPresetSelect) {
    roomAutoDjPresetSelect.disabled = blocked || roomAutoDjBusy;
  }
  if (roomAutoDjUrlInput && (!document.activeElement || document.activeElement !== roomAutoDjUrlInput)) {
    roomAutoDjUrlInput.value = roomAutoDjUrl;
  }
  if (roomAutoDjUrlInput) {
    roomAutoDjUrlInput.disabled = blocked || roomAutoDjBusy;
  }
  if (roomAutoDjTitleInput && (!document.activeElement || document.activeElement !== roomAutoDjTitleInput)) {
    roomAutoDjTitleInput.value = roomAutoDjTitle;
  }
  if (roomAutoDjTitleInput) {
    roomAutoDjTitleInput.disabled = blocked || roomAutoDjBusy;
  }
  if (roomAutoDjSaveBtn) {
    roomAutoDjSaveBtn.disabled = blocked || roomAutoDjBusy;
    if (!roomAutoDjBusy) {
      roomAutoDjSaveBtn.textContent = t("roomAutoDjSaveBtn");
    }
  }
  if (roomAutoDjOffBtn) {
    roomAutoDjOffBtn.disabled = blocked || roomAutoDjBusy || mode === "off";
    if (!roomAutoDjBusy) {
      roomAutoDjOffBtn.textContent = t("roomAutoDjOffBtn");
    }
  }
  syncRoomAutoDjCustomVisibility();
}

function applyAutoDjMetaUpdate(opts) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var feedbackEl = (opts && opts.feedbackEl) || roomAutoDjMsg;
  var triggerBtn = (opts && opts.triggerBtn) || null;
  var nextMode = normalizeAutoDjMode(opts && opts.mode);
  var nextUrl = String((opts && opts.url) || "").trim();
  var nextTitle = String((opts && opts.title) || "").trim();
  var startNow = Boolean(opts && opts.startNow !== false);

  function showFeedback(kind, txt) {
    if (feedbackEl === roomAutoDjMsg) {
      setRoomAutoDjMessage(kind, txt);
    } else if (feedbackEl) {
      feedbackEl.className = "msg " + (kind || "info");
      feedbackEl.textContent = txt;
    }
  }

  if (!roomsEnabled) {
    showFeedback("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    showFeedback("err", t("errRoomShutdown"));
    return;
  }
  if (nextMode === "custom") {
    var normUrl = normalizeMediaUrl(nextUrl);
    if (!normUrl) {
      showFeedback("err", t("errAutoDjUrlRequired"));
      return;
    }
    nextUrl = normUrl;
  }

  var payload = {
    autoDjMode: nextMode,
    pin: getCleanPin()
  };
  if (nextMode === "custom") {
    payload.autoDjUrl = nextUrl;
    payload.autoDjTitle = nextTitle.slice(0, 160);
    payload.autoDjStartNow = startNow;
  } else if (nextMode === "global") {
    payload.autoDjUrl = "";
    payload.autoDjTitle = "";
    payload.autoDjStartNow = startNow;
  }

  roomAutoDjBusy = true;
  renderRoomAutoDjState();
  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = t("btnSaving");
  }
  showFeedback("info", t("msgAutoDjSaving", { room: rLabel }));

  function restoreRadioAutoDjBtn() {
    if (!triggerBtn) return;
    triggerBtn.disabled = false;
    var role = triggerBtn.getAttribute ? triggerBtn.getAttribute("data-role") : "";
    if (role === "radio-set-autodj") {
      triggerBtn.textContent = t("btnSetAutoDj");
    } else if (triggerBtn === roomAutoDjSaveBtn) {
      triggerBtn.textContent = t("roomAutoDjSaveBtn");
    } else if (triggerBtn === roomAutoDjOffBtn) {
      triggerBtn.textContent = t("roomAutoDjOffBtn");
    }
  }

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomAutoDjBusy = false;
      if (res.status >= 200 && res.status < 300) {
        var body = res.body || {};
        roomAutoDjMode = normalizeAutoDjMode(body.autoDjMode || nextMode);
        roomAutoDjUrl = String(body.autoDjUrl !== undefined ? body.autoDjUrl : (nextMode === "custom" ? nextUrl : "")).trim();
        roomAutoDjTitle = String(body.autoDjTitle !== undefined ? body.autoDjTitle : (nextMode === "custom" ? nextTitle : "")).trim();
        roomAutoDjActive = typeof body.autoDjActive === "boolean"
          ? body.autoDjActive
          : (roomAutoDjMode === "custom" ? Boolean(roomAutoDjUrl) : (roomAutoDjMode === "global" && globalAutoDjEnabled));
        roomAutoDjEffectiveTitle = String(
          body.autoDjEffectiveTitle
          || (roomAutoDjMode === "custom" ? (roomAutoDjTitle || roomAutoDjUrl) : globalAutoDjDefaultTitle)
          || "24/7 Auto-DJ"
        ).trim();

        if (roomAutoDjMode === "off") {
          showFeedback("ok", t("msgAutoDjTurnedOff", { room: rLabel }));
        } else if (roomAutoDjMode === "custom") {
          showFeedback("ok", t("msgAutoDjSaved", { room: rLabel, title: roomAutoDjEffectiveTitle }));
        } else {
          showFeedback("ok", t("msgAutoDjGlobalSaved", { room: rLabel }));
        }

        if (triggerBtn && triggerBtn.getAttribute && triggerBtn.getAttribute("data-role") === "radio-set-autodj") {
          triggerBtn.textContent = t("btnAutoDjOk");
          setTimeout(restoreRadioAutoDjBtn, 1800);
        } else {
          restoreRadioAutoDjBtn();
        }

        if (body.state) {
          renderRoomQueue(body.state);
        } else {
          renderRoomAutoDjState();
          loadRoomState();
        }
      } else {
        restoreRadioAutoDjBtn();
        renderRoomAutoDjState();
        showFeedback(
          "err",
          extractErrorMsg(res.body, t("errAutoDjSaveFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomAutoDjBusy = false;
      restoreRadioAutoDjBtn();
      renderRoomAutoDjState();
      showFeedback("err", t("errAutoDjNetwork"));
    });
}

if (roomAutoDjModeSelect) {
  roomAutoDjModeSelect.addEventListener("change", function () {
    setRoomAutoDjMessage("", "");
    syncRoomAutoDjCustomVisibility();
  });
}
if (roomAutoDjPresetSelect) {
  roomAutoDjPresetSelect.addEventListener("change", function () {
    var chosenUrl = String(roomAutoDjPresetSelect.value || "").trim();
    if (!chosenUrl) return;
    var matched = null;
    for (var i = 0; i < radioCuratedPresets.length; i++) {
      if (String((radioCuratedPresets[i] && radioCuratedPresets[i].url) || "").trim() === chosenUrl) {
        matched = radioCuratedPresets[i];
        break;
      }
    }
    if (roomAutoDjModeSelect) {
      roomAutoDjModeSelect.value = "custom";
    }
    if (roomAutoDjUrlInput) {
      roomAutoDjUrlInput.value = chosenUrl;
    }
    if (roomAutoDjTitleInput && matched) {
      roomAutoDjTitleInput.value = String(matched.name || matched.title || "").trim();
    }
    setRoomAutoDjMessage("", "");
    syncRoomAutoDjCustomVisibility();
  });
}
if (roomAutoDjSaveBtn) {
  roomAutoDjSaveBtn.addEventListener("click", function () {
    var chosenMode = roomAutoDjModeSelect ? normalizeAutoDjMode(roomAutoDjModeSelect.value) : "global";
    applyAutoDjMetaUpdate({
      mode: chosenMode,
      url: roomAutoDjUrlInput ? roomAutoDjUrlInput.value : "",
      title: roomAutoDjTitleInput ? roomAutoDjTitleInput.value : "",
      startNow: true,
      feedbackEl: roomAutoDjMsg,
      triggerBtn: roomAutoDjSaveBtn
    });
  });
}
if (roomAutoDjOffBtn) {
  roomAutoDjOffBtn.addEventListener("click", function () {
    applyAutoDjMetaUpdate({
      mode: "off",
      url: "",
      title: "",
      startNow: false,
      feedbackEl: roomAutoDjMsg,
      triggerBtn: roomAutoDjOffBtn
    });
  });
}

function normalizeBrandingMode(raw) {
  var m = String(raw || "").toLowerCase().trim();
  if (m === "custom" || m === "none") return m;
  return "global";
}

function normalizeBrandingLayout(raw) {
  return String(raw || "").toLowerCase().trim() === "atlas2048" ? "atlas2048" : "single";
}

function normalizeVenueMode(raw) {
  var m = String(raw || "").toLowerCase().trim();
  for (var i = 0; i < STUDIO_VENUE_MODES.length; i++) {
    if (STUDIO_VENUE_MODES[i] === m) return m;
  }
  return "default";
}

function normalizeHexColor(raw) {
  var s = String(raw || "").trim();
  if (/^#[0-9a-fA-F]{6}$/.test(s)) return s.toUpperCase();
  return "";
}

function translateVenueMode(mode) {
  var m = normalizeVenueMode(mode);
  if (m === "club") return t("venueModeClub");
  if (m === "bar") return t("venueModeBar");
  if (m === "cinema") return t("venueModeCinema");
  if (m === "karaoke") return t("venueModeKaraoke");
  if (m === "panel") return t("venueModePanel");
  if (m === "expo") return t("venueModeExpo");
  return t("venueModeDefault");
}

function getStudioSlotHint(slot) {
  if (slot === "logo") return t("studioSlotLogoHint");
  if (slot === "banner") return t("studioSlotBannerHint");
  return t("studioSlotPosterHint");
}

function getStudioSlotEls(slot) {
  if (slot === "logo") {
    return {
      tile: studioTileLogo,
      img: studioPreviewLogo,
      empty: studioEmptyLogo,
      file: studioFileLogo,
      clearBtn: studioClearLogoBtn
    };
  }
  if (slot === "banner") {
    return {
      tile: studioTileBanner,
      img: studioPreviewBanner,
      empty: studioEmptyBanner,
      file: studioFileBanner,
      clearBtn: studioClearBannerBtn
    };
  }
  return {
    tile: studioTilePoster,
    img: studioPreviewPoster,
    empty: studioEmptyPoster,
    file: studioFilePoster,
    clearBtn: studioClearPosterBtn
  };
}

function hasStudioImageChanges() {
  for (var i = 0; i < STUDIO_SLOTS.length; i++) {
    var s = STUDIO_SLOTS[i];
    if (studioPendingSlots[s] || studioClearedSlots[s]) return true;
  }
  return false;
}

function resetStudioSlotDrafts() {
  studioPendingSlots = { logo: "", poster: "", banner: "" };
  studioPendingDataUrls = { logo: "", poster: "", banner: "" };
  studioClearedSlots = { logo: false, poster: false, banner: false };
  studioSlotBroken = { logo: false, poster: false, banner: false };
  for (var i = 0; i < STUDIO_SLOTS.length; i++) {
    var els = getStudioSlotEls(STUDIO_SLOTS[i]);
    if (els.file) {
      try { els.file.value = ""; } catch (_e) {}
    }
  }
}

function extractBase64FromDataUrl(dataUrl) {
  var result = String(dataUrl || "");
  var commaIdx = result.indexOf(",");
  return commaIdx >= 0 ? result.slice(commaIdx + 1).trim() : result.trim();
}

function estimateBase64Bytes(b64) {
  var len = String(b64 || "").length;
  return Math.floor(len * 0.75);
}

function isSupportedBrandingImageFile(file) {
  if (!file) return false;
  var mime = String(file.type || "").toLowerCase();
  var name = String(file.name || "").toLowerCase();
  return mime === "image/png"
    || mime === "image/jpeg"
    || /\.png$/i.test(name)
    || /\.jpe?g$/i.test(name);
}

function setRoomBrandingMessage(kind, text) {
  if (!roomBrandingMsg) return;
  if (!text) {
    roomBrandingMsg.className = "msg hidden";
    roomBrandingMsg.textContent = "";
    return;
  }
  roomBrandingMsg.className = "msg " + (kind || "info");
  roomBrandingMsg.textContent = text;
}

function clearRoomBrandingFileInput() {
  if (!roomBrandingFileInput) return;
  try {
    roomBrandingFileInput.value = "";
  } catch (_e) {}
}

function validateRoomBrandingFile(file) {
  if (!file) return t("errRoomBrandingNoFile");
  if (!isSupportedBrandingImageFile(file)) return t("errRoomBrandingType");
  if (typeof file.size === "number" && file.size > MAX_STUDIO_CLIENT_FILE_BYTES) {
    return t("errRoomBrandingSize");
  }
  return "";
}

function readAndPrepareStudioImage(file, slot, onReady, onError) {
  if (!file) {
    onError(t("errRoomBrandingNoFile"));
    return;
  }
  if (!isSupportedBrandingImageFile(file)) {
    onError(t("errRoomBrandingType"));
    return;
  }
  if (typeof file.size === "number" && file.size > MAX_STUDIO_CLIENT_FILE_BYTES) {
    onError(t("errRoomBrandingSize"));
    return;
  }
  if (typeof FileReader !== "function") {
    onError(t("errRoomBrandingRead"));
    return;
  }
  var mime = String(file.type || "").toLowerCase();
  var name = String(file.name || "").toLowerCase();
  var isPng = mime === "image/png" || /\.png$/i.test(name);
  var limits = STUDIO_SLOT_LIMITS[slot] || STUDIO_SLOT_LIMITS.poster;

  var reader = new FileReader();
  reader.onload = function () {
    var dataUrl = String(reader.result || "");
    var rawB64 = extractBase64FromDataUrl(dataUrl);
    if (!rawB64) {
      onError(t("errRoomBrandingRead"));
      return;
    }
    var estBytes = estimateBase64Bytes(rawB64);
    var rawFileOver = typeof file.size === "number" && file.size > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES;
    if (estBytes <= STUDIO_AUTO_RESIZE_THRESHOLD_BYTES && !rawFileOver) {
      onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
      return;
    }
    if (typeof Image !== "function" || typeof document === "undefined" || typeof document.createElement !== "function") {
      if (estBytes <= MAX_ROOM_BRANDING_BYTES) {
        onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
      } else {
        onError(t("errRoomBrandingSize"));
      }
      return;
    }

    setRoomBrandingMessage("info", t("studioResizingImage"));
    var img = new Image();
    img.onload = function () {
      try {
        var natW = Number(img.naturalWidth || img.width || 0);
        var natH = Number(img.naturalHeight || img.height || 0);
        if (natW <= 0 || natH <= 0) {
          onError(t("errRoomBrandingRead"));
          return;
        }
        var scale = Math.min(1, limits.maxW / natW, limits.maxH / natH);
        var targetW = Math.max(1, Math.round(natW * scale));
        var targetH = Math.max(1, Math.round(natH * scale));
        var canvas = document.createElement("canvas");
        if (!canvas || typeof canvas.getContext !== "function") {
          if (estBytes <= MAX_ROOM_BRANDING_BYTES) {
            onReady({ base64: rawB64, dataUrl: dataUrl, resized: false });
          } else {
            onError(t("errRoomBrandingSize"));
          }
          return;
        }
        canvas.width = targetW;
        canvas.height = targetH;
        var ctx = canvas.getContext("2d");
        if (!ctx) {
          onError(t("errRoomBrandingRead"));
          return;
        }
        var outUrl = "";
        var outB64 = "";
        if (slot === "logo" && isPng) {
          ctx.clearRect(0, 0, targetW, targetH);
          ctx.drawImage(img, 0, 0, targetW, targetH);
          outUrl = canvas.toDataURL("image/png");
          outB64 = extractBase64FromDataUrl(outUrl);
          if (estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
            var smallW = Math.max(1, Math.round(targetW * 0.65));
            var smallH = Math.max(1, Math.round(targetH * 0.65));
            canvas.width = smallW;
            canvas.height = smallH;
            ctx.clearRect(0, 0, smallW, smallH);
            ctx.drawImage(img, 0, 0, smallW, smallH);
            outUrl = canvas.toDataURL("image/png");
            outB64 = extractBase64FromDataUrl(outUrl);
          }
        }
        if (!outB64 || estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
          canvas.width = targetW;
          canvas.height = targetH;
          ctx.fillStyle = "#060911";
          ctx.fillRect(0, 0, targetW, targetH);
          ctx.drawImage(img, 0, 0, targetW, targetH);
          outUrl = canvas.toDataURL("image/jpeg", 0.86);
          outB64 = extractBase64FromDataUrl(outUrl);
          if (estimateBase64Bytes(outB64) > STUDIO_AUTO_RESIZE_THRESHOLD_BYTES) {
            outUrl = canvas.toDataURL("image/jpeg", 0.72);
            outB64 = extractBase64FromDataUrl(outUrl);
          }
          if (estimateBase64Bytes(outB64) > MAX_ROOM_BRANDING_BYTES) {
            var w2 = Math.max(1, Math.round(targetW * 0.6));
            var h2 = Math.max(1, Math.round(targetH * 0.6));
            canvas.width = w2;
            canvas.height = h2;
            ctx.fillStyle = "#060911";
            ctx.fillRect(0, 0, w2, h2);
            ctx.drawImage(img, 0, 0, w2, h2);
            outUrl = canvas.toDataURL("image/jpeg", 0.70);
            outB64 = extractBase64FromDataUrl(outUrl);
          }
        }
        if (!outB64 || estimateBase64Bytes(outB64) > MAX_ROOM_BRANDING_BYTES) {
          onError(t("errRoomBrandingSize"));
          return;
        }
        onReady({ base64: outB64, dataUrl: outUrl, resized: true });
      } catch (_canvasErr) {
        onError(t("errRoomBrandingRead"));
      }
    };
    img.onerror = function () {
      onError(t("errRoomBrandingRead"));
    };
    img.src = dataUrl;
  };
  reader.onerror = function () {
    onError(t("errRoomBrandingRead"));
  };
  reader.readAsDataURL(file);
}

function renderStudioLiveThemeBar() {
  if (!studioLiveThemeBar) return;
  var curVenue = normalizeVenueMode(studioVenueMode);
  var curColorA = normalizeHexColor(studioBrandColorA);
  var curColorB = normalizeHexColor(studioBrandColorB);
  var curTitle = (studioEventTitleInput && document.activeElement === studioEventTitleInput)
    ? String(studioEventTitleInput.value || "").trim().slice(0, 80)
    : studioEventTitle;
  var curTicker = (studioEventTickerInput && document.activeElement === studioEventTickerInput)
    ? String(studioEventTickerInput.value || "").trim().slice(0, 160)
    : studioEventTicker;
  var showBar = curVenue !== "default" || Boolean(curColorA || curColorB || curTitle || curTicker);
  studioLiveThemeBar.classList.toggle("hidden", !showBar);
  if (!showBar) return;
  if (studioLiveThemeBar.style) {
    studioLiveThemeBar.style.borderLeftColor = curColorA || "#38BDF8";
    if (curColorA && curColorB) {
      studioLiveThemeBar.style.backgroundImage = "linear-gradient(90deg, " + curColorA + "22, " + curColorB + "1A)";
    } else {
      studioLiveThemeBar.style.backgroundImage = "";
    }
  }
  if (studioLiveTitleText) {
    studioLiveTitleText.textContent = curTitle || translateVenueMode(curVenue);
  }
  if (studioLiveVenuePill) {
    studioLiveVenuePill.textContent = translateVenueMode(curVenue);
  }
  if (studioLiveTickerText) {
    studioLiveTickerText.textContent = curTicker;
    studioLiveTickerText.classList.toggle("hidden", !curTicker);
  }
}

function renderRoomBrandingState() {
  var enabled = roomsEnabled && !roomShutdown && roomBrandingEnabled;
  if (roomBrandingWrap) {
    roomBrandingWrap.classList.toggle("hidden", !roomBrandingEnabled);
  }
  var mode = normalizeBrandingMode(roomBrandingMode);
  var layout = normalizeBrandingLayout(roomBrandingLayout);
  var curVenue = normalizeVenueMode(studioVenueMode);
  var curColorA = normalizeHexColor(studioBrandColorA);
  var curColorB = normalizeHexColor(studioBrandColorB);
  var pendingImgChanges = hasStudioImageChanges();
  var hasThemeExtras = curVenue !== "default" || Boolean(curColorA || curColorB || studioEventTitle || studioEventTicker);

  if (studioLayoutBadge) {
    if (mode === "custom" && layout === "atlas2048") {
      studioLayoutBadge.classList.remove("hidden");
      studioLayoutBadge.textContent = t("studioLayoutAtlas");
    } else if (hasThemeExtras) {
      studioLayoutBadge.classList.remove("hidden");
      studioLayoutBadge.textContent = t("studioLayoutTheme");
    } else {
      studioLayoutBadge.classList.add("hidden");
      studioLayoutBadge.textContent = "";
    }
  }

  if (roomBrandingBadge) {
    if (mode === "custom") {
      roomBrandingBadge.className = "pill branding-custom";
      roomBrandingBadge.textContent = t("roomBrandingBadgeCustom");
    } else if (mode === "none") {
      roomBrandingBadge.className = "pill branding-none";
      roomBrandingBadge.textContent = t("roomBrandingBadgeNone");
    } else {
      roomBrandingBadge.className = "pill";
      roomBrandingBadge.textContent = t("roomBrandingBadgeGlobal");
    }
  }
  if (roomBrandingModeSelect) {
    roomBrandingModeSelect.value = mode;
    roomBrandingModeSelect.disabled = !enabled || roomBrandingBusy;
  }
  if (roomBrandingFileInput) {
    roomBrandingFileInput.disabled = !enabled || roomBrandingBusy;
  }
  if (roomBrandingUploadBtn) {
    roomBrandingUploadBtn.disabled = !enabled || roomBrandingBusy;
    if (!roomBrandingBusy) {
      roomBrandingUploadBtn.textContent = t("roomBrandingUploadBtn");
    }
  }
  var hasAnyRoomCustomization = mode !== "global"
    || roomHasCustomBranding
    || hasThemeExtras
    || pendingImgChanges;
  if (roomBrandingResetBtn) {
    roomBrandingResetBtn.disabled = !enabled || roomBrandingBusy || !hasAnyRoomCustomization;
    if (!roomBrandingBusy) {
      roomBrandingResetBtn.textContent = t("roomBrandingResetBtn");
    }
  }
  if (roomBrandingPinNote) {
    var showPinHint = roomBrandingRequirePin || roomPinProtected;
    roomBrandingPinNote.classList.toggle("hidden", !showPinHint);
    if (showPinHint) {
      roomBrandingPinNote.textContent = (roomBrandingRequirePin && !roomPinProtected)
        ? t("roomBrandingPinRequiredAdmin")
        : t("roomBrandingPinNotice");
    } else {
      roomBrandingPinNote.textContent = "";
    }
  }

  var roomId = getSelectedRoom();
  var previewUrl = "";
  if (mode === "custom" && roomBrandingVersion) {
    previewUrl = "/api/v1/rooms/" + roomId + "/branding/idle.jpg?v=" + encodeURIComponent(roomBrandingVersion);
  } else if (mode === "global" && globalIdleBrandingAvailable) {
    previewUrl = "/api/v1/branding/idle.jpg";
  }

  if (roomBrandingPreviewImg && roomBrandingPreviewEmpty) {
    if (previewUrl) {
      setPreviewImgSrc(roomBrandingPreviewImg, previewUrl);
      roomBrandingPreviewImg.classList.remove("hidden");
      roomBrandingPreviewEmpty.classList.add("hidden");
      if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.add("has-img");
    } else {
      setPreviewImgSrc(roomBrandingPreviewImg, "");
      roomBrandingPreviewImg.classList.add("hidden");
      roomBrandingPreviewEmpty.classList.remove("hidden");
      roomBrandingPreviewEmpty.textContent = mode === "none"
        ? t("roomBrandingPreviewHidden")
        : t("roomBrandingPreviewNone");
      if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.remove("has-img");
    }
  }

  for (var si = 0; si < STUDIO_SLOTS.length; si++) {
    var slot = STUDIO_SLOTS[si];
    var els = getStudioSlotEls(slot);
    var pendingUrl = studioPendingDataUrls[slot];
    var cleared = Boolean(studioClearedSlots[slot]);
    var serverSlotUrl = (!cleared && mode === "custom" && roomBrandingVersion && layout === "atlas2048" && !studioSlotBroken[slot])
      ? ("/api/v1/rooms/" + roomId + "/branding/slot/" + slot + "?v=" + encodeURIComponent(roomBrandingVersion))
      : "";
    var activeSlotSrc = pendingUrl || serverSlotUrl;

    if (els.file) els.file.disabled = !enabled || roomBrandingBusy;
    if (els.tile) {
      els.tile.classList.toggle("has-img", Boolean(activeSlotSrc));
      els.tile.classList.toggle("is-pending", Boolean(pendingUrl || cleared));
    }
    if (els.clearBtn) {
      els.clearBtn.classList.toggle("hidden", !activeSlotSrc);
      els.clearBtn.disabled = !enabled || roomBrandingBusy;
    }
    if (els.img && els.empty) {
      if (activeSlotSrc) {
        setPreviewImgSrc(els.img, activeSlotSrc);
        els.img.classList.remove("hidden");
        els.empty.classList.add("hidden");
      } else {
        setPreviewImgSrc(els.img, "");
        els.img.classList.add("hidden");
        els.empty.classList.remove("hidden");
        els.empty.textContent = cleared ? t("studioSlotCleared") : getStudioSlotHint(slot);
      }
    }
  }

  if (studioVenueChips && studioVenueChips.children) {
    for (var vi = 0; vi < studioVenueChips.children.length; vi++) {
      var vBtn = studioVenueChips.children[vi];
      if (!vBtn || !vBtn.getAttribute) continue;
      var vm = vBtn.getAttribute("data-venue-mode");
      if (!vm) continue;
      var isVAct = vm === curVenue;
      vBtn.classList.toggle("active", isVAct);
      if (typeof vBtn.setAttribute === "function") {
        vBtn.setAttribute("aria-pressed", isVAct ? "true" : "false");
      }
      vBtn.disabled = !enabled || roomBrandingBusy;
    }
  }

  if (studioColorAInput && (!document.activeElement || document.activeElement !== studioColorAInput)) {
    studioColorAInput.value = curColorA || "#00E5FF";
  }
  if (studioColorAInput) studioColorAInput.disabled = !enabled || roomBrandingBusy;
  if (studioColorAHex) studioColorAHex.textContent = curColorA || t("studioColorAuto");

  if (studioColorBInput && (!document.activeElement || document.activeElement !== studioColorBInput)) {
    studioColorBInput.value = curColorB || "#FF1FAD";
  }
  if (studioColorBInput) studioColorBInput.disabled = !enabled || roomBrandingBusy;
  if (studioColorBHex) studioColorBHex.textContent = curColorB || t("studioColorAuto");

  if (studioClearColorsBtn) {
    studioClearColorsBtn.disabled = !enabled || roomBrandingBusy || (!curColorA && !curColorB);
  }

  if (studioPaletteChips && studioPaletteChips.children) {
    for (var pi = 0; pi < studioPaletteChips.children.length; pi++) {
      var pBtn = studioPaletteChips.children[pi];
      if (!pBtn || !pBtn.getAttribute) continue;
      var pa = normalizeHexColor(pBtn.getAttribute("data-color-a"));
      var pb = normalizeHexColor(pBtn.getAttribute("data-color-b"));
      var isPAct = Boolean(curColorA && curColorB && curColorA === pa && curColorB === pb);
      pBtn.classList.toggle("active", isPAct);
      pBtn.disabled = !enabled || roomBrandingBusy;
    }
  }

  if (studioEventTitleInput && (!document.activeElement || document.activeElement !== studioEventTitleInput)) {
    studioEventTitleInput.value = studioEventTitle;
  }
  if (studioEventTitleInput) studioEventTitleInput.disabled = !enabled || roomBrandingBusy;

  if (studioEventTickerInput && (!document.activeElement || document.activeElement !== studioEventTickerInput)) {
    studioEventTickerInput.value = studioEventTicker;
  }
  if (studioEventTickerInput) studioEventTickerInput.disabled = !enabled || roomBrandingBusy;

  if (studioSaveThemeBtn) {
    studioSaveThemeBtn.disabled = !enabled || roomBrandingBusy;
    if (!roomBrandingBusy) {
      studioSaveThemeBtn.textContent = t("studioSaveThemeBtn");
    }
  }
  if (studioApplyAtlasBtn) {
    studioApplyAtlasBtn.disabled = !enabled || roomBrandingBusy;
    studioApplyAtlasBtn.classList.toggle("studio-apply-pending", pendingImgChanges);
    if (!roomBrandingBusy) {
      studioApplyAtlasBtn.textContent = t("studioApplyAtlasBtn");
    }
  }

  renderStudioLiveThemeBar();
}

if (roomBrandingPreviewImg) {
  roomBrandingPreviewImg.addEventListener("error", function () {
    setPreviewImgSrc(roomBrandingPreviewImg, "");
    roomBrandingPreviewImg.classList.add("hidden");
    if (roomBrandingPreviewBox) roomBrandingPreviewBox.classList.remove("has-img");
    if (roomBrandingPreviewEmpty) {
      roomBrandingPreviewEmpty.classList.remove("hidden");
      roomBrandingPreviewEmpty.textContent = normalizeBrandingMode(roomBrandingMode) === "none"
        ? t("roomBrandingPreviewHidden")
        : t("roomBrandingPreviewNone");
    }
  });
}

function submitRoomBrandingMode(nextMode) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var desired = normalizeBrandingMode(nextMode);
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    renderRoomBrandingState();
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    renderRoomBrandingState();
    return;
  }
  if (!roomBrandingEnabled) {
    setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
    renderRoomBrandingState();
    return;
  }
  if (desired === "custom" && !roomHasCustomBranding) {
    setRoomBrandingMessage("info", t("roomBrandingPickFilePrompt"));
    return;
  }
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (roomBrandingModeSelect) roomBrandingModeSelect.value = desired;
  setRoomBrandingMessage("info", t("roomBrandingModeSaving", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      brandingMode: desired,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || desired);
        if (res.body && typeof res.body.brandingVersion === "string") {
          roomBrandingVersion = res.body.brandingVersion;
        }
        if (res.body && typeof res.body.hasRoomBranding === "boolean") {
          roomHasCustomBranding = res.body.hasRoomBranding;
        }
        setRoomBrandingMessage("ok", t("roomBrandingModeSaved"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        setRoomBrandingMessage(
          "err",
          extractErrorMsg(res.body, t("errRoomBrandingModeFallback", { room: rLabel, status: res.status }))
        );
        renderRoomBrandingState();
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      setRoomBrandingMessage("err", t("errRoomBrandingModeNetwork"));
      renderRoomBrandingState();
    });
}

function uploadRoomBrandingPoster() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  if (!roomBrandingEnabled) {
    setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
    return;
  }
  var files = roomBrandingFileInput && roomBrandingFileInput.files;
  var file = files && files[0];
  readAndPrepareStudioImage(
    file,
    "poster",
    function (prepared) {
      roomBrandingBusy = true;
      renderRoomBrandingState();
      if (roomBrandingUploadBtn) {
        roomBrandingUploadBtn.textContent = t("roomBrandingUploading");
      }
      fetch("/api/v1/rooms/" + roomId + "/branding", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          imageBase64: prepared.base64,
          pin: getCleanPin()
        })
      })
        .then(readJsonSafe)
        .then(function (res) {
          roomBrandingBusy = false;
          if (res.status >= 200 && res.status < 300) {
            studioThemeTouched = false;
        roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "custom");
            roomBrandingLayout = normalizeBrandingLayout((res.body && res.body.brandingLayout) || "single");
            roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
            roomHasCustomBranding = true;
            clearRoomBrandingFileInput();
            setRoomBrandingMessage("ok", t("roomBrandingUploadedOk"));
            if (res.body && res.body.state) {
              renderRoomQueue(res.body.state);
            } else {
              renderRoomBrandingState();
              loadRoomState();
            }
          } else {
            renderRoomBrandingState();
            setRoomBrandingMessage(
              "err",
              extractErrorMsg(res.body, t("errRoomBrandingUploadFallback", { room: rLabel, status: res.status }))
            );
          }
        })
        .catch(function () {
          roomBrandingBusy = false;
          renderRoomBrandingState();
          setRoomBrandingMessage("err", t("errRoomBrandingUploadNetwork"));
        });
    },
    function (errMsg) {
      setRoomBrandingMessage("err", errMsg);
    }
  );
}

function buildStudioThemePayload() {
  var titleVal = studioEventTitleInput ? String(studioEventTitleInput.value || "").trim().slice(0, 80) : studioEventTitle;
  var tickerVal = studioEventTickerInput ? String(studioEventTickerInput.value || "").trim().slice(0, 160) : studioEventTicker;
  return {
    venueMode: normalizeVenueMode(studioVenueMode),
    brandColorA: normalizeHexColor(studioBrandColorA),
    brandColorB: normalizeHexColor(studioBrandColorB),
    eventTitle: titleVal,
    eventTicker: tickerVal,
    pin: getCleanPin()
  };
}

function saveStudioThemeMeta() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  if (!roomBrandingEnabled) {
    setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
    return;
  }
  var payload = buildStudioThemePayload();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioSaveThemeBtn) {
    studioSaveThemeBtn.textContent = t("btnSaving");
  }
  setRoomBrandingMessage("info", t("studioThemeSaving", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        studioThemeTouched = false;
        studioVenueMode = normalizeVenueMode((res.body && res.body.venueMode) || payload.venueMode);
        studioBrandColorA = normalizeHexColor((res.body && res.body.brandColorA !== undefined) ? res.body.brandColorA : payload.brandColorA);
        studioBrandColorB = normalizeHexColor((res.body && res.body.brandColorB !== undefined) ? res.body.brandColorB : payload.brandColorB);
        studioEventTitle = String((res.body && res.body.eventTitle !== undefined) ? res.body.eventTitle : payload.eventTitle).slice(0, 80);
        studioEventTicker = String((res.body && res.body.eventTicker !== undefined) ? res.body.eventTicker : payload.eventTicker).slice(0, 160);
        setRoomBrandingMessage("ok", t("studioThemeSavedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage(
          "err",
          extractErrorMsg(res.body, t("errStudioThemeFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioThemeNetwork"));
    });
}

function applyStudioAtlasAndTheme() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  if (!roomBrandingEnabled) {
    setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
    return;
  }
  if (!hasStudioImageChanges()) {
    saveStudioThemeMeta();
    return;
  }
  var payload = buildStudioThemePayload();
  if (studioPendingSlots.logo) payload.logoBase64 = studioPendingSlots.logo;
  if (studioPendingSlots.poster) payload.posterBase64 = studioPendingSlots.poster;
  if (studioPendingSlots.banner) payload.bannerBase64 = studioPendingSlots.banner;
  var clears = [];
  for (var i = 0; i < STUDIO_SLOTS.length; i++) {
    var sl = STUDIO_SLOTS[i];
    if (studioClearedSlots[sl] && !studioPendingSlots[sl]) {
      clears.push(sl);
    }
  }
  if (clears.length) {
    payload.clearSlots = clears;
  }

  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioApplyAtlasBtn) {
    studioApplyAtlasBtn.textContent = t("studioAtlasApplying");
  }
  setRoomBrandingMessage("info", t("studioAtlasSaving", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/branding/atlas", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        studioThemeTouched = false;
        roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "custom");
        roomBrandingLayout = normalizeBrandingLayout((res.body && res.body.brandingLayout) || "atlas2048");
        roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
        roomHasCustomBranding = roomBrandingMode === "custom" && Boolean(roomBrandingVersion);
        studioThemeTouched = false;
        studioVenueMode = normalizeVenueMode((res.body && res.body.venueMode) || payload.venueMode);
        studioBrandColorA = normalizeHexColor((res.body && res.body.brandColorA !== undefined) ? res.body.brandColorA : payload.brandColorA);
        studioBrandColorB = normalizeHexColor((res.body && res.body.brandColorB !== undefined) ? res.body.brandColorB : payload.brandColorB);
        studioEventTitle = String((res.body && res.body.eventTitle !== undefined) ? res.body.eventTitle : payload.eventTitle).slice(0, 80);
        studioEventTicker = String((res.body && res.body.eventTicker !== undefined) ? res.body.eventTicker : payload.eventTicker).slice(0, 160);
        resetStudioSlotDrafts();
        setRoomBrandingMessage("ok", t("studioAtlasAppliedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage(
          "err",
          extractErrorMsg(res.body, t("errStudioAtlasFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioAtlasNetwork"));
    });
}

function handleStudioSlotFilePick(slot) {
  var els = getStudioSlotEls(slot);
  var files = els.file && els.file.files;
  var file = files && files[0];
  if (!file) return;
  readAndPrepareStudioImage(
    file,
    slot,
    function (prepared) {
      studioPendingSlots[slot] = prepared.base64;
      studioPendingDataUrls[slot] = prepared.dataUrl;
      studioClearedSlots[slot] = false;
      studioSlotBroken[slot] = false;
      setRoomBrandingMessage("info", prepared.resized ? t("studioImageResizedOk") : t("studioImageReadyOk"));
      renderRoomBrandingState();
    },
    function (errMsg) {
      if (els.file) {
        try { els.file.value = ""; } catch (_e) {}
      }
      setRoomBrandingMessage("err", errMsg);
    }
  );
}

function clearStudioSlot(slot) {
  var els = getStudioSlotEls(slot);
  if (els.file) {
    try { els.file.value = ""; } catch (_e) {}
  }
  if (studioPendingSlots[slot]) {
    studioPendingSlots[slot] = "";
    studioPendingDataUrls[slot] = "";
    setRoomBrandingMessage("", "");
  } else if (normalizeBrandingMode(roomBrandingMode) === "custom" && normalizeBrandingLayout(roomBrandingLayout) === "atlas2048" && !studioSlotBroken[slot]) {
    studioClearedSlots[slot] = true;
    setRoomBrandingMessage("info", t("studioSlotMarkedClear"));
  }
  renderRoomBrandingState();
}

function resetRoomBrandingToGlobal() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  if (!roomBrandingEnabled) {
    setRoomBrandingMessage("err", t("errRoomBrandingDisabled"));
    return;
  }
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (roomBrandingResetBtn) {
    roomBrandingResetBtn.textContent = t("roomBrandingResetting");
  }

  var pinVal = getCleanPin();
  var delUrl = "/api/v1/rooms/" + roomId + "/branding?mode=global&pin=" + encodeURIComponent(pinVal);
  var headers = {};
  if (pinVal) {
    headers["X-Room-Pin"] = pinVal;
  }
  fetch(delUrl, {
    method: "DELETE",
    headers: headers
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        studioThemeTouched = false;
        roomBrandingMode = normalizeBrandingMode((res.body && res.body.brandingMode) || "global");
        roomBrandingLayout = "single";
        roomBrandingVersion = String((res.body && res.body.brandingVersion) || "");
        roomHasCustomBranding = false;
        studioThemeTouched = false;
  lastRoomStateFingerprint = "";
  lastRoomFetchAtMs = 0;
  studioVenueMode = "default";
        studioBrandColorA = "";
        studioBrandColorB = "";
        studioEventTitle = "";
        studioEventTicker = "";
        if (studioEventTitleInput) studioEventTitleInput.value = "";
        if (studioEventTickerInput) studioEventTickerInput.value = "";
        resetStudioSlotDrafts();
        clearRoomBrandingFileInput();
        setRoomBrandingMessage("ok", t("roomBrandingResetOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage(
          "err",
          extractErrorMsg(res.body, t("errRoomBrandingResetFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errRoomBrandingResetNetwork"));
    });
}

if (roomBrandingModeSelect) {
  roomBrandingModeSelect.addEventListener("change", function () {
    submitRoomBrandingMode(roomBrandingModeSelect.value);
  });
}
if (roomBrandingFileInput) {
  roomBrandingFileInput.addEventListener("change", function () {
    var files = roomBrandingFileInput.files;
    var file = files && files[0];
    if (!file) {
      setRoomBrandingMessage("", "");
      return;
    }
    var err = validateRoomBrandingFile(file);
    if (err) {
      setRoomBrandingMessage("err", err);
    } else {
      setRoomBrandingMessage("", "");
    }
  });
}
if (roomBrandingUploadBtn) {
  roomBrandingUploadBtn.addEventListener("click", uploadRoomBrandingPoster);
}
if (roomBrandingResetBtn) {
  roomBrandingResetBtn.addEventListener("click", resetRoomBrandingToGlobal);
}
if (studioSaveThemeBtn) {
  studioSaveThemeBtn.addEventListener("click", saveStudioThemeMeta);
}
if (studioApplyAtlasBtn) {
  studioApplyAtlasBtn.addEventListener("click", applyStudioAtlasAndTheme);
}
if (studioFileLogo) {
  studioFileLogo.addEventListener("change", function () { handleStudioSlotFilePick("logo"); });
}
if (studioFilePoster) {
  studioFilePoster.addEventListener("change", function () { handleStudioSlotFilePick("poster"); });
}
if (studioFileBanner) {
  studioFileBanner.addEventListener("change", function () { handleStudioSlotFilePick("banner"); });
}
if (studioClearLogoBtn) {
  studioClearLogoBtn.addEventListener("click", function () { clearStudioSlot("logo"); });
}
if (studioClearPosterBtn) {
  studioClearPosterBtn.addEventListener("click", function () { clearStudioSlot("poster"); });
}
if (studioClearBannerBtn) {
  studioClearBannerBtn.addEventListener("click", function () { clearStudioSlot("banner"); });
}
function bindStudioSlotImgError(imgEl, slot) {
  if (!imgEl) return;
  imgEl.addEventListener("error", function () {
    var activePreview = (imgEl.getAttribute && imgEl.getAttribute("data-preview-src")) || "";
    setPreviewImgSrc(imgEl, "");
    if (!studioPendingDataUrls[slot] && activePreview && !studioSlotBroken[slot]) {
      studioSlotBroken[slot] = true;
      renderRoomBrandingState();
    }
  });
}
bindStudioSlotImgError(studioPreviewLogo, "logo");
bindStudioSlotImgError(studioPreviewPoster, "poster");
bindStudioSlotImgError(studioPreviewBanner, "banner");

function normalizeDisplayEnum(field, raw) {
  var clean = String(raw || "").trim().toLowerCase();
  if (field === "visualizerMode") {
    if (clean === "spectrum" || clean === "radial" || clean === "wave" || clean === "synthwave" || clean === "plasma") return clean;
    return "inherit";
  }
  if (field === "lightshowPreset") {
    if (clean === "auto" || clean === "rave" || clean === "laser" || clean === "chill" || clean === "strobe" || clean === "off") return clean;
    return "inherit";
  }
  if (field === "stereoMode") {
    if (clean === "ou" || clean === "over-under" || clean === "overunder") clean = "over_under";
    if (clean === "2d" || clean === "sbs" || clean === "over_under") return clean;
    return "inherit";
  }
  if (field === "aspectMode") {
    if (clean === "16_9") clean = "16:9";
    else if (clean === "21_9") clean = "21:9";
    else if (clean === "4_3") clean = "4:3";
    else if (clean === "9_16") clean = "9:16";
    if (clean === "auto" || clean === "16:9" || clean === "21:9" || clean === "4:3" || clean === "9:16" || clean === "fill") return clean;
    return "inherit";
  }
  if (field === "ambilightPreset") {
    if (clean === "off" || clean === "subtle" || clean === "vivid") return clean;
    return "inherit";
  }
  return "inherit";
}

function setRoomDisplayMessage(kind, text) {
  if (!roomDisplayMsg) return;
  if (!text) {
    roomDisplayMsg.className = "msg hidden";
    roomDisplayMsg.textContent = "";
    return;
  }
  roomDisplayMsg.className = "msg " + kind;
  roomDisplayMsg.textContent = text;
}

function isDisplayControlLockedByPin() {
  return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length < 4);
}

function renderDisplayChipGroup(groupEl, field, activeVal, locked) {
  if (!groupEl || !groupEl.children) return;
  for (var i = 0; i < groupEl.children.length; i++) {
    var btn = groupEl.children[i];
    if (!btn || !btn.getAttribute) continue;
    var v = btn.getAttribute("data-display-val");
    if (!v) continue;
    var isAct = v === activeVal;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-pressed", isAct ? "true" : "false");
    btn.disabled = isRoomControlBlocked() || roomDisplayBusy || locked;
  }
}

function renderRoomDisplayControls() {
  if (roomDisplayStudioWrap) {
    roomDisplayStudioWrap.classList.toggle("hidden", !roomsEnabled);
  }
  var locked = isDisplayControlLockedByPin();
  if (roomDisplayPinNote) {
    roomDisplayPinNote.classList.toggle("hidden", !locked || roomShutdown);
    roomDisplayPinNote.textContent = (locked && !roomShutdown) ? t("roomDisplayPinNotice") : "";
  }
  var hasCustomDisplay = roomDisplayState.visualizerMode !== "inherit"
    || roomDisplayState.lightshowPreset !== "inherit"
    || roomDisplayState.stereoMode !== "inherit"
    || roomDisplayState.aspectMode !== "inherit"
    || roomDisplayState.ambilightPreset !== "inherit";
  if (roomDisplaySeqBadge) {
    if (roomDisplaySeq > 0 && hasCustomDisplay) {
      roomDisplaySeqBadge.classList.remove("hidden");
      roomDisplaySeqBadge.textContent = t("roomDisplaySeqBadge", { seq: roomDisplaySeq });
    } else {
      roomDisplaySeqBadge.classList.add("hidden");
      roomDisplaySeqBadge.textContent = "";
    }
  }
  renderDisplayChipGroup(displayVisChips, "visualizerMode", roomDisplayState.visualizerMode, locked);
  renderDisplayChipGroup(displayLightshowChips, "lightshowPreset", roomDisplayState.lightshowPreset, locked);
  renderDisplayChipGroup(displayAmbilightChips, "ambilightPreset", roomDisplayState.ambilightPreset, locked);
  renderDisplayChipGroup(displayStereoChips, "stereoMode", roomDisplayState.stereoMode, locked);
  renderDisplayChipGroup(displayAspectChips, "aspectMode", roomDisplayState.aspectMode, locked);
  if (roomDisplayResetBtn) {
    roomDisplayResetBtn.disabled = isRoomControlBlocked() || roomDisplayBusy || locked || !hasCustomDisplay;
    roomDisplayResetBtn.textContent = t("roomDisplayResetBtn");
  }
}

function submitRoomDisplayUpdate(patchObj, isReset) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomDisplayMessage("err", t("errRoomsDisabled"));
    renderRoomDisplayControls();
    return;
  }
  if (roomShutdown) {
    setRoomDisplayMessage("err", t("errRoomShutdown"));
    renderRoomDisplayControls();
    return;
  }
  if (isDisplayControlLockedByPin()) {
    setRoomDisplayMessage("err", t("roomDisplayPinNotice"));
    renderRoomDisplayControls();
    return;
  }
  var payload = { pin: getCleanPin() };
  var keys = ["visualizerMode", "lightshowPreset", "stereoMode", "aspectMode", "ambilightPreset"];
  for (var i = 0; i < keys.length; i++) {
    var k = keys[i];
    if (Object.prototype.hasOwnProperty.call(patchObj, k)) {
      payload[k] = normalizeDisplayEnum(k, patchObj[k]);
    }
  }
  roomDisplayBusy = true;
  renderRoomDisplayControls();
  setRoomDisplayMessage("info", t("roomDisplaySaving", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomDisplayBusy = false;
      if (res.status >= 200 && res.status < 300) {
        setRoomDisplayMessage("ok", isReset ? t("roomDisplayResetOk") : t("roomDisplaySavedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        renderRoomDisplayControls();
        setRoomDisplayMessage(
          "err",
          extractErrorMsg(res.body, t("errDisplaySaveFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomDisplayBusy = false;
      renderRoomDisplayControls();
      setRoomDisplayMessage("err", t("errDisplayNetwork"));
    });
}

function bindDisplayChipGroup(groupEl) {
  if (!groupEl) return;
  groupEl.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== groupEl && (!btn.getAttribute || !btn.getAttribute("data-display-val"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === groupEl || !btn.getAttribute) return;
    var field = btn.getAttribute("data-display-field");
    var val = btn.getAttribute("data-display-val");
    if (!field || !val) return;
    var patch = {};
    patch[field] = val;
    submitRoomDisplayUpdate(patch, false);
  });
}

bindDisplayChipGroup(displayVisChips);
bindDisplayChipGroup(displayLightshowChips);
bindDisplayChipGroup(displayAmbilightChips);
bindDisplayChipGroup(displayStereoChips);
bindDisplayChipGroup(displayAspectChips);
if (roomDisplayResetBtn) {
  roomDisplayResetBtn.addEventListener("click", function () {
    submitRoomDisplayUpdate({
      visualizerMode: "inherit",
      lightshowPreset: "inherit",
      stereoMode: "inherit",
      aspectMode: "inherit",
      ambilightPreset: "inherit"
    }, true);
  });
}
if (studioVenueChips) {
  studioVenueChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioVenueChips && (!btn.getAttribute || !btn.getAttribute("data-venue-mode"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioVenueChips || !btn.getAttribute) return;
    var nextVm = btn.getAttribute("data-venue-mode");
    if (!nextVm) return;
    studioThemeTouched = true;
    studioVenueMode = normalizeVenueMode(nextVm);
    renderRoomBrandingState();
  });
}
if (studioPaletteChips) {
  studioPaletteChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioPaletteChips && (!btn.getAttribute || !btn.getAttribute("data-color-a"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioPaletteChips || !btn.getAttribute) return;
    var ca = normalizeHexColor(btn.getAttribute("data-color-a"));
    var cb = normalizeHexColor(btn.getAttribute("data-color-b"));
    if (!ca || !cb) return;
    studioThemeTouched = true;
    studioBrandColorA = ca;
    studioBrandColorB = cb;
    if (studioColorAInput) studioColorAInput.value = ca;
    if (studioColorBInput) studioColorBInput.value = cb;
    renderRoomBrandingState();
  });
}
if (studioColorAInput) {
  studioColorAInput.addEventListener("input", function () {
    var hex = normalizeHexColor(studioColorAInput.value);
    if (hex) {
      studioThemeTouched = true;
      studioBrandColorA = hex;
      renderRoomBrandingState();
    }
  });
}
if (studioColorBInput) {
  studioColorBInput.addEventListener("input", function () {
    var hex = normalizeHexColor(studioColorBInput.value);
    if (hex) {
      studioThemeTouched = true;
      studioBrandColorB = hex;
      renderRoomBrandingState();
    }
  });
}
if (studioClearColorsBtn) {
  studioClearColorsBtn.addEventListener("click", function () {
    studioThemeTouched = true;
    studioBrandColorA = "";
    studioBrandColorB = "";
    renderRoomBrandingState();
  });
}
if (studioEventTitleInput) {
  studioEventTitleInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioEventTitle = String(studioEventTitleInput.value || "").slice(0, 80);
    renderStudioLiveThemeBar();
  });
}
if (studioEventTickerInput) {
  studioEventTickerInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioEventTicker = String(studioEventTickerInput.value || "").slice(0, 160);
    renderStudioLiveThemeBar();
  });
}

// ---- Creator Lockdown & Event Moderation / Group Rights ----
function normalizeModToggle(raw) {
  var s = String(raw || "").toLowerCase().trim();
  if (s === "on" || s === "true" || s === "1") return "on";
  if (s === "off" || s === "false" || s === "0") return "off";
  return "inherit";
}

function normalizeGroupControlMode(raw) {
  var s = String(raw || "").toLowerCase().trim();
  if (s === "open" || s === "staff_only" || s === "lead_only") return s;
  return "inherit";
}

function parseModNameLines(rawText, maxCount) {
  var seen = {};
  var out = [];
  var lines = String(rawText || "").split(/\r?\n/);
  for (var i = 0; i < lines.length; i++) {
    var cleaned = String(lines[i] || "").trim().slice(0, 64);
    if (!cleaned) continue;
    var key = cleaned.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(seen, key)) continue;
    seen[key] = true;
    out.push(cleaned);
    if (out.length >= maxCount) break;
  }
  return out;
}

function setModMessage(kind, text) {
  if (!modMsg) return;
  if (!text) {
    modMsg.className = "msg hidden";
    modMsg.textContent = "";
    return;
  }
  modMsg.className = "msg " + (kind || "info");
  modMsg.textContent = text;
}

function setRoomPushMessage(kind, text) {
  if (!roomPushMsg) return;
  if (!text) {
    roomPushMsg.className = "msg hidden";
    roomPushMsg.textContent = "";
    return;
  }
  roomPushMsg.className = "msg " + (kind || "info");
  roomPushMsg.textContent = text;
}

function showPortalPushToast(seq, text) {
  if (!portalPushToast || !portalPushToastText || !text) return;
  portalPushToastText.textContent = t("roomPushLivePrefix", { seq: seq, text: text });
  portalPushToast.classList.remove("hidden");
  if (pushToastTimer) clearTimeout(pushToastTimer);
  pushToastTimer = setTimeout(function () {
    if (portalPushToast) portalPushToast.classList.add("hidden");
  }, 12000);
}

if (portalPushToastCloseBtn) {
  portalPushToastCloseBtn.addEventListener("click", function () {
    if (pushToastTimer) {
      clearTimeout(pushToastTimer);
      pushToastTimer = null;
    }
    if (portalPushToast) portalPushToast.classList.add("hidden");
  });
}

function isModerationLockedByPin() {
  return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length < 4);
}

function applyMaintenanceFromPayload(data) {
  if (!data || typeof data !== "object") return;
  if (!Object.prototype.hasOwnProperty.call(data, "maintenanceActive")) return;
  maintenanceActive = Boolean(data.maintenanceActive);
  if (maintenanceActive) {
    var rawMsg = String(data.maintenanceMessage || "").trim().slice(0, 240);
    maintenanceMessage = rawMsg || DEFAULT_MAINTENANCE_MESSAGE;
    maintenanceStartedAtUnix = (typeof data.maintenanceStartedAtUnix === "number" && isFinite(data.maintenanceStartedAtUnix))
      ? Math.max(0, data.maintenanceStartedAtUnix)
      : 0;
    maintenanceExpiresAtUnix = (typeof data.maintenanceExpiresAtUnix === "number" && isFinite(data.maintenanceExpiresAtUnix))
      ? Math.max(0, data.maintenanceExpiresAtUnix)
      : 0;
  } else {
    maintenanceMessage = "";
    maintenanceStartedAtUnix = 0;
    maintenanceExpiresAtUnix = 0;
  }
}

function renderMaintenanceBanner() {
  var show = Boolean(maintenanceActive || maintenanceReconnecting);
  if (roomMaintenanceBanner) {
    roomMaintenanceBanner.classList.toggle("hidden", !show);
  }
  if (roomMaintenanceMessageText) {
    roomMaintenanceMessageText.textContent = maintenanceActive
      ? (maintenanceMessage || DEFAULT_MAINTENANCE_MESSAGE)
      : "";
  }
  if (roomMaintenanceReconnectText) {
    var showReconnect = Boolean(maintenanceReconnecting);
    roomMaintenanceReconnectText.classList.toggle("hidden", !showReconnect);
    roomMaintenanceReconnectText.textContent = showReconnect ? MAINTENANCE_RECONNECT_TEXT : "";
  }
}

function renderRoomShutdownState() {
  if (roomShutdownBanner) {
    roomShutdownBanner.classList.toggle("hidden", !roomShutdown);
  }
  if (roomShutdownBadge) {
    roomShutdownBadge.classList.toggle("hidden", !roomShutdown);
  }
  if (roomShutdownReasonText) {
    roomShutdownReasonText.textContent = roomShutdown
      ? (roomShutdownReason || t("roomShutdownDefaultReason"))
      : "";
  }
  var blocked = isRoomControlBlocked();
  if (setPinBtn) setPinBtn.disabled = blocked;
  if (roomLabelInput) roomLabelInput.disabled = blocked;
  if (saveRoomLabelBtn) saveRoomLabelBtn.disabled = blocked;
  if (hostOnlyToggle) hostOnlyToggle.disabled = blocked;
  if (guestMaxInput) guestMaxInput.disabled = blocked;
  if (eventSyncToggle) eventSyncToggle.disabled = blocked;
  if (upvoteQueueToggle) upvoteQueueToggle.disabled = blocked;
  if (saveHostPolicyBtn) saveHostPolicyBtn.disabled = blocked;
  if (directPlayNowBtn) directPlayNowBtn.disabled = blocked;
  if (directSendRoomBtn) directSendRoomBtn.disabled = blocked;
  if (sharedPlayNowBtn) sharedPlayNowBtn.disabled = blocked;
  if (sharedQueueBtn) sharedQueueBtn.disabled = blocked;
  if (clearRoomBtn) {
    var curCount = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
    clearRoomBtn.disabled = blocked || !curCount;
  }
  updateQueueActionLockState();
}

function renderRoomModerationControls() {
  if (roomModerationWrap) {
    roomModerationWrap.classList.toggle("hidden", !roomsEnabled);
  }
  if (roomPanicBadge) {
    roomPanicBadge.classList.toggle("hidden", roomPanicLockdown !== "on");
  }
  var locked = isModerationLockedByPin();
  if (modPinNote) {
    modPinNote.classList.toggle("hidden", !locked || roomShutdown);
    modPinNote.textContent = (locked && !roomShutdown) ? t("modPinNotice") : "";
  }
  if (roomModMatchBadge) {
    var isPlain = roomModMatchMode === "plain";
    roomModMatchBadge.textContent = isPlain ? t("roomModMatchPlain") : t("roomModMatchHash");
  }
  var totalRoster = roomStaffCount + roomVipCount + roomBlockedCount;
  if (roomModRosterCountBadge) {
    if (totalRoster > 0) {
      roomModRosterCountBadge.classList.remove("hidden");
      roomModRosterCountBadge.textContent = t("roomModRosterCounts", {
        staff: roomStaffCount,
        vip: roomVipCount,
        blocked: roomBlockedCount
      });
    } else {
      roomModRosterCountBadge.classList.add("hidden");
      roomModRosterCountBadge.textContent = "";
    }
  }
  var hasCustomMod = roomGroupControlMode !== "inherit"
    || roomSpawnProtection !== "inherit"
    || roomControlBoothLock !== "inherit"
    || roomPanicLockdown !== "inherit"
    || totalRoster > 0;
  if (roomModSeqBadge) {
    if (roomModerationSeq > 0 && hasCustomMod) {
      roomModSeqBadge.classList.remove("hidden");
      roomModSeqBadge.textContent = t("roomModSeqBadge", { seq: roomModerationSeq });
    } else {
      roomModSeqBadge.classList.add("hidden");
      roomModSeqBadge.textContent = "";
    }
  }
  if (modLastBroadcastBar) {
    if (roomBroadcastSeq > 0 && roomBroadcastText) {
      modLastBroadcastBar.classList.remove("hidden");
      modLastBroadcastBar.textContent = t("modLastBroadcastPrefix", { text: roomBroadcastText });
    } else {
      modLastBroadcastBar.classList.add("hidden");
      modLastBroadcastBar.textContent = "";
    }
  }
  if (modGroupControlSelect && (!document.activeElement || document.activeElement !== modGroupControlSelect)) {
    modGroupControlSelect.value = roomGroupControlMode;
  }
  if (modSpawnProtectionSelect && (!document.activeElement || document.activeElement !== modSpawnProtectionSelect)) {
    modSpawnProtectionSelect.value = roomSpawnProtection;
  }
  if (modControlBoothSelect && (!document.activeElement || document.activeElement !== modControlBoothSelect)) {
    modControlBoothSelect.value = roomControlBoothLock;
  }
  if (modPanicLockdownSelect && (!document.activeElement || document.activeElement !== modPanicLockdownSelect)) {
    modPanicLockdownSelect.value = roomPanicLockdown;
  }
  var ctrlDisabled = isRoomControlBlocked() || roomModBusy || locked;
  if (modGroupControlSelect) modGroupControlSelect.disabled = ctrlDisabled;
  if (modSpawnProtectionSelect) modSpawnProtectionSelect.disabled = ctrlDisabled;
  if (modControlBoothSelect) modControlBoothSelect.disabled = ctrlDisabled;
  if (modPanicLockdownSelect) modPanicLockdownSelect.disabled = ctrlDisabled;
  if (modStaffInput) modStaffInput.disabled = ctrlDisabled;
  if (modVipInput) modVipInput.disabled = ctrlDisabled;
  if (modBlockedInput) modBlockedInput.disabled = ctrlDisabled;
  if (modBroadcastInput) modBroadcastInput.disabled = ctrlDisabled;
  if (modBroadcastBtn) {
    modBroadcastBtn.disabled = ctrlDisabled;
    if (!roomModBusy) modBroadcastBtn.textContent = t("modBroadcastBtn");
  }
  if (roomPushBox) {
    roomPushBox.classList.toggle("hidden", !roomsEnabled);
  }
  if (roomPushSeqBadge) {
    if (roomBroadcastSeq > 0) {
      roomPushSeqBadge.classList.remove("hidden");
      roomPushSeqBadge.textContent = t("roomPushSeqPill", { seq: roomBroadcastSeq });
    } else {
      roomPushSeqBadge.classList.add("hidden");
      roomPushSeqBadge.textContent = "";
    }
  }
  if (roomPushLastBar) {
    if (roomBroadcastSeq > 0 && roomBroadcastText) {
      roomPushLastBar.classList.remove("hidden");
      roomPushLastBar.textContent = t("roomPushLastPrefix", { seq: roomBroadcastSeq, text: roomBroadcastText });
    } else {
      roomPushLastBar.classList.add("hidden");
      roomPushLastBar.textContent = "";
    }
  }
  if (roomPushInput) roomPushInput.disabled = ctrlDisabled;
  if (roomPushBtn) {
    roomPushBtn.disabled = ctrlDisabled;
    if (!roomModBusy) roomPushBtn.textContent = t("roomPushBtn");
  }
  var pushChips = roomPushBox ? roomPushBox.querySelectorAll(".room-push-chip") : [];
  for (var pcIdx = 0; pcIdx < pushChips.length; pcIdx++) {
    pushChips[pcIdx].disabled = ctrlDisabled;
  }
  if (modSaveBtn) {
    modSaveBtn.disabled = ctrlDisabled;
    if (!roomModBusy) modSaveBtn.textContent = t("modSaveBtn");
  }
  if (modResetBtn) {
    modResetBtn.disabled = ctrlDisabled;
    if (!roomModBusy) modResetBtn.textContent = t("modResetBtn");
  }
}

function submitRoomModeration(broadcastOnly) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setModMessage("err", t("errRoomsDisabled"));
    renderRoomModerationControls();
    return;
  }
  if (roomShutdown) {
    setModMessage("err", t("errRoomShutdown"));
    renderRoomModerationControls();
    return;
  }
  if (isModerationLockedByPin()) {
    setModMessage("err", t("modPinNotice"));
    renderRoomModerationControls();
    return;
  }
  var bText = modBroadcastInput ? String(modBroadcastInput.value || "").trim().slice(0, 120) : "";
  if (broadcastOnly && !bText) {
    setModMessage("err", t("errModBroadcastEmpty"));
    return;
  }
  var payload = { pin: getCleanPin() };
  if (broadcastOnly) {
    payload.broadcastText = bText;
  } else {
    payload.roomGroupControlMode = normalizeGroupControlMode(modGroupControlSelect ? modGroupControlSelect.value : "inherit");
    payload.roomSpawnProtection = normalizeModToggle(modSpawnProtectionSelect ? modSpawnProtectionSelect.value : "inherit");
    payload.roomControlBoothLock = normalizeModToggle(modControlBoothSelect ? modControlBoothSelect.value : "inherit");
    payload.roomPanicLockdown = normalizeModToggle(modPanicLockdownSelect ? modPanicLockdownSelect.value : "inherit");
    var staffVal = modStaffInput ? modStaffInput.value : "";
    var vipVal = modVipInput ? modVipInput.value : "";
    var blockedVal = modBlockedInput ? modBlockedInput.value : "";
    if (roomModMatchMode === "plain" || modListTouched.staff || String(staffVal || "").trim()) {
      payload.roomStaff = parseModNameLines(staffVal, 32);
    }
    if (roomModMatchMode === "plain" || modListTouched.vip || String(vipVal || "").trim()) {
      payload.roomVipAutoApprove = parseModNameLines(vipVal, 64);
    }
    if (roomModMatchMode === "plain" || modListTouched.blocked || String(blockedVal || "").trim()) {
      payload.roomBlockedUsers = parseModNameLines(blockedVal, 128);
    }
    if (bText) {
      payload.broadcastText = bText;
    }
  }
  roomModBusy = true;
  renderRoomModerationControls();
  if (broadcastOnly && modBroadcastBtn) {
    modBroadcastBtn.textContent = t("btnSending");
  } else if (!broadcastOnly && modSaveBtn) {
    modSaveBtn.textContent = t("btnSaving");
  }
  setModMessage("info", broadcastOnly ? t("modBroadcastSending", { room: rLabel }) : t("modSaving", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/moderation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomModBusy = false;
      if (res.status >= 200 && res.status < 300) {
        if (!broadcastOnly) {
          modListTouched = { staff: false, vip: false, blocked: false };
        }
        if (bText && modBroadcastInput) {
          modBroadcastInput.value = "";
        }
        setModMessage("ok", broadcastOnly ? t("modBroadcastSentOk") : t("modSavedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        renderRoomModerationControls();
        setModMessage(
          "err",
          extractErrorMsg(res.body, t("errModSaveFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomModBusy = false;
      renderRoomModerationControls();
      setModMessage("err", t("errModNetwork"));
    });
}

function resetRoomModeration() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setModMessage("err", t("errRoomsDisabled"));
    renderRoomModerationControls();
    return;
  }
  if (roomShutdown) {
    setModMessage("err", t("errRoomShutdown"));
    renderRoomModerationControls();
    return;
  }
  if (isModerationLockedByPin()) {
    setModMessage("err", t("modPinNotice"));
    renderRoomModerationControls();
    return;
  }
  roomModBusy = true;
  renderRoomModerationControls();
  if (modResetBtn) modResetBtn.textContent = t("roomBrandingResetting");
  setModMessage("info", t("modResetting", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/moderation/clear", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomModBusy = false;
      if (res.status >= 200 && res.status < 300) {
        if (modStaffInput) modStaffInput.value = "";
        if (modVipInput) modVipInput.value = "";
        if (modBlockedInput) modBlockedInput.value = "";
        if (modBroadcastInput) modBroadcastInput.value = "";
        modListTouched = { staff: false, vip: false, blocked: false };
        setModMessage("ok", t("modResetOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        renderRoomModerationControls();
        setModMessage(
          "err",
          extractErrorMsg(res.body, t("errModResetFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomModBusy = false;
      renderRoomModerationControls();
      setModMessage("err", t("errModResetNetwork"));
    });
}

if (modStaffInput) {
  modStaffInput.addEventListener("input", function () { modListTouched.staff = true; });
}
if (modVipInput) {
  modVipInput.addEventListener("input", function () { modListTouched.vip = true; });
}
if (modBlockedInput) {
  modBlockedInput.addEventListener("input", function () { modListTouched.blocked = true; });
}
if (modSaveBtn) {
  modSaveBtn.addEventListener("click", function () { submitRoomModeration(false); });
}
if (modBroadcastBtn) {
  modBroadcastBtn.addEventListener("click", function () { submitRoomModeration(true); });
}
function sendRoomPushNotification(customText) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    setRoomPushMessage("err", t("errRoomsDisabled"));
    renderRoomModerationControls();
    return;
  }
  if (roomShutdown) {
    setRoomPushMessage("err", t("errRoomShutdown"));
    renderRoomModerationControls();
    return;
  }
  if (isModerationLockedByPin()) {
    setRoomPushMessage("err", t("modPinNotice"));
    renderRoomModerationControls();
    return;
  }
  var raw = (typeof customText === "string" ? customText : (roomPushInput ? roomPushInput.value : "")) || "";
  var pText = String(raw).trim().slice(0, 120);
  if (!pText) {
    setRoomPushMessage("err", t("errRoomPushEmpty"));
    return;
  }
  roomModBusy = true;
  renderRoomModerationControls();
  if (roomPushBtn) roomPushBtn.textContent = t("btnSending");
  setRoomPushMessage("info", t("roomPushSending", { room: rLabel }));

  fetch("/api/v1/rooms/" + roomId + "/moderation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin(), broadcastText: pText })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomModBusy = false;
      if (res.status >= 200 && res.status < 300) {
        if (roomPushInput) roomPushInput.value = "";
        setRoomPushMessage("ok", t("roomPushSentOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        renderRoomModerationControls();
        setRoomPushMessage(
          "err",
          extractErrorMsg(res.body, t("errModSaveFallback", { room: rLabel, status: res.status }))
        );
      }
    })
    .catch(function () {
      roomModBusy = false;
      renderRoomModerationControls();
      setRoomPushMessage("err", t("errModNetwork"));
    });
}
if (roomPushBtn) {
  roomPushBtn.addEventListener("click", function () { sendRoomPushNotification(); });
}
if (roomPushInput) {
  roomPushInput.addEventListener("keydown", function (ev) {
    if (ev.key === "Enter") {
      ev.preventDefault();
      sendRoomPushNotification();
    }
  });
}
if (roomPushBox) {
  var pushPresetBtns = roomPushBox.querySelectorAll(".room-push-chip");
  for (var ppb = 0; ppb < pushPresetBtns.length; ppb++) {
    pushPresetBtns[ppb].addEventListener("click", function () {
      var idx = this.getAttribute("data-push-preset-idx");
      var presetMsg = idx === "0" ? t("roomPushPreset0") : (idx === "1" ? t("roomPushPreset1") : t("roomPushPreset2"));
      if (roomPushInput) {
        roomPushInput.value = presetMsg;
        roomPushInput.focus();
      }
    });
  }
}
if (modResetBtn) {
  modResetBtn.addEventListener("click", resetRoomModeration);
}
