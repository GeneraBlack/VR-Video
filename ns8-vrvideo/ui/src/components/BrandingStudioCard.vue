<template>
  <div class="branding-studio-card" :class="{ 'is-profile': mode === 'profile' }">
    <div class="studio-header">
      <div class="studio-header-main">
        <div class="studio-title-row">
          <h4 v-if="mode === 'global'">{{ $t("settings.branding_title") }}</h4>
          <h5 v-else>
            {{
              $t("settings.profile_studio_title", {
                name: profileName || profileSlug,
              })
            }}
          </h5>
          <span v-if="mode === 'profile' && profileSlug" class="meta-chip">
            {{ profileSlug }}
          </span>
        </div>
        <p class="hint-text">
          {{
            mode === "profile"
              ? $t("settings.profile_studio_desc")
              : $t("settings.branding_studio_desc")
          }}
        </p>
      </div>
      <div class="studio-header-badges">
        <span
          class="branding-badge"
          :class="{
            active: hasIdleBranding,
            'theme-only': !hasIdleBranding && hasThemeOverride,
          }"
        >
          {{ statusBadgeLabel }}
        </span>
        <span v-if="layoutBadgeLabel" class="status-pill pill-accent">
          {{ layoutBadgeLabel }}
        </span>
        <NsButton
          v-if="mode === 'profile'"
          kind="ghost"
          size="small"
          type="button"
          :icon="Close20"
          @click="$emit('close')"
        >
          {{ $t("settings.profile_studio_close") }}
        </NsButton>
      </div>
    </div>

    <NsInlineNotification
      v-if="localError || errorMsg"
      kind="error"
      :title="
        mode === 'profile'
          ? $t('action.manage-profiles')
          : $t('action.manage-branding')
      "
      :description="localError || errorMsg"
      :showCloseButton="true"
      @close="clearErrors"
      class="mg-bottom"
    />
    <NsInlineNotification
      v-if="successMsg"
      kind="success"
      :title="successMsg"
      :showCloseButton="true"
      @close="$emit('clear-success')"
      class="mg-bottom"
    />

    <!-- 3-Slot Stage Atlas Grid -->
    <div class="studio-section mg-bottom">
      <div class="studio-section-label">
        {{ $t("settings.studio_atlas_heading") }}
      </div>
      <div class="studio-slots-grid">
        <div
          v-for="slot in slotDefs"
          :key="slot.key"
          class="studio-slot-tile"
          :class="{
            'has-image': Boolean(slotImageSrc(slot.key)),
            'is-cleared': Boolean(clearSlots[slot.key]),
            'is-pending': Boolean(pendingPreviews[slot.key]),
          }"
        >
          <div class="studio-slot-top">
            <span class="studio-slot-name">{{ $t(slot.labelKey) }}</span>
            <button
              v-if="canClearSlot(slot.key)"
              type="button"
              class="studio-slot-clear-btn"
              :title="
                clearSlots[slot.key]
                  ? $t('settings.studio_slot_undo_clear')
                  : $t('settings.studio_slot_clear_title')
              "
              :aria-label="
                clearSlots[slot.key]
                  ? $t('settings.studio_slot_undo_clear')
                  : $t('settings.studio_slot_clear_title')
              "
              :disabled="isBusy"
              @click="toggleClearSlot(slot.key)"
            >
              {{ clearSlots[slot.key] ? "↺" : "×" }}
            </button>
          </div>

          <label class="studio-slot-dropzone" :for="slotInputId(slot.key)">
            <img
              v-if="slotImageSrc(slot.key)"
              :src="slotImageSrc(slot.key)"
              :alt="$t(slot.labelKey)"
              class="studio-slot-img"
              @error="onSlotImgError(slot.key)"
            />
            <span v-else class="studio-slot-empty">
              {{
                clearSlots[slot.key]
                  ? $t("settings.studio_slot_cleared")
                  : $t(slot.hintKey)
              }}
            </span>
          </label>

          <div class="studio-slot-footer">
            <input
              :id="slotInputId(slot.key)"
              :ref="slotInputRef(slot.key)"
              type="file"
              accept="image/png,image/jpeg"
              class="studio-slot-file-input"
              :disabled="isBusy"
              @change="onSlotFileSelected(slot.key, $event)"
            />
            <span v-if="pendingPreviews[slot.key]" class="slot-state-tag pending">
              {{ $t("settings.studio_slot_pending") }}
            </span>
            <span
              v-else-if="clearSlots[slot.key]"
              class="slot-state-tag cleared"
            >
              {{ $t("settings.studio_slot_cleared") }}
            </span>
            <span
              v-else-if="serverSlots[slot.key]"
              class="slot-state-tag active"
            >
              {{ $t("settings.studio_slot_active") }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- Venue Mode & Brand Colors / Palettes -->
    <div class="studio-section mg-bottom">
      <div class="studio-section-label">
        {{ $t("settings.studio_venue_mode_label") }}
      </div>
      <div
        class="studio-venue-chips"
        role="group"
        :aria-label="$t('settings.studio_venue_mode_label')"
      >
        <button
          v-for="vm in venueModes"
          :key="vm.value || '__inherit__'"
          type="button"
          class="studio-chip"
          :class="{ active: draft.venueMode === vm.value }"
          :aria-pressed="draft.venueMode === vm.value ? 'true' : 'false'"
          :disabled="isBusy"
          @click="draft.venueMode = vm.value"
        >
          {{ $t(vm.labelKey) }}
        </button>
      </div>
    </div>

    <div class="studio-section mg-bottom">
      <div class="studio-section-label">
        {{ $t("settings.studio_colors_label") }}
      </div>
      <div class="studio-colors-row">
        <label class="studio-color-picker">
          <span class="studio-color-label">{{
            $t("settings.studio_color_a")
          }}</span>
          <span class="studio-color-input-wrap">
            <input
              type="color"
              :value="draft.brandColorA || '#00E5FF'"
              :disabled="isBusy"
              @input="onColorInput('brandColorA', $event)"
            />
            <code class="studio-color-hex">{{
              draft.brandColorA || $t("settings.studio_color_auto")
            }}</code>
          </span>
        </label>
        <label class="studio-color-picker">
          <span class="studio-color-label">{{
            $t("settings.studio_color_b")
          }}</span>
          <span class="studio-color-input-wrap">
            <input
              type="color"
              :value="draft.brandColorB || '#FF1FAD'"
              :disabled="isBusy"
              @input="onColorInput('brandColorB', $event)"
            />
            <code class="studio-color-hex">{{
              draft.brandColorB || $t("settings.studio_color_auto")
            }}</code>
          </span>
        </label>
        <NsButton
          kind="ghost"
          size="small"
          type="button"
          :disabled="isBusy || (!draft.brandColorA && !draft.brandColorB)"
          @click="resetColorsToAuto"
        >
          {{ $t("settings.studio_colors_auto_btn") }}
        </NsButton>
      </div>

      <div class="studio-palettes-row">
        <button
          v-for="pal in quickPalettes"
          :key="pal.key"
          type="button"
          class="studio-palette-btn"
          :class="{ active: isPaletteActive(pal) }"
          :disabled="isBusy"
          @click="applyPalette(pal)"
        >
          <span class="studio-swatch-pair" aria-hidden="true">
            <span
              class="studio-swatch"
              :style="{ backgroundColor: pal.colorA }"
            ></span>
            <span
              class="studio-swatch"
              :style="{ backgroundColor: pal.colorB }"
            ></span>
          </span>
          <span>{{ $t(pal.labelKey) }}</span>
        </button>
      </div>
    </div>

    <!-- Event Title & Live Ticker -->
    <div class="form-grid-2 mg-bottom">
      <NsTextInput
        :label="$t('settings.studio_event_title_label')"
        :placeholder="$t('settings.studio_event_title_placeholder')"
        v-model="draft.eventTitle"
        maxlength="80"
        :disabled="isBusy"
      />
      <NsTextInput
        :label="$t('settings.studio_event_ticker_label')"
        :placeholder="$t('settings.studio_event_ticker_placeholder')"
        v-model="draft.eventTicker"
        maxlength="160"
        :disabled="isBusy"
      />
    </div>

    <!-- Composed Atlas Live Preview -->
    <div class="studio-section mg-bottom">
      <div class="studio-section-label">
        {{ $t("settings.studio_atlas_preview_label") }}
      </div>
      <div v-if="atlasPreviewUrl" class="studio-atlas-preview-wrap">
        <img
          :src="atlasPreviewUrl"
          alt="Composed idle branding atlas"
          class="studio-atlas-preview-img"
          @error="atlasLoadError = true"
        />
      </div>
      <div v-else class="studio-atlas-preview-empty">
        <span v-if="hasIdleBranding && !publicOrigin">
          {{ $t("settings.studio_atlas_preview_no_host") }}
        </span>
        <span v-else>
          {{ $t("settings.studio_atlas_preview_empty") }}
        </span>
      </div>
    </div>

    <!-- Primary Studio Actions -->
    <div class="studio-actions mg-bottom">
      <NsButton
        kind="primary"
        type="button"
        :icon="Upload20"
        :loading="loading"
        :disabled="isBusy"
        @click="emitSaveStudio"
      >
        {{ $t("settings.studio_save_atlas_btn") }}
      </NsButton>
      <NsButton
        kind="secondary"
        type="button"
        :icon="Save20"
        :loading="loading"
        :disabled="isBusy"
        @click="emitSaveMeta"
      >
        {{ $t("settings.studio_save_meta_btn") }}
      </NsButton>
      <NsButton
        kind="danger--tertiary"
        type="button"
        :icon="Reset20"
        :disabled="!hasAnyBranding || isBusy"
        @click="$emit('clear')"
      >
        {{
          mode === "profile"
            ? $t("settings.profile_clear_branding")
            : $t("settings.branding_reset_btn")
        }}
      </NsButton>
    </div>

    <!-- Collapsible Legacy Single Poster Quick Upload -->
    <details class="studio-legacy-details mg-bottom">
      <summary class="studio-legacy-summary">
        {{ $t("settings.studio_legacy_summary") }}
      </summary>
      <div class="studio-legacy-body">
        <div class="branding-upload-row mg-bottom-sm">
          <label :for="legacyInputId" class="branding-file-label">
            {{ $t("settings.branding_file_label") }}
          </label>
          <input
            :id="legacyInputId"
            ref="legacyFileInput"
            type="file"
            accept="image/png,image/jpeg"
            class="branding-file-input"
            :disabled="isBusy"
            @change="onLegacyFileSelected"
          />
        </div>
        <div v-if="legacyPreviewUrl" class="branding-preview-wrap mg-bottom-sm">
          <img :src="legacyPreviewUrl" alt="" class="branding-preview" />
        </div>
        <NsButton
          kind="secondary"
          size="small"
          type="button"
          :icon="Upload20"
          :loading="loading"
          :disabled="!legacyBase64 || isBusy"
          @click="emitUploadLegacy"
        >
          {{ $t("settings.studio_legacy_upload_btn") }}
        </NsButton>
      </div>
    </details>
  </div>
</template>

<script>
import Save20 from "@carbon/icons-vue/es/save/20";
import Upload20 from "@carbon/icons-vue/es/upload/20";
import Reset20 from "@carbon/icons-vue/es/reset/20";
import Close20 from "@carbon/icons-vue/es/close/20";

const SLOT_DEFS = [
  {
    key: "logo",
    labelKey: "settings.studio_slot_logo",
    hintKey: "settings.studio_slot_logo_hint",
  },
  {
    key: "poster",
    labelKey: "settings.studio_slot_poster",
    hintKey: "settings.studio_slot_poster_hint",
  },
  {
    key: "banner",
    labelKey: "settings.studio_slot_banner",
    hintKey: "settings.studio_slot_banner_hint",
  },
];

const VENUE_MODES = [
  { value: "default", labelKey: "settings.venue_mode_default" },
  { value: "club", labelKey: "settings.venue_mode_club" },
  { value: "bar", labelKey: "settings.venue_mode_bar" },
  { value: "cinema", labelKey: "settings.venue_mode_cinema" },
  { value: "karaoke", labelKey: "settings.venue_mode_karaoke" },
  { value: "panel", labelKey: "settings.venue_mode_panel" },
  { value: "expo", labelKey: "settings.venue_mode_expo" },
];

const QUICK_PALETTES = [
  {
    key: "cyber",
    labelKey: "settings.palette_cyber_neon",
    colorA: "#00E5FF",
    colorB: "#FF1FAD",
  },
  {
    key: "gala",
    labelKey: "settings.palette_gold_gala",
    colorA: "#F59E0B",
    colorB: "#FDE68A",
  },
  {
    key: "emerald",
    labelKey: "settings.palette_club_emerald",
    colorA: "#10B981",
    colorB: "#06B6D4",
  },
  {
    key: "crimson",
    labelKey: "settings.palette_crimson_theater",
    colorA: "#E11D48",
    colorB: "#F59E0B",
  },
  {
    key: "arctic",
    labelKey: "settings.palette_arctic_holo",
    colorA: "#38BDF8",
    colorB: "#A855F7",
  },
];

function normalizeHexColor(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const cleaned = raw.startsWith("#") ? raw.slice(1) : raw;
  if (!/^[0-9a-fA-F]{6}$/.test(cleaned)) return "";
  return `#${cleaned.toUpperCase()}`;
}

export default {
  name: "BrandingStudioCard",
  props: {
    mode: {
      type: String,
      default: "global",
      validator: (val) => val === "global" || val === "profile",
    },
    brandingState: {
      type: Object,
      default: () => ({}),
    },
    profileSlug: {
      type: String,
      default: "",
    },
    profileName: {
      type: String,
      default: "",
    },
    publicOrigin: {
      type: String,
      default: "",
    },
    loading: {
      type: Boolean,
      default: false,
    },
    disabled: {
      type: Boolean,
      default: false,
    },
    errorMsg: {
      type: String,
      default: "",
    },
    successMsg: {
      type: String,
      default: "",
    },
  },
  data() {
    return {
      Save20,
      Upload20,
      Reset20,
      Close20,
      slotDefs: SLOT_DEFS,
      quickPalettes: QUICK_PALETTES,
      localError: "",
      atlasLoadError: false,
      slotLoadErrors: { logo: false, poster: false, banner: false },
      pendingBase64: { logo: "", poster: "", banner: "" },
      pendingPreviews: { logo: "", poster: "", banner: "" },
      clearSlots: { logo: false, poster: false, banner: false },
      legacyBase64: "",
      legacyPreviewUrl: "",
      draft: {
        venueMode: this.mode === "profile" ? "" : "default",
        brandColorA: "",
        brandColorB: "",
        eventTitle: "",
        eventTicker: "",
      },
    };
  },
  computed: {
    isBusy() {
      return Boolean(this.loading || this.disabled);
    },
    idPrefix() {
      return this.mode === "profile"
        ? `profile_${this.profileSlug || "unknown"}`
        : "global";
    },
    legacyInputId() {
      return `${this.idPrefix}_legacy_branding_input`;
    },
    venueModes() {
      if (this.mode === "profile") {
        return [
          { value: "", labelKey: "settings.venue_mode_inherit" },
          ...VENUE_MODES,
        ];
      }
      return VENUE_MODES;
    },
    hasIdleBranding() {
      return Boolean(this.brandingState && this.brandingState.hasIdleBranding);
    },
    brandingLayout() {
      return String(
        (this.brandingState && this.brandingState.brandingLayout) || "single"
      ).toLowerCase();
    },
    serverSlots() {
      const s = this.brandingState && this.brandingState.slots;
      const hasSlot = (key) => {
        if (Array.isArray(s)) {
          return s.indexOf(key) >= 0;
        }
        if (s && typeof s === "object") {
          return Boolean(s[key]);
        }
        return false;
      };
      return {
        logo: hasSlot("logo"),
        poster: hasSlot("poster"),
        banner: hasSlot("banner"),
      };
    },
    serverSlotVersions() {
      const v = (this.brandingState && this.brandingState.slotVersions) || {};
      return {
        logo: String(v.logo || ""),
        poster: String(v.poster || ""),
        banner: String(v.banner || ""),
      };
    },
    hasThemeOverride() {
      const st = this.brandingState || {};
      const vm = String(st.venueMode || "");
      const hasCustomVenue =
        this.mode === "profile" ? vm !== "" : vm !== "" && vm !== "default";
      return Boolean(
        hasCustomVenue ||
          normalizeHexColor(st.brandColorA) ||
          normalizeHexColor(st.brandColorB) ||
          String(st.eventTitle || "").trim() ||
          String(st.eventTicker || "").trim()
      );
    },
    hasAnyBranding() {
      return Boolean(
        this.hasIdleBranding ||
          this.serverSlots.logo ||
          this.serverSlots.poster ||
          this.serverSlots.banner ||
          this.hasThemeOverride
      );
    },
    statusBadgeLabel() {
      if (this.mode === "profile") {
        if (this.hasIdleBranding) {
          return this.$t("settings.profile_branding_active");
        }
        if (this.hasThemeOverride) {
          return this.$t("settings.profile_branding_theme_only");
        }
        return this.$t("settings.profile_branding_default");
      }
      return this.hasIdleBranding
        ? this.$t("settings.branding_status_active")
        : this.$t("settings.branding_status_default");
    },
    layoutBadgeLabel() {
      if (this.hasIdleBranding) {
        return this.brandingLayout === "atlas2048"
          ? this.$t("settings.studio_layout_atlas")
          : this.$t("settings.studio_layout_single");
      }
      if (this.hasThemeOverride) {
        return this.$t("settings.studio_layout_theme");
      }
      return "";
    },
    atlasPreviewUrl() {
      if (!this.hasIdleBranding || !this.publicOrigin || this.atlasLoadError) {
        return "";
      }
      const ver = encodeURIComponent(
        String((this.brandingState && this.brandingState.idleBrandingVersion) || "0")
      );
      if (this.mode === "profile") {
        if (!this.profileSlug) return "";
        return `${this.publicOrigin}/api/v1/profiles/${encodeURIComponent(
          this.profileSlug
        )}/branding/idle.jpg?v=${ver}`;
      }
      return `${this.publicOrigin}/api/v1/branding/idle.jpg?v=${ver}`;
    },
  },
  watch: {
    profileSlug() {
      this.resetPendingUploads();
      this.syncDraftFromState();
    },
    brandingState: {
      deep: true,
      immediate: true,
      handler() {
        this.atlasLoadError = false;
        this.slotLoadErrors = { logo: false, poster: false, banner: false };
        this.syncDraftFromState();
      },
    },
  },
  methods: {
    slotInputId(slot) {
      return `${this.idPrefix}_slot_${slot}`;
    },
    slotInputRef(slot) {
      return `slotInput_${slot}`;
    },
    syncDraftFromState() {
      const st = this.brandingState || {};
      const rawVm =
        st.venueMode !== undefined && st.venueMode !== null
          ? String(st.venueMode).trim().toLowerCase()
          : "";
      this.draft = {
        venueMode:
          this.mode === "profile" ? rawVm : rawVm || "default",
        brandColorA: normalizeHexColor(st.brandColorA),
        brandColorB: normalizeHexColor(st.brandColorB),
        eventTitle: String(st.eventTitle || ""),
        eventTicker: String(st.eventTicker || ""),
      };
    },
    resetPendingUploads() {
      this.localError = "";
      this.pendingBase64 = { logo: "", poster: "", banner: "" };
      this.pendingPreviews = { logo: "", poster: "", banner: "" };
      this.clearSlots = { logo: false, poster: false, banner: false };
      this.legacyBase64 = "";
      this.legacyPreviewUrl = "";
      for (const def of SLOT_DEFS) {
        const refEntry = this.$refs[this.slotInputRef(def.key)];
        const inputEl = Array.isArray(refEntry) ? refEntry[0] : refEntry;
        if (inputEl) inputEl.value = "";
      }
      if (this.$refs.legacyFileInput) {
        this.$refs.legacyFileInput.value = "";
      }
    },
    clearErrors() {
      this.localError = "";
      this.$emit("clear-error");
    },
    slotImageSrc(slot) {
      if (this.pendingPreviews[slot]) {
        return this.pendingPreviews[slot];
      }
      if (this.clearSlots[slot]) {
        return "";
      }
      if (
        !this.serverSlots[slot] ||
        !this.publicOrigin ||
        this.slotLoadErrors[slot]
      ) {
        return "";
      }
      const ver = encodeURIComponent(
        this.serverSlotVersions[slot] ||
          String((this.brandingState && this.brandingState.idleBrandingVersion) || "0")
      );
      if (this.mode === "profile") {
        if (!this.profileSlug) return "";
        return `${this.publicOrigin}/api/v1/profiles/${encodeURIComponent(
          this.profileSlug
        )}/branding/slot/${slot}?own=1&v=${ver}`;
      }
      return `${this.publicOrigin}/api/v1/branding/slot/${slot}?v=${ver}`;
    },
    onSlotImgError(slot) {
      this.$set(this.slotLoadErrors, slot, true);
    },
    canClearSlot(slot) {
      return Boolean(this.pendingPreviews[slot] || this.serverSlots[slot]);
    },
    toggleClearSlot(slot) {
      this.clearErrors();
      if (this.pendingPreviews[slot]) {
        this.$set(this.pendingBase64, slot, "");
        this.$set(this.pendingPreviews, slot, "");
        const refEntry = this.$refs[this.slotInputRef(slot)];
        const inputEl = Array.isArray(refEntry) ? refEntry[0] : refEntry;
        if (inputEl) inputEl.value = "";
        return;
      }
      if (this.serverSlots[slot]) {
        this.$set(this.clearSlots, slot, !this.clearSlots[slot]);
      }
    },
    readValidatedImageFile(file, onSuccess, inputEl) {
      const mime = String(file.type || "").toLowerCase();
      const name = String(file.name || "").toLowerCase();
      const validType =
        mime === "image/png" ||
        mime === "image/jpeg" ||
        name.endsWith(".png") ||
        name.endsWith(".jpg") ||
        name.endsWith(".jpeg");
      if (!validType) {
        this.localError = this.$t("settings.branding_err_type");
        if (inputEl) inputEl.value = "";
        return;
      }
      if (file.size > 2 * 1024 * 1024) {
        this.localError = this.$t("settings.branding_err_size");
        if (inputEl) inputEl.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const result = String(reader.result || "");
        const idx = result.indexOf(",");
        const b64 = idx >= 0 ? result.slice(idx + 1).trim() : result.trim();
        if (!b64) {
          this.localError = this.$t("settings.branding_err_read");
          return;
        }
        onSuccess(b64, result);
      };
      reader.onerror = () => {
        this.localError = this.$t("settings.branding_err_read");
      };
      reader.readAsDataURL(file);
    },
    onSlotFileSelected(slot, event) {
      this.clearErrors();
      this.$emit("clear-success");
      const inputEl = event && event.target;
      const files = inputEl && inputEl.files;
      const file = files && files[0];
      if (!file) return;
      this.readValidatedImageFile(
        file,
        (b64, dataUrl) => {
          this.$set(this.pendingBase64, slot, b64);
          this.$set(this.pendingPreviews, slot, dataUrl);
          this.$set(this.clearSlots, slot, false);
          this.$set(this.slotLoadErrors, slot, false);
        },
        inputEl
      );
    },
    onLegacyFileSelected(event) {
      this.clearErrors();
      this.$emit("clear-success");
      this.legacyBase64 = "";
      this.legacyPreviewUrl = "";
      const inputEl = event && event.target;
      const files = inputEl && inputEl.files;
      const file = files && files[0];
      if (!file) return;
      this.readValidatedImageFile(
        file,
        (b64, dataUrl) => {
          this.legacyBase64 = b64;
          this.legacyPreviewUrl = dataUrl;
        },
        inputEl
      );
    },
    onColorInput(field, event) {
      const hex = normalizeHexColor(event && event.target && event.target.value);
      this.draft[field] = hex;
    },
    resetColorsToAuto() {
      this.draft.brandColorA = "";
      this.draft.brandColorB = "";
    },
    isPaletteActive(pal) {
      return (
        this.draft.brandColorA === pal.colorA &&
        this.draft.brandColorB === pal.colorB
      );
    },
    applyPalette(pal) {
      this.draft.brandColorA = pal.colorA;
      this.draft.brandColorB = pal.colorB;
    },
    buildMetaPayload() {
      return {
        venueMode: this.draft.venueMode,
        brandColorA: normalizeHexColor(this.draft.brandColorA),
        brandColorB: normalizeHexColor(this.draft.brandColorB),
        eventTitle: String(this.draft.eventTitle || "").trim().slice(0, 80),
        eventTicker: String(this.draft.eventTicker || "").trim().slice(0, 160),
      };
    },
    emitSaveStudio() {
      this.clearErrors();
      const payload = {
        ...this.buildMetaPayload(),
      };
      if (this.pendingBase64.logo) {
        payload.logoBase64 = this.pendingBase64.logo;
      }
      if (this.pendingBase64.poster) {
        payload.posterBase64 = this.pendingBase64.poster;
      }
      if (this.pendingBase64.banner) {
        payload.bannerBase64 = this.pendingBase64.banner;
      }
      const cleared = Object.keys(this.clearSlots).filter(
        (k) => this.clearSlots[k]
      );
      if (cleared.length) {
        payload.clearSlots = cleared;
      }
      this.$emit("save-studio", payload);
    },
    emitSaveMeta() {
      this.clearErrors();
      this.$emit("save-meta", this.buildMetaPayload());
    },
    emitUploadLegacy() {
      if (!this.legacyBase64) return;
      this.clearErrors();
      this.$emit("upload-legacy", { imageBase64: this.legacyBase64 });
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.branding-studio-card.is-profile {
  padding: $spacing-05;
  border: 1px solid #4589ff;
  background: rgba(15, 98, 254, 0.06);
  margin-bottom: $spacing-05;
}

.studio-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-04;
  flex-wrap: wrap;
  margin-bottom: $spacing-04;
}

.studio-header-main {
  flex: 1;
  min-width: 240px;
}

.studio-title-row {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-02;
}

.studio-header-badges {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.hint-text {
  color: #c6c6c6;
  font-size: 0.85rem;
  line-height: 1.4;
}

.mg-bottom {
  margin-bottom: $spacing-05;
}

.mg-bottom-sm {
  margin-bottom: $spacing-02;
}

.branding-badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 600;
  background: #525252;
  color: #f4f4f4;
}

.branding-badge.active {
  background: #198038;
  color: #ffffff;
}

.branding-badge.theme-only {
  background: #0f62fe;
  color: #ffffff;
}

.status-pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 0.75rem;
  font-weight: 700;
}

.pill-accent {
  background: #0f62fe;
  color: #ffffff;
}

.meta-chip {
  color: #c6c6c6;
  font-size: 0.8rem;
  background: #393939;
  padding: 2px 8px;
  border-radius: 8px;
}

.studio-section-label {
  font-size: 0.8rem;
  font-weight: 600;
  color: #c6c6c6;
  margin-bottom: $spacing-03;
}

.studio-slots-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: $spacing-04;
}

.studio-slot-tile {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
  padding: $spacing-03;
  border: 1px solid #525252;
  background: #161616;
}

.studio-slot-tile.is-pending {
  border-color: #4589ff;
}

.studio-slot-tile.is-cleared {
  border-color: #fa4d56;
}

.studio-slot-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-02;
}

.studio-slot-name {
  font-size: 0.85rem;
  font-weight: 600;
  color: #f4f4f4;
}

.studio-slot-clear-btn {
  appearance: none;
  background: #393939;
  color: #f4f4f4;
  border: 1px solid #6f6f6f;
  width: 22px;
  height: 22px;
  line-height: 1;
  font-size: 0.9rem;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.studio-slot-clear-btn:hover:not(:disabled) {
  background: #da1e28;
  border-color: #da1e28;
}

.studio-slot-dropzone {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 112px;
  border: 1px dashed #6f6f6f;
  background: #262626;
  cursor: pointer;
  overflow: hidden;
  padding: $spacing-02;
}

.studio-slot-img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  display: block;
}

.studio-slot-empty {
  font-size: 0.78rem;
  color: #a8a8a8;
  text-align: center;
}

.studio-slot-footer {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
}

.studio-slot-file-input {
  color: #f4f4f4;
  font-size: 0.78rem;
  max-width: 100%;
}

.slot-state-tag {
  font-size: 0.72rem;
  font-weight: 600;
}

.slot-state-tag.pending {
  color: #78a9ff;
}

.slot-state-tag.active {
  color: #42be65;
}

.slot-state-tag.cleared {
  color: #ff8389;
}

.studio-venue-chips {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-02;
}

.studio-chip {
  appearance: none;
  background: #262626;
  color: #e0e0e0;
  border: 1px solid #525252;
  padding: 6px 12px;
  border-radius: 16px;
  font-size: 0.82rem;
  cursor: pointer;
}

.studio-chip:hover:not(:disabled) {
  border-color: #8d8d8d;
}

.studio-chip.active {
  background: #0f62fe;
  border-color: #0f62fe;
  color: #ffffff;
  font-weight: 600;
}

.studio-colors-row {
  display: flex;
  align-items: center;
  gap: $spacing-04;
  flex-wrap: wrap;
  margin-bottom: $spacing-03;
}

.studio-color-picker {
  display: inline-flex;
  align-items: center;
  gap: $spacing-02;
}

.studio-color-label {
  font-size: 0.82rem;
  color: #c6c6c6;
}

.studio-color-input-wrap {
  display: inline-flex;
  align-items: center;
  gap: $spacing-02;
  background: #161616;
  border: 1px solid #525252;
  padding: 3px 8px;
}

.studio-color-input-wrap input[type="color"] {
  width: 26px;
  height: 22px;
  border: none;
  background: transparent;
  padding: 0;
  cursor: pointer;
}

.studio-color-hex {
  font-size: 0.78rem;
  color: #f4f4f4;
}

.studio-palettes-row {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-02;
}

.studio-palette-btn {
  appearance: none;
  display: inline-flex;
  align-items: center;
  gap: $spacing-02;
  padding: 5px 10px;
  background: #262626;
  color: #f4f4f4;
  border: 1px solid #525252;
  font-size: 0.8rem;
  cursor: pointer;
}

.studio-palette-btn.active {
  border-color: #4589ff;
  background: rgba(15, 98, 254, 0.2);
}

.studio-swatch-pair {
  display: inline-flex;
  align-items: center;
}

.studio-swatch {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.35);
}

.studio-swatch + .studio-swatch {
  margin-left: -4px;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: $spacing-04;
}

.studio-atlas-preview-wrap {
  max-width: 360px;
}

.studio-atlas-preview-img {
  width: 100%;
  height: auto;
  border: 1px solid #525252;
  display: block;
}

.studio-atlas-preview-empty {
  padding: $spacing-04;
  border: 1px dashed #525252;
  background: #161616;
  color: #a8a8a8;
  font-size: 0.82rem;
}

.studio-actions {
  display: flex;
  gap: $spacing-03;
  flex-wrap: wrap;
  align-items: center;
}

.studio-legacy-details {
  border: 1px solid #393939;
  padding: $spacing-03;
  background: #161616;
}

.studio-legacy-summary {
  cursor: pointer;
  font-size: 0.84rem;
  color: #c6c6c6;
  font-weight: 600;
}

.studio-legacy-body {
  margin-top: $spacing-03;
}

.branding-upload-row {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
}

.branding-file-label {
  font-size: 0.82rem;
  color: #c6c6c6;
}

.branding-file-input {
  color: #f4f4f4;
  font-size: 0.875rem;
}

.branding-preview-wrap {
  max-width: 320px;
}

.branding-preview {
  width: 100%;
  height: auto;
  border: 1px solid #525252;
  display: block;
}
</style>
