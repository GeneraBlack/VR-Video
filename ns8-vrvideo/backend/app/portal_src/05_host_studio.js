
// ---- Host Security Gate & Show Safety ----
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
          if (stageRoomPinInput) stageRoomPinInput.value = cleanPin;
        }
        setHostGateMessage("ok", t("hostUnlockedOk"));
        updateHostGateUi();
        updateDspLockUi();
        updateStagePinBarUi();
        updateQueueActionLockState();
        if (typeof renderNowPlayingStage === "function") renderNowPlayingStage(lastRoomStateData);
        if (typeof renderReactionsState === "function") renderReactionsState();
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
        if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
        if (typeof renderStageMonitorBar === "function") renderStageMonitorBar();
        if (typeof renderProgramMixerState === "function") renderProgramMixerState();
        if (typeof startStageMonitorTicker === "function") startStageMonitorTicker();
        if (activeHostSubTab === "branding" && enableRoomBrandKits && typeof loadBrandKits === "function") {
          loadBrandKits({ silent: true });
        }
        if (activeHostSubTab === "mixer" && programMixerAvailable && typeof loadMixerStatus === "function") {
          loadMixerStatus({ silent: true });
        }
        if (typeof syncMixerPreviewPolling === "function") syncMixerPreviewPolling();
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
          if (stageRoomPinInput) stageRoomPinInput.value = desired;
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
    clearActivePinSession();
    if (typeof stopMixerPreviewPolling === "function") stopMixerPreviewPolling();
    if (typeof stopMixerPfl === "function") stopMixerPfl(true);
    if (typeof stopStageMonitorTicker === "function") stopStageMonitorTicker();
  });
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
        if (stageRoomPinInput) stageRoomPinInput.value = isActive ? desiredPin : "";
        pinActionMsg.className = "msg ok";
        pinActionMsg.textContent = isActive
          ? t("pinActive")
          : t("pinRemoved");
        pinRequiredNote.classList.toggle("hidden", !isActive);
        updateStagePinBarUi();
        updateQueueActionLockState();
        if (typeof renderNowPlayingStage === "function") renderNowPlayingStage(lastRoomStateData);
        if (typeof renderReactionsState === "function") renderReactionsState();
        renderRoomBrandingState();
        renderRoomDisplayControls();
        renderRoomModerationControls();
        if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
        if (typeof renderStageMonitorBar === "function") renderStageMonitorBar();
        if (typeof renderProgramMixerState === "function") renderProgramMixerState();
        if (typeof startStageMonitorTicker === "function") startStageMonitorTicker();
        if (activeHostSubTab === "branding" && enableRoomBrandKits && typeof loadBrandKits === "function") {
          loadBrandKits({ silent: true });
        }
        if (activeHostSubTab === "mixer" && programMixerAvailable && typeof loadMixerStatus === "function") {
          loadMixerStatus({ silent: true });
        }
        if (typeof syncMixerPreviewPolling === "function") syncMixerPreviewPolling();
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
if (roomAutoSkipToggle) roomAutoSkipToggle.addEventListener("change", submitAutoSkipToggle);
if (roomRepeatQueueToggle) {
  roomRepeatQueueToggle.addEventListener("change", function () {
    submitRoomExtraSettings({ repeatQueue: Boolean(roomRepeatQueueToggle.checked) });
  });
}
if (roomDiscordNowPlayingToggle) {
  roomDiscordNowPlayingToggle.addEventListener("change", function () {
    submitRoomExtraSettings({ discordNotifyNowPlaying: Boolean(roomDiscordNowPlayingToggle.checked) });
  });
}
if (roomVoteSkipSelect) {
  roomVoteSkipSelect.addEventListener("change", function () {
    var val = parseInt(roomVoteSkipSelect.value || "0", 10);
    var clean = (!isNaN(val) && val >= 2 && val <= 10) ? val : 0;
    submitRoomExtraSettings({ voteSkipThreshold: clean });
  });
}
if (clearRoomBtn) clearRoomBtn.addEventListener("click", clearRoomQueue);
refreshRoomBtn.addEventListener("click", loadRoomState);

function submitRoomExtraSettings(patchObj) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  var payload = Object.assign({ pin: getCleanPin() }, patchObj || {});
  fetch("/api/v1/rooms/" + roomId + "/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300) {
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.textContent = t("hostPolicySaved");
        }
        showPortalToast(t("hostPolicySaved"), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        var errTxt = extractErrorMsg(res.body, t("errHostPolicyFallback", { room: rLabel, status: res.status }));
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
        loadRoomState();
      }
    })
    .catch(function () {
      showPortalToast(t("errHostPolicyNetwork"), { kind: "err" });
    });
}

function submitAutoSkipToggle() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    if (roomAutoSkipToggle) roomAutoSkipToggle.checked = roomAutoSkipOnError;
    if (pinActionMsg) {
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errRoomsDisabled");
    }
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    if (roomAutoSkipToggle) roomAutoSkipToggle.checked = roomAutoSkipOnError;
    if (pinActionMsg) {
      pinActionMsg.className = "msg err";
      pinActionMsg.textContent = t("errRoomShutdown");
    }
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  var desired = Boolean(roomAutoSkipToggle && roomAutoSkipToggle.checked);
  if (roomAutoSkipToggle) roomAutoSkipToggle.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      autoSkipOnError: desired,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (roomAutoSkipToggle) roomAutoSkipToggle.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        roomAutoSkipOnError = (res.body && typeof res.body.autoSkipOnError === "boolean")
          ? res.body.autoSkipOnError
          : desired;
        if (roomAutoSkipToggle) roomAutoSkipToggle.checked = roomAutoSkipOnError;
        if (roomAutoSkipBadge) roomAutoSkipBadge.classList.toggle("hidden", !roomAutoSkipOnError);
        if (pinActionMsg) {
          pinActionMsg.className = "msg ok";
          pinActionMsg.textContent = t("hostPolicySaved");
        }
        showPortalToast(t("hostPolicySaved"), { kind: "ok" });
      } else {
        if (roomAutoSkipToggle) roomAutoSkipToggle.checked = roomAutoSkipOnError;
        var errTxt = extractErrorMsg(res.body, t("errHostPolicyFallback", { room: rLabel, status: res.status }));
        if (pinActionMsg) {
          pinActionMsg.className = "msg err";
          pinActionMsg.textContent = errTxt;
        }
        showPortalToast(errTxt, { kind: "err" });
      }
    })
    .catch(function () {
      if (roomAutoSkipToggle) {
        roomAutoSkipToggle.disabled = false;
        roomAutoSkipToggle.checked = roomAutoSkipOnError;
      }
      if (pinActionMsg) {
        pinActionMsg.className = "msg err";
        pinActionMsg.textContent = t("errHostPolicyNetwork");
      }
      showPortalToast(t("errHostPolicyNetwork"), { kind: "err" });
    });
}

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

  var vsRaw = parseInt((roomVoteSkipSelect && roomVoteSkipSelect.value) || "0", 10);
  var voteSkipVal = (!isNaN(vsRaw) && vsRaw >= 2 && vsRaw <= 10) ? vsRaw : 0;

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      hostOnlyControl: Boolean(hostOnlyToggle && hostOnlyToggle.checked),
      guestMaxItems: guestLimit,
      eventSyncEnabled: Boolean(eventSyncToggle && eventSyncToggle.checked),
      upvoteQueueEnabled: Boolean(upvoteQueueToggle && upvoteQueueToggle.checked),
      autoSkipOnError: Boolean(roomAutoSkipToggle && roomAutoSkipToggle.checked),
      repeatQueue: Boolean(roomRepeatQueueToggle && roomRepeatQueueToggle.checked),
      discordNotifyNowPlaying: Boolean(roomDiscordNowPlayingToggle && roomDiscordNowPlayingToggle.checked),
      voteSkipThreshold: voteSkipVal,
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
  if (slot === "logo" || slot === "partner1" || slot === "partner2" || slot === "partner3") {
    return t("studioSlotLogoHint");
  }
  if (slot === "banner") return t("studioSlotBannerHint");
  return t("studioSlotPosterHint");
}

function slotKeyToPascal(slot) {
  var s = String(slot || "poster");
  return s.charAt(0).toUpperCase() + s.slice(1);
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
  if (slot === "poster") {
    return {
      tile: studioTilePoster,
      img: studioPreviewPoster,
      empty: studioEmptyPoster,
      file: studioFilePoster,
      clearBtn: studioClearPosterBtn
    };
  }
  var p = slotKeyToPascal(slot);
  return {
    tile: typeof document !== "undefined" ? document.getElementById("studioTile" + p) : null,
    img: typeof document !== "undefined" ? document.getElementById("studioPreview" + p) : null,
    empty: typeof document !== "undefined" ? document.getElementById("studioEmpty" + p) : null,
    file: typeof document !== "undefined" ? document.getElementById("studioFile" + p) : null,
    clearBtn: typeof document !== "undefined" ? document.getElementById("studioClear" + p + "Btn") : null
  };
}

function hasStudioImageChanges() {
  for (var i = 0; i < STUDIO_ALL_SLOTS.length; i++) {
    var s = STUDIO_ALL_SLOTS[i];
    if (studioPendingSlots[s] || studioClearedSlots[s]) return true;
  }
  return false;
}

function resetStudioSlotDrafts() {
  studioPendingSlots = {};
  studioPendingDataUrls = {};
  studioClearedSlots = {};
  studioSlotBroken = {};
  for (var i = 0; i < STUDIO_ALL_SLOTS.length; i++) {
    var sk = STUDIO_ALL_SLOTS[i];
    studioPendingSlots[sk] = "";
    studioPendingDataUrls[sk] = "";
    studioClearedSlots[sk] = false;
    studioSlotBroken[sk] = false;
    var els = getStudioSlotEls(sk);
    if (els.file) {
      try { els.file.value = ""; } catch (_e) {}
    }
  }
}

// ---- White-Label Web-Remote Theme Engine ----
function parseHexColorRgb(hex) {
  var h = normalizeHexColor(hex);
  if (!h) return null;
  return {
    r: parseInt(h.slice(1, 3), 16),
    g: parseInt(h.slice(3, 5), 16),
    b: parseInt(h.slice(5, 7), 16)
  };
}

function rgbChannelToLinear(c) {
  var v = Math.max(0, Math.min(255, Number(c) || 0)) / 255;
  return v <= 0.03928 ? (v / 12.92) : Math.pow((v + 0.055) / 1.055, 2.4);
}

function calcRelativeLuminance(rgb) {
  if (!rgb) return 0;
  return 0.2126 * rgbChannelToLinear(rgb.r)
    + 0.7152 * rgbChannelToLinear(rgb.g)
    + 0.0722 * rgbChannelToLinear(rgb.b);
}

function mixRgbColor(rgbA, rgbB, tRatio) {
  var k = Math.max(0, Math.min(1, Number(tRatio) || 0));
  return {
    r: Math.round(rgbA.r + (rgbB.r - rgbA.r) * k),
    g: Math.round(rgbA.g + (rgbB.g - rgbA.g) * k),
    b: Math.round(rgbA.b + (rgbB.b - rgbA.b) * k)
  };
}

function rgbToHexStr(rgb) {
  function hex2(n) {
    var s = Math.max(0, Math.min(255, Math.round(Number(n) || 0))).toString(16);
    return s.length < 2 ? ("0" + s) : s;
  }
  return "#" + hex2(rgb.r) + hex2(rgb.g) + hex2(rgb.b);
}

function rgbToCssRgba(rgb, alpha) {
  return "rgba(" + rgb.r + ", " + rgb.g + ", " + rgb.b + ", " + String(alpha) + ")";
}

function guardAccentFillRgb(rgb) {
  var cur = { r: rgb.r, g: rgb.g, b: rgb.b };
  var white = { r: 255, g: 255, b: 255 };
  var slate = { r: 15, g: 23, b: 42 };
  for (var i = 0; i < 6; i++) {
    var lum = calcRelativeLuminance(cur);
    if (lum < 0.16) {
      cur = mixRgbColor(cur, white, 0.24);
    } else if (lum > 0.52) {
      cur = mixRgbColor(cur, slate, 0.24);
    } else {
      break;
    }
  }
  return cur;
}

function guardAccentTextRgb(rgb) {
  var cur = { r: rgb.r, g: rgb.g, b: rgb.b };
  var white = { r: 255, g: 255, b: 255 };
  for (var i = 0; i < 7; i++) {
    if (calcRelativeLuminance(cur) >= 0.44) break;
    cur = mixRgbColor(cur, white, 0.28);
  }
  return cur;
}

function clearWhiteLabelCssVars() {
  var rootStyle = (typeof document !== "undefined" && document && document.documentElement && document.documentElement.style)
    ? document.documentElement.style
    : null;
  var props = [
    "--accent", "--accent-hover", "--accent-text", "--accent-soft",
    "--border-focus", "--bg-glow-top", "--bg-glow-right", "--brand-b"
  ];
  if (rootStyle && typeof rootStyle.removeProperty === "function") {
    for (var i = 0; i < props.length; i++) {
      rootStyle.removeProperty(props[i]);
    }
  }
  if (typeof document !== "undefined" && document && document.body && document.body.classList) {
    document.body.classList.remove("is-white-label");
  }
}

function applyWhiteLabelTheme(state) {
  var hasObj = Boolean(state && typeof state === "object");
  var bMode = hasObj ? normalizeBrandingMode(state.brandingMode) : "global";
  if (!hasObj || bMode === "none") {
    clearWhiteLabelCssVars();
    whiteLabelLogoUrl = "";
    whiteLabelLogoBroken = false;
    if (heroBrandLogoImg) {
      setPreviewImgSrc(heroBrandLogoImg, "");
      heroBrandLogoImg.classList.add("hidden");
    }
    if (heroBrandSvg) heroBrandSvg.classList.remove("hidden");
    if (heroBrandMark && heroBrandMark.classList) heroBrandMark.classList.remove("has-brand-logo");
    if (heroEventTitlePill) {
      heroEventTitlePill.textContent = "";
      heroEventTitlePill.classList.add("hidden");
    }
    return;
  }

  var colA = normalizeHexColor(state.brandColorA);
  var colB = normalizeHexColor(state.brandColorB);
  var rootStyle = (typeof document !== "undefined" && document && document.documentElement && document.documentElement.style)
    ? document.documentElement.style
    : null;
  if (colA || colB) {
    var effA = colA || colB;
    var effB = colB || colA;
    var rgbA = parseHexColorRgb(effA);
    var rgbB = parseHexColorRgb(effB);
    if (rgbA && rgbB) {
      var fillRgb = guardAccentFillRgb(rgbA);
      var hoverRgb = mixRgbColor(fillRgb, { r: 10, g: 14, b: 23 }, 0.2);
      var textRgb = guardAccentTextRgb(rgbA);
      if (rootStyle && typeof rootStyle.setProperty === "function") {
        rootStyle.setProperty("--accent", rgbToHexStr(fillRgb));
        rootStyle.setProperty("--accent-hover", rgbToHexStr(hoverRgb));
        rootStyle.setProperty("--accent-text", rgbToHexStr(textRgb));
        rootStyle.setProperty("--accent-soft", rgbToCssRgba(rgbA, 0.16));
        rootStyle.setProperty("--border-focus", rgbToCssRgba(textRgb, 0.68));
        rootStyle.setProperty("--bg-glow-top", rgbToCssRgba(rgbA, 0.18));
        rootStyle.setProperty("--bg-glow-right", rgbToCssRgba(rgbB, 0.13));
        rootStyle.setProperty("--brand-b", effB);
      }
      if (typeof document !== "undefined" && document && document.body && document.body.classList) {
        document.body.classList.add("is-white-label");
      }
    }
  } else {
    clearWhiteLabelCssVars();
  }

  var bLayout = normalizeBrandingLayout(state.brandingLayout);
  var bVer = String(state.brandingVersion || "").trim();
  var roomId = getSelectedRoom();
  var nextLogo = (bMode === "custom" && bLayout === "atlas2048" && bVer)
    ? ("/api/v1/rooms/" + roomId + "/branding/slot/logo?v=" + encodeURIComponent(bVer))
    : "";
  if (nextLogo !== whiteLabelLogoUrl) {
    whiteLabelLogoUrl = nextLogo;
    whiteLabelLogoBroken = false;
  }
  var showLogo = Boolean(nextLogo && !whiteLabelLogoBroken);
  if (heroBrandLogoImg) {
    if (showLogo) {
      setPreviewImgSrc(heroBrandLogoImg, nextLogo);
      heroBrandLogoImg.classList.remove("hidden");
    } else {
      setPreviewImgSrc(heroBrandLogoImg, "");
      heroBrandLogoImg.classList.add("hidden");
    }
  }
  if (heroBrandSvg) heroBrandSvg.classList.toggle("hidden", showLogo);
  if (heroBrandMark && heroBrandMark.classList) {
    heroBrandMark.classList.toggle("has-brand-logo", showLogo);
  }

  var evTitle = String(state.eventTitle || "").trim().slice(0, 80);
  if (heroEventTitlePill) {
    if (evTitle) {
      heroEventTitlePill.textContent = evTitle;
      heroEventTitlePill.classList.remove("hidden");
    } else {
      heroEventTitlePill.textContent = "";
      heroEventTitlePill.classList.add("hidden");
    }
  }
}

if (heroBrandLogoImg) {
  heroBrandLogoImg.addEventListener("error", function () {
    whiteLabelLogoBroken = true;
    setPreviewImgSrc(heroBrandLogoImg, "");
    heroBrandLogoImg.classList.add("hidden");
    if (heroBrandSvg) heroBrandSvg.classList.remove("hidden");
    if (heroBrandMark && heroBrandMark.classList) heroBrandMark.classList.remove("has-brand-logo");
  });
}

// ---- Branding Studio v2 State Helpers ----
var lastHydratedV2Version = "";
var lastHydratedV2StateRef = null;
var studioV2Dirty = false;

function defaultSlotTransformObj(slot) {
  var isLogo = slot === "logo";
  return {
    fit: "contain",
    zoom: 1.0,
    offsetX: 0.0,
    offsetY: 0.0,
    padding: isLogo ? 36 : 0,
    autoTrim: isLogo
  };
}

function makeDefaultStudioV2Config() {
  return {
    fontStyle: "modern",
    frameStyle: "neon",
    logoBgMode: "studio",
    posterMode: "image",
    bannerMode: "image",
    slotTransforms: {
      logo: defaultSlotTransformObj("logo"),
      poster: defaultSlotTransformObj("poster"),
      banner: defaultSlotTransformObj("banner")
    },
    boardConfig: {
      lineupHeading: "",
      lineup: [],
      rulesHeading: "",
      rulesLines: [],
      qrUrl: "",
      qrLabel: "",
      partnersHeading: "",
      carouselSources: ["poster", "lineup", "info_qr", "auto"]
    },
    atmosphere: {
      signageEffect: "static",
      roomBrightnessPct: 127,
      neonIntensityPct: 127,
      fogDensityPct: 127,
      goboEnabled: false,
      goboRotate: false
    },
    sceneLayerMask: 0,
    sceneLayerOverrideMask: 0,
    carouselSlides: 0,
    carouselIntervalSec: 15,
    welcomeBannerEnabled: false,
    brandDropKind: "confetti",
    photoWallTileCount: 3
  };
}

function resetStudioV2Defaults() {
  studioV2Config = makeDefaultStudioV2Config();
  studioActiveTransformSlot = "logo";
  studioV2Dirty = false;
  lastHydratedV2Version = "";
  lastHydratedV2StateRef = null;
}

function clampStudioNum(val, minV, maxV, fallback) {
  var n = Number(val);
  if (!isFinite(n)) return fallback;
  return Math.max(minV, Math.min(maxV, n));
}

function clampStudioAtmoPct(val) {
  var n = Number(val);
  if (!isFinite(n) || Math.round(n) === 127) return 127;
  return Math.max(0, Math.min(100, Math.round(n)));
}

function normalizeSlotTransformObj(raw, slot) {
  var def = defaultSlotTransformObj(slot);
  var src = (raw && typeof raw === "object") ? raw : {};
  var fitRaw = String(src.fit || "").toLowerCase().trim();
  var fit = (fitRaw === "cover" || fitRaw === "blur_backdrop") ? fitRaw : "contain";
  return {
    fit: fit,
    zoom: clampStudioNum(src.zoom, 0.6, 1.5, def.zoom),
    offsetX: clampStudioNum(src.offsetX, -0.5, 0.5, def.offsetX),
    offsetY: clampStudioNum(src.offsetY, -0.5, 0.5, def.offsetY),
    padding: Math.round(clampStudioNum(src.padding, 0, 120, def.padding)),
    autoTrim: src.autoTrim !== undefined ? Boolean(src.autoTrim) : def.autoTrim
  };
}

function normalizeStudioV2Config(raw) {
  var def = makeDefaultStudioV2Config();
  var src = (raw && typeof raw === "object") ? raw : {};
  var rawTx = (src.slotTransforms && typeof src.slotTransforms === "object") ? src.slotTransforms : {};
  var rawBoard = (src.boardConfig && typeof src.boardConfig === "object") ? src.boardConfig : {};
  var rawAtmo = (src.atmosphere && typeof src.atmosphere === "object") ? src.atmosphere : {};

  var fontRaw = String(src.fontStyle || "").toLowerCase().trim();
  var fontStyle = (fontRaw === "cyber" || fontRaw === "lounge" || fontRaw === "bold") ? fontRaw : "modern";
  var frameRaw = String(src.frameStyle || "").toLowerCase().trim();
  var frameStyle = (frameRaw === "minimal" || frameRaw === "none") ? frameRaw : "neon";
  var bgRaw = String(src.logoBgMode || "").toLowerCase().trim();
  var logoBgMode = (bgRaw === "transparent" || bgRaw === "solid_dark" || bgRaw === "color_glow") ? bgRaw : "studio";
  var posterRaw = String(src.posterMode || "").toLowerCase().trim();
  var posterMode = (posterRaw === "lineup" || posterRaw === "info_qr" || posterRaw === "hybrid_qr" || posterRaw === "carousel")
    ? posterRaw
    : "image";
  var bannerRaw = String(src.bannerMode || "").toLowerCase().trim();
  var bannerMode = (bannerRaw === "auto_stage" || bannerRaw === "partners") ? bannerRaw : "image";
  var fxRaw = String(rawAtmo.signageEffect || "").toLowerCase().trim();
  var signageEffect = (fxRaw === "pulse" || fxRaw === "scanline" || fxRaw === "sweep" || fxRaw === "audiolink")
    ? fxRaw
    : "static";
  var dropRaw = String(src.brandDropKind || "").toLowerCase().trim();
  var brandDropKind = (dropRaw === "spark" || dropRaw === "burst") ? dropRaw : "confetti";

  var rawLineup = Array.isArray(rawBoard.lineup)
    ? rawBoard.lineup
    : (Array.isArray(rawBoard.lineupEntries) ? rawBoard.lineupEntries : []);
  var lineup = [];
  for (var li = 0; li < rawLineup.length && lineup.length < 8; li++) {
    var row = rawLineup[li];
    if (!row || typeof row !== "object") continue;
    lineup.push({
      time: String(row.time || "").slice(0, 24),
      act: String(row.act || "").slice(0, 64),
      active: Boolean(row.active)
    });
  }

  var rawRules = Array.isArray(rawBoard.rulesLines) ? rawBoard.rulesLines : [];
  var rulesLines = [];
  for (var ri = 0; ri < rawRules.length && rulesLines.length < 6; ri++) {
    var line = String(rawRules[ri] || "").trim().slice(0, 96);
    if (line) rulesLines.push(line);
  }

  var rawSources = Array.isArray(rawBoard.carouselSources)
    ? rawBoard.carouselSources
    : (Array.isArray(src.carouselSlides) ? src.carouselSlides : def.boardConfig.carouselSources);
  var carouselSources = [];
  for (var ci = 0; ci < 4; ci++) {
    var sv = String((rawSources && rawSources[ci]) || def.boardConfig.carouselSources[ci] || "auto").toLowerCase().trim();
    if (!sv) sv = "auto";
    carouselSources.push(sv);
  }

  var rawIntv = Number(src.carouselIntervalSec);
  var carouselIntervalSec = (rawIntv === 10 || rawIntv === 20 || rawIntv === 30) ? rawIntv : 15;
  var rawSlidesCount = Array.isArray(src.carouselSlides) ? src.carouselSlides.length : Number(src.carouselSlides);
  var carouselSlides = (rawSlidesCount === 2 || rawSlidesCount === 3 || rawSlidesCount === 4) ? rawSlidesCount : 0;
  var rawTiles = Number(src.photoWallTileCount);
  var photoWallTileCount = (rawTiles === 2 || rawTiles === 4 || rawTiles === 5) ? rawTiles : 3;

  return {
    fontStyle: fontStyle,
    frameStyle: frameStyle,
    logoBgMode: logoBgMode,
    posterMode: posterMode,
    bannerMode: bannerMode,
    slotTransforms: {
      logo: normalizeSlotTransformObj(rawTx.logo, "logo"),
      poster: normalizeSlotTransformObj(rawTx.poster, "poster"),
      banner: normalizeSlotTransformObj(rawTx.banner, "banner")
    },
    boardConfig: {
      lineupHeading: String(rawBoard.lineupHeading || "").slice(0, 48),
      lineup: lineup,
      rulesHeading: String(rawBoard.rulesHeading || "").slice(0, 48),
      rulesLines: rulesLines,
      qrUrl: String(rawBoard.qrUrl || "").slice(0, 300),
      qrLabel: String(rawBoard.qrLabel || "").slice(0, 48),
      partnersHeading: String(rawBoard.partnersHeading || "").slice(0, 48),
      carouselSources: carouselSources
    },
    atmosphere: {
      signageEffect: signageEffect,
      roomBrightnessPct: clampStudioAtmoPct(rawAtmo.roomBrightnessPct),
      neonIntensityPct: clampStudioAtmoPct(rawAtmo.neonIntensityPct),
      fogDensityPct: clampStudioAtmoPct(rawAtmo.fogDensityPct),
      goboEnabled: Boolean(rawAtmo.goboEnabled),
      goboRotate: Boolean(rawAtmo.goboRotate)
    },
    sceneLayerMask: Math.max(0, Math.min(255, Math.round(Number(src.sceneLayerMask) || 0))),
    sceneLayerOverrideMask: Math.max(0, Math.min(255, Math.round(Number(src.sceneLayerOverrideMask) || 0))),
    carouselSlides: carouselSlides,
    carouselIntervalSec: carouselIntervalSec,
    welcomeBannerEnabled: Boolean(src.welcomeBannerEnabled),
    brandDropKind: brandDropKind,
    photoWallTileCount: photoWallTileCount
  };
}

function hydrateStudioV2FromRoomState(data) {
  if (!data || typeof data !== "object") return;
  if (roomBrandingVersion !== lastHydratedV2Version) {
    lastHydratedV2Version = roomBrandingVersion;
    for (var bi = 0; bi < STUDIO_ALL_SLOTS.length; bi++) {
      studioSlotBroken[STUDIO_ALL_SLOTS[bi]] = false;
    }
  }
  if (typeof data.brandingMediaType === "string" && data.brandingMediaType) {
    roomBrandingMediaType = data.brandingMediaType;
  }
  if (typeof data.hasStingerJingle === "boolean") {
    roomHasStingerJingle = data.hasStingerJingle;
  }
  if (typeof data.brandDropSeq === "number" && isFinite(data.brandDropSeq)) {
    roomBrandDropSeq = Math.max(0, Math.floor(data.brandDropSeq));
  }
  if (typeof data.brandDropKind === "string" && data.brandDropKind) {
    var dk = data.brandDropKind.toLowerCase().trim();
    if (dk === "confetti" || dk === "spark" || dk === "burst") roomBrandDropKind = dk;
  }
  if (Array.isArray(data.sceneLayerLabels)) {
    roomSceneLayerLabels = data.sceneLayerLabels.slice(0, 8);
  }
  if (data !== lastHydratedV2StateRef && !studioThemeTouched) {
    lastHydratedV2StateRef = data;
    if (data.brandColorSurface !== undefined) {
      studioBrandColorSurface = normalizeHexColor(data.brandColorSurface);
    }
    if (data.brandingStudio && typeof data.brandingStudio === "object") {
      studioV2Config = normalizeStudioV2Config(data.brandingStudio);
    }
    studioV2Dirty = false;
  }
}

function getEffectiveSceneLayerLabels() {
  var out = [];
  for (var i = 0; i < 8; i++) {
    var lbl = String((roomSceneLayerLabels && roomSceneLayerLabels[i]) || (configSceneLayerLabels && configSceneLayerLabels[i]) || "").trim();
    out.push(lbl || t("studioLayerDefaultName", { n: i + 1 }));
  }
  return out;
}

function renderStudioLineupRows() {
  if (!studioLineupRows) return;
  clearNode(studioLineupRows);
  var enabled = roomsEnabled && !roomShutdown && roomBrandingEnabled && !roomBrandingBusy;
  var rows = (studioV2Config.boardConfig && Array.isArray(studioV2Config.boardConfig.lineup))
    ? studioV2Config.boardConfig.lineup
    : [];
  for (var i = 0; i < rows.length; i++) {
    (function (idx, entry) {
      var rowEl = document.createElement("div");
      rowEl.className = "studio-lineup-row";

      var timeIn = document.createElement("input");
      timeIn.type = "text";
      timeIn.maxLength = 16;
      timeIn.value = String(entry.time || "");
      timeIn.placeholder = t("studioLineupTimePlaceholder");
      timeIn.disabled = !enabled;
      timeIn.addEventListener("input", function () {
        studioThemeTouched = true;
        studioV2Dirty = true;
        entry.time = String(timeIn.value || "").slice(0, 16);
      });
      rowEl.appendChild(timeIn);

      var actIn = document.createElement("input");
      actIn.type = "text";
      actIn.maxLength = 48;
      actIn.value = String(entry.act || "");
      actIn.placeholder = t("studioLineupActPlaceholder");
      actIn.disabled = !enabled;
      actIn.addEventListener("input", function () {
        studioThemeTouched = true;
        studioV2Dirty = true;
        entry.act = String(actIn.value || "").slice(0, 48);
      });
      rowEl.appendChild(actIn);

      var actLbl = document.createElement("label");
      actLbl.className = "studio-lineup-active-lbl";
      actLbl.title = t("studioLineupActiveTitle");
      var actChk = document.createElement("input");
      actChk.type = "checkbox";
      actChk.checked = Boolean(entry.active);
      actChk.disabled = !enabled;
      actChk.addEventListener("change", function () {
        studioThemeTouched = true;
        studioV2Dirty = true;
        for (var k = 0; k < rows.length; k++) {
          rows[k].active = (k === idx) ? Boolean(actChk.checked) : false;
        }
        renderStudioLineupRows();
      });
      actLbl.appendChild(actChk);
      rowEl.appendChild(actLbl);

      var delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "sec danger sm queue-act-btn";
      delBtn.textContent = "\u2715";
      delBtn.disabled = !enabled;
      delBtn.addEventListener("click", function () {
        studioThemeTouched = true;
        studioV2Dirty = true;
        rows.splice(idx, 1);
        renderStudioLineupRows();
      });
      rowEl.appendChild(delBtn);

      studioLineupRows.appendChild(rowEl);
    })(i, rows[i]);
  }
  if (studioLineupAddBtn) {
    studioLineupAddBtn.disabled = !enabled || rows.length >= 8;
  }
}

function renderStudioSceneLayerChips() {
  if (!studioSceneLayerChips) return;
  clearNode(studioSceneLayerChips);
  var enabled = roomsEnabled && !roomShutdown && roomBrandingEnabled && !roomBrandingBusy;
  var labels = getEffectiveSceneLayerLabels();
  var mask = studioV2Config.sceneLayerMask || 0;
  var ovMask = studioV2Config.sceneLayerOverrideMask || 0;
  for (var i = 0; i < 8; i++) {
    (function (idx, name) {
      var bit = 1 << idx;
      var isOv = Boolean(ovMask & bit);
      var isOn = Boolean(mask & bit);
      var stateText = !isOv
        ? t("studioLayerStateInherit")
        : (isOn ? t("studioLayerStateOn") : t("studioLayerStateOff"));
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip studio-layer-chip" + (isOv ? (isOn ? " is-layer-on" : " is-layer-off") : "");
      btn.setAttribute("data-scene-layer", String(idx));
      btn.disabled = !enabled;

      var nameSpan = document.createElement("span");
      nameSpan.textContent = name;
      btn.appendChild(nameSpan);

      var stateSpan = document.createElement("span");
      stateSpan.className = "studio-layer-state";
      stateSpan.textContent = stateText;
      btn.appendChild(stateSpan);

      btn.addEventListener("click", function () {
        studioThemeTouched = true;
        var curOv = Boolean(studioV2Config.sceneLayerOverrideMask & bit);
        var curOn = Boolean(studioV2Config.sceneLayerMask & bit);
        if (!curOv) {
          studioV2Config.sceneLayerOverrideMask |= bit;
          studioV2Config.sceneLayerMask |= bit;
        } else if (curOn) {
          studioV2Config.sceneLayerMask &= (~bit & 0xFF);
        } else {
          studioV2Config.sceneLayerOverrideMask &= (~bit & 0xFF);
          studioV2Config.sceneLayerMask &= (~bit & 0xFF);
        }
        renderStudioSceneLayerChips();
        scheduleStudioLiveSync(140);
      });
      studioSceneLayerChips.appendChild(btn);
    })(i, labels[i]);
  }
}

function renderBrandKitsSelect() {
  if (studioBrandKitsDetails) {
    studioBrandKitsDetails.classList.toggle("hidden", !enableRoomBrandKits);
  }
  if (studioKitsCountPill) {
    studioKitsCountPill.textContent = String(studioBrandKits.length);
  }
  if (!studioBrandKitSelect) return;
  var prev = String(studioBrandKitSelect.value || "");
  clearNode(studioBrandKitSelect);
  var opt0 = document.createElement("option");
  opt0.value = "";
  opt0.textContent = t("studioBrandKitSelectPlaceholder");
  studioBrandKitSelect.appendChild(opt0);
  for (var i = 0; i < studioBrandKits.length; i++) {
    var kit = studioBrandKits[i];
    if (!kit || !kit.id) continue;
    var opt = document.createElement("option");
    opt.value = String(kit.id);
    var suffix = kit.venueMode && kit.venueMode !== "default" ? (" [" + translateVenueMode(kit.venueMode) + "]") : "";
    opt.textContent = String(kit.name || kit.id) + suffix;
    studioBrandKitSelect.appendChild(opt);
  }
  if (prev) studioBrandKitSelect.value = prev;
}

function renderStudioV2Controls(enabled, mode, layout, roomId) {
  var cfg = studioV2Config;
  var dis = !enabled || roomBrandingBusy;

  // Live Actions: Brand-Drop & HD Intro Stinger
  if (studioBrandDropKindSelect) {
    if (!document.activeElement || document.activeElement !== studioBrandDropKindSelect) {
      studioBrandDropKindSelect.value = cfg.brandDropKind || roomBrandDropKind || "confetti";
    }
    studioBrandDropKindSelect.disabled = dis;
  }
  if (studioBrandDropBtn) {
    studioBrandDropBtn.disabled = dis;
    if (!roomBrandingBusy) studioBrandDropBtn.textContent = t("studioBrandDropBtn");
  }
  if (studioStingerControlsWrap) {
    studioStingerControlsWrap.classList.toggle("hidden", !enableBrandStinger);
  }
  if (studioPlayStingerBtn) {
    studioPlayStingerBtn.disabled = dis;
    if (!roomBrandingBusy) studioPlayStingerBtn.textContent = t("studioPlayStingerBtn");
  }
  if (studioStingerUploadBtn) {
    studioStingerUploadBtn.disabled = dis;
    if (!roomBrandingBusy) studioStingerUploadBtn.textContent = t("studioStingerUploadBtn");
  }
  if (studioStingerClearBtn) {
    studioStingerClearBtn.classList.toggle("hidden", !roomHasStingerJingle);
    studioStingerClearBtn.disabled = dis;
  }
  if (studioStingerJingleBadge) {
    studioStingerJingleBadge.classList.toggle("hidden", !roomHasStingerJingle);
  }

  // Brand-Kits controls
  renderBrandKitsSelect();
  var hasKitSel = Boolean(studioBrandKitSelect && studioBrandKitSelect.value);
  if (studioBrandKitSelect) studioBrandKitSelect.disabled = dis;
  if (studioKitApplyBtn) {
    studioKitApplyBtn.disabled = dis || !hasKitSel;
    if (!roomBrandingBusy) studioKitApplyBtn.textContent = t("studioKitApplyBtn");
  }
  if (studioKitExportBtn) studioKitExportBtn.disabled = dis || !hasKitSel;
  if (studioKitImportBtn) studioKitImportBtn.disabled = dis;
  if (studioKitDeleteBtn) studioKitDeleteBtn.disabled = dis || !hasKitSel;
  if (studioKitNameInput) studioKitNameInput.disabled = dis;
  if (studioKitDescInput) studioKitDescInput.disabled = dis;
  if (studioKitSaveBtn) {
    studioKitSaveBtn.disabled = dis;
    if (!roomBrandingBusy) studioKitSaveBtn.textContent = t("studioKitSaveBtn");
  }

  // Extract Colors button
  var canExtractLogo = Boolean(
    studioPendingSlots.logo
    || (!studioClearedSlots.logo && mode === "custom" && layout === "atlas2048" && roomBrandingVersion && !studioSlotBroken.logo)
  );
  if (studioExtractColorsBtn) {
    studioExtractColorsBtn.disabled = dis || !canExtractLogo;
    if (!roomBrandingBusy) studioExtractColorsBtn.textContent = t("studioExtractColorsBtn");
  }

  // Smart Scaling & Style
  if (studioTransformSlotTabs && studioTransformSlotTabs.children) {
    for (var ti = 0; ti < studioTransformSlotTabs.children.length; ti++) {
      var tBtn = studioTransformSlotTabs.children[ti];
      if (!tBtn || !tBtn.getAttribute) continue;
      var ts = tBtn.getAttribute("data-transform-slot");
      if (!ts) continue;
      var isTAct = ts === studioActiveTransformSlot;
      tBtn.classList.toggle("active", isTAct);
      tBtn.setAttribute("aria-pressed", isTAct ? "true" : "false");
      tBtn.disabled = dis;
    }
  }
  var activeTx = (cfg.slotTransforms && cfg.slotTransforms[studioActiveTransformSlot])
    || defaultSlotTransformObj(studioActiveTransformSlot);
  var activeFit = activeTx.fit || "contain";
  if (studioFitModeSelect) {
    if (!document.activeElement || document.activeElement !== studioFitModeSelect) {
      studioFitModeSelect.value = activeFit;
    }
    studioFitModeSelect.disabled = dis;
  }
  if (studioFitModeCards && studioFitModeCards.children) {
    for (var fmi = 0; fmi < studioFitModeCards.children.length; fmi++) {
      var fmBtn = studioFitModeCards.children[fmi];
      if (!fmBtn || !fmBtn.getAttribute) continue;
      var fmVal = fmBtn.getAttribute("data-fit-mode");
      if (!fmVal) continue;
      var isFmAct = fmVal === activeFit;
      fmBtn.classList.toggle("active", isFmAct);
      fmBtn.setAttribute("aria-checked", isFmAct ? "true" : "false");
      fmBtn.disabled = dis;
    }
  }
  var zoomPct = Math.round((activeTx.zoom || 1) * 100);
  if (studioZoomRange) {
    if (!document.activeElement || document.activeElement !== studioZoomRange) studioZoomRange.value = String(zoomPct);
    studioZoomRange.disabled = dis;
  }
  if (studioZoomVal) studioZoomVal.textContent = String(zoomPct) + "%";
  var padPx = Math.round(activeTx.padding || 0);
  var isCoverFit = activeFit === "cover";
  if (studioPaddingCard) {
    studioPaddingCard.classList.toggle("is-disabled-mode", isCoverFit);
  }
  if (studioPaddingRange) {
    if (!document.activeElement || document.activeElement !== studioPaddingRange) studioPaddingRange.value = String(padPx);
    studioPaddingRange.disabled = dis || isCoverFit;
  }
  if (studioPaddingVal) {
    studioPaddingVal.textContent = isCoverFit ? t("studioFitPaddingFullBleed") : (String(padPx) + "px");
  }
  renderStudioScaleLivePreview(activeTx, cfg, mode, layout, roomId);
  var offXPct = Math.round((activeTx.offsetX || 0) * 100);
  if (studioOffsetXRange) {
    if (!document.activeElement || document.activeElement !== studioOffsetXRange) studioOffsetXRange.value = String(offXPct);
    studioOffsetXRange.disabled = dis;
  }
  if (studioOffsetXVal) studioOffsetXVal.textContent = String(offXPct) + "%";
  var offYPct = Math.round((activeTx.offsetY || 0) * 100);
  if (studioOffsetYRange) {
    if (!document.activeElement || document.activeElement !== studioOffsetYRange) studioOffsetYRange.value = String(offYPct);
    studioOffsetYRange.disabled = dis;
  }
  if (studioOffsetYVal) studioOffsetYVal.textContent = String(offYPct) + "%";
  if (studioAutoTrimToggle) {
    studioAutoTrimToggle.checked = Boolean(activeTx.autoTrim);
    studioAutoTrimToggle.disabled = dis;
  }
  if (studioLogoTransparentToggle) {
    studioLogoTransparentToggle.checked = cfg.logoBgMode === "transparent";
    studioLogoTransparentToggle.disabled = dis;
  }
  if (studioFrameStyleChips && studioFrameStyleChips.children) {
    for (var fi = 0; fi < studioFrameStyleChips.children.length; fi++) {
      var fBtn = studioFrameStyleChips.children[fi];
      if (!fBtn || !fBtn.getAttribute) continue;
      var fv = fBtn.getAttribute("data-frame-style");
      if (!fv) continue;
      var isFAct = fv === cfg.frameStyle;
      fBtn.classList.toggle("active", isFAct);
      fBtn.setAttribute("aria-pressed", isFAct ? "true" : "false");
      fBtn.disabled = dis;
    }
  }
  if (studioFontStyleChips && studioFontStyleChips.children) {
    for (var fni = 0; fni < studioFontStyleChips.children.length; fni++) {
      var fnBtn = studioFontStyleChips.children[fni];
      if (!fnBtn || !fnBtn.getAttribute) continue;
      var fnv = fnBtn.getAttribute("data-font-style");
      if (!fnv) continue;
      var isFnAct = fnv === cfg.fontStyle;
      fnBtn.classList.toggle("active", isFnAct);
      fnBtn.setAttribute("aria-pressed", isFnAct ? "true" : "false");
      fnBtn.disabled = dis;
    }
  }

  // Dynamic Boards & 4-Slide Carousel
  var pMode = cfg.posterMode || "image";
  var bModeSel = cfg.bannerMode || "image";
  if (studioPosterModeSelect) {
    if (!document.activeElement || document.activeElement !== studioPosterModeSelect) studioPosterModeSelect.value = pMode;
    studioPosterModeSelect.disabled = dis;
  }
  if (studioBannerModeSelect) {
    if (!document.activeElement || document.activeElement !== studioBannerModeSelect) studioBannerModeSelect.value = bModeSel;
    studioBannerModeSelect.disabled = dis;
  }
  if (studioLineupEditor) {
    studioLineupEditor.classList.toggle("hidden", pMode !== "lineup" && pMode !== "carousel");
  }
  if (studioLineupHeadingInput) {
    if (!document.activeElement || document.activeElement !== studioLineupHeadingInput) {
      studioLineupHeadingInput.value = (cfg.boardConfig && cfg.boardConfig.lineupHeading) || "";
    }
    studioLineupHeadingInput.disabled = dis;
  }
  renderStudioLineupRows();
  if (studioQrRulesEditor) {
    studioQrRulesEditor.classList.toggle("hidden", pMode !== "info_qr" && pMode !== "hybrid_qr" && pMode !== "carousel");
  }
  if (studioRulesFieldsWrap) {
    studioRulesFieldsWrap.classList.toggle("hidden", pMode === "hybrid_qr");
  }
  if (studioQrUrlInput) {
    if (!document.activeElement || document.activeElement !== studioQrUrlInput) {
      studioQrUrlInput.value = (cfg.boardConfig && cfg.boardConfig.qrUrl) || "";
    }
    studioQrUrlInput.disabled = dis;
  }
  if (studioQrLabelInput) {
    if (!document.activeElement || document.activeElement !== studioQrLabelInput) {
      studioQrLabelInput.value = (cfg.boardConfig && cfg.boardConfig.qrLabel) || "";
    }
    studioQrLabelInput.disabled = dis;
  }
  if (studioRulesHeadingInput) {
    if (!document.activeElement || document.activeElement !== studioRulesHeadingInput) {
      studioRulesHeadingInput.value = (cfg.boardConfig && cfg.boardConfig.rulesHeading) || "";
    }
    studioRulesHeadingInput.disabled = dis;
  }
  if (studioRulesLinesInput) {
    if (!document.activeElement || document.activeElement !== studioRulesLinesInput) {
      studioRulesLinesInput.value = (cfg.boardConfig && Array.isArray(cfg.boardConfig.rulesLines))
        ? cfg.boardConfig.rulesLines.join("\n")
        : "";
    }
    studioRulesLinesInput.disabled = dis;
  }
  if (studioCarouselEditor) {
    studioCarouselEditor.classList.toggle("hidden", pMode !== "carousel");
  }
  if (studioCarouselIntervalSelect) {
    if (!document.activeElement || document.activeElement !== studioCarouselIntervalSelect) {
      studioCarouselIntervalSelect.value = String(cfg.carouselIntervalSec || 15);
    }
    studioCarouselIntervalSelect.disabled = dis;
  }
  var cSources = (cfg.boardConfig && Array.isArray(cfg.boardConfig.carouselSources))
    ? cfg.boardConfig.carouselSources
    : ["poster", "lineup", "info_qr", "auto"];
  for (var sIdx = 1; sIdx <= 4; sIdx++) {
    var selEl = typeof document !== "undefined" ? document.getElementById("studioSlideMode" + String(sIdx)) : null;
    if (selEl) {
      if (!document.activeElement || document.activeElement !== selEl) {
        var rawSrc = String(cSources[sIdx - 1] || "auto").toLowerCase();
        var mapped = rawSrc;
        if (rawSrc === "slide" + String(sIdx)) mapped = "image";
        else if (rawSrc === "auto") mapped = (sIdx === 4 && cfg.carouselSlides > 0 && cfg.carouselSlides < 4) ? "off" : (sIdx === 1 ? "poster" : (sIdx === 2 ? "lineup" : (sIdx === 3 ? "info_qr" : "off")));
        if (sIdx >= 3 && cfg.carouselSlides > 0 && sIdx > cfg.carouselSlides) mapped = "off";
        selEl.value = mapped;
      }
      selEl.disabled = dis;
    }
  }
  if (studioPartnersEditor) {
    studioPartnersEditor.classList.toggle("hidden", bModeSel !== "partners" && pMode !== "carousel");
  }

  // Extra image slots (partner1..3, slide1..4)
  var extraSlots = ["partner1", "partner2", "partner3", "slide1", "slide2", "slide3", "slide4"];
  for (var ei = 0; ei < extraSlots.length; ei++) {
    var eSlot = extraSlots[ei];
    var eEls = getStudioSlotEls(eSlot);
    var ePending = studioPendingDataUrls[eSlot];
    var eCleared = Boolean(studioClearedSlots[eSlot]);
    var eServerUrl = (!eCleared && mode === "custom" && roomBrandingVersion && layout === "atlas2048" && !studioSlotBroken[eSlot])
      ? ("/api/v1/rooms/" + roomId + "/branding/slot/" + eSlot + "?v=" + encodeURIComponent(roomBrandingVersion))
      : "";
    var eSrc = ePending || eServerUrl;
    if (eEls.file) eEls.file.disabled = dis;
    if (eEls.tile) {
      eEls.tile.classList.toggle("has-img", Boolean(eSrc));
      eEls.tile.classList.toggle("is-pending", Boolean(ePending || eCleared));
    }
    if (eEls.clearBtn) {
      eEls.clearBtn.classList.toggle("hidden", !eSrc);
      eEls.clearBtn.disabled = dis;
    }
    if (eEls.img && eEls.empty) {
      if (eSrc) {
        setPreviewImgSrc(eEls.img, eSrc);
        eEls.img.classList.remove("hidden");
        eEls.empty.classList.add("hidden");
      } else {
        setPreviewImgSrc(eEls.img, "");
        eEls.img.classList.add("hidden");
        eEls.empty.classList.remove("hidden");
        eEls.empty.textContent = eCleared ? t("studioSlotCleared") : getStudioSlotHint(eSlot);
      }
    }
  }

  // Atmosphere, Surface Color, Spatial FX & 8 Scene Layers
  var curSurface = normalizeHexColor(studioBrandColorSurface);
  if (studioColorSurfaceInput && (!document.activeElement || document.activeElement !== studioColorSurfaceInput)) {
    studioColorSurfaceInput.value = curSurface || "#1E293B";
  }
  if (studioColorSurfaceInput) studioColorSurfaceInput.disabled = dis;
  if (studioColorSurfaceHex) studioColorSurfaceHex.textContent = curSurface || t("studioColorAuto");
  if (studioClearSurfaceColorBtn) studioClearSurfaceColorBtn.disabled = dis || !curSurface;

  var atmo = cfg.atmosphere || makeDefaultStudioV2Config().atmosphere;
  var brAuto = atmo.roomBrightnessPct === 127;
  if (studioBrightnessAutoToggle) {
    studioBrightnessAutoToggle.checked = brAuto;
    studioBrightnessAutoToggle.disabled = dis;
  }
  if (studioBrightnessRange) {
    if (!brAuto && (!document.activeElement || document.activeElement !== studioBrightnessRange)) {
      studioBrightnessRange.value = String(atmo.roomBrightnessPct);
    }
    studioBrightnessRange.disabled = dis || brAuto;
  }
  if (studioBrightnessVal) {
    studioBrightnessVal.textContent = brAuto ? t("studioColorAuto") : (String(atmo.roomBrightnessPct) + "%");
  }

  var neonAuto = atmo.neonIntensityPct === 127;
  var neonDisplayPct = neonAuto ? 100 : Math.min(200, Math.max(0, Math.round(atmo.neonIntensityPct * 2)));
  if (studioNeonAutoToggle) {
    studioNeonAutoToggle.checked = neonAuto;
    studioNeonAutoToggle.disabled = dis;
  }
  if (studioNeonRange) {
    if (!neonAuto && (!document.activeElement || document.activeElement !== studioNeonRange)) {
      studioNeonRange.value = String(neonDisplayPct);
    }
    studioNeonRange.disabled = dis || neonAuto;
  }
  if (studioNeonVal) {
    studioNeonVal.textContent = neonAuto ? t("studioColorAuto") : (String(neonDisplayPct) + "%");
  }

  var fogAuto = atmo.fogDensityPct === 127;
  if (studioFogAutoToggle) {
    studioFogAutoToggle.checked = fogAuto;
    studioFogAutoToggle.disabled = dis;
  }
  if (studioFogRange) {
    if (!fogAuto && (!document.activeElement || document.activeElement !== studioFogRange)) {
      studioFogRange.value = String(atmo.fogDensityPct);
    }
    studioFogRange.disabled = dis || fogAuto;
  }
  if (studioFogVal) {
    studioFogVal.textContent = fogAuto ? t("studioColorAuto") : (String(atmo.fogDensityPct) + "%");
  }

  if (studioPhotoWallTilesSelect) {
    if (!document.activeElement || document.activeElement !== studioPhotoWallTilesSelect) {
      studioPhotoWallTilesSelect.value = String(cfg.photoWallTileCount || 3);
    }
    studioPhotoWallTilesSelect.disabled = dis;
  }

  if (studioSignageFxChips && studioSignageFxChips.children) {
    for (var sxi = 0; sxi < studioSignageFxChips.children.length; sxi++) {
      var sxBtn = studioSignageFxChips.children[sxi];
      if (!sxBtn || !sxBtn.getAttribute) continue;
      var sxv = sxBtn.getAttribute("data-signage-fx");
      if (!sxv) continue;
      var isSxAct = sxv === (atmo.signageEffect || "static");
      sxBtn.classList.toggle("active", isSxAct);
      sxBtn.setAttribute("aria-pressed", isSxAct ? "true" : "false");
      sxBtn.disabled = dis;
    }
  }

  if (studioGoboEnabledToggle) {
    studioGoboEnabledToggle.checked = Boolean(atmo.goboEnabled);
    studioGoboEnabledToggle.disabled = dis;
  }
  if (studioGoboRotateToggle) {
    studioGoboRotateToggle.checked = Boolean(atmo.goboRotate);
    studioGoboRotateToggle.disabled = dis || !atmo.goboEnabled;
  }
  if (studioWelcomeBannerToggle) {
    studioWelcomeBannerToggle.checked = Boolean(cfg.welcomeBannerEnabled);
    studioWelcomeBannerToggle.disabled = dis;
  }
  renderStudioSceneLayerChips();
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

function buildStudioScaleSampleSvg(slot, colorA, colorB) {
  var cA = normalizeHexColor(colorA) || "#00E5FF";
  var cB = normalizeHexColor(colorB) || "#FF1FAD";
  // Use a crisp 16:9 sample visual so contain / cover / blur_backdrop differences pop immediately even before uploading
  var label = slot === "banner" ? "STAGE BANNER" : (slot === "poster" ? "EVENT POSTER" : "BRAND LOGO");
  var svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 360'>"
    + "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
    + "<stop offset='0%' stop-color='" + cA + "' stop-opacity='0.9'/>"
    + "<stop offset='50%' stop-color='#1B2338'/>"
    + "<stop offset='100%' stop-color='" + cB + "' stop-opacity='0.9'/>"
    + "</linearGradient></defs>"
    + "<rect width='640' height='360' fill='url(#g)'/>"
    + "<circle cx='320' cy='150' r='64' fill='none' stroke='#FFFFFF' stroke-opacity='0.9' stroke-width='8'/>"
    + "<polygon points='304,122 304,178 352,150' fill='#FFFFFF'/>"
    + "<text x='320' y='265' fill='#FFFFFF' font-family='sans-serif' font-size='34' font-weight='700' text-anchor='middle' letter-spacing='3'>" + label + "</text>"
    + "<rect x='18' y='18' width='604' height='324' rx='14' fill='none' stroke='#FFFFFF' stroke-opacity='0.35' stroke-width='4'/>"
    + "</svg>";
  return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
}

function renderStudioScaleLivePreview(activeTx, cfg, mode, layout, roomId) {
  if (!studioScaleLiveStage || !studioScalePreviewImg || !studioScalePreviewFgWrap) return;
  var slot = studioActiveTransformSlot || "logo";
  var fit = (activeTx && activeTx.fit) || "contain";
  var isBanner = slot === "banner";
  var isTransparentLogo = slot === "logo" && cfg && cfg.logoBgMode === "transparent" && fit !== "blur_backdrop";
  var cA = normalizeHexColor(studioBrandColorA) || "#00E5FF";
  var cB = normalizeHexColor(studioBrandColorB) || "#FF1FAD";
  var cSurf = normalizeHexColor(studioBrandColorSurface) || "#101624";

  studioScaleLiveStage.classList.toggle("is-banner", isBanner);
  studioScaleLiveStage.classList.toggle("is-contain", fit === "contain");
  studioScaleLiveStage.classList.toggle("is-cover", fit === "cover");
  studioScaleLiveStage.classList.toggle("is-blur", fit === "blur_backdrop");
  studioScaleLiveStage.classList.toggle("is-transparent", isTransparentLogo);
  studioScaleLiveStage.setAttribute("data-frame", (cfg && cfg.frameStyle) || "neon");
  if (studioScaleLiveStage.style) {
    if (typeof studioScaleLiveStage.style.setProperty === "function") {
      studioScaleLiveStage.style.setProperty("--studio-preview-accent", cA);
    }
    studioScaleLiveStage.style.backgroundColor = isTransparentLogo ? "" : cSurf;
  }

  var pendingUrl = studioPendingDataUrls[slot];
  var cleared = Boolean(studioClearedSlots[slot]);
  var serverSlotUrl = (!cleared && mode === "custom" && roomBrandingVersion && layout === "atlas2048" && !studioSlotBroken[slot])
    ? ("/api/v1/rooms/" + roomId + "/branding/slot/" + slot + "?v=" + encodeURIComponent(roomBrandingVersion))
    : "";
  var srcUrl = pendingUrl || serverSlotUrl || buildStudioScaleSampleSvg(slot, cA, cB);

  setPreviewImgSrc(studioScalePreviewImg, srcUrl);
  if (studioScalePreviewBg && studioScalePreviewBg.style) {
    studioScalePreviewBg.style.backgroundImage = fit === "blur_backdrop" ? ("url(\"" + srcUrl.replace(/"/g, "\\\"") + "\")") : "none";
  }

  var padRatio = Math.max(0, Math.min(120, Number(activeTx.padding || 0))) / 1024;
  var effPadPct = 0;
  if (fit === "contain") {
    effPadPct = Math.round(padRatio * 1000) / 10;
  } else if (fit === "blur_backdrop") {
    effPadPct = Math.max(9.5, Math.round(padRatio * 1000) / 10);
  }
  if (studioScalePreviewFgWrap.style) {
    studioScalePreviewFgWrap.style.padding = String(effPadPct) + "%";
  }

  var zoom = clampStudioNum(activeTx.zoom, 0.6, 1.5, 1.0);
  var ox = Math.round(clampStudioNum(activeTx.offsetX, -0.5, 0.5, 0) * 100);
  var oy = Math.round(clampStudioNum(activeTx.offsetY, -0.5, 0.5, 0) * 100);
  if (studioScalePreviewImg.style) {
    studioScalePreviewImg.style.transform = "translate(" + String(ox) + "%, " + String(oy) + "%) scale(" + String(zoom) + ")";
  }

  if (studioScalePreviewBadge) {
    var slotLabel = slot === "banner" ? (t("studioSlotBanner") + " 2:1")
      : (slot === "poster" ? (t("studioSlotPoster") + " 1:1") : (t("studioSlotLogo") + " 1:1"));
    var fitLabel = fit === "cover" ? t("studioFitCover")
      : (fit === "blur_backdrop" ? t("studioFitBlur") : t("studioFitContain"));
    studioScalePreviewBadge.textContent = slotLabel + " · " + fitLabel;
  }
  if (studioScalePreviewCaption) {
    studioScalePreviewCaption.textContent = fit === "cover"
      ? t("studioScalePreviewHintCover")
      : (fit === "blur_backdrop" ? t("studioScalePreviewHintBlur") : t("studioScalePreviewHintContain"));
  }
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
  if (lastRoomStateData && typeof lastRoomStateData === "object") {
    hydrateStudioV2FromRoomState(lastRoomStateData);
    applyWhiteLabelTheme(lastRoomStateData);
  }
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
  var hasThemeExtras = curVenue !== "default" || Boolean(curColorA || curColorB || normalizeHexColor(studioBrandColorSurface) || studioEventTitle || studioEventTicker);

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

  renderStudioV2Controls(enabled, mode, layout, roomId);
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

function buildCleanBrandingStudioPayload() {
  var cfg = normalizeStudioV2Config(studioV2Config);
  if (studioLineupHeadingInput) {
    cfg.boardConfig.lineupHeading = String(studioLineupHeadingInput.value || "").trim().slice(0, 48);
  }
  if (studioQrUrlInput) {
    cfg.boardConfig.qrUrl = String(studioQrUrlInput.value || "").trim().slice(0, 300);
  }
  if (studioQrLabelInput) {
    cfg.boardConfig.qrLabel = String(studioQrLabelInput.value || "").trim().slice(0, 48);
  }
  if (studioRulesHeadingInput) {
    cfg.boardConfig.rulesHeading = String(studioRulesHeadingInput.value || "").trim().slice(0, 48);
  }
  if (studioRulesLinesInput) {
    var rawLines = String(studioRulesLinesInput.value || "").split(/\r?\n/);
    var cleanedLines = [];
    for (var ri = 0; ri < rawLines.length && cleanedLines.length < 6; ri++) {
      var ln = String(rawLines[ri] || "").trim().slice(0, 96);
      if (ln) cleanedLines.push(ln);
    }
    cfg.boardConfig.rulesLines = cleanedLines;
  }
  if (cfg.posterMode === "carousel") {
    var cSources = [];
    var activeSlideCount = 0;
    for (var sIdx = 1; sIdx <= 4; sIdx++) {
      var selEl = typeof document !== "undefined" ? document.getElementById("studioSlideMode" + String(sIdx)) : null;
      var rawChoice = selEl ? String(selEl.value || "auto").toLowerCase().trim() : String((cfg.boardConfig.carouselSources && cfg.boardConfig.carouselSources[sIdx - 1]) || "auto").toLowerCase();
      if (rawChoice === "off") {
        cSources.push("auto");
      } else {
        activeSlideCount += 1;
        cSources.push(rawChoice === "image" ? ("slide" + String(sIdx)) : rawChoice);
      }
    }
    cfg.boardConfig.carouselSources = cSources;
    cfg.carouselSlides = Math.max(2, Math.min(4, activeSlideCount));
  } else {
    cfg.carouselSlides = 0;
  }
  return cfg;
}

function buildStudioThemePayload() {
  var titleVal = studioEventTitleInput ? String(studioEventTitleInput.value || "").trim().slice(0, 80) : studioEventTitle;
  var tickerVal = studioEventTickerInput ? String(studioEventTickerInput.value || "").trim().slice(0, 160) : studioEventTicker;
  return {
    venueMode: normalizeVenueMode(studioVenueMode),
    brandColorA: normalizeHexColor(studioBrandColorA),
    brandColorB: normalizeHexColor(studioBrandColorB),
    brandColorSurface: normalizeHexColor(studioBrandColorSurface),
    eventTitle: titleVal,
    eventTicker: tickerVal,
    brandingStudio: buildCleanBrandingStudioPayload(),
    pin: getCleanPin()
  };
}

var studioLiveSyncTimer = null;
var studioLiveSyncInFlight = false;
var studioLiveSyncPending = false;
var studioLiveSyncReqSeq = 0;

function cancelStudioLiveSync() {
  if (studioLiveSyncTimer) {
    clearTimeout(studioLiveSyncTimer);
    studioLiveSyncTimer = null;
  }
  studioLiveSyncPending = false;
}

function isStudioLiveSyncEnabled() {
  return Boolean(
    studioLiveSyncToggle &&
    studioLiveSyncToggle.checked &&
    roomsEnabled &&
    !roomShutdown &&
    roomBrandingEnabled &&
    !roomBrandingBusy
  );
}

function scheduleStudioLiveSync(delayMs) {
  if (!isStudioLiveSyncEnabled()) return;
  if (studioLiveSyncTimer) {
    clearTimeout(studioLiveSyncTimer);
  }
  var wait = typeof delayMs === "number" && delayMs >= 40 ? delayMs : 300;
  studioLiveSyncTimer = setTimeout(function () {
    studioLiveSyncTimer = null;
    flushStudioLiveSync();
  }, wait);
}

function flushStudioLiveSync() {
  if (!isStudioLiveSyncEnabled()) return;
  if (studioLiveSyncInFlight) {
    studioLiveSyncPending = true;
    return;
  }
  var roomId = getSelectedRoom();
  var payload = buildStudioThemePayload();
  studioLiveSyncInFlight = true;
  studioLiveSyncPending = false;
  var mySeq = ++studioLiveSyncReqSeq;

  fetch("/api/v1/rooms/" + roomId + "/meta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      studioLiveSyncInFlight = false;
      if (mySeq !== studioLiveSyncReqSeq) {
        if (studioLiveSyncPending) flushStudioLiveSync();
        return;
      }
      if (res.status >= 200 && res.status < 300) {
        if (!studioLiveSyncPending) {
          studioThemeTouched = false;
          setRoomBrandingMessage("ok", t("studioLiveSyncedOk"));
        }
      } else {
        setRoomBrandingMessage(
          "err",
          extractErrorMsg(res.body, t("errStudioThemeFallback", { room: formatRoomLabel(roomId), status: res.status }))
        );
      }
      if (studioLiveSyncPending) {
        flushStudioLiveSync();
      }
    })
    .catch(function () {
      studioLiveSyncInFlight = false;
      if (studioLiveSyncPending) {
        studioLiveSyncPending = false;
      }
    });
}

function saveStudioThemeMeta() {
  cancelStudioLiveSync();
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
  cancelStudioLiveSync();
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
  if (!hasStudioImageChanges() && !studioV2Dirty) {
    saveStudioThemeMeta();
    return;
  }
  var payload = buildStudioThemePayload();
  var slotKeyToPayloadField = {
    logo: "logoBase64",
    poster: "posterBase64",
    banner: "bannerBase64",
    partner1: "partner1Base64",
    partner2: "partner2Base64",
    partner3: "partner3Base64",
    slide1: "slide1Base64",
    slide2: "slide2Base64",
    slide3: "slide3Base64",
    slide4: "slide4Base64"
  };
  var clears = [];
  for (var i = 0; i < STUDIO_ALL_SLOTS.length; i++) {
    var sl = STUDIO_ALL_SLOTS[i];
    if (studioPendingSlots[sl]) {
      payload[slotKeyToPayloadField[sl]] = studioPendingSlots[sl];
    } else if (studioClearedSlots[sl]) {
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
        studioBrandColorSurface = "";
        studioEventTitle = "";
        studioEventTicker = "";
        roomHasStingerJingle = false;
        resetStudioV2Defaults();
        applyWhiteLabelTheme(null);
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

// Bind extra partner1..3 and slide1..4 slots
var STUDIO_EXTRA_SLOTS = ["partner1", "partner2", "partner3", "slide1", "slide2", "slide3", "slide4"];
for (var exi = 0; exi < STUDIO_EXTRA_SLOTS.length; exi++) {
  (function (extraSlot) {
    var exEls = getStudioSlotEls(extraSlot);
    if (exEls.file) {
      exEls.file.addEventListener("change", function () { handleStudioSlotFilePick(extraSlot); });
    }
    if (exEls.clearBtn) {
      exEls.clearBtn.addEventListener("click", function () { clearStudioSlot(extraSlot); });
    }
    bindStudioSlotImgError(exEls.img, extraSlot);
  })(STUDIO_EXTRA_SLOTS[exi]);
}

// ---- Branding Studio v2 Actions: Extract Colors, Brand-Kits, Brand-Drop, HD Intro Stinger ----
function extractColorsFromStudioLogo() {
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
  function sendExtractReq(b64) {
    if (!b64) {
      setRoomBrandingMessage("err", t("errStudioExtractNeedLogo"));
      return;
    }
    roomBrandingBusy = true;
    renderRoomBrandingState();
    setRoomBrandingMessage("info", t("studioExtractingColors"));
    fetch("/api/v1/branding/extract-colors", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ imageBase64: b64 })
    })
      .then(readJsonSafe)
      .then(function (res) {
        roomBrandingBusy = false;
        if (res.status >= 200 && res.status < 300 && res.body) {
          var cA = normalizeHexColor(res.body.colorA);
          var cB = normalizeHexColor(res.body.colorB);
          var cS = normalizeHexColor(res.body.surfaceColor);
          if (cA) studioBrandColorA = cA;
          if (cB) studioBrandColorB = cB;
          if (cS) studioBrandColorSurface = cS;
          studioThemeTouched = true;
          if (studioColorAInput && cA) studioColorAInput.value = cA;
          if (studioColorBInput && cB) studioColorBInput.value = cB;
          if (studioColorSurfaceInput && cS) studioColorSurfaceInput.value = cS;
          setRoomBrandingMessage("ok", t("studioColorsExtractedOk"));
          renderRoomBrandingState();
        } else {
          renderRoomBrandingState();
          setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioExtractFallback", { status: res.status })));
        }
      })
      .catch(function () {
        roomBrandingBusy = false;
        renderRoomBrandingState();
        setRoomBrandingMessage("err", t("errStudioExtractFallback", { status: 0 }));
      });
  }

  if (studioPendingSlots.logo) {
    sendExtractReq(studioPendingSlots.logo);
    return;
  }
  var mode = normalizeBrandingMode(roomBrandingMode);
  var layout = normalizeBrandingLayout(roomBrandingLayout);
  if (mode === "custom" && layout === "atlas2048" && roomBrandingVersion && !studioSlotBroken.logo && !studioClearedSlots.logo) {
    var logoUrl = "/api/v1/rooms/" + getSelectedRoom() + "/branding/slot/logo?v=" + encodeURIComponent(roomBrandingVersion);
    setRoomBrandingMessage("info", t("studioExtractingColors"));
    fetch(logoUrl, { cache: "no-store" })
      .then(function (r) {
        if (!r || !r.ok || typeof r.blob !== "function") throw new Error("fetch");
        return r.blob();
      })
      .then(function (blob) {
        if (typeof FileReader !== "function") {
          setRoomBrandingMessage("err", t("errStudioExtractNeedLogo"));
          return;
        }
        var fr = new FileReader();
        fr.onload = function () {
          sendExtractReq(extractBase64FromDataUrl(String(fr.result || "")));
        };
        fr.onerror = function () {
          setRoomBrandingMessage("err", t("errStudioExtractNeedLogo"));
        };
        fr.readAsDataURL(blob);
      })
      .catch(function () {
        setRoomBrandingMessage("err", t("errStudioExtractNeedLogo"));
      });
    return;
  }
  setRoomBrandingMessage("err", t("errStudioExtractNeedLogo"));
}

function loadBrandKits(opts) {
  if (!enableRoomBrandKits) return;
  fetch("/api/v1/branding/kits", { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300 && res.body && Array.isArray(res.body.kits)) {
        studioBrandKits = res.body.kits;
        studioBrandKitsLoaded = true;
        renderRoomBrandingState();
      }
    })
    .catch(function () {});
}

function findBrandKitById(kitId) {
  for (var i = 0; i < studioBrandKits.length; i++) {
    if (studioBrandKits[i] && String(studioBrandKits[i].id) === String(kitId)) {
      return studioBrandKits[i];
    }
  }
  return null;
}

function applySelectedBrandKit() {
  var kitId = studioBrandKitSelect ? String(studioBrandKitSelect.value || "").trim() : "";
  if (!kitId) {
    setRoomBrandingMessage("err", t("errStudioKitSelectFirst"));
    return;
  }
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  var kitObj = findBrandKitById(kitId);
  var kitName = (kitObj && kitObj.name) ? String(kitObj.name) : kitId;
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioKitApplyBtn) studioKitApplyBtn.textContent = t("studioKitApplying");
  setRoomBrandingMessage("info", t("studioKitApplying"));

  fetch("/api/v1/rooms/" + roomId + "/branding/kits/" + encodeURIComponent(kitId) + "/apply", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        studioThemeTouched = false;
        studioV2Dirty = false;
        resetStudioSlotDrafts();
        setRoomBrandingMessage("ok", t("studioKitAppliedOk", { name: kitName }));
        showPortalToast(t("studioKitAppliedOk", { name: kitName }), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioKitFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioKitNetwork"));
    });
}

function saveCurrentAsBrandKit() {
  var kitName = studioKitNameInput ? String(studioKitNameInput.value || "").trim().slice(0, 60) : "";
  if (!kitName) {
    setRoomBrandingMessage("err", t("errStudioKitNameRequired"));
    return;
  }
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  var kitDesc = studioKitDescInput ? String(studioKitDescInput.value || "").trim().slice(0, 120) : "";
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioKitSaveBtn) studioKitSaveBtn.textContent = t("studioKitSaving");
  setRoomBrandingMessage("info", t("studioKitSaving"));

  fetch("/api/v1/branding/kits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: kitName,
      description: kitDesc,
      roomId: roomId,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        if (studioKitNameInput) studioKitNameInput.value = "";
        if (studioKitDescInput) studioKitDescInput.value = "";
        setRoomBrandingMessage("ok", t("studioKitSavedOk", { name: kitName }));
        showPortalToast(t("studioKitSavedOk", { name: kitName }), { kind: "ok" });
        loadBrandKits();
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioKitFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioKitNetwork"));
    });
}

function exportSelectedBrandKit() {
  var kitId = studioBrandKitSelect ? String(studioBrandKitSelect.value || "").trim() : "";
  if (!kitId) {
    setRoomBrandingMessage("err", t("errStudioKitSelectFirst"));
    return;
  }
  var kitObj = findBrandKitById(kitId);
  var safeSlug = String((kitObj && kitObj.name) || kitId).replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "") || "brand-kit";
  fetch("/api/v1/branding/kits/" + encodeURIComponent(kitId) + "/export", { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300 && res.body) {
        var jsonStr = JSON.stringify(res.body, null, 2);
        try {
          if (typeof Blob === "function" && typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
            var blob = new Blob([jsonStr], { type: "application/json;charset=utf-8" });
            var objUrl = URL.createObjectURL(blob);
            var link = document.createElement("a");
            link.href = objUrl;
            link.download = safeSlug + ".vrbrand.json";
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
        } catch (_dlErr) {}
        setRoomBrandingMessage("ok", t("studioKitExportedOk"));
      } else {
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioKitFallback", { status: res.status })));
      }
    })
    .catch(function () {
      setRoomBrandingMessage("err", t("errStudioKitNetwork"));
    });
}

function importBrandKitJson(rawText) {
  var bundle = null;
  try {
    bundle = JSON.parse(String(rawText || ""));
  } catch (_jErr) {
    setRoomBrandingMessage("err", t("errStudioKitImportInvalid"));
    return;
  }
  if (!bundle || typeof bundle !== "object" || Array.isArray(bundle)) {
    setRoomBrandingMessage("err", t("errStudioKitImportInvalid"));
    return;
  }
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  setRoomBrandingMessage("info", t("studioKitSaving"));
  fetch("/api/v1/branding/kits/import", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      bundle: bundle,
      roomId: roomId,
      pin: getCleanPin()
    })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        var importedName = (res.body && res.body.kit && res.body.kit.name)
          ? String(res.body.kit.name)
          : String((bundle.kit && bundle.kit.name) || bundle.name || "Brand-Kit");
        setRoomBrandingMessage("ok", t("studioKitImportedOk", { name: importedName }));
        showPortalToast(t("studioKitImportedOk", { name: importedName }), { kind: "ok" });
        loadBrandKits();
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioKitFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioKitNetwork"));
    });
}

function deleteSelectedBrandKit() {
  var kitId = studioBrandKitSelect ? String(studioBrandKitSelect.value || "").trim() : "";
  if (!kitId) {
    setRoomBrandingMessage("err", t("errStudioKitSelectFirst"));
    return;
  }
  var kitObj = findBrandKitById(kitId);
  var kitName = (kitObj && kitObj.name) ? String(kitObj.name) : kitId;
  if (typeof window !== "undefined" && typeof window.confirm === "function") {
    if (!window.confirm(t("confirmDeleteBrandKit", { name: kitName }))) {
      return;
    }
  }
  var roomId = getSelectedRoom();
  var pinVal = getCleanPin();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  var url = "/api/v1/branding/kits/" + encodeURIComponent(kitId)
    + "?roomId=" + encodeURIComponent(String(roomId))
    + "&pin=" + encodeURIComponent(pinVal);
  var headers = {};
  if (pinVal) headers["X-Room-Pin"] = pinVal;

  fetch(url, { method: "DELETE", headers: headers })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        if (studioBrandKitSelect) studioBrandKitSelect.value = "";
        setRoomBrandingMessage("ok", t("studioKitDeletedOk"));
        loadBrandKits();
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioKitFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioKitNetwork"));
    });
}

function triggerRoomBrandDrop() {
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  var kind = studioBrandDropKindSelect ? String(studioBrandDropKindSelect.value || "confetti").toLowerCase().trim() : "confetti";
  if (kind !== "spark" && kind !== "burst") kind = "confetti";
  studioV2Config.brandDropKind = kind;
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioBrandDropBtn) studioBrandDropBtn.textContent = t("studioBrandDropSending");
  setRoomBrandingMessage("info", t("studioBrandDropSending"));
  triggerHaptic(20);

  fetch("/api/v1/rooms/" + roomId + "/branding/drop", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind: kind, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        var okMsg = t("studioBrandDropSentOk", { kind: kind });
        setRoomBrandingMessage("ok", okMsg);
        showPortalToast(okMsg, { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioBrandDropFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioBrandDropNetwork"));
    });
}

function playRoomBrandStinger() {
  if (!roomsEnabled) {
    setRoomBrandingMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setRoomBrandingMessage("err", t("errRoomShutdown"));
    return;
  }
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  if (studioPlayStingerBtn) studioPlayStingerBtn.textContent = t("studioStingerPlaying");
  setRoomBrandingMessage("info", t("studioStingerPlaying"));
  triggerHaptic(20);

  fetch("/api/v1/rooms/" + roomId + "/branding/stinger/play", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        setRoomBrandingMessage("ok", t("studioStingerPlayedOk"));
        showPortalToast(t("studioStingerPlayedOk"), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
          loadRoomState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioStingerFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioStingerNetwork"));
    });
}

function uploadRoomStingerJingle(file) {
  if (!file) return;
  var mime = String(file.type || "").toLowerCase();
  var name = String(file.name || "").toLowerCase();
  var okType = mime === "audio/mpeg" || mime === "audio/mp3" || mime === "audio/ogg"
    || mime === "audio/wav" || mime === "audio/x-wav" || mime === "audio/mp4" || mime === "audio/x-m4a"
    || /\.(?:mp3|ogg|wav|m4a)$/i.test(name);
  if (!okType) {
    setRoomBrandingMessage("err", t("errStudioStingerJingleType"));
    return;
  }
  if (typeof file.size === "number" && file.size > 1024 * 1024) {
    setRoomBrandingMessage("err", t("errStudioStingerJingleSize"));
    return;
  }
  if (typeof FileReader !== "function") return;
  var fr = new FileReader();
  fr.onload = function () {
    var b64 = extractBase64FromDataUrl(String(fr.result || ""));
    if (!b64 || estimateBase64Bytes(b64) > 1024 * 1024) {
      setRoomBrandingMessage("err", t("errStudioStingerJingleSize"));
      return;
    }
    var roomId = getSelectedRoom();
    roomBrandingBusy = true;
    renderRoomBrandingState();
    setRoomBrandingMessage("info", t("studioStingerJingleUploading"));
    fetch("/api/v1/rooms/" + roomId + "/branding/stinger/jingle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ audioBase64: b64, clear: false, pin: getCleanPin() })
    })
      .then(readJsonSafe)
      .then(function (res) {
        roomBrandingBusy = false;
        if (res.status >= 200 && res.status < 300) {
          roomHasStingerJingle = true;
          setRoomBrandingMessage("ok", t("studioStingerJingleSavedOk"));
          if (res.body && res.body.state) {
            renderRoomQueue(res.body.state);
          } else {
            renderRoomBrandingState();
          }
        } else {
          renderRoomBrandingState();
          setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioStingerJingleFallback", { status: res.status })));
        }
      })
      .catch(function () {
        roomBrandingBusy = false;
        renderRoomBrandingState();
        setRoomBrandingMessage("err", t("errStudioStingerJingleFallback", { status: 0 }));
      });
  };
  fr.readAsDataURL(file);
}

function clearRoomStingerJingle() {
  var roomId = getSelectedRoom();
  roomBrandingBusy = true;
  renderRoomBrandingState();
  fetch("/api/v1/rooms/" + roomId + "/branding/stinger/jingle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ clear: true, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      roomBrandingBusy = false;
      if (res.status >= 200 && res.status < 300) {
        roomHasStingerJingle = false;
        setRoomBrandingMessage("ok", t("studioStingerJingleClearedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          renderRoomBrandingState();
        }
      } else {
        renderRoomBrandingState();
        setRoomBrandingMessage("err", extractErrorMsg(res.body, t("errStudioStingerJingleFallback", { status: res.status })));
      }
    })
    .catch(function () {
      roomBrandingBusy = false;
      renderRoomBrandingState();
      setRoomBrandingMessage("err", t("errStudioStingerJingleFallback", { status: 0 }));
    });
}

// ---- Branding Studio v2 Event Bindings ----
if (studioBrandDropKindSelect) {
  studioBrandDropKindSelect.addEventListener("change", function () {
    studioThemeTouched = true;
    var k = String(studioBrandDropKindSelect.value || "confetti").toLowerCase();
    studioV2Config.brandDropKind = (k === "spark" || k === "burst") ? k : "confetti";
  });
}
if (studioBrandDropBtn) {
  studioBrandDropBtn.addEventListener("click", triggerRoomBrandDrop);
}
if (studioPlayStingerBtn) {
  studioPlayStingerBtn.addEventListener("click", playRoomBrandStinger);
}
if (studioStingerUploadBtn && studioStingerJingleFile) {
  studioStingerUploadBtn.addEventListener("click", function () {
    if (typeof studioStingerJingleFile.click === "function") studioStingerJingleFile.click();
  });
  studioStingerJingleFile.addEventListener("change", function () {
    var f = studioStingerJingleFile.files && studioStingerJingleFile.files[0];
    if (f) uploadRoomStingerJingle(f);
    try { studioStingerJingleFile.value = ""; } catch (_e) {}
  });
}
if (studioStingerClearBtn) {
  studioStingerClearBtn.addEventListener("click", clearRoomStingerJingle);
}
if (studioBrandKitSelect) {
  studioBrandKitSelect.addEventListener("change", function () { renderRoomBrandingState(); });
}
if (studioKitApplyBtn) studioKitApplyBtn.addEventListener("click", applySelectedBrandKit);
if (studioKitSaveBtn) studioKitSaveBtn.addEventListener("click", saveCurrentAsBrandKit);
if (studioKitExportBtn) studioKitExportBtn.addEventListener("click", exportSelectedBrandKit);
if (studioKitDeleteBtn) studioKitDeleteBtn.addEventListener("click", deleteSelectedBrandKit);
if (studioKitImportBtn && studioKitImportFile) {
  studioKitImportBtn.addEventListener("click", function () {
    if (typeof studioKitImportFile.click === "function") studioKitImportFile.click();
  });
  studioKitImportFile.addEventListener("change", function () {
    var f = studioKitImportFile.files && studioKitImportFile.files[0];
    if (!f || typeof FileReader !== "function") return;
    var fr = new FileReader();
    fr.onload = function () {
      importBrandKitJson(String(fr.result || ""));
      try { studioKitImportFile.value = ""; } catch (_e) {}
    };
    fr.onerror = function () {
      setRoomBrandingMessage("err", t("errStudioKitImportInvalid"));
      try { studioKitImportFile.value = ""; } catch (_e) {}
    };
    fr.readAsText(f);
  });
}
if (studioExtractColorsBtn) {
  studioExtractColorsBtn.addEventListener("click", extractColorsFromStudioLogo);
}
if (studioTransformSlotTabs) {
  studioTransformSlotTabs.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioTransformSlotTabs && (!btn.getAttribute || !btn.getAttribute("data-transform-slot"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioTransformSlotTabs || !btn.getAttribute) return;
    var nextSlot = btn.getAttribute("data-transform-slot");
    if (nextSlot === "logo" || nextSlot === "poster" || nextSlot === "banner") {
      studioActiveTransformSlot = nextSlot;
      renderRoomBrandingState();
    }
  });
}
function updateActiveSlotTransform(field, value) {
  studioThemeTouched = true;
  studioV2Dirty = true;
  if (!studioV2Config.slotTransforms) studioV2Config.slotTransforms = {};
  if (!studioV2Config.slotTransforms[studioActiveTransformSlot]) {
    studioV2Config.slotTransforms[studioActiveTransformSlot] = defaultSlotTransformObj(studioActiveTransformSlot);
  }
  studioV2Config.slotTransforms[studioActiveTransformSlot][field] = value;
  renderRoomBrandingState();
}
if (studioFitModeSelect) {
  studioFitModeSelect.addEventListener("change", function () {
    updateActiveSlotTransform("fit", String(studioFitModeSelect.value || "contain"));
  });
}
if (studioFitModeCards) {
  studioFitModeCards.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioFitModeCards && (!btn.getAttribute || !btn.getAttribute("data-fit-mode"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioFitModeCards || !btn.getAttribute || btn.disabled) return;
    var fm = String(btn.getAttribute("data-fit-mode") || "contain");
    if (studioFitModeSelect) studioFitModeSelect.value = fm;
    updateActiveSlotTransform("fit", fm);
  });
}
if (studioZoomRange) {
  studioZoomRange.addEventListener("input", function () {
    updateActiveSlotTransform("zoom", clampStudioNum(Number(studioZoomRange.value) / 100, 0.6, 1.5, 1.0));
  });
}
if (studioPaddingRange) {
  studioPaddingRange.addEventListener("input", function () {
    updateActiveSlotTransform("padding", Math.round(clampStudioNum(Number(studioPaddingRange.value), 0, 120, 0)));
  });
}
if (studioOffsetXRange) {
  studioOffsetXRange.addEventListener("input", function () {
    updateActiveSlotTransform("offsetX", clampStudioNum(Number(studioOffsetXRange.value) / 100, -0.5, 0.5, 0));
  });
}
if (studioOffsetYRange) {
  studioOffsetYRange.addEventListener("input", function () {
    updateActiveSlotTransform("offsetY", clampStudioNum(Number(studioOffsetYRange.value) / 100, -0.5, 0.5, 0));
  });
}
if (studioAutoTrimToggle) {
  studioAutoTrimToggle.addEventListener("change", function () {
    updateActiveSlotTransform("autoTrim", Boolean(studioAutoTrimToggle.checked));
  });
}
if (studioLogoTransparentToggle) {
  studioLogoTransparentToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.logoBgMode = studioLogoTransparentToggle.checked ? "transparent" : "studio";
    renderRoomBrandingState();
  });
}
if (studioFrameStyleChips) {
  studioFrameStyleChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioFrameStyleChips && (!btn.getAttribute || !btn.getAttribute("data-frame-style"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioFrameStyleChips || !btn.getAttribute) return;
    var val = btn.getAttribute("data-frame-style");
    if (val === "neon" || val === "minimal" || val === "none") {
      studioThemeTouched = true;
      studioV2Dirty = true;
      studioV2Config.frameStyle = val;
      renderRoomBrandingState();
    }
  });
}
if (studioFontStyleChips) {
  studioFontStyleChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioFontStyleChips && (!btn.getAttribute || !btn.getAttribute("data-font-style"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioFontStyleChips || !btn.getAttribute) return;
    var val = btn.getAttribute("data-font-style");
    if (val === "modern" || val === "cyber" || val === "lounge" || val === "bold") {
      studioThemeTouched = true;
      studioV2Dirty = true;
      studioV2Config.fontStyle = val;
      renderRoomBrandingState();
    }
  });
}
if (studioPosterModeSelect) {
  studioPosterModeSelect.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.posterMode = String(studioPosterModeSelect.value || "image");
    renderRoomBrandingState();
  });
}
if (studioBannerModeSelect) {
  studioBannerModeSelect.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.bannerMode = String(studioBannerModeSelect.value || "image");
    renderRoomBrandingState();
  });
}
if (studioLineupAddBtn) {
  studioLineupAddBtn.addEventListener("click", function () {
    if (!studioV2Config.boardConfig) studioV2Config.boardConfig = makeDefaultStudioV2Config().boardConfig;
    if (!Array.isArray(studioV2Config.boardConfig.lineup)) studioV2Config.boardConfig.lineup = [];
    if (studioV2Config.boardConfig.lineup.length >= 8) return;
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.boardConfig.lineup.push({ time: "", act: "", active: studioV2Config.boardConfig.lineup.length === 0 });
    renderStudioLineupRows();
  });
}
if (studioLineupHeadingInput) {
  studioLineupHeadingInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.boardConfig.lineupHeading = String(studioLineupHeadingInput.value || "").slice(0, 48);
  });
}
if (studioQrUrlInput) {
  studioQrUrlInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.boardConfig.qrUrl = String(studioQrUrlInput.value || "").slice(0, 300);
  });
}
if (studioQrLabelInput) {
  studioQrLabelInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.boardConfig.qrLabel = String(studioQrLabelInput.value || "").slice(0, 48);
  });
}
if (studioRulesHeadingInput) {
  studioRulesHeadingInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    studioV2Config.boardConfig.rulesHeading = String(studioRulesHeadingInput.value || "").slice(0, 48);
  });
}
if (studioRulesLinesInput) {
  studioRulesLinesInput.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
  });
}
if (studioCarouselIntervalSelect) {
  studioCarouselIntervalSelect.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Dirty = true;
    var iv = parseInt(studioCarouselIntervalSelect.value || "15", 10);
    studioV2Config.carouselIntervalSec = (iv === 10 || iv === 20 || iv === 30) ? iv : 15;
  });
}
for (var smi = 1; smi <= 4; smi++) {
  (function (idx) {
    var sel = typeof document !== "undefined" ? document.getElementById("studioSlideMode" + String(idx)) : null;
    if (sel) {
      sel.addEventListener("change", function () {
        studioThemeTouched = true;
        studioV2Dirty = true;
        var val = String(sel.value || "auto").toLowerCase();
        if (!studioV2Config.boardConfig.carouselSources) {
          studioV2Config.boardConfig.carouselSources = ["poster", "lineup", "info_qr", "auto"];
        }
        studioV2Config.boardConfig.carouselSources[idx - 1] = val === "image" ? ("slide" + String(idx)) : (val === "off" ? "auto" : val);
      });
    }
  })(smi);
}
if (studioColorSurfaceInput) {
  studioColorSurfaceInput.addEventListener("input", function () {
    var hex = normalizeHexColor(studioColorSurfaceInput.value);
    if (hex) {
      studioThemeTouched = true;
      studioBrandColorSurface = hex;
      renderRoomBrandingState();
      scheduleStudioLiveSync(300);
    }
  });
}
if (studioClearSurfaceColorBtn) {
  studioClearSurfaceColorBtn.addEventListener("click", function () {
    studioThemeTouched = true;
    studioBrandColorSurface = "";
    renderRoomBrandingState();
    scheduleStudioLiveSync(120);
  });
}
if (studioBrightnessAutoToggle) {
  studioBrightnessAutoToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.roomBrightnessPct = studioBrightnessAutoToggle.checked
      ? 127
      : Math.max(0, Math.min(100, parseInt((studioBrightnessRange && studioBrightnessRange.value) || "100", 10) || 0));
    renderRoomBrandingState();
    scheduleStudioLiveSync(140);
  });
}
if (studioBrightnessRange) {
  studioBrightnessRange.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.roomBrightnessPct = Math.max(0, Math.min(100, parseInt(studioBrightnessRange.value || "100", 10) || 0));
    renderRoomBrandingState();
    scheduleStudioLiveSync(300);
  });
}
if (studioNeonAutoToggle) {
  studioNeonAutoToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    var disp = parseInt((studioNeonRange && studioNeonRange.value) || "100", 10) || 0;
    studioV2Config.atmosphere.neonIntensityPct = studioNeonAutoToggle.checked
      ? 127
      : Math.max(0, Math.min(100, Math.round(disp / 2)));
    renderRoomBrandingState();
    scheduleStudioLiveSync(140);
  });
}
if (studioNeonRange) {
  studioNeonRange.addEventListener("input", function () {
    studioThemeTouched = true;
    var disp = parseInt(studioNeonRange.value || "100", 10) || 0;
    studioV2Config.atmosphere.neonIntensityPct = Math.max(0, Math.min(100, Math.round(disp / 2)));
    renderRoomBrandingState();
    scheduleStudioLiveSync(300);
  });
}
if (studioFogAutoToggle) {
  studioFogAutoToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.fogDensityPct = studioFogAutoToggle.checked
      ? 127
      : Math.max(0, Math.min(100, parseInt((studioFogRange && studioFogRange.value) || "20", 10) || 0));
    renderRoomBrandingState();
    scheduleStudioLiveSync(140);
  });
}
if (studioFogRange) {
  studioFogRange.addEventListener("input", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.fogDensityPct = Math.max(0, Math.min(100, parseInt(studioFogRange.value || "20", 10) || 0));
    renderRoomBrandingState();
    scheduleStudioLiveSync(300);
  });
}
if (studioPhotoWallTilesSelect) {
  studioPhotoWallTilesSelect.addEventListener("change", function () {
    studioThemeTouched = true;
    var tv = parseInt(studioPhotoWallTilesSelect.value || "3", 10);
    studioV2Config.photoWallTileCount = (tv === 2 || tv === 4 || tv === 5) ? tv : 3;
    scheduleStudioLiveSync(140);
  });
}
if (studioSignageFxChips) {
  studioSignageFxChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== studioSignageFxChips && (!btn.getAttribute || !btn.getAttribute("data-signage-fx"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === studioSignageFxChips || !btn.getAttribute) return;
    var val = btn.getAttribute("data-signage-fx");
    if (val === "static" || val === "pulse" || val === "scanline" || val === "sweep" || val === "audiolink") {
      studioThemeTouched = true;
      studioV2Config.atmosphere.signageEffect = val;
      renderRoomBrandingState();
      scheduleStudioLiveSync(140);
    }
  });
}
if (studioGoboEnabledToggle) {
  studioGoboEnabledToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.goboEnabled = Boolean(studioGoboEnabledToggle.checked);
    renderRoomBrandingState();
    scheduleStudioLiveSync(140);
  });
}
if (studioGoboRotateToggle) {
  studioGoboRotateToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Config.atmosphere.goboRotate = Boolean(studioGoboRotateToggle.checked);
    scheduleStudioLiveSync(140);
  });
}
if (studioWelcomeBannerToggle) {
  studioWelcomeBannerToggle.addEventListener("change", function () {
    studioThemeTouched = true;
    studioV2Config.welcomeBannerEnabled = Boolean(studioWelcomeBannerToggle.checked);
  });
}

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
    scheduleStudioLiveSync(120);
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
    scheduleStudioLiveSync(120);
  });
}
if (studioColorAInput) {
  studioColorAInput.addEventListener("input", function () {
    var hex = normalizeHexColor(studioColorAInput.value);
    if (hex) {
      studioThemeTouched = true;
      studioBrandColorA = hex;
      renderRoomBrandingState();
      scheduleStudioLiveSync(300);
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
      scheduleStudioLiveSync(300);
    }
  });
}
if (studioClearColorsBtn) {
  studioClearColorsBtn.addEventListener("click", function () {
    studioThemeTouched = true;
    studioBrandColorA = "";
    studioBrandColorB = "";
    renderRoomBrandingState();
    scheduleStudioLiveSync(120);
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

// ---- Wave 2: Live Stage Monitor Bar, Show Director & Cue Engine ----
function setStageMonitorMessage(kind, text) {
  if (!stageMonitorMsg) return;
  if (!text) {
    stageMonitorMsg.className = "msg hidden";
    stageMonitorMsg.textContent = "";
    return;
  }
  stageMonitorMsg.className = "msg " + (kind || "info");
  stageMonitorMsg.classList.remove("hidden");
  stageMonitorMsg.textContent = text;
}

function setShowDirectorMessage(kind, text) {
  if (!showDirectorMsg) return;
  if (!text) {
    showDirectorMsg.className = "msg hidden";
    showDirectorMsg.textContent = "";
    return;
  }
  showDirectorMsg.className = "msg " + (kind || "info");
  showDirectorMsg.classList.remove("hidden");
  showDirectorMsg.textContent = text;
}

function formatHmsSeconds(totalSeconds) {
  var sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  var hrs = Math.floor(sec / 3600);
  var mins = Math.floor((sec % 3600) / 60);
  var rem = sec % 60;
  return pad2(hrs) + ":" + pad2(mins) + ":" + pad2(rem);
}

function getEffectiveServerNowUnix() {
  return (Date.now() + serverClockOffsetMs) / 1000;
}

function updateStageClockReadout() {
  var nowUnix = getEffectiveServerNowUnix();
  if (stageTimecode) {
    if (roomShowState.eventStartedAtUnix > 0) {
      var elapsed = Math.max(0, Math.floor(nowUnix - roomShowState.eventStartedAtUnix));
      stageTimecode.textContent = formatHmsSeconds(elapsed);
    } else {
      stageTimecode.textContent = "00:00:00";
    }
  }
  if (showCountdownRemainingBadge) {
    if (roomShowState.countdownUntilUnix > nowUnix) {
      var remSec = Math.max(0, Math.ceil(roomShowState.countdownUntilUnix - nowUnix));
      var prefix = roomShowState.countdownTitle ? (roomShowState.countdownTitle + " \u00b7 ") : "";
      showCountdownRemainingBadge.textContent = prefix + formatHmsSeconds(remSec);
      showCountdownRemainingBadge.classList.remove("hidden");
    } else {
      showCountdownRemainingBadge.classList.add("hidden");
      showCountdownRemainingBadge.textContent = "00:00";
    }
  }
}

function stopStageMonitorTicker() {
  if (stageTickerTimer && typeof clearInterval === "function") {
    clearInterval(stageTickerTimer);
    stageTickerTimer = null;
  }
}

function startStageMonitorTicker() {
  stopStageMonitorTicker();
  updateStageClockReadout();
  if (!hostUnlocked) return;
  if (typeof setInterval === "function") {
    stageTickerTimer = setInterval(function () {
      if (!hostUnlocked) {
        stopStageMonitorTicker();
        return;
      }
      updateStageClockReadout();
    }, 1000);
  }
}

function normalizeShowCueEntry(rawCue, idx) {
  var c = (rawCue && typeof rawCue === "object") ? rawCue : {};
  var name = String(c.name || ("Cue " + String(idx + 1))).trim().slice(0, 40) || ("Cue " + String(idx + 1));
  var out = { name: name };
  if (typeof c.fadeSeconds === "number" && isFinite(c.fadeSeconds)) {
    out.fadeSeconds = Math.max(0, Math.min(8, c.fadeSeconds));
  }
  if (typeof c.lightIntensity === "number" && isFinite(c.lightIntensity)) {
    out.lightIntensity = Math.max(0, Math.min(2, c.lightIntensity));
  }
  if (typeof c.lightSpeed === "number" && isFinite(c.lightSpeed)) {
    out.lightSpeed = Math.max(0.25, Math.min(3, c.lightSpeed));
  }
  if (typeof c.showBpm === "number" && isFinite(c.showBpm)) {
    out.showBpm = c.showBpm <= 0 ? 0 : Math.max(40, Math.min(220, c.showBpm));
  }
  if (typeof c.fixtureMask === "number" && isFinite(c.fixtureMask)) {
    out.fixtureMask = Math.max(0, Math.min(31, Math.floor(c.fixtureMask)));
  }
  if (typeof c.blackoutActive === "boolean") out.blackoutActive = c.blackoutActive;
  if (typeof c.curtainActive === "boolean") out.curtainActive = c.curtainActive;
  if (typeof c.screenBrightness === "number" && isFinite(c.screenBrightness)) {
    out.screenBrightness = Math.max(0.1, Math.min(1.5, c.screenBrightness));
  }
  if (typeof c.audioDucking === "boolean") out.audioDucking = c.audioDucking;
  var ca = normalizeHexColor(c.brandColorA);
  var cb = normalizeHexColor(c.brandColorB);
  if (ca) out.brandColorA = ca;
  if (cb) out.brandColorB = cb;
  return out;
}

function applyShowDirectorStateFromRoom(data, opts) {
  if (!data || typeof data !== "object") return;
  var isPartial = Boolean(opts && opts.partial);
  if (Object.prototype.hasOwnProperty.call(data, "cueSeq")) {
    roomShowState.cueSeq = Math.max(0, Math.floor(Number(data.cueSeq) || 0));
  }
  if (Object.prototype.hasOwnProperty.call(data, "activeCueName")) {
    roomShowState.activeCueName = String(data.activeCueName || "").trim().slice(0, 60);
  }
  if (typeof data.fadeSeconds === "number" && isFinite(data.fadeSeconds)) {
    roomShowState.fadeSeconds = Math.max(0, Math.min(8, data.fadeSeconds));
  }
  if (typeof data.lightIntensity === "number" && isFinite(data.lightIntensity)) {
    roomShowState.lightIntensity = Math.max(0, Math.min(2, data.lightIntensity));
  }
  if (typeof data.lightSpeed === "number" && isFinite(data.lightSpeed)) {
    roomShowState.lightSpeed = Math.max(0.25, Math.min(3, data.lightSpeed));
  }
  if (typeof data.showBpm === "number" && isFinite(data.showBpm)) {
    roomShowState.showBpm = data.showBpm <= 0 ? 0 : Math.max(40, Math.min(220, data.showBpm));
  }
  if (typeof data.fixtureMask === "number" && isFinite(data.fixtureMask)) {
    roomShowState.fixtureMask = Math.max(0, Math.min(31, Math.floor(data.fixtureMask)));
  }
  if (typeof data.blackoutActive === "boolean") {
    roomShowState.blackoutActive = data.blackoutActive;
  }
  if (typeof data.curtainActive === "boolean") {
    roomShowState.curtainActive = data.curtainActive;
  }
  if (typeof data.screenBrightness === "number" && isFinite(data.screenBrightness)) {
    roomShowState.screenBrightness = Math.max(0.1, Math.min(1.5, data.screenBrightness));
  }
  if (typeof data.audioDucking === "boolean") {
    roomShowState.audioDucking = data.audioDucking;
  }
  if (Object.prototype.hasOwnProperty.call(data, "countdownTitle")) {
    roomShowState.countdownTitle = String(data.countdownTitle || "").trim().slice(0, 60);
  }
  if (typeof data.countdownUntilUnix === "number" && isFinite(data.countdownUntilUnix)) {
    roomShowState.countdownUntilUnix = Math.max(0, data.countdownUntilUnix);
  }
  if (Array.isArray(data.cues)) {
    var nextCues = [];
    for (var i = 0; i < data.cues.length && i < 6; i++) {
      nextCues.push(normalizeShowCueEntry(data.cues[i], i));
    }
    roomShowState.cues = nextCues;
  } else if (!isPartial && !Array.isArray(roomShowState.cues)) {
    roomShowState.cues = [];
  }
  if (Object.prototype.hasOwnProperty.call(data, "playbackTransport")) {
    roomShowState.playbackTransport = String(data.playbackTransport || "playing").trim().toLowerCase() === "paused" ? "paused" : "playing";
  } else if (typeof data.transportPaused === "boolean") {
    roomShowState.playbackTransport = data.transportPaused ? "paused" : "playing";
  }
  if (typeof data.transportSeq === "number" && isFinite(data.transportSeq)) {
    roomShowState.transportSeq = Math.max(0, Math.floor(data.transportSeq));
  }
  if (typeof data.nextSlot === "number" && isFinite(data.nextSlot)) {
    roomShowState.nextSlot = Math.floor(data.nextSlot);
  } else if (!isPartial) {
    roomShowState.nextSlot = -1;
  }
  if (Object.prototype.hasOwnProperty.call(data, "nextTitle")) {
    roomShowState.nextTitle = String(data.nextTitle || "").trim();
  } else if (!isPartial) {
    roomShowState.nextTitle = "";
  }
  if (data.nextPrewarmHint && typeof data.nextPrewarmHint === "object") {
    roomShowState.nextPrewarmHint = data.nextPrewarmHint;
  } else if (!isPartial) {
    roomShowState.nextPrewarmHint = {};
  }
  if (typeof data.eventStartedAtUnix === "number" && isFinite(data.eventStartedAtUnix)) {
    roomShowState.eventStartedAtUnix = Math.max(0, data.eventStartedAtUnix);
  }
  if (typeof data.serverNowUnix === "number" && isFinite(data.serverNowUnix) && data.serverNowUnix > 0) {
    roomShowState.serverNowUnix = data.serverNowUnix;
    serverClockOffsetMs = (data.serverNowUnix * 1000) - Date.now();
  }
  if (Object.prototype.hasOwnProperty.call(data, "programMixerEnabled")) {
    roomProgramMixerEnabled = Boolean(data.programMixerEnabled);
    mixerState.enabled = roomProgramMixerEnabled;
  }
  if (Object.prototype.hasOwnProperty.call(data, "programMixerUrl")) {
    roomProgramMixerUrl = String(data.programMixerUrl || "").trim();
  }

  renderStageMonitorBar();
  renderShowDirectorControls();
  renderProgramMixerState();
  if (hostUnlocked) {
    startStageMonitorTicker();
  }
}

function isShowControlLockedByPin() {
  return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length < 4);
}

function submitShowUpdate(patchObj, okMsg, feedbackTarget) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  var msgFn = feedbackTarget === "stage" ? setStageMonitorMessage : setShowDirectorMessage;
  if (!roomsEnabled) {
    msgFn("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    msgFn("err", t("errRoomShutdown"));
    return;
  }
  if (isShowControlLockedByPin()) {
    msgFn("err", t("roomDisplayPinNotice"));
    return;
  }
  var payload = Object.assign({ pin: getCleanPin() }, patchObj || {});
  showDirectorBusy = true;
  renderStageMonitorBar();
  renderShowDirectorControls();

  fetch("/api/v1/rooms/" + roomId + "/show", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
    .then(readJsonSafe)
    .then(function (res) {
      showDirectorBusy = false;
      if (res.status >= 200 && res.status < 300) {
        msgFn("ok", okMsg || t("showSavedOk"));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else if (res.body) {
          applyShowDirectorStateFromRoom(res.body, { silent: true, partial: true });
        } else {
          loadRoomState();
        }
      } else {
        renderStageMonitorBar();
        renderShowDirectorControls();
        msgFn("err", extractErrorMsg(res.body, t("errShowFallback", { status: res.status })));
      }
    })
    .catch(function () {
      showDirectorBusy = false;
      renderStageMonitorBar();
      renderShowDirectorControls();
      msgFn("err", t("errShowNetwork"));
    });
}

function submitRoomTransport(actionName) {
  var roomId = getSelectedRoom();
  var cleanAction = String(actionName || "").trim().toLowerCase();
  if (!cleanAction) return;
  if (!roomsEnabled) {
    setStageMonitorMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setStageMonitorMessage("err", t("errRoomShutdown"));
    return;
  }
  if (isShowControlLockedByPin()) {
    setStageMonitorMessage("err", t("roomDisplayPinNotice"));
    return;
  }
  showDirectorBusy = true;
  renderStageMonitorBar();

  fetch("/api/v1/rooms/" + roomId + "/transport", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: cleanAction, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      showDirectorBusy = false;
      if (res.status >= 200 && res.status < 300) {
        setStageMonitorMessage("ok", t("stageTransportSent", { action: cleanAction.toUpperCase() }));
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          if (res.body && res.body.playbackTransport) {
            roomShowState.playbackTransport = res.body.playbackTransport;
          }
          renderStageMonitorBar();
          loadRoomState();
        }
      } else {
        renderStageMonitorBar();
        setStageMonitorMessage("err", extractErrorMsg(res.body, t("errTransportFallback", { status: res.status })));
      }
    })
    .catch(function () {
      showDirectorBusy = false;
      renderStageMonitorBar();
      setStageMonitorMessage("err", t("errTransportNetwork"));
    });
}

function fireShowCueEntry(cueObj, sourceTarget) {
  if (!cueObj || typeof cueObj !== "object") return;
  var patch = { activeCueName: String(cueObj.name || "").trim().slice(0, 60) };
  if (typeof cueObj.fadeSeconds === "number") patch.fadeSeconds = cueObj.fadeSeconds;
  if (typeof cueObj.lightIntensity === "number") patch.lightIntensity = cueObj.lightIntensity;
  if (typeof cueObj.lightSpeed === "number") patch.lightSpeed = cueObj.lightSpeed;
  if (typeof cueObj.showBpm === "number") patch.showBpm = cueObj.showBpm;
  if (typeof cueObj.fixtureMask === "number") patch.fixtureMask = cueObj.fixtureMask;
  if (typeof cueObj.blackoutActive === "boolean") patch.blackoutActive = cueObj.blackoutActive;
  if (typeof cueObj.curtainActive === "boolean") patch.curtainActive = cueObj.curtainActive;
  if (typeof cueObj.screenBrightness === "number") patch.screenBrightness = cueObj.screenBrightness;
  if (typeof cueObj.audioDucking === "boolean") patch.audioDucking = cueObj.audioDucking;
  submitShowUpdate(patch, t("showCueFiredOk", { name: patch.activeCueName }), sourceTarget);
}

function readShowEngineInputs() {
  var fadeVal = showFadeRange ? Number(showFadeRange.value) : roomShowState.fadeSeconds;
  var intPct = showLightIntensityRange ? Number(showLightIntensityRange.value) : Math.round(roomShowState.lightIntensity * 100);
  var spdPct = showLightSpeedRange ? Number(showLightSpeedRange.value) : Math.round(roomShowState.lightSpeed * 100);
  var dimPct = showScreenDimmerRange ? Number(showScreenDimmerRange.value) : Math.round(roomShowState.screenBrightness * 100);
  var bpmRaw = showBpmInput ? Number(showBpmInput.value) : roomShowState.showBpm;
  return {
    fadeSeconds: isFinite(fadeVal) ? Math.max(0, Math.min(8, fadeVal)) : 1.5,
    lightIntensity: isFinite(intPct) ? Math.max(0, Math.min(2, Math.round((intPct / 100) * 100) / 100)) : 1.0,
    lightSpeed: isFinite(spdPct) ? Math.max(0.25, Math.min(3, Math.round((spdPct / 100) * 100) / 100)) : 1.0,
    screenBrightness: isFinite(dimPct) ? Math.max(0.1, Math.min(1.5, Math.round((dimPct / 100) * 100) / 100)) : 1.0,
    showBpm: (isFinite(bpmRaw) && bpmRaw > 0) ? Math.max(40, Math.min(220, Math.round(bpmRaw))) : 0,
    fixtureMask: roomShowState.fixtureMask,
    blackoutActive: roomShowState.blackoutActive,
    curtainActive: roomShowState.curtainActive,
    audioDucking: roomShowState.audioDucking
  };
}

function saveCurrentShowToCueSlot(slotIdx) {
  var idx = Math.max(0, Math.min(5, Math.floor(Number(slotIdx) || 0)));
  var rawName = showCueNameInput ? String(showCueNameInput.value || "").trim() : "";
  var existingCue = roomShowState.cues[idx];
  var cueName = rawName || (existingCue && existingCue.name) || ("Cue " + String(idx + 1));
  var engineVals = readShowEngineInputs();
  var newCue = Object.assign({ name: cueName.slice(0, 40) }, engineVals);
  if (studioBrandColorA) newCue.brandColorA = studioBrandColorA;
  if (studioBrandColorB) newCue.brandColorB = studioBrandColorB;

  var nextCues = [];
  var targetLen = Math.min(6, Math.max(roomShowState.cues.length, idx + 1));
  for (var i = 0; i < targetLen; i++) {
    if (i === idx) {
      nextCues.push(newCue);
    } else if (roomShowState.cues[i]) {
      nextCues.push(normalizeShowCueEntry(roomShowState.cues[i], i));
    } else {
      nextCues.push({ name: "Cue " + String(i + 1) });
    }
  }
  submitShowUpdate(
    { cues: nextCues, activeCueName: newCue.name },
    t("showCueSavedOk", { slot: idx + 1 }),
    "show"
  );
}

function syncShowRangeLabels() {
  if (showFadeValue && showFadeRange) {
    showFadeValue.textContent = String(Number(showFadeRange.value || 0)) + "s";
  }
  if (showLightIntensityValue && showLightIntensityRange) {
    showLightIntensityValue.textContent = String(Math.round(Number(showLightIntensityRange.value || 0))) + "%";
  }
  if (showLightSpeedValue && showLightSpeedRange) {
    var spd = (Number(showLightSpeedRange.value || 100) / 100).toFixed(2);
    showLightSpeedValue.textContent = spd + "x";
  }
  if (showScreenDimmerValue && showScreenDimmerRange) {
    showScreenDimmerValue.textContent = String(Math.round(Number(showScreenDimmerRange.value || 100))) + "%";
  }
}

function renderShowCueDeck() {
  var locked = isShowControlLockedByPin();
  var blocked = isRoomControlBlocked() || locked || showDirectorBusy;
  if (showCueDeckGrid) {
    clearNode(showCueDeckGrid);
    for (var i = 0; i < 6; i++) {
      (function (slotIdx) {
        var cueObj = roomShowState.cues[slotIdx] || null;
        var hasCue = Boolean(cueObj && cueObj.name);
        var isActive = Boolean(hasCue && roomShowState.activeCueName && cueObj.name === roomShowState.activeCueName);

        var card = document.createElement("div");
        card.className = "show-cue-card" + (isActive ? " is-active" : "");

        var head = document.createElement("div");
        head.className = "show-cue-card-head";
        var numSpan = document.createElement("span");
        numSpan.className = "show-cue-slot-num";
        numSpan.textContent = "#" + String(slotIdx + 1);
        head.appendChild(numSpan);

        var nameSpan = document.createElement("span");
        nameSpan.className = "show-cue-slot-name";
        nameSpan.textContent = hasCue ? cueObj.name : t("showCueEmptySlot", { slot: slotIdx + 1 });
        head.appendChild(nameSpan);
        card.appendChild(head);

        var acts = document.createElement("div");
        acts.className = "show-cue-card-actions";

        var fireBtn = document.createElement("button");
        fireBtn.type = "button";
        fireBtn.id = "showCueFireBtn" + String(slotIdx);
        fireBtn.className = (isActive ? "play-now" : "primary") + " sm";
        fireBtn.setAttribute("data-role", "cue-fire");
        fireBtn.setAttribute("data-cue-slot", String(slotIdx));
        fireBtn.textContent = t("showCueFireBtn");
        fireBtn.disabled = blocked || !hasCue;
        fireBtn.addEventListener("click", function () {
          if (cueObj) fireShowCueEntry(cueObj, "show");
        });
        acts.appendChild(fireBtn);

        var saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.id = "showCueSaveBtn" + String(slotIdx);
        saveBtn.className = "sec sm";
        saveBtn.setAttribute("data-role", "cue-save");
        saveBtn.setAttribute("data-cue-slot", String(slotIdx));
        saveBtn.textContent = t("showCueSaveBtn");
        saveBtn.disabled = blocked;
        saveBtn.addEventListener("click", function () {
          saveCurrentShowToCueSlot(slotIdx);
        });
        acts.appendChild(saveBtn);

        card.appendChild(acts);
        showCueDeckGrid.appendChild(card);
      })(i);
    }
  }

  for (var q = 0; q < 6; q++) {
    var qBtn = document.getElementById("stageQuickCue" + String(q));
    if (!qBtn) continue;
    var qCue = roomShowState.cues[q] || null;
    var qHas = Boolean(qCue && qCue.name);
    var qAct = Boolean(qHas && roomShowState.activeCueName && qCue.name === roomShowState.activeCueName);
    qBtn.textContent = qHas ? (String(q + 1) + " \u00b7 " + qCue.name.slice(0, 12)) : String(q + 1);
    qBtn.title = qHas ? qCue.name : t("showCueEmptySlot", { slot: q + 1 });
    qBtn.classList.toggle("is-active", qAct);
    qBtn.disabled = blocked || !qHas;
  }
}

function renderStageMonitorBar() {
  if (stageMonitorBar) {
    stageMonitorBar.classList.toggle("hidden", !roomsEnabled);
  }
  updateStageClockReadout();
  if (stageActiveCuePill) {
    stageActiveCuePill.textContent = roomShowState.activeCueName || t("stageCueNone");
  }
  var isPaused = roomShowState.playbackTransport === "paused";
  if (stageTransportPill) {
    stageTransportPill.textContent = isPaused ? t("stageTransportPaused") : t("stageTransportPlaying");
    stageTransportPill.classList.toggle("is-paused", isPaused);
  }
  var locked = isShowControlLockedByPin();
  var disabled = isRoomControlBlocked() || locked || showDirectorBusy;

  if (stageBlackoutBtn) {
    stageBlackoutBtn.classList.toggle("is-active", roomShowState.blackoutActive);
    stageBlackoutBtn.setAttribute("aria-pressed", roomShowState.blackoutActive ? "true" : "false");
    stageBlackoutBtn.disabled = disabled;
  }
  if (stageCurtainBtn) {
    stageCurtainBtn.classList.toggle("is-active-warn", roomShowState.curtainActive);
    stageCurtainBtn.setAttribute("aria-pressed", roomShowState.curtainActive ? "true" : "false");
    stageCurtainBtn.disabled = disabled;
  }
  if (stageDuckingBtn) {
    stageDuckingBtn.classList.toggle("is-active-warn", roomShowState.audioDucking);
    stageDuckingBtn.setAttribute("aria-pressed", roomShowState.audioDucking ? "true" : "false");
    stageDuckingBtn.disabled = disabled;
  }
  if (stageTransportPlayBtn) {
    stageTransportPlayBtn.classList.toggle("is-active", !isPaused);
    stageTransportPlayBtn.disabled = disabled;
  }
  if (stageTransportPauseBtn) {
    stageTransportPauseBtn.classList.toggle("is-active", isPaused);
    stageTransportPauseBtn.disabled = disabled;
  }
  if (stageTransportSkipBtn) stageTransportSkipBtn.disabled = disabled;
  if (stageTransportRestartBtn) stageTransportRestartBtn.disabled = disabled;
  renderShowCueDeck();
}

function renderShowDirectorControls() {
  if (showDirectorWrap) {
    showDirectorWrap.classList.toggle("hidden", !roomsEnabled);
  }
  var locked = isShowControlLockedByPin();
  var disabled = isRoomControlBlocked() || locked || showDirectorBusy;

  if (showCueSeqBadge) {
    if (roomShowState.cueSeq > 0) {
      showCueSeqBadge.classList.remove("hidden");
      showCueSeqBadge.textContent = t("showCueSeqBadge", { seq: roomShowState.cueSeq });
    } else {
      showCueSeqBadge.classList.add("hidden");
      showCueSeqBadge.textContent = "";
    }
  }
  if (showPrewarmBadge) {
    if (roomShowState.nextSlot >= 0 && roomShowState.nextTitle) {
      showPrewarmBadge.classList.remove("hidden");
      showPrewarmBadge.textContent = t("showPrewarmNext", { title: roomShowState.nextTitle });
    } else {
      showPrewarmBadge.classList.add("hidden");
      showPrewarmBadge.textContent = "";
    }
  }
  if (showFadeRange && (!document.activeElement || document.activeElement !== showFadeRange)) {
    showFadeRange.value = String(roomShowState.fadeSeconds);
  }
  if (showLightIntensityRange && (!document.activeElement || document.activeElement !== showLightIntensityRange)) {
    showLightIntensityRange.value = String(Math.round(roomShowState.lightIntensity * 100));
  }
  if (showLightSpeedRange && (!document.activeElement || document.activeElement !== showLightSpeedRange)) {
    showLightSpeedRange.value = String(Math.round(roomShowState.lightSpeed * 100));
  }
  if (showScreenDimmerRange && (!document.activeElement || document.activeElement !== showScreenDimmerRange)) {
    showScreenDimmerRange.value = String(Math.round(roomShowState.screenBrightness * 100));
  }
  syncShowRangeLabels();

  if (showBpmInput && (!document.activeElement || document.activeElement !== showBpmInput)) {
    showBpmInput.value = String(roomShowState.showBpm > 0 ? Math.round(roomShowState.showBpm) : 0);
  }
  if (showFixtureChips && showFixtureChips.children) {
    for (var fi = 0; fi < showFixtureChips.children.length; fi++) {
      var fBtn = showFixtureChips.children[fi];
      if (!fBtn || !fBtn.getAttribute) continue;
      var bit = parseInt(fBtn.getAttribute("data-fixture-bit") || "0", 10);
      if (!bit) continue;
      var on = (roomShowState.fixtureMask & bit) !== 0;
      fBtn.classList.toggle("active", on);
      fBtn.setAttribute("aria-pressed", on ? "true" : "false");
      fBtn.disabled = disabled;
    }
  }
  if (showBlackoutBtn) {
    showBlackoutBtn.classList.toggle("is-active", roomShowState.blackoutActive);
    showBlackoutBtn.setAttribute("aria-pressed", roomShowState.blackoutActive ? "true" : "false");
    showBlackoutBtn.disabled = disabled;
  }
  if (showCurtainBtn) {
    showCurtainBtn.classList.toggle("is-active-warn", roomShowState.curtainActive);
    showCurtainBtn.setAttribute("aria-pressed", roomShowState.curtainActive ? "true" : "false");
    showCurtainBtn.disabled = disabled;
  }
  if (showDuckingBtn) {
    showDuckingBtn.classList.toggle("is-active-warn", roomShowState.audioDucking);
    showDuckingBtn.setAttribute("aria-pressed", roomShowState.audioDucking ? "true" : "false");
    showDuckingBtn.disabled = disabled;
  }
  if (showCountdownTitleInput && (!document.activeElement || document.activeElement !== showCountdownTitleInput)) {
    showCountdownTitleInput.value = roomShowState.countdownTitle || "";
  }
  if (showFadeRange) showFadeRange.disabled = disabled;
  if (showLightIntensityRange) showLightIntensityRange.disabled = disabled;
  if (showLightSpeedRange) showLightSpeedRange.disabled = disabled;
  if (showScreenDimmerRange) showScreenDimmerRange.disabled = disabled;
  if (showCueNameInput) showCueNameInput.disabled = disabled;
  if (showTapBpmBtn) showTapBpmBtn.disabled = disabled;
  if (showBpmInput) showBpmInput.disabled = disabled;
  if (showBpmApplyBtn) showBpmApplyBtn.disabled = disabled;
  if (showBpmOffBtn) {
    showBpmOffBtn.disabled = disabled;
    showBpmOffBtn.textContent = t("showBpmOffBtn") + (roomShowState.showBpm <= 0 ? " (" + t("showBpmOffLabel") + ")" : "");
  }
  if (showApplyEngineBtn) showApplyEngineBtn.disabled = disabled;
  if (showCountdownTitleInput) showCountdownTitleInput.disabled = disabled;
  if (showCountdownSecondsInput) showCountdownSecondsInput.disabled = disabled;
  if (showCountdownStartBtn) showCountdownStartBtn.disabled = disabled;
  if (showCountdownClearBtn) showCountdownClearBtn.disabled = disabled;

  updateStageClockReadout();
  renderShowCueDeck();
}

function handleTapBpm() {
  var nowMs = Date.now();
  if (tapBpmTimestamps.length && (nowMs - tapBpmTimestamps[tapBpmTimestamps.length - 1]) > 2500) {
    tapBpmTimestamps = [];
  }
  tapBpmTimestamps.push(nowMs);
  if (tapBpmTimestamps.length > 6) {
    tapBpmTimestamps.shift();
  }
  if (tapBpmTimestamps.length >= 2) {
    var avgMs = (tapBpmTimestamps[tapBpmTimestamps.length - 1] - tapBpmTimestamps[0]) / (tapBpmTimestamps.length - 1);
    if (avgMs > 0) {
      var bpm = Math.max(40, Math.min(220, Math.round(60000 / avgMs)));
      if (showBpmInput) showBpmInput.value = String(bpm);
      submitShowUpdate({ showBpm: bpm }, null, "show");
    }
  }
}

if (stageBlackoutBtn) {
  stageBlackoutBtn.addEventListener("click", function () {
    submitShowUpdate({ blackoutActive: !roomShowState.blackoutActive }, null, "stage");
  });
}
if (stageCurtainBtn) {
  stageCurtainBtn.addEventListener("click", function () {
    submitShowUpdate({ curtainActive: !roomShowState.curtainActive }, null, "stage");
  });
}
if (stageDuckingBtn) {
  stageDuckingBtn.addEventListener("click", function () {
    submitShowUpdate({ audioDucking: !roomShowState.audioDucking }, null, "stage");
  });
}
if (stageQuickCueBar) {
  stageQuickCueBar.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== stageQuickCueBar && (!btn.getAttribute || !btn.getAttribute("data-cue-idx"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === stageQuickCueBar || !btn.getAttribute) return;
    var idx = parseInt(btn.getAttribute("data-cue-idx") || "-1", 10);
    if (idx >= 0 && idx < 6 && roomShowState.cues[idx]) {
      fireShowCueEntry(roomShowState.cues[idx], "stage");
    }
  });
}
if (stageTransportBar) {
  stageTransportBar.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== stageTransportBar && (!btn.getAttribute || !btn.getAttribute("data-transport"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === stageTransportBar || !btn.getAttribute) return;
    var act = btn.getAttribute("data-transport");
    if (act) submitRoomTransport(act);
  });
}

if (showFadeRange) {
  showFadeRange.addEventListener("input", syncShowRangeLabels);
  showFadeRange.addEventListener("change", function () {
    submitShowUpdate({ fadeSeconds: readShowEngineInputs().fadeSeconds }, null, "show");
  });
}
if (showLightIntensityRange) {
  showLightIntensityRange.addEventListener("input", syncShowRangeLabels);
  showLightIntensityRange.addEventListener("change", function () {
    submitShowUpdate({ lightIntensity: readShowEngineInputs().lightIntensity }, null, "show");
  });
}
if (showLightSpeedRange) {
  showLightSpeedRange.addEventListener("input", syncShowRangeLabels);
  showLightSpeedRange.addEventListener("change", function () {
    submitShowUpdate({ lightSpeed: readShowEngineInputs().lightSpeed }, null, "show");
  });
}
if (showScreenDimmerRange) {
  showScreenDimmerRange.addEventListener("input", syncShowRangeLabels);
  showScreenDimmerRange.addEventListener("change", function () {
    submitShowUpdate({ screenBrightness: readShowEngineInputs().screenBrightness }, null, "show");
  });
}
if (showTapBpmBtn) {
  showTapBpmBtn.addEventListener("click", handleTapBpm);
}
if (showBpmApplyBtn) {
  showBpmApplyBtn.addEventListener("click", function () {
    var raw = showBpmInput ? Number(showBpmInput.value) : 0;
    var eff = (isFinite(raw) && raw > 0) ? Math.max(40, Math.min(220, Math.round(raw))) : 0;
    if (showBpmInput) showBpmInput.value = String(eff);
    submitShowUpdate({ showBpm: eff }, null, "show");
  });
}
if (showBpmOffBtn) {
  showBpmOffBtn.addEventListener("click", function () {
    if (showBpmInput) showBpmInput.value = "0";
    submitShowUpdate({ showBpm: 0 }, null, "show");
  });
}
if (showFixtureChips) {
  showFixtureChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== showFixtureChips && (!btn.getAttribute || !btn.getAttribute("data-fixture-bit"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === showFixtureChips || !btn.getAttribute) return;
    var bit = parseInt(btn.getAttribute("data-fixture-bit") || "0", 10);
    if (!bit) return;
    var nextMask = (roomShowState.fixtureMask ^ bit) & 31;
    submitShowUpdate({ fixtureMask: nextMask }, null, "show");
  });
}
if (showBlackoutBtn) {
  showBlackoutBtn.addEventListener("click", function () {
    submitShowUpdate({ blackoutActive: !roomShowState.blackoutActive }, null, "show");
  });
}
if (showCurtainBtn) {
  showCurtainBtn.addEventListener("click", function () {
    submitShowUpdate({ curtainActive: !roomShowState.curtainActive }, null, "show");
  });
}
if (showDuckingBtn) {
  showDuckingBtn.addEventListener("click", function () {
    submitShowUpdate({ audioDucking: !roomShowState.audioDucking }, null, "show");
  });
}
if (showApplyEngineBtn) {
  showApplyEngineBtn.addEventListener("click", function () {
    submitShowUpdate(readShowEngineInputs(), null, "show");
  });
}
if (showCountdownStartBtn) {
  showCountdownStartBtn.addEventListener("click", function () {
    var titleVal = showCountdownTitleInput ? String(showCountdownTitleInput.value || "").trim().slice(0, 60) : "";
    var secVal = showCountdownSecondsInput ? Number(showCountdownSecondsInput.value) : 300;
    var cleanSec = isFinite(secVal) ? Math.max(5, Math.min(86400, Math.round(secVal))) : 300;
    if (showCountdownSecondsInput) showCountdownSecondsInput.value = String(cleanSec);
    submitShowUpdate(
      { countdownTitle: titleVal, countdownSeconds: cleanSec },
      t("showCountdownStartedOk"),
      "show"
    );
  });
}
if (showCountdownClearBtn) {
  showCountdownClearBtn.addEventListener("click", function () {
    if (showCountdownTitleInput) showCountdownTitleInput.value = "";
    submitShowUpdate(
      { countdownTitle: "", countdownUntilUnix: 0 },
      t("showCountdownClearedOk"),
      "show"
    );
  });
}

// ---- Wave 2: Live A/B Program Mixer (Regie) ----
function setMixerMessage(kind, text) {
  if (!mixerMsg) return;
  if (!text) {
    mixerMsg.className = "msg hidden";
    mixerMsg.textContent = "";
    return;
  }
  mixerMsg.className = "msg " + (kind || "info");
  mixerMsg.classList.remove("hidden");
  mixerMsg.textContent = text;
}

function translateDeckStatus(rawStatus) {
  var st = String(rawStatus || "empty").toLowerCase().trim();
  if (st === "probing") return t("mixerDeckStatusProbing");
  if (st === "ready") return t("mixerDeckStatusReady");
  if (st === "live") return t("mixerDeckStatusLive");
  if (st === "error") return t("mixerDeckStatusError");
  return t("mixerDeckStatusEmpty");
}

function applyMixerStatePayload(mObj, programUrl) {
  if (!mObj || typeof mObj !== "object") return;
  mixerState.enabled = Boolean(mObj.enabled);
  roomProgramMixerEnabled = mixerState.enabled;
  if (typeof programUrl === "string" && programUrl) {
    roomProgramMixerUrl = programUrl;
  } else if (!mixerState.enabled) {
    roomProgramMixerUrl = "";
  }
  mixerState.activeDeck = String(mObj.activeDeck || "A").toUpperCase() === "B" ? "B" : "A";
  if (mObj.deckA && typeof mObj.deckA === "object") {
    mixerState.deckA = Object.assign({}, mixerState.deckA, mObj.deckA);
  }
  if (mObj.deckB && typeof mObj.deckB === "object") {
    mixerState.deckB = Object.assign({}, mixerState.deckB, mObj.deckB);
  }
  if (mObj.transitionStyle) {
    mixerState.transitionStyle = String(mObj.transitionStyle).toLowerCase();
  }
  if (typeof mObj.transitionSeconds === "number" && isFinite(mObj.transitionSeconds)) {
    mixerState.transitionSeconds = Math.max(0, Math.min(6, mObj.transitionSeconds));
  }
  if (typeof mObj.mixRatio === "number" && isFinite(mObj.mixRatio)) {
    mixerState.mixRatio = Math.max(0, Math.min(1, mObj.mixRatio));
  }
  if (mObj.mixMode) {
    mixerState.mixMode = String(mObj.mixMode).toLowerCase();
  }
  if (typeof mObj.afv === "boolean") mixerState.afv = mObj.afv;
  if (typeof mObj.audioGainA === "number" && isFinite(mObj.audioGainA)) {
    mixerState.audioGainA = Math.max(0, Math.min(1.5, mObj.audioGainA));
  }
  if (typeof mObj.audioGainB === "number" && isFinite(mObj.audioGainB)) {
    mixerState.audioGainB = Math.max(0, Math.min(1.5, mObj.audioGainB));
  }
  if (typeof mObj.muteA === "boolean") mixerState.muteA = mObj.muteA;
  if (typeof mObj.muteB === "boolean") mixerState.muteB = mObj.muteB;
  if (typeof mObj.micDucking === "boolean") mixerState.micDucking = mObj.micDucking;
  mixerState.inTransition = Boolean(mObj.inTransition);
  mixerState.lastError = String(mObj.lastError || "").trim();

  renderProgramMixerState();
  syncMixerPreviewPolling();
}

function shouldPollMixerPreviews() {
  var isHidden = typeof document !== "undefined" && Boolean(document.hidden);
  return Boolean(
    hostUnlocked
    && activeNav === "host"
    && activeHostSubTab === "mixer"
    && programMixerAvailable
    && mixerState.enabled
    && !roomShutdown
    && !isHidden
  );
}

function clearMixerPreviewImages() {
  var pairs = [
    { img: mixerDeckAPreviewImg, empty: mixerDeckAPreviewEmpty },
    { img: mixerDeckBPreviewImg, empty: mixerDeckBPreviewEmpty }
  ];
  for (var i = 0; i < pairs.length; i++) {
    if (pairs[i].img) {
      setPreviewImgSrc(pairs[i].img, "");
      pairs[i].img.classList.add("hidden");
    }
    if (pairs[i].empty) {
      pairs[i].empty.classList.remove("hidden");
    }
  }
}

function stopMixerPreviewPolling() {
  if (mixerPreviewTimer && typeof clearInterval === "function") {
    clearInterval(mixerPreviewTimer);
    mixerPreviewTimer = null;
  }
  if (!mixerState.enabled || !hostUnlocked) {
    clearMixerPreviewImages();
  }
}

function refreshMixerPreviewsOnce() {
  if (!shouldPollMixerPreviews()) return;
  var roomId = getSelectedRoom();
  var pinVal = getCleanPin();
  var ts = Date.now();
  var decks = [
    { id: "A", data: mixerState.deckA, img: mixerDeckAPreviewImg, empty: mixerDeckAPreviewEmpty },
    { id: "B", data: mixerState.deckB, img: mixerDeckBPreviewImg, empty: mixerDeckBPreviewEmpty }
  ];
  for (var i = 0; i < decks.length; i++) {
    var d = decks[i];
    var st = String((d.data && d.data.status) || "empty").toLowerCase();
    var hasStream = Boolean(d.data && (st === "ready" || st === "live") && (d.data.resolvedUrl || d.data.url));
    if (hasStream && d.img) {
      var pUrl = "/api/v1/rooms/" + roomId + "/mixer/preview.jpg?deck=" + d.id
        + "&pin=" + encodeURIComponent(pinVal)
        + "&ts=" + String(ts);
      setPreviewImgSrc(d.img, pUrl);
      d.img.classList.remove("hidden");
      if (d.empty) d.empty.classList.add("hidden");
    } else if (d.img) {
      setPreviewImgSrc(d.img, "");
      d.img.classList.add("hidden");
      if (d.empty) d.empty.classList.remove("hidden");
    }
  }
}

function syncMixerPreviewPolling() {
  if (!shouldPollMixerPreviews()) {
    stopMixerPreviewPolling();
    return;
  }
  refreshMixerPreviewsOnce();
  if (!mixerPreviewTimer && typeof setInterval === "function") {
    mixerPreviewTimer = setInterval(function () {
      if (!shouldPollMixerPreviews()) {
        stopMixerPreviewPolling();
        return;
      }
      refreshMixerPreviewsOnce();
    }, 2500);
  }
}

if (mixerDeckAPreviewImg) {
  mixerDeckAPreviewImg.addEventListener("error", function () {
    setPreviewImgSrc(mixerDeckAPreviewImg, "");
    mixerDeckAPreviewImg.classList.add("hidden");
    if (mixerDeckAPreviewEmpty) mixerDeckAPreviewEmpty.classList.remove("hidden");
  });
}
if (mixerDeckBPreviewImg) {
  mixerDeckBPreviewImg.addEventListener("error", function () {
    setPreviewImgSrc(mixerDeckBPreviewImg, "");
    mixerDeckBPreviewImg.classList.add("hidden");
    if (mixerDeckBPreviewEmpty) mixerDeckBPreviewEmpty.classList.remove("hidden");
  });
}

function stopMixerPfl(silent) {
  mixerActivePflDeck = "";
  if (mixerPflPlayer) {
    if (typeof mixerPflPlayer.pause === "function") {
      try { mixerPflPlayer.pause(); } catch (_pErr) {}
    }
    if (typeof mixerPflPlayer.removeAttribute === "function") {
      mixerPflPlayer.removeAttribute("src");
    }
    if (typeof mixerPflPlayer.load === "function") {
      try { mixerPflPlayer.load(); } catch (_lErr) {}
    }
  }
  if (mixerPflWrap) mixerPflWrap.classList.add("hidden");
  if (!silent) {
    setMixerMessage("info", t("mixerPflStopped"));
  }
  renderProgramMixerState();
}

function triggerMixerPfl(deckId) {
  var deck = String(deckId || "A").toUpperCase() === "B" ? "B" : "A";
  if (mixerActivePflDeck === deck) {
    stopMixerPfl(false);
    return;
  }
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown || !programMixerAvailable) return;
  if (isShowControlLockedByPin()) {
    setMixerMessage("err", t("roomDisplayPinNotice"));
    return;
  }
  var url = "/api/v1/rooms/" + roomId + "/mixer/pfl/" + deck + "?pin=" + encodeURIComponent(getCleanPin());
  fetch(url, { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status >= 200 && res.status < 300 && res.body) {
        var pflUrl = String(res.body.pflUrl || res.body.streamUrl || "").trim();
        if (!pflUrl) return;
        mixerActivePflDeck = deck;
        if (mixerPflPlayer) {
          mixerPflPlayer.src = pflUrl;
          if (typeof mixerPflPlayer.play === "function") {
            var playRes = mixerPflPlayer.play();
            if (playRes && typeof playRes.catch === "function") {
              playRes.catch(function () {});
            }
          }
        }
        if (mixerPflLabel) {
          mixerPflLabel.textContent = t("mixerPflPlaying", {
            deck: deck,
            title: String(res.body.title || pflUrl)
          });
        }
        if (mixerPflWrap) mixerPflWrap.classList.remove("hidden");
        renderProgramMixerState();
      } else {
        setMixerMessage("err", extractErrorMsg(res.body, t("errMixerFallback", { status: res.status })));
      }
    })
    .catch(function () {
      setMixerMessage("err", t("errMixerNetwork"));
    });
}

function syncMixerRangeLabels() {
  if (mixerTBarValue && mixerTBarRange) {
    var pct = Math.round(Number(mixerTBarRange.value || 0));
    var side = pct <= 10 ? "A" : (pct >= 90 ? "B" : "A+B");
    mixerTBarValue.textContent = String(pct) + "% (" + side + ")";
  }
  if (mixerAudioGainAVal && mixerAudioGainARange) {
    mixerAudioGainAVal.textContent = String(Math.round(Number(mixerAudioGainARange.value || 100))) + "%";
  }
  if (mixerAudioGainBVal && mixerAudioGainBRange) {
    mixerAudioGainBVal.textContent = String(Math.round(Number(mixerAudioGainBRange.value || 100))) + "%";
  }
}

function renderMixerDeckCard(deckId, dState, els) {
  var isProgram = mixerState.enabled && mixerState.activeDeck === deckId;
  var st = String((dState && dState.status) || "empty").toLowerCase();
  if (els.card) els.card.classList.toggle("is-program", isProgram);
  if (els.roleBadge) {
    els.roleBadge.textContent = isProgram ? t("mixerRoleProgram") : t("mixerRolePreview");
    els.roleBadge.classList.toggle("is-program", isProgram);
  }
  if (els.statusBadge) {
    els.statusBadge.textContent = translateDeckStatus(st);
  }
  if (els.codecBadge) {
    var parts = [];
    if (dState && dState.resolution) parts.push(dState.resolution);
    if (dState && dState.videoCodec) parts.push(dState.videoCodec);
    if (dState && dState.audioCodec) parts.push(dState.audioCodec);
    if (parts.length) {
      els.codecBadge.textContent = parts.join(" \u00b7 ");
      els.codecBadge.classList.remove("hidden");
    } else {
      els.codecBadge.textContent = "";
      els.codecBadge.classList.add("hidden");
    }
  }
  if (els.title) {
    els.title.textContent = (dState && (dState.title || dState.url)) ? String(dState.title || dState.url) : t("mixerDeckEmpty");
  }
  var hasStream = Boolean(dState && (st === "ready" || st === "live") && (dState.resolvedUrl || dState.url));
  if (els.pflBtn) {
    var pflActive = mixerActivePflDeck === deckId;
    els.pflBtn.classList.toggle("is-active", pflActive);
    els.pflBtn.setAttribute("aria-pressed", pflActive ? "true" : "false");
    els.pflBtn.disabled = els.disabled || !mixerState.enabled || !hasStream;
  }
  if (els.urlInput) els.urlInput.disabled = els.disabled || !mixerState.enabled;
  if (els.preloadBtn) els.preloadBtn.disabled = els.disabled || !mixerState.enabled;
  if (els.preloadNextBtn) els.preloadNextBtn.disabled = els.disabled || !mixerState.enabled;
}

function renderProgramMixerState() {
  var serverEnabled = Boolean(programMixerAvailable);
  if (hostSubBtnMixer) {
    hostSubBtnMixer.classList.toggle("hidden", !serverEnabled);
  }
  if (mixerDisabledNotice) {
    mixerDisabledNotice.classList.toggle("hidden", serverEnabled);
  }
  if (mixerStudioWrap) {
    mixerStudioWrap.classList.toggle("hidden", !serverEnabled);
  }
  if (!serverEnabled) return;

  var locked = isShowControlLockedByPin();
  var disabled = isRoomControlBlocked() || locked || mixerBusy;
  var enabled = Boolean(mixerState.enabled);

  if (mixerStatusPill) {
    if (!enabled) {
      mixerStatusPill.className = "pill";
      mixerStatusPill.textContent = t("mixerStatusOffline");
    } else if (mixerState.inTransition) {
      mixerStatusPill.className = "pill audio";
      mixerStatusPill.textContent = t("mixerStatusTransitioning");
    } else {
      mixerStatusPill.className = "pill live";
      mixerStatusPill.textContent = t("mixerStatusLive");
    }
  }
  if (mixerToggleBtn) {
    mixerToggleBtn.textContent = enabled ? t("mixerDisableBtn") : t("mixerEnableBtn");
    mixerToggleBtn.className = (enabled ? "sec danger" : "primary") + " sm";
    mixerToggleBtn.disabled = disabled;
  }

  var effUrl = roomProgramMixerUrl || (enabled ? ("/api/v1/rooms/" + getSelectedRoom() + "/program.m3u8") : "");
  if (mixerProgramUrlWrap) {
    mixerProgramUrlWrap.classList.toggle("hidden", !enabled || !effUrl);
  }
  if (mixerProgramUrlInput) {
    mixerProgramUrlInput.value = effUrl;
  }
  if (mixerCopyProgramUrlBtn) {
    mixerCopyProgramUrlBtn.disabled = !enabled || !effUrl;
  }

  var errText = mixerState.lastError || (mixerState.deckA && mixerState.deckA.error) || (mixerState.deckB && mixerState.deckB.error) || "";
  if (mixerLastErrorBar) {
    if (errText) {
      mixerLastErrorBar.textContent = errText;
      mixerLastErrorBar.classList.remove("hidden");
    } else {
      mixerLastErrorBar.textContent = "";
      mixerLastErrorBar.classList.add("hidden");
    }
  }

  renderMixerDeckCard("A", mixerState.deckA, {
    card: mixerDeckACard,
    roleBadge: mixerDeckARoleBadge,
    statusBadge: mixerDeckAStatusBadge,
    codecBadge: mixerDeckACodecBadge,
    title: mixerDeckATitle,
    urlInput: mixerDeckAUrlInput,
    preloadBtn: mixerDeckAPreloadBtn,
    preloadNextBtn: mixerDeckAPreloadNextBtn,
    pflBtn: mixerDeckAPflBtn,
    disabled: disabled
  });
  renderMixerDeckCard("B", mixerState.deckB, {
    card: mixerDeckBCard,
    roleBadge: mixerDeckBRoleBadge,
    statusBadge: mixerDeckBStatusBadge,
    codecBadge: mixerDeckBCodecBadge,
    title: mixerDeckBTitle,
    urlInput: mixerDeckBUrlInput,
    preloadBtn: mixerDeckBPreloadBtn,
    preloadNextBtn: mixerDeckBPreloadNextBtn,
    pflBtn: mixerDeckBPflBtn,
    disabled: disabled
  });

  if (mixerTBarRange && (!document.activeElement || document.activeElement !== mixerTBarRange)) {
    mixerTBarRange.value = String(Math.round((mixerState.mixRatio || 0) * 100));
  }
  if (mixerTBarRange) mixerTBarRange.disabled = disabled || !enabled;

  if (mixerMixModeChips && mixerMixModeChips.children) {
    for (var mi = 0; mi < mixerMixModeChips.children.length; mi++) {
      var mBtn = mixerMixModeChips.children[mi];
      if (!mBtn || !mBtn.getAttribute) continue;
      var mm = mBtn.getAttribute("data-mix-mode");
      if (!mm) continue;
      var mAct = mm === mixerState.mixMode;
      mBtn.classList.toggle("active", mAct);
      mBtn.setAttribute("aria-pressed", mAct ? "true" : "false");
      mBtn.disabled = disabled || !enabled;
    }
  }

  if (mixerTransitionStyleSelect && (!document.activeElement || document.activeElement !== mixerTransitionStyleSelect)) {
    mixerTransitionStyleSelect.value = mixerState.transitionStyle || "crossfade";
  }
  if (mixerTransitionStyleSelect) mixerTransitionStyleSelect.disabled = disabled || !enabled;
  if (mixerTransitionSecInput && (!document.activeElement || document.activeElement !== mixerTransitionSecInput)) {
    mixerTransitionSecInput.value = String(mixerState.transitionSeconds !== undefined ? mixerState.transitionSeconds : 2);
  }
  if (mixerTransitionSecInput) mixerTransitionSecInput.disabled = disabled || !enabled;

  var standbyDeck = mixerState.activeDeck === "A" ? "B" : "A";
  if (mixerTakeBtn) {
    mixerTakeBtn.textContent = t("mixerTakeBtnDir", { from: mixerState.activeDeck, to: standbyDeck });
    mixerTakeBtn.disabled = disabled || !enabled;
  }

  if (mixerAudioGainARange && (!document.activeElement || document.activeElement !== mixerAudioGainARange)) {
    mixerAudioGainARange.value = String(Math.round((mixerState.audioGainA !== undefined ? mixerState.audioGainA : 1) * 100));
  }
  if (mixerAudioGainARange) mixerAudioGainARange.disabled = disabled || !enabled;
  if (mixerAudioGainBRange && (!document.activeElement || document.activeElement !== mixerAudioGainBRange)) {
    mixerAudioGainBRange.value = String(Math.round((mixerState.audioGainB !== undefined ? mixerState.audioGainB : 1) * 100));
  }
  if (mixerAudioGainBRange) mixerAudioGainBRange.disabled = disabled || !enabled;

  if (mixerMuteABtn) {
    mixerMuteABtn.classList.toggle("is-active", mixerState.muteA);
    mixerMuteABtn.setAttribute("aria-pressed", mixerState.muteA ? "true" : "false");
    mixerMuteABtn.disabled = disabled || !enabled;
  }
  if (mixerMuteBBtn) {
    mixerMuteBBtn.classList.toggle("is-active", mixerState.muteB);
    mixerMuteBBtn.setAttribute("aria-pressed", mixerState.muteB ? "true" : "false");
    mixerMuteBBtn.disabled = disabled || !enabled;
  }
  if (mixerAfvToggle) {
    mixerAfvToggle.checked = Boolean(mixerState.afv);
    mixerAfvToggle.disabled = disabled || !enabled;
  }
  if (mixerMicDuckingBtn) {
    mixerMicDuckingBtn.classList.toggle("is-active-warn", mixerState.micDucking);
    mixerMicDuckingBtn.setAttribute("aria-pressed", mixerState.micDucking ? "true" : "false");
    mixerMicDuckingBtn.disabled = disabled || !enabled;
  }
  syncMixerRangeLabels();
}

function postMixerAction(payload, okMsg, opts) {
  var silent = Boolean(opts && opts.silent);
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    if (!silent) setMixerMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    if (!silent) setMixerMessage("err", t("errRoomShutdown"));
    return;
  }
  if (!programMixerAvailable && payload && payload.action !== "status" && payload.action !== "disable") {
    if (!silent) setMixerMessage("err", t("mixerDisabledNotice"));
    return;
  }
  if (isShowControlLockedByPin()) {
    if (!silent) setMixerMessage("err", t("roomDisplayPinNotice"));
    return;
  }
  var body = Object.assign({ pin: getCleanPin() }, payload || {});
  if (!silent) {
    mixerBusy = true;
    renderProgramMixerState();
  }

  fetch("/api/v1/rooms/" + roomId + "/mixer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  })
    .then(readJsonSafe)
    .then(function (res) {
      mixerBusy = false;
      if (res.status >= 200 && res.status < 300 && res.body) {
        if (okMsg && !silent) setMixerMessage("ok", okMsg);
        if (res.body.mixer) {
          applyMixerStatePayload(res.body.mixer, res.body.programUrl);
        } else {
          renderProgramMixerState();
        }
      } else {
        renderProgramMixerState();
        if (!silent) {
          setMixerMessage("err", extractErrorMsg(res.body, t("errMixerFallback", { status: res.status })));
        }
      }
    })
    .catch(function () {
      mixerBusy = false;
      renderProgramMixerState();
      if (!silent) setMixerMessage("err", t("errMixerNetwork"));
    });
}

function loadMixerStatus(opts) {
  postMixerAction({ action: "status" }, "", { silent: Boolean(opts && opts.silent) });
}

function preloadDeckFromInput(deckId, urlInputEl) {
  var rawUrl = urlInputEl ? String(urlInputEl.value || "").trim() : "";
  var normUrl = normalizeMediaUrl(rawUrl) || rawUrl;
  if (!normUrl) {
    setMixerMessage("err", t("errMixerUrlRequired"));
    return;
  }
  setMixerMessage("info", t("mixerPreloading", { deck: deckId }));
  postMixerAction(
    {
      action: "preload",
      deck: deckId,
      url: normUrl,
      title: "",
      mediaType: "auto"
    },
    t("mixerPreloadedOk", { deck: deckId })
  );
}

function preloadNextQueueToDeck(deckId, urlInputEl) {
  var items = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items : [];
  var nextSeq = (roomShowState.nextPrewarmHint && typeof roomShowState.nextPrewarmHint.seq === "number")
    ? roomShowState.nextPrewarmHint.seq
    : -1;
  var nextItem = null;
  for (var i = 0; i < items.length; i++) {
    if (nextSeq >= 0 && items[i] && items[i].seq === nextSeq) {
      nextItem = items[i];
      break;
    }
  }
  if (!nextItem && items.length >= 2) {
    nextItem = items[1];
  }
  var nextUrl = String((nextItem && (nextItem.sourceUrl || nextItem.url)) || "").trim();
  if (!nextItem || !nextUrl) {
    setMixerMessage("err", t("mixerNoNextQueue"));
    return;
  }
  if (urlInputEl) urlInputEl.value = nextUrl;
  setMixerMessage("info", t("mixerPreloading", { deck: deckId }));
  postMixerAction(
    {
      action: "preload",
      deck: deckId,
      url: nextUrl,
      title: String(nextItem.title || ""),
      mediaType: normalizeMediaType(nextItem.mediaType || "auto")
    },
    t("mixerPreloadedOk", { deck: deckId })
  );
}

if (mixerToggleBtn) {
  mixerToggleBtn.addEventListener("click", function () {
    var nextAct = mixerState.enabled ? "disable" : "enable";
    postMixerAction(
      { action: nextAct },
      nextAct === "enable" ? t("mixerEnabledOk") : t("mixerDisabledOk")
    );
  });
}
if (mixerCopyProgramUrlBtn) {
  mixerCopyProgramUrlBtn.addEventListener("click", function () {
    var u = mixerProgramUrlInput ? String(mixerProgramUrlInput.value || "").trim() : "";
    if (!u) return;
    copyText(u, mixerMsg, t("msgSlotLinkCopied", { url: u }));
  });
}
if (mixerDeckAPreloadBtn) {
  mixerDeckAPreloadBtn.addEventListener("click", function () { preloadDeckFromInput("A", mixerDeckAUrlInput); });
}
if (mixerDeckBPreloadBtn) {
  mixerDeckBPreloadBtn.addEventListener("click", function () { preloadDeckFromInput("B", mixerDeckBUrlInput); });
}
if (mixerDeckAPreloadNextBtn) {
  mixerDeckAPreloadNextBtn.addEventListener("click", function () { preloadNextQueueToDeck("A", mixerDeckAUrlInput); });
}
if (mixerDeckBPreloadNextBtn) {
  mixerDeckBPreloadNextBtn.addEventListener("click", function () { preloadNextQueueToDeck("B", mixerDeckBUrlInput); });
}
if (mixerDeckAPflBtn) {
  mixerDeckAPflBtn.addEventListener("click", function () { triggerMixerPfl("A"); });
}
if (mixerDeckBPflBtn) {
  mixerDeckBPflBtn.addEventListener("click", function () { triggerMixerPfl("B"); });
}
if (mixerPflStopBtn) {
  mixerPflStopBtn.addEventListener("click", function () { stopMixerPfl(false); });
}
if (mixerTBarRange) {
  mixerTBarRange.addEventListener("input", syncMixerRangeLabels);
  mixerTBarRange.addEventListener("change", function () {
    var ratio = Math.max(0, Math.min(1, Number(mixerTBarRange.value || 0) / 100));
    postMixerAction({ action: "mix", mixRatio: ratio }, t("mixerMixUpdatedOk"));
  });
}
if (mixerMixModeChips) {
  mixerMixModeChips.addEventListener("click", function (ev) {
    var btn = ev && ev.target;
    while (btn && btn !== mixerMixModeChips && (!btn.getAttribute || !btn.getAttribute("data-mix-mode"))) {
      btn = btn.parentNode;
    }
    if (!btn || btn === mixerMixModeChips || !btn.getAttribute) return;
    var mode = btn.getAttribute("data-mix-mode");
    if (mode) {
      postMixerAction({ action: "mix", mixMode: mode }, t("mixerMixUpdatedOk"));
    }
  });
}
if (mixerTakeBtn) {
  mixerTakeBtn.addEventListener("click", function () {
    var target = mixerState.activeDeck === "A" ? "B" : "A";
    var style = mixerTransitionStyleSelect ? String(mixerTransitionStyleSelect.value || "crossfade") : "crossfade";
    var durRaw = mixerTransitionSecInput ? Number(mixerTransitionSecInput.value) : 2;
    var dur = isFinite(durRaw) ? Math.max(0, Math.min(6, durRaw)) : 2;
    postMixerAction(
      { action: "transition", targetDeck: target, style: style, duration: dur },
      t("mixerTransitionOk", { deck: target })
    );
  });
}
if (mixerAudioGainARange) {
  mixerAudioGainARange.addEventListener("input", syncMixerRangeLabels);
  mixerAudioGainARange.addEventListener("change", function () {
    var gainA = Math.max(0, Math.min(1.5, Number(mixerAudioGainARange.value || 100) / 100));
    postMixerAction({ action: "mix", audioGainA: gainA }, t("mixerMixUpdatedOk"));
  });
}
if (mixerAudioGainBRange) {
  mixerAudioGainBRange.addEventListener("input", syncMixerRangeLabels);
  mixerAudioGainBRange.addEventListener("change", function () {
    var gainB = Math.max(0, Math.min(1.5, Number(mixerAudioGainBRange.value || 100) / 100));
    postMixerAction({ action: "mix", audioGainB: gainB }, t("mixerMixUpdatedOk"));
  });
}
if (mixerMuteABtn) {
  mixerMuteABtn.addEventListener("click", function () {
    postMixerAction({ action: "mix", muteA: !mixerState.muteA }, t("mixerMixUpdatedOk"));
  });
}
if (mixerMuteBBtn) {
  mixerMuteBBtn.addEventListener("click", function () {
    postMixerAction({ action: "mix", muteB: !mixerState.muteB }, t("mixerMixUpdatedOk"));
  });
}
if (mixerAfvToggle) {
  mixerAfvToggle.addEventListener("change", function () {
    postMixerAction({ action: "mix", afv: Boolean(mixerAfvToggle.checked) }, t("mixerMixUpdatedOk"));
  });
}
if (mixerMicDuckingBtn) {
  mixerMicDuckingBtn.addEventListener("click", function () {
    postMixerAction({ action: "mix", micDucking: !mixerState.micDucking }, t("mixerMixUpdatedOk"));
  });
}

// ---- v2.21.0: Saved Setlists & Host Quick Poll Creator ----
function setHostSetlistMessage(kind, text) {
  if (!hostSetlistMsg) return;
  if (!text) {
    hostSetlistMsg.className = "msg hidden";
    hostSetlistMsg.textContent = "";
    return;
  }
  hostSetlistMsg.className = "msg " + (kind || "info");
  hostSetlistMsg.classList.remove("hidden");
  hostSetlistMsg.textContent = text;
}

function setHostPollMessage(kind, text) {
  if (!hostPollMsg) return;
  if (!text) {
    hostPollMsg.className = "msg hidden";
    hostPollMsg.textContent = "";
    return;
  }
  hostPollMsg.className = "msg " + (kind || "info");
  hostPollMsg.classList.remove("hidden");
  hostPollMsg.textContent = text;
}

function saveRoomSetlist() {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    setHostSetlistMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setHostSetlistMessage("err", t("errRoomShutdown"));
    return;
  }
  var nameVal = String((hostSetlistNameInput && hostSetlistNameInput.value) || "").trim().slice(0, 60);
  if (!nameVal) {
    setHostSetlistMessage("err", t("errSetlistNameRequired"));
    return;
  }
  if (hostSetlistSaveBtn) hostSetlistSaveBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/setlists", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: nameVal, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (hostSetlistSaveBtn) hostSetlistSaveBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        if (hostSetlistNameInput) hostSetlistNameInput.value = "";
        var okTxt = t("msgSetlistSaved", { name: nameVal });
        setHostSetlistMessage("ok", okTxt);
        showPortalToast(okTxt, { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        setHostSetlistMessage("err", extractErrorMsg(res.body, t("errSetlistFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (hostSetlistSaveBtn) hostSetlistSaveBtn.disabled = false;
      setHostSetlistMessage("err", t("errSetlistFallback", { status: 0 }));
    });
}

function loadRoomSetlistPreset(presetId, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown || !presetId) return;
  if (triggerBtn) triggerBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/setlists/" + encodeURIComponent(String(presetId)) + "/load", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        var loadedCount = (res.body && typeof res.body.loaded === "number") ? res.body.loaded : 0;
        var okTxt = t("msgSetlistLoaded", { count: loadedCount });
        setHostSetlistMessage("ok", okTxt);
        showPortalToast(okTxt, { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        setHostSetlistMessage("err", extractErrorMsg(res.body, t("errSetlistFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      setHostSetlistMessage("err", t("errSetlistFallback", { status: 0 }));
    });
}

function deleteRoomSetlistPreset(presetId, triggerBtn) {
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown || !presetId) return;
  if (triggerBtn) triggerBtn.disabled = true;
  var url = "/api/v1/rooms/" + roomId + "/setlists/" + encodeURIComponent(String(presetId))
    + "?pin=" + encodeURIComponent(getCleanPin());
  fetch(url, { method: "DELETE" })
    .then(readJsonSafe)
    .then(function (res) {
      if (triggerBtn) triggerBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        setHostSetlistMessage("ok", t("msgSetlistDeleted"));
        showPortalToast(t("msgSetlistDeleted"), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        setHostSetlistMessage("err", extractErrorMsg(res.body, t("errSetlistFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (triggerBtn) triggerBtn.disabled = false;
      setHostSetlistMessage("err", t("errSetlistFallback", { status: 0 }));
    });
}

function renderHostSetlists() {
  if (!hostSetlistList) return;
  clearNode(hostSetlistList);
  var blocked = isRoomControlBlocked();
  if (hostSetlistSaveBtn) hostSetlistSaveBtn.disabled = blocked;
  var list = Array.isArray(roomSavedSetlists) ? roomSavedSetlists : [];
  if (!list.length) {
    var empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("hostSetlistEmpty");
    hostSetlistList.appendChild(empty);
    return;
  }
  for (var i = 0; i < list.length; i++) {
    (function (preset) {
      if (!preset || typeof preset !== "object" || !preset.id) return;
      var row = document.createElement("div");
      row.className = "host-setlist-row";

      var info = document.createElement("div");
      info.className = "host-setlist-info";
      var nameEl = document.createElement("span");
      nameEl.className = "host-setlist-name";
      nameEl.textContent = String(preset.name || preset.id);
      info.appendChild(nameEl);

      var cntPill = document.createElement("span");
      cntPill.className = "pill duration";
      cntPill.textContent = t("setlistTrackCount", { count: Math.max(0, Number(preset.count || 0) || 0) });
      info.appendChild(cntPill);
      row.appendChild(info);

      var acts = document.createElement("div");
      acts.className = "host-setlist-actions";

      var loadBtn = document.createElement("button");
      loadBtn.type = "button";
      loadBtn.className = "primary sm";
      loadBtn.setAttribute("data-role", "setlist-load");
      loadBtn.textContent = t("btnSetlistLoad");
      loadBtn.disabled = blocked;
      loadBtn.addEventListener("click", function () {
        loadRoomSetlistPreset(preset.id, loadBtn);
      });
      acts.appendChild(loadBtn);

      var delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "sec danger sm";
      delBtn.setAttribute("data-role", "setlist-delete");
      delBtn.textContent = t("btnSetlistDelete");
      delBtn.disabled = blocked;
      delBtn.addEventListener("click", function () {
        deleteRoomSetlistPreset(preset.id, delBtn);
      });
      acts.appendChild(delBtn);

      row.appendChild(acts);
      hostSetlistList.appendChild(row);
    })(list[i]);
  }
}

function renderHostPollControls() {
  var hasPoll = Boolean(roomActivePoll && roomActivePoll.question);
  var blocked = isRoomControlBlocked();
  if (hostPollStatusPill) {
    hostPollStatusPill.classList.toggle("hidden", !hasPoll);
    if (hasPoll) {
      hostPollStatusPill.className = "pill play-now";
      hostPollStatusPill.textContent = t("hostPollActiveBadge");
    }
  }
  if (hostPollStartBtn) hostPollStartBtn.disabled = blocked;
  if (hostPollCloseBtn) hostPollCloseBtn.disabled = blocked || !hasPoll;
}

function startHostPoll() {
  var roomId = getSelectedRoom();
  if (!roomsEnabled) {
    setHostPollMessage("err", t("errRoomsDisabled"));
    return;
  }
  if (roomShutdown) {
    setHostPollMessage("err", t("errRoomShutdown"));
    return;
  }
  var question = String((hostPollQuestionInput && hostPollQuestionInput.value) || "").trim().slice(0, 120);
  var optInputs = [hostPollOpt0, hostPollOpt1, hostPollOpt2, hostPollOpt3];
  var options = [];
  for (var i = 0; i < optInputs.length; i++) {
    var val = String((optInputs[i] && optInputs[i].value) || "").trim().slice(0, 60);
    if (val) options.push(val);
  }
  if (!question || options.length < 2) {
    setHostPollMessage("err", t("errPollInvalid"));
    return;
  }
  if (hostPollStartBtn) hostPollStartBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/poll", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: question, options: options, pin: getCleanPin() })
  })
    .then(readJsonSafe)
    .then(function (res) {
      if (hostPollStartBtn) hostPollStartBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        if (hostPollQuestionInput) hostPollQuestionInput.value = "";
        for (var j = 0; j < optInputs.length; j++) {
          if (optInputs[j]) optInputs[j].value = "";
        }
        setHostPollMessage("ok", t("msgPollStarted"));
        showPortalToast(t("msgPollStarted"), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        setHostPollMessage("err", extractErrorMsg(res.body, t("errPollFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (hostPollStartBtn) hostPollStartBtn.disabled = false;
      setHostPollMessage("err", t("errPollFallback", { status: 0 }));
    });
}

function closeHostPoll() {
  var roomId = getSelectedRoom();
  if (!roomsEnabled || roomShutdown) return;
  if (hostPollCloseBtn) hostPollCloseBtn.disabled = true;
  fetch("/api/v1/rooms/" + roomId + "/poll?pin=" + encodeURIComponent(getCleanPin()), { method: "DELETE" })
    .then(readJsonSafe)
    .then(function (res) {
      if (hostPollCloseBtn) hostPollCloseBtn.disabled = false;
      if (res.status >= 200 && res.status < 300) {
        setHostPollMessage("ok", t("msgPollClosed"));
        showPortalToast(t("msgPollClosed"), { kind: "ok" });
        if (res.body && res.body.state) {
          renderRoomQueue(res.body.state);
        } else {
          loadRoomState();
        }
      } else {
        setHostPollMessage("err", extractErrorMsg(res.body, t("errPollFallback", { status: res.status })));
      }
    })
    .catch(function () {
      if (hostPollCloseBtn) hostPollCloseBtn.disabled = false;
      setHostPollMessage("err", t("errPollFallback", { status: 0 }));
    });
}

if (hostSetlistSaveBtn) {
  hostSetlistSaveBtn.addEventListener("click", saveRoomSetlist);
}
if (hostSetlistNameInput) {
  hostSetlistNameInput.addEventListener("keydown", function (ev) {
    if (ev && ev.key === "Enter") {
      ev.preventDefault();
      saveRoomSetlist();
    }
  });
}
if (hostPollStartBtn) {
  hostPollStartBtn.addEventListener("click", startHostPoll);
}
if (hostPollCloseBtn) {
  hostPollCloseBtn.addEventListener("click", closeHostPoll);
}

// ---- Wave 2: Extend Fingerprint, Room Render & Language Re-render Hooks ----
if (typeof buildRoomStateFingerprint === "function") {
  var _baseBuildRoomStateFingerprint = buildRoomStateFingerprint;
  buildRoomStateFingerprint = function (data) {
    var base = _baseBuildRoomStateFingerprint(data);
    if (!base || !data || typeof data !== "object") return base;
    return base + "|" + JSON.stringify({
      cs: data.cueSeq || 0,
      acn: data.activeCueName || "",
      fs: data.fadeSeconds !== undefined ? data.fadeSeconds : 1.5,
      li: data.lightIntensity !== undefined ? data.lightIntensity : 1,
      ls: data.lightSpeed !== undefined ? data.lightSpeed : 1,
      bpm: data.showBpm || 0,
      fm: data.fixtureMask !== undefined ? data.fixtureMask : 31,
      bo: Boolean(data.blackoutActive),
      cu: Boolean(data.curtainActive),
      sb: data.screenBrightness !== undefined ? data.screenBrightness : 1,
      ad: Boolean(data.audioDucking),
      ct: data.countdownTitle || "",
      cuu: data.countdownUntilUnix || 0,
      pme: Boolean(data.programMixerEnabled),
      pmu: data.programMixerUrl || "",
      pt: data.playbackTransport || "",
      tsq: data.transportSeq || 0,
      ns: data.nextSlot !== undefined ? data.nextSlot : -1,
      nt: data.nextTitle || "",
      esu: data.eventStartedAtUnix || 0,
      cues: Array.isArray(data.cues) ? data.cues : []
    });
  };
}

if (typeof renderRoomQueue === "function") {
  var _baseRenderRoomQueue = renderRoomQueue;
  renderRoomQueue = function (data, opts) {
    _baseRenderRoomQueue(data, opts);
    lastRoomStateFingerprint = buildRoomStateFingerprint(data);
    applyShowDirectorStateFromRoom(data, opts);
    renderHostSetlists();
    renderHostPollControls();
  };
}

if (typeof reRenderRoomState === "function") {
  var _baseReRenderRoomState = reRenderRoomState;
  reRenderRoomState = function () {
    _baseReRenderRoomState();
    renderStageMonitorBar();
    renderShowDirectorControls();
    renderProgramMixerState();
    renderHostSetlists();
    renderHostPollControls();
  };
}

renderStageMonitorBar();
renderShowDirectorControls();
renderProgramMixerState();
renderHostSetlists();
renderHostPollControls();
