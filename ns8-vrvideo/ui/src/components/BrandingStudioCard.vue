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
        <span
          v-if="isPngCutoutActive"
          class="status-pill pill-teal"
        >
          {{ $t("settings.studio_badge_png_alpha") }}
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
        <label class="studio-color-picker">
          <span class="studio-color-label">{{
            $t("settings.studio_color_surface")
          }}</span>
          <span class="studio-color-input-wrap">
            <input
              type="color"
              :value="draft.brandColorSurface || '#111827'"
              :disabled="isBusy"
              @input="onColorInput('brandColorSurface', $event)"
            />
            <code class="studio-color-hex">{{
              draft.brandColorSurface || $t("settings.studio_color_auto")
            }}</code>
          </span>
        </label>
        <NsButton
          kind="secondary"
          size="small"
          type="button"
          :icon="MagicWand20"
          :loading="extractingColors"
          :disabled="isBusy || extractingColors || !canExtractLogoColors"
          @click="emitExtractColors"
        >
          {{ $t("settings.studio_extract_colors_btn") }}
        </NsButton>
        <NsButton
          kind="ghost"
          size="small"
          type="button"
          :disabled="
            isBusy ||
            (!draft.brandColorA && !draft.brandColorB && !draft.brandColorSurface)
          "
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
            <span
              class="studio-swatch"
              :style="{ backgroundColor: pal.surfaceColor }"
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

    <!-- v2 Collapsible Section 1: Smart Scaling & Style -->
    <details class="studio-v2-details mg-bottom">
      <summary class="studio-v2-summary">
        {{ $t("settings.studio_v2_scaling_summary") }}
      </summary>
      <div class="studio-v2-body">
        <!-- Per-Slot Transform Selector -->
        <div class="studio-subblock mg-bottom-sm">
          <div class="studio-section-label">
            {{ $t("settings.studio_scaling_slot_label") }}
          </div>
          <div class="studio-venue-chips mg-bottom-sm">
            <button
              v-for="slot in slotDefs"
              :key="'tx_' + slot.key"
              type="button"
              class="studio-chip"
              :class="{ active: activeTransformSlot === slot.key }"
              :disabled="isBusy"
              @click="activeTransformSlot = slot.key"
            >
              {{ $t(slot.labelKey) }}
            </button>
          </div>

          <div class="studio-control-grid">
            <div class="studio-field">
              <span class="studio-field-label">
                {{ $t("settings.studio_fit_mode_label") }}
              </span>
              <div class="studio-fit-card-grid">
                <button
                  v-for="fm in fitModes"
                  :key="fm.value"
                  type="button"
                  class="studio-fit-card-btn"
                  :class="{ active: currentSlotTransform.fit === fm.value }"
                  :disabled="isBusy"
                  @click="setSlotTransformField('fit', fm.value)"
                >
                  <span class="studio-fit-card-title">{{ $t(fm.labelKey) }}</span>
                  <span class="studio-fit-card-desc">{{ $t(fm.descKey) }}</span>
                </button>
              </div>
            </div>

            <div class="studio-field">
              <label class="studio-slider-row">
                <span class="studio-field-label">
                  {{ $t("settings.studio_zoom_label") }}:
                  <strong>{{ Math.round(currentSlotTransform.zoom * 100) }}%</strong>
                </span>
                <input
                  type="range"
                  min="60"
                  max="150"
                  step="5"
                  :value="Math.round(currentSlotTransform.zoom * 100)"
                  :disabled="isBusy"
                  @input="
                    setSlotTransformField(
                      'zoom',
                      Number($event.target.value) / 100
                    )
                  "
                />
              </label>
            </div>

            <div class="studio-field" :class="{ 'studio-field-muted': currentSlotTransform.fit === 'cover' }">
              <label class="studio-slider-row">
                <span class="studio-field-label">
                  {{ $t("settings.studio_padding_label") }}:
                  <strong>{{
                    currentSlotTransform.fit === "cover"
                      ? $t("settings.studio_fit_padding_full_bleed")
                      : currentSlotTransform.padding + " px"
                  }}</strong>
                </span>
                <input
                  type="range"
                  min="0"
                  max="120"
                  step="4"
                  :value="currentSlotTransform.padding"
                  :disabled="isBusy || currentSlotTransform.fit === 'cover'"
                  @input="
                    setSlotTransformField(
                      'padding',
                      Number($event.target.value)
                    )
                  "
                />
              </label>
            </div>

            <div class="studio-field">
              <label class="studio-slider-row">
                <span class="studio-field-label">
                  {{ $t("settings.studio_offset_x_label") }}:
                  <strong>{{ Math.round(currentSlotTransform.offsetX * 100) }}%</strong>
                </span>
                <input
                  type="range"
                  min="-50"
                  max="50"
                  step="5"
                  :value="Math.round(currentSlotTransform.offsetX * 100)"
                  :disabled="isBusy"
                  @input="
                    setSlotTransformField(
                      'offsetX',
                      Number($event.target.value) / 100
                    )
                  "
                />
              </label>
            </div>

            <div class="studio-field">
              <label class="studio-slider-row">
                <span class="studio-field-label">
                  {{ $t("settings.studio_offset_y_label") }}:
                  <strong>{{ Math.round(currentSlotTransform.offsetY * 100) }}%</strong>
                </span>
                <input
                  type="range"
                  min="-50"
                  max="50"
                  step="5"
                  :value="Math.round(currentSlotTransform.offsetY * 100)"
                  :disabled="isBusy"
                  @input="
                    setSlotTransformField(
                      'offsetY',
                      Number($event.target.value) / 100
                    )
                  "
                />
              </label>
            </div>

            <div class="studio-field studio-field-align-end">
              <label class="studio-check">
                <input
                  type="checkbox"
                  :checked="Boolean(currentSlotTransform.autoTrim)"
                  :disabled="isBusy"
                  @change="
                    setSlotTransformField(
                      'autoTrim',
                      Boolean($event.target.checked)
                    )
                  "
                />
                <span>{{ $t("settings.studio_auto_trim_label") }}</span>
              </label>
            </div>
          </div>
        </div>

        <!-- Cutout, Frame & Typography -->
        <div class="studio-subblock">
          <div class="studio-control-grid">
            <div class="studio-field">
              <label class="studio-check">
                <input
                  type="checkbox"
                  :checked="studio.logoBgMode === 'transparent'"
                  :disabled="isBusy"
                  @change="toggleLogoTransparent($event.target.checked)"
                />
                <span>{{ $t("settings.studio_logo_transparent_label") }}</span>
              </label>
              <p class="hint-text">
                {{ $t("settings.studio_logo_transparent_hint") }}
              </p>
            </div>

            <div class="studio-field">
              <cv-select
                :label="$t('settings.studio_logo_bg_mode_label')"
                v-model="studio.logoBgMode"
                :disabled="isBusy"
              >
                <cv-select-option value="studio">
                  {{ $t("settings.studio_logo_bg_studio") }}
                </cv-select-option>
                <cv-select-option value="transparent">
                  {{ $t("settings.studio_logo_bg_transparent") }}
                </cv-select-option>
                <cv-select-option value="solid_dark">
                  {{ $t("settings.studio_logo_bg_solid_dark") }}
                </cv-select-option>
                <cv-select-option value="color_glow">
                  {{ $t("settings.studio_logo_bg_color_glow") }}
                </cv-select-option>
              </cv-select>
            </div>

            <div class="studio-field">
              <span class="studio-field-label">
                {{ $t("settings.studio_frame_style_label") }}
              </span>
              <div class="studio-venue-chips">
                <button
                  v-for="fr in frameStyles"
                  :key="fr.value"
                  type="button"
                  class="studio-chip studio-chip-sm"
                  :class="{ active: studio.frameStyle === fr.value }"
                  :disabled="isBusy"
                  @click="studio.frameStyle = fr.value"
                >
                  {{ $t(fr.labelKey) }}
                </button>
              </div>
            </div>

            <div class="studio-field">
              <span class="studio-field-label">
                {{ $t("settings.studio_font_style_label") }}
              </span>
              <div class="studio-venue-chips">
                <button
                  v-for="ft in fontStyles"
                  :key="ft.value"
                  type="button"
                  class="studio-chip studio-chip-sm"
                  :class="{ active: studio.fontStyle === ft.value }"
                  :disabled="isBusy"
                  @click="studio.fontStyle = ft.value"
                >
                  {{ $t(ft.labelKey) }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </details>

    <!-- v2 Collapsible Section 2: Dynamic Boards & 4-Slide Carousel -->
    <details class="studio-v2-details mg-bottom">
      <summary class="studio-v2-summary">
        {{ $t("settings.studio_v2_boards_summary") }}
      </summary>
      <div class="studio-v2-body">
        <!-- Poster Mode -->
        <div class="studio-subblock mg-bottom-sm">
          <div class="studio-section-label">
            {{ $t("settings.studio_poster_mode_label") }}
          </div>
          <div class="studio-venue-chips mg-bottom-sm">
            <button
              v-for="pm in posterModes"
              :key="pm.value"
              type="button"
              class="studio-chip studio-chip-sm"
              :class="{ active: studio.posterMode === pm.value }"
              :disabled="isBusy"
              @click="studio.posterMode = pm.value"
            >
              {{ $t(pm.labelKey) }}
            </button>
          </div>

          <!-- Inline DJ Lineup Editor -->
          <div
            v-if="studio.posterMode === 'lineup' || studio.posterMode === 'carousel'"
            class="studio-board-editor mg-bottom-sm"
          >
            <NsTextInput
              :label="$t('settings.studio_lineup_heading_label')"
              :placeholder="$t('settings.studio_lineup_heading_placeholder')"
              v-model="studio.boardConfig.lineupHeading"
              maxlength="48"
              :disabled="isBusy"
              class="mg-bottom-sm"
            />
            <div class="studio-section-label">
              {{ $t("settings.studio_lineup_rows_label") }}
              ({{ studio.boardConfig.lineupEntries.length }}/8)
            </div>
            <div
              v-for="(entry, idx) in studio.boardConfig.lineupEntries"
              :key="'lineup_' + idx"
              class="studio-lineup-row"
            >
              <input
                type="text"
                class="studio-inline-input studio-inline-time"
                :placeholder="$t('settings.studio_lineup_time_placeholder')"
                maxlength="16"
                v-model="entry.time"
                :disabled="isBusy"
              />
              <input
                type="text"
                class="studio-inline-input studio-inline-act"
                :placeholder="$t('settings.studio_lineup_act_placeholder')"
                maxlength="48"
                v-model="entry.act"
                :disabled="isBusy"
              />
              <label class="studio-check studio-check-compact">
                <input
                  type="checkbox"
                  v-model="entry.active"
                  :disabled="isBusy"
                />
                <span>{{ $t("settings.studio_lineup_active_label") }}</span>
              </label>
              <button
                type="button"
                class="studio-slot-clear-btn"
                :disabled="isBusy"
                @click="removeLineupEntry(idx)"
              >
                ×
              </button>
            </div>
            <NsButton
              kind="ghost"
              size="small"
              type="button"
              :icon="Add20"
              :disabled="isBusy || studio.boardConfig.lineupEntries.length >= 8"
              @click="addLineupEntry"
            >
              {{ $t("settings.studio_lineup_add_btn") }}
            </NsButton>
          </div>

          <!-- Inline Rules & QR Editor -->
          <div
            v-if="
              studio.posterMode === 'info_qr' ||
              studio.posterMode === 'hybrid_qr' ||
              studio.posterMode === 'carousel'
            "
            class="studio-board-editor mg-bottom-sm"
          >
            <div class="form-grid-2 mg-bottom-sm">
              <NsTextInput
                :label="$t('settings.studio_qr_url_label')"
                :placeholder="$t('settings.studio_qr_url_placeholder')"
                v-model="studio.boardConfig.qrUrl"
                maxlength="256"
                :disabled="isBusy"
              />
              <NsTextInput
                :label="$t('settings.studio_qr_label_label')"
                :placeholder="$t('settings.studio_qr_label_placeholder')"
                v-model="studio.boardConfig.qrLabel"
                maxlength="48"
                :disabled="isBusy"
              />
            </div>
            <div
              v-if="
                studio.posterMode === 'info_qr' ||
                studio.posterMode === 'carousel'
              "
            >
              <NsTextInput
                :label="$t('settings.studio_rules_heading_label')"
                :placeholder="$t('settings.studio_rules_heading_placeholder')"
                v-model="studio.boardConfig.rulesHeading"
                maxlength="48"
                :disabled="isBusy"
                class="mg-bottom-sm"
              />
              <cv-text-area
                :label="$t('settings.studio_rules_lines_label')"
                :placeholder="$t('settings.studio_rules_lines_placeholder')"
                v-model="rulesLinesText"
                :rows="4"
                :disabled="isBusy"
              />
            </div>
          </div>

          <!-- 4-Slide Carousel Controls & Slots -->
          <div
            v-if="studio.posterMode === 'carousel'"
            class="studio-board-editor"
          >
            <div class="form-grid-2 mg-bottom-sm">
              <cv-select
                :label="$t('settings.studio_carousel_interval_label')"
                v-model="carouselIntervalStr"
                :disabled="isBusy"
              >
                <cv-select-option value="10">10s</cv-select-option>
                <cv-select-option value="15">15s</cv-select-option>
                <cv-select-option value="20">20s</cv-select-option>
                <cv-select-option value="30">30s</cv-select-option>
              </cv-select>
              <cv-select
                :label="$t('settings.studio_carousel_slides_count_label')"
                v-model="carouselSlidesStr"
                :disabled="isBusy"
              >
                <cv-select-option value="0">
                  {{ $t("settings.studio_carousel_slides_auto") }}
                </cv-select-option>
                <cv-select-option value="2">
                  {{ $t("settings.studio_carousel_slides_n", { count: 2 }) }}
                </cv-select-option>
                <cv-select-option value="3">
                  {{ $t("settings.studio_carousel_slides_n", { count: 3 }) }}
                </cv-select-option>
                <cv-select-option value="4">
                  {{ $t("settings.studio_carousel_slides_n", { count: 4 }) }}
                </cv-select-option>
              </cv-select>
            </div>
            <p class="hint-text mg-bottom-sm">
              {{ $t("settings.studio_carousel_hint") }}
            </p>
            <div class="studio-extra-slots-grid">
              <div
                v-for="slide in slideSlotDefs"
                :key="slide.key"
                class="studio-slot-tile studio-slot-tile-sm"
                :class="{
                  'is-cleared': Boolean(clearSlots[slide.key]),
                  'is-pending': Boolean(pendingPreviews[slide.key]),
                }"
              >
                <div class="studio-slot-top">
                  <span class="studio-slot-name">
                    {{ $t("settings.studio_slot_slide", { num: slide.num }) }}
                  </span>
                  <button
                    v-if="canClearSlot(slide.key)"
                    type="button"
                    class="studio-slot-clear-btn"
                    :disabled="isBusy"
                    @click="toggleClearSlot(slide.key)"
                  >
                    {{ clearSlots[slide.key] ? "↺" : "×" }}
                  </button>
                </div>
                <label class="studio-slot-dropzone studio-slot-dropzone-sm" :for="slotInputId(slide.key)">
                  <img
                    v-if="slotImageSrc(slide.key)"
                    :src="slotImageSrc(slide.key)"
                    :alt="slide.key"
                    class="studio-slot-img"
                    @error="onSlotImgError(slide.key)"
                  />
                  <span v-else class="studio-slot-empty">
                    {{
                      clearSlots[slide.key]
                        ? $t("settings.studio_slot_cleared")
                        : $t("settings.studio_slot_slide_hint")
                    }}
                  </span>
                </label>
                <input
                  :id="slotInputId(slide.key)"
                  :ref="slotInputRef(slide.key)"
                  type="file"
                  accept="image/png,image/jpeg"
                  class="studio-slot-file-input"
                  :disabled="isBusy"
                  @change="onSlotFileSelected(slide.key, $event)"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- Banner Mode -->
        <div class="studio-subblock">
          <div class="studio-section-label">
            {{ $t("settings.studio_banner_mode_label") }}
          </div>
          <div class="studio-venue-chips mg-bottom-sm">
            <button
              v-for="bm in bannerModes"
              :key="bm.value"
              type="button"
              class="studio-chip studio-chip-sm"
              :class="{ active: studio.bannerMode === bm.value }"
              :disabled="isBusy"
              @click="studio.bannerMode = bm.value"
            >
              {{ $t(bm.labelKey) }}
            </button>
          </div>

          <div
            v-if="studio.bannerMode === 'partners'"
            class="studio-board-editor"
          >
            <p class="hint-text mg-bottom-sm">
              {{ $t("settings.studio_partners_hint") }}
            </p>
            <div class="studio-extra-slots-grid">
              <div
                v-for="partner in partnerSlotDefs"
                :key="partner.key"
                class="studio-slot-tile studio-slot-tile-sm"
                :class="{
                  'is-cleared': Boolean(clearSlots[partner.key]),
                  'is-pending': Boolean(pendingPreviews[partner.key]),
                }"
              >
                <div class="studio-slot-top">
                  <span class="studio-slot-name">
                    {{ $t("settings.studio_slot_partner", { num: partner.num }) }}
                  </span>
                  <button
                    v-if="canClearSlot(partner.key)"
                    type="button"
                    class="studio-slot-clear-btn"
                    :disabled="isBusy"
                    @click="toggleClearSlot(partner.key)"
                  >
                    {{ clearSlots[partner.key] ? "↺" : "×" }}
                  </button>
                </div>
                <label class="studio-slot-dropzone studio-slot-dropzone-sm" :for="slotInputId(partner.key)">
                  <img
                    v-if="slotImageSrc(partner.key)"
                    :src="slotImageSrc(partner.key)"
                    :alt="partner.key"
                    class="studio-slot-img"
                    @error="onSlotImgError(partner.key)"
                  />
                  <span v-else class="studio-slot-empty">
                    {{
                      clearSlots[partner.key]
                        ? $t("settings.studio_slot_cleared")
                        : $t("settings.studio_slot_partner_hint")
                    }}
                  </span>
                </label>
                <input
                  :id="slotInputId(partner.key)"
                  :ref="slotInputRef(partner.key)"
                  type="file"
                  accept="image/png,image/jpeg"
                  class="studio-slot-file-input"
                  :disabled="isBusy"
                  @change="onSlotFileSelected(partner.key, $event)"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </details>

    <!-- v2 Collapsible Section 3: Atmosphere, Spatial Defaults & 8 Named Scene Layers -->
    <details class="studio-v2-details mg-bottom">
      <summary class="studio-v2-summary">
        {{ $t("settings.studio_v2_atmosphere_summary") }}
      </summary>
      <div class="studio-v2-body">
        <!-- Signage FX -->
        <div class="studio-subblock mg-bottom-sm">
          <div class="studio-section-label">
            {{ $t("settings.studio_signage_fx_label") }}
          </div>
          <div class="studio-venue-chips">
            <button
              v-for="fx in signageEffects"
              :key="fx.value"
              type="button"
              class="studio-chip studio-chip-sm"
              :class="{ active: studio.atmosphere.signageEffect === fx.value }"
              :disabled="isBusy"
              @click="studio.atmosphere.signageEffect = fx.value"
            >
              {{ $t(fx.labelKey) }}
            </button>
          </div>
        </div>

        <!-- Brightness / Neon / Fog Sliders -->
        <div class="studio-subblock mg-bottom-sm">
          <div class="studio-control-grid">
            <div class="studio-field">
              <div class="studio-slider-header">
                <span class="studio-field-label">
                  {{ $t("settings.studio_room_brightness_label") }}:
                  <strong>
                    {{
                      studio.atmosphere.roomBrightnessPct === 127
                        ? $t("settings.studio_auto_inherit")
                        : studio.atmosphere.roomBrightnessPct + "%"
                    }}
                  </strong>
                </span>
                <label class="studio-check studio-check-compact">
                  <input
                    type="checkbox"
                    :checked="studio.atmosphere.roomBrightnessPct === 127"
                    :disabled="isBusy"
                    @change="
                      toggleAtmosphereAuto(
                        'roomBrightnessPct',
                        $event.target.checked,
                        80
                      )
                    "
                  />
                  <span>{{ $t("settings.studio_auto_inherit") }}</span>
                </label>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                :value="
                  studio.atmosphere.roomBrightnessPct === 127
                    ? 80
                    : studio.atmosphere.roomBrightnessPct
                "
                :disabled="isBusy || studio.atmosphere.roomBrightnessPct === 127"
                @input="
                  studio.atmosphere.roomBrightnessPct = Number(
                    $event.target.value
                  )
                "
              />
            </div>

            <div class="studio-field">
              <div class="studio-slider-header">
                <span class="studio-field-label">
                  {{ $t("settings.studio_neon_intensity_label") }}:
                  <strong>
                    {{
                      studio.atmosphere.neonIntensityPct === 127
                        ? $t("settings.studio_auto_inherit")
                        : studio.atmosphere.neonIntensityPct * 2 + "%"
                    }}
                  </strong>
                </span>
                <label class="studio-check studio-check-compact">
                  <input
                    type="checkbox"
                    :checked="studio.atmosphere.neonIntensityPct === 127"
                    :disabled="isBusy"
                    @change="
                      toggleAtmosphereAuto(
                        'neonIntensityPct',
                        $event.target.checked,
                        50
                      )
                    "
                  />
                  <span>{{ $t("settings.studio_auto_inherit") }}</span>
                </label>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                :value="
                  studio.atmosphere.neonIntensityPct === 127
                    ? 50
                    : studio.atmosphere.neonIntensityPct
                "
                :disabled="isBusy || studio.atmosphere.neonIntensityPct === 127"
                @input="
                  studio.atmosphere.neonIntensityPct = Number(
                    $event.target.value
                  )
                "
              />
            </div>

            <div class="studio-field">
              <div class="studio-slider-header">
                <span class="studio-field-label">
                  {{ $t("settings.studio_fog_density_label") }}:
                  <strong>
                    {{
                      studio.atmosphere.fogDensityPct === 127
                        ? $t("settings.studio_auto_inherit")
                        : studio.atmosphere.fogDensityPct + "%"
                    }}
                  </strong>
                </span>
                <label class="studio-check studio-check-compact">
                  <input
                    type="checkbox"
                    :checked="studio.atmosphere.fogDensityPct === 127"
                    :disabled="isBusy"
                    @change="
                      toggleAtmosphereAuto(
                        'fogDensityPct',
                        $event.target.checked,
                        25
                      )
                    "
                  />
                  <span>{{ $t("settings.studio_auto_inherit") }}</span>
                </label>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                :value="
                  studio.atmosphere.fogDensityPct === 127
                    ? 25
                    : studio.atmosphere.fogDensityPct
                "
                :disabled="isBusy || studio.atmosphere.fogDensityPct === 127"
                @input="
                  studio.atmosphere.fogDensityPct = Number($event.target.value)
                "
              />
            </div>
          </div>
        </div>

        <!-- Gobo, Photo-Wall Density & Welcome Banner -->
        <div class="studio-subblock mg-bottom-sm">
          <div class="studio-control-grid">
            <div class="studio-field">
              <label class="studio-check">
                <input
                  type="checkbox"
                  v-model="studio.atmosphere.goboEnabled"
                  :disabled="isBusy"
                />
                <span>{{ $t("settings.studio_gobo_enabled_label") }}</span>
              </label>
              <label class="studio-check mg-top-xs">
                <input
                  type="checkbox"
                  v-model="studio.atmosphere.goboRotate"
                  :disabled="isBusy || !studio.atmosphere.goboEnabled"
                />
                <span>{{ $t("settings.studio_gobo_rotate_label") }}</span>
              </label>
            </div>

            <div class="studio-field">
              <cv-select
                :label="$t('settings.studio_photowall_density_label')"
                v-model="photoWallTileCountStr"
                :disabled="isBusy"
              >
                <cv-select-option value="2">
                  {{ $t("settings.studio_photowall_tiles", { count: 2 }) }}
                </cv-select-option>
                <cv-select-option value="3">
                  {{ $t("settings.studio_photowall_tiles", { count: 3 }) }}
                </cv-select-option>
                <cv-select-option value="4">
                  {{ $t("settings.studio_photowall_tiles", { count: 4 }) }}
                </cv-select-option>
                <cv-select-option value="5">
                  {{ $t("settings.studio_photowall_tiles", { count: 5 }) }}
                </cv-select-option>
              </cv-select>
            </div>

            <div class="studio-field studio-field-align-end">
              <label class="studio-check">
                <input
                  type="checkbox"
                  v-model="studio.welcomeBannerEnabled"
                  :disabled="isBusy"
                />
                <span>{{ $t("settings.studio_welcome_banner_label") }}</span>
              </label>
            </div>
          </div>
        </div>

        <!-- 8 Named Scene Layer Labels -->
        <div class="studio-subblock">
          <div class="studio-section-label">
            {{ $t("settings.studio_scene_layers_heading") }}
          </div>
          <p class="hint-text mg-bottom-sm">
            {{ $t("settings.studio_scene_layers_hint") }}
          </p>
          <div class="studio-layers-grid">
            <div
              v-for="idx in 8"
              :key="'layer_' + idx"
              class="studio-layer-item"
            >
              <label class="studio-field-label" :for="layerInputId(idx - 1)">
                {{ $t("settings.studio_scene_layer_label", { num: idx }) }}
              </label>
              <div class="studio-layer-row">
                <input
                  :id="layerInputId(idx - 1)"
                  type="text"
                  class="studio-inline-input"
                  maxlength="32"
                  :placeholder="$t('settings.studio_scene_layer_placeholder_' + idx)"
                  :value="layerLabelsDraft[idx - 1]"
                  :disabled="isBusy"
                  @input="onLayerLabelInput(idx - 1, $event.target.value)"
                />
                <select
                  class="studio-inline-select"
                  :value="getSceneLayerState(idx - 1)"
                  :disabled="isBusy"
                  @change="setSceneLayerState(idx - 1, $event.target.value)"
                >
                  <option value="auto">
                    {{ $t("settings.studio_scene_layer_state_auto") }}
                  </option>
                  <option value="on">
                    {{ $t("settings.studio_scene_layer_state_on") }}
                  </option>
                  <option value="off">
                    {{ $t("settings.studio_scene_layer_state_off") }}
                  </option>
                </select>
              </div>
            </div>
          </div>
        </div>
      </div>
    </details>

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

    <!-- v2 Collapsible Section 4: Saved Group Brand-Kits Manager (Global Mode) -->
    <details
      v-if="mode === 'global'"
      class="studio-v2-details mg-bottom"
    >
      <summary class="studio-v2-summary">
        {{ $t("settings.studio_v2_kits_summary") }} ({{ brandKits.length }}/32)
      </summary>
      <div class="studio-v2-body">
        <div class="studio-kits-header mg-bottom-sm">
          <p class="hint-text">
            {{ $t("settings.studio_kits_desc") }}
          </p>
          <NsButton
            kind="ghost"
            size="small"
            type="button"
            :icon="Renew20"
            :loading="kitsLoading"
            :disabled="isBusy || kitsLoading"
            @click="$emit('refresh-kits')"
          >
            {{ $t("settings.refresh") }}
          </NsButton>
        </div>

        <!-- Existing Saved Brand-Kits -->
        <div v-if="brandKits.length" class="studio-kits-list mg-bottom-sm">
          <div
            v-for="kit in brandKits"
            :key="kit.id"
            class="studio-kit-row"
          >
            <div class="studio-kit-info">
              <div class="studio-kit-title-row">
                <strong>{{ kit.name || kit.id }}</strong>
                <span v-if="kit.venueMode" class="meta-chip">
                  {{ kit.venueMode }}
                </span>
                <span
                  v-if="kit.brandColorA || kit.brandColorB || kit.brandColorSurface"
                  class="studio-swatch-pair"
                >
                  <span
                    v-if="kit.brandColorA"
                    class="studio-swatch"
                    :style="{ backgroundColor: kit.brandColorA }"
                    :title="kit.brandColorA"
                  ></span>
                  <span
                    v-if="kit.brandColorB"
                    class="studio-swatch"
                    :style="{ backgroundColor: kit.brandColorB }"
                    :title="kit.brandColorB"
                  ></span>
                  <span
                    v-if="kit.brandColorSurface"
                    class="studio-swatch"
                    :style="{ backgroundColor: kit.brandColorSurface }"
                    :title="kit.brandColorSurface"
                  ></span>
                </span>
              </div>
              <div v-if="kit.description" class="hint-text">
                {{ kit.description }}
              </div>
              <div v-if="kit.updatedAt" class="studio-kit-meta">
                {{ kit.updatedAt }}
              </div>
            </div>
            <div class="studio-kit-actions">
              <NsButton
                kind="secondary"
                size="small"
                type="button"
                :icon="Download20"
                :disabled="isBusy || kitsLoading"
                @click="$emit('export-kit', { kitId: kit.id, kitName: kit.name || kit.id })"
              >
                {{ $t("settings.studio_kit_export_btn") }}
              </NsButton>
              <NsButton
                kind="danger--ghost"
                size="small"
                type="button"
                :icon="TrashCan20"
                :disabled="isBusy || kitsLoading"
                @click="$emit('delete-kit', { kitId: kit.id })"
              >
                {{ $t("settings.delete") }}
              </NsButton>
            </div>
          </div>
        </div>
        <p v-else class="hint-text mg-bottom-sm">
          {{ $t("settings.studio_kits_empty") }}
        </p>

        <!-- Save Current Studio as Kit -->
        <div class="studio-board-editor mg-bottom-sm">
          <div class="form-grid-2 mg-bottom-sm">
            <NsTextInput
              :label="$t('settings.studio_kit_name_label')"
              :placeholder="$t('settings.studio_kit_name_placeholder')"
              v-model.trim="kitDraft.name"
              maxlength="64"
              :disabled="isBusy || kitsLoading"
            />
            <NsTextInput
              :label="$t('settings.studio_kit_desc_label')"
              :placeholder="$t('settings.studio_kit_desc_placeholder')"
              v-model.trim="kitDraft.description"
              maxlength="160"
              :disabled="isBusy || kitsLoading"
            />
          </div>
          <NsButton
            kind="primary"
            size="small"
            type="button"
            :icon="Save20"
            :loading="kitsLoading"
            :disabled="isBusy || kitsLoading || !kitDraft.name || brandKits.length >= 32"
            @click="emitSaveKit"
          >
            {{ $t("settings.studio_kit_save_btn") }}
          </NsButton>
        </div>

        <!-- Import .vrbrand.json -->
        <div class="studio-board-editor">
          <div class="branding-upload-row mg-bottom-sm">
            <label :for="kitImportInputId" class="branding-file-label">
              {{ $t("settings.studio_kit_import_label") }}
            </label>
            <input
              :id="kitImportInputId"
              ref="kitImportFileInput"
              type="file"
              accept=".json,.vrbrand.json,application/json"
              class="branding-file-input"
              :disabled="isBusy || kitsLoading"
              @change="onKitImportFileSelected"
            />
          </div>
          <NsButton
            kind="secondary"
            size="small"
            type="button"
            :icon="Upload20"
            :loading="kitsLoading"
            :disabled="isBusy || kitsLoading || !pendingImportBundle"
            @click="emitImportKit"
          >
            {{ $t("settings.studio_kit_import_btn") }}
          </NsButton>
        </div>
      </div>
    </details>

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
import MagicWand20 from "@carbon/icons-vue/es/magic-wand/20";
import Download20 from "@carbon/icons-vue/es/download/20";
import TrashCan20 from "@carbon/icons-vue/es/trash-can/20";
import Add20 from "@carbon/icons-vue/es/add/20";
import Renew20 from "@carbon/icons-vue/es/renew/20";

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

const PARTNER_SLOT_DEFS = [
  { key: "partner1", num: 1 },
  { key: "partner2", num: 2 },
  { key: "partner3", num: 3 },
];

const SLIDE_SLOT_DEFS = [
  { key: "slide1", num: 1 },
  { key: "slide2", num: 2 },
  { key: "slide3", num: 3 },
  { key: "slide4", num: 4 },
];

const ALL_SLOT_KEYS = [
  "logo",
  "poster",
  "banner",
  "partner1",
  "partner2",
  "partner3",
  "slide1",
  "slide2",
  "slide3",
  "slide4",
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

const FIT_MODES = [
  {
    value: "contain",
    labelKey: "settings.studio_fit_contain",
    descKey: "settings.studio_fit_contain_desc",
  },
  {
    value: "cover",
    labelKey: "settings.studio_fit_cover",
    descKey: "settings.studio_fit_cover_desc",
  },
  {
    value: "blur_backdrop",
    labelKey: "settings.studio_fit_blur_backdrop",
    descKey: "settings.studio_fit_blur_backdrop_desc",
  },
];

const FRAME_STYLES = [
  { value: "neon", labelKey: "settings.studio_frame_neon" },
  { value: "minimal", labelKey: "settings.studio_frame_minimal" },
  { value: "none", labelKey: "settings.studio_frame_none" },
];

const FONT_STYLES = [
  { value: "modern", labelKey: "settings.studio_font_modern" },
  { value: "cyber", labelKey: "settings.studio_font_cyber" },
  { value: "lounge", labelKey: "settings.studio_font_lounge" },
  { value: "bold", labelKey: "settings.studio_font_bold" },
];

const POSTER_MODES = [
  { value: "image", labelKey: "settings.studio_poster_mode_image" },
  { value: "lineup", labelKey: "settings.studio_poster_mode_lineup" },
  { value: "info_qr", labelKey: "settings.studio_poster_mode_info_qr" },
  { value: "hybrid_qr", labelKey: "settings.studio_poster_mode_hybrid_qr" },
  { value: "carousel", labelKey: "settings.studio_poster_mode_carousel" },
];

const BANNER_MODES = [
  { value: "image", labelKey: "settings.studio_banner_mode_image" },
  { value: "auto_stage", labelKey: "settings.studio_banner_mode_auto_stage" },
  { value: "partners", labelKey: "settings.studio_banner_mode_partners" },
];

const SIGNAGE_EFFECTS = [
  { value: "static", labelKey: "settings.studio_fx_static" },
  { value: "pulse", labelKey: "settings.studio_fx_pulse" },
  { value: "scanline", labelKey: "settings.studio_fx_scanline" },
  { value: "sweep", labelKey: "settings.studio_fx_sweep" },
  { value: "audiolink", labelKey: "settings.studio_fx_audiolink" },
];

const QUICK_PALETTES = [
  {
    key: "cyber",
    labelKey: "settings.palette_cyber_neon",
    colorA: "#00E5FF",
    colorB: "#FF1FAD",
    surfaceColor: "#101626",
  },
  {
    key: "gala",
    labelKey: "settings.palette_gold_gala",
    colorA: "#F59E0B",
    colorB: "#FDE68A",
    surfaceColor: "#1F1810",
  },
  {
    key: "emerald",
    labelKey: "settings.palette_club_emerald",
    colorA: "#10B981",
    colorB: "#06B6D4",
    surfaceColor: "#0D1F1C",
  },
  {
    key: "crimson",
    labelKey: "settings.palette_crimson_theater",
    colorA: "#E11D48",
    colorB: "#F59E0B",
    surfaceColor: "#220F16",
  },
  {
    key: "arctic",
    labelKey: "settings.palette_arctic_holo",
    colorA: "#38BDF8",
    colorB: "#A855F7",
    surfaceColor: "#13182B",
  },
];

function makeSlotMap(defaultVal) {
  const out = {};
  for (const key of ALL_SLOT_KEYS) {
    out[key] = defaultVal;
  }
  return out;
}

function defaultSlotTransform(slotKey) {
  const isLogo = slotKey === "logo";
  return {
    fit: "contain",
    zoom: 1.0,
    offsetX: 0.0,
    offsetY: 0.0,
    padding: isLogo ? 36 : 0,
    autoTrim: isLogo,
  };
}

function defaultBrandingStudio() {
  return {
    fontStyle: "modern",
    frameStyle: "neon",
    logoBgMode: "studio",
    posterMode: "image",
    bannerMode: "image",
    slotTransforms: {
      logo: defaultSlotTransform("logo"),
      poster: defaultSlotTransform("poster"),
      banner: defaultSlotTransform("banner"),
    },
    boardConfig: {
      lineupHeading: "",
      lineupEntries: [],
      rulesHeading: "",
      rulesLines: [],
      qrUrl: "",
      qrLabel: "",
    },
    atmosphere: {
      signageEffect: "static",
      roomBrightnessPct: 127,
      neonIntensityPct: 127,
      fogDensityPct: 127,
      goboEnabled: false,
      goboRotate: false,
    },
    sceneLayerMask: 0,
    sceneLayerOverrideMask: 0,
    carouselSlides: 0,
    carouselIntervalSec: 15,
    welcomeBannerEnabled: false,
    photoWallTileCount: 3,
  };
}

function clampNum(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

function clampAtmospherePct(value) {
  const n = Number(value);
  if (!Number.isFinite(n) || Math.round(n) === 127) return 127;
  return Math.max(0, Math.min(100, Math.round(n)));
}

function normalizeSlotTransform(raw, slotKey) {
  const def = defaultSlotTransform(slotKey);
  const src = raw && typeof raw === "object" ? raw : {};
  const fit = ["contain", "cover", "blur_backdrop"].includes(
    String(src.fit || "").toLowerCase()
  )
    ? String(src.fit).toLowerCase()
    : def.fit;
  return {
    fit,
    zoom: clampNum(src.zoom, 0.6, 1.5, def.zoom),
    offsetX: clampNum(src.offsetX, -0.5, 0.5, def.offsetX),
    offsetY: clampNum(src.offsetY, -0.5, 0.5, def.offsetY),
    padding: Math.round(clampNum(src.padding, 0, 120, def.padding)),
    autoTrim:
      src.autoTrim !== undefined ? Boolean(src.autoTrim) : def.autoTrim,
  };
}

function normalizeStudioConfig(raw) {
  const def = defaultBrandingStudio();
  const src = raw && typeof raw === "object" ? raw : {};
  const rawTx =
    src.slotTransforms && typeof src.slotTransforms === "object"
      ? src.slotTransforms
      : {};
  const rawBoard =
    src.boardConfig && typeof src.boardConfig === "object"
      ? src.boardConfig
      : {};
  const rawAtmo =
    src.atmosphere && typeof src.atmosphere === "object" ? src.atmosphere : {};

  const fontStyle = ["modern", "cyber", "lounge", "bold"].includes(
    String(src.fontStyle || "").toLowerCase()
  )
    ? String(src.fontStyle).toLowerCase()
    : def.fontStyle;
  const frameStyle = ["neon", "minimal", "none"].includes(
    String(src.frameStyle || "").toLowerCase()
  )
    ? String(src.frameStyle).toLowerCase()
    : def.frameStyle;
  const logoBgMode = [
    "studio",
    "transparent",
    "solid_dark",
    "color_glow",
  ].includes(String(src.logoBgMode || "").toLowerCase())
    ? String(src.logoBgMode).toLowerCase()
    : def.logoBgMode;
  const posterMode = [
    "image",
    "lineup",
    "info_qr",
    "hybrid_qr",
    "carousel",
  ].includes(String(src.posterMode || "").toLowerCase())
    ? String(src.posterMode).toLowerCase()
    : def.posterMode;
  const bannerMode = ["image", "auto_stage", "partners"].includes(
    String(src.bannerMode || "").toLowerCase()
  )
    ? String(src.bannerMode).toLowerCase()
    : def.bannerMode;
  const signageEffect = [
    "static",
    "pulse",
    "scanline",
    "sweep",
    "audiolink",
  ].includes(String(rawAtmo.signageEffect || "").toLowerCase())
    ? String(rawAtmo.signageEffect).toLowerCase()
    : def.atmosphere.signageEffect;

  const rawLineup = Array.isArray(rawBoard.lineup)
    ? rawBoard.lineup
    : Array.isArray(rawBoard.lineupEntries)
      ? rawBoard.lineupEntries
      : [];
  const lineupEntries = rawLineup.slice(0, 8).map((item) => ({
    time: String((item && item.time) || "").slice(0, 16),
    act: String((item && item.act) || "").slice(0, 48),
    active: Boolean(item && item.active),
  }));
  const rulesLines = Array.isArray(rawBoard.rulesLines)
    ? rawBoard.rulesLines
        .slice(0, 6)
        .map((line) => String(line || "").trim().slice(0, 96))
        .filter(Boolean)
    : [];

  const rawInterval = Number(src.carouselIntervalSec);
  const carouselIntervalSec = [10, 15, 20, 30].includes(rawInterval)
    ? rawInterval
    : 15;
  const rawSlides = Number(src.carouselSlides);
  const carouselSlides = [0, 2, 3, 4].includes(rawSlides) ? rawSlides : 0;
  const rawTiles = Number(src.photoWallTileCount);
  const photoWallTileCount = [2, 3, 4, 5].includes(rawTiles) ? rawTiles : 3;

  return {
    fontStyle,
    frameStyle,
    logoBgMode,
    posterMode,
    bannerMode,
    slotTransforms: {
      logo: normalizeSlotTransform(rawTx.logo, "logo"),
      poster: normalizeSlotTransform(rawTx.poster, "poster"),
      banner: normalizeSlotTransform(rawTx.banner, "banner"),
    },
    boardConfig: {
      lineupHeading: String(rawBoard.lineupHeading || "").slice(0, 48),
      lineupEntries,
      rulesHeading: String(rawBoard.rulesHeading || "").slice(0, 48),
      rulesLines,
      qrUrl: String(rawBoard.qrUrl || "").slice(0, 256),
      qrLabel: String(rawBoard.qrLabel || "").slice(0, 48),
    },
    atmosphere: {
      signageEffect,
      roomBrightnessPct: clampAtmospherePct(rawAtmo.roomBrightnessPct),
      neonIntensityPct: clampAtmospherePct(rawAtmo.neonIntensityPct),
      fogDensityPct: clampAtmospherePct(rawAtmo.fogDensityPct),
      goboEnabled: Boolean(rawAtmo.goboEnabled),
      goboRotate: Boolean(rawAtmo.goboRotate),
    },
    sceneLayerMask: Math.max(
      0,
      Math.min(255, Math.round(Number(src.sceneLayerMask) || 0))
    ),
    sceneLayerOverrideMask: Math.max(
      0,
      Math.min(255, Math.round(Number(src.sceneLayerOverrideMask) || 0))
    ),
    carouselSlides,
    carouselIntervalSec,
    welcomeBannerEnabled: Boolean(src.welcomeBannerEnabled),
    photoWallTileCount,
  };
}

function normalizeLayerLabels(raw) {
  const arr = Array.isArray(raw) ? raw : [];
  const out = [];
  for (let i = 0; i < 8; i += 1) {
    out.push(String(arr[i] || "").trim().slice(0, 32));
  }
  return out;
}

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
    extractingColors: {
      type: Boolean,
      default: false,
    },
    sceneLayerLabels: {
      type: Array,
      default: () => [],
    },
    brandKits: {
      type: Array,
      default: () => [],
    },
    kitsLoading: {
      type: Boolean,
      default: false,
    },
  },
  data() {
    return {
      Save20,
      Upload20,
      Reset20,
      Close20,
      MagicWand20,
      Download20,
      TrashCan20,
      Add20,
      Renew20,
      slotDefs: SLOT_DEFS,
      partnerSlotDefs: PARTNER_SLOT_DEFS,
      slideSlotDefs: SLIDE_SLOT_DEFS,
      fitModes: FIT_MODES,
      frameStyles: FRAME_STYLES,
      fontStyles: FONT_STYLES,
      posterModes: POSTER_MODES,
      bannerModes: BANNER_MODES,
      signageEffects: SIGNAGE_EFFECTS,
      quickPalettes: QUICK_PALETTES,
      activeTransformSlot: "logo",
      localError: "",
      atlasLoadError: false,
      slotLoadErrors: makeSlotMap(false),
      pendingBase64: makeSlotMap(""),
      pendingPreviews: makeSlotMap(""),
      clearSlots: makeSlotMap(false),
      legacyBase64: "",
      legacyPreviewUrl: "",
      rulesLinesText: "",
      layerLabelsDraft: ["", "", "", "", "", "", "", ""],
      kitDraft: {
        name: "",
        description: "",
      },
      pendingImportBundle: null,
      draft: {
        venueMode: this.mode === "profile" ? "" : "default",
        brandColorA: "",
        brandColorB: "",
        brandColorSurface: "",
        eventTitle: "",
        eventTicker: "",
      },
      studio: defaultBrandingStudio(),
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
    kitImportInputId() {
      return `${this.idPrefix}_kit_import_input`;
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
    isPngCutoutActive() {
      const mediaType = String(
        (this.brandingState && this.brandingState.brandingMediaType) || ""
      ).toLowerCase();
      return mediaType === "image/png" || this.studio.logoBgMode === "transparent";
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
      const map = {};
      for (const key of ALL_SLOT_KEYS) {
        map[key] = hasSlot(key);
      }
      return map;
    },
    serverSlotVersions() {
      const v = (this.brandingState && this.brandingState.slotVersions) || {};
      const map = {};
      for (const key of ALL_SLOT_KEYS) {
        map[key] = String(v[key] || "");
      }
      return map;
    },
    canExtractLogoColors() {
      return Boolean(
        this.pendingBase64.logo ||
          (this.serverSlots.logo && !this.clearSlots.logo)
      );
    },
    currentSlotTransform() {
      const map = (this.studio && this.studio.slotTransforms) || {};
      return map[this.activeTransformSlot] || defaultSlotTransform(this.activeTransformSlot);
    },
    carouselIntervalStr: {
      get() {
        return String(this.studio.carouselIntervalSec || 15);
      },
      set(val) {
        const n = Number(val);
        this.studio.carouselIntervalSec = [10, 15, 20, 30].includes(n) ? n : 15;
      },
    },
    carouselSlidesStr: {
      get() {
        return String(this.studio.carouselSlides || 0);
      },
      set(val) {
        const n = Number(val);
        this.studio.carouselSlides = [0, 2, 3, 4].includes(n) ? n : 0;
      },
    },
    photoWallTileCountStr: {
      get() {
        return String(this.studio.photoWallTileCount || 3);
      },
      set(val) {
        const n = Number(val);
        this.studio.photoWallTileCount = [2, 3, 4, 5].includes(n) ? n : 3;
      },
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
          normalizeHexColor(st.brandColorSurface) ||
          String(st.eventTitle || "").trim() ||
          String(st.eventTicker || "").trim()
      );
    },
    hasAnyBranding() {
      const anySlot = ALL_SLOT_KEYS.some((k) => Boolean(this.serverSlots[k]));
      return Boolean(this.hasIdleBranding || anySlot || this.hasThemeOverride);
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
        String(
          (this.brandingState && this.brandingState.idleBrandingVersion) || "0"
        )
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
        this.slotLoadErrors = makeSlotMap(false);
        this.syncDraftFromState();
      },
    },
    sceneLayerLabels: {
      deep: true,
      handler(nextVal) {
        const stLabels =
          this.brandingState && Array.isArray(this.brandingState.sceneLayerLabels)
            ? this.brandingState.sceneLayerLabels
            : [];
        if (!stLabels.some((x) => String(x || "").trim()) && Array.isArray(nextVal)) {
          this.layerLabelsDraft = normalizeLayerLabels(nextVal);
        }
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
    layerInputId(idx) {
      return `${this.idPrefix}_scene_layer_${idx}`;
    },
    syncDraftFromState() {
      const st = this.brandingState || {};
      const rawVm =
        st.venueMode !== undefined && st.venueMode !== null
          ? String(st.venueMode).trim().toLowerCase()
          : "";
      this.draft = {
        venueMode: this.mode === "profile" ? rawVm : rawVm || "default",
        brandColorA: normalizeHexColor(st.brandColorA),
        brandColorB: normalizeHexColor(st.brandColorB),
        brandColorSurface: normalizeHexColor(st.brandColorSurface),
        eventTitle: String(st.eventTitle || ""),
        eventTicker: String(st.eventTicker || ""),
      };
      this.studio = normalizeStudioConfig(st.brandingStudio);
      this.rulesLinesText = (this.studio.boardConfig.rulesLines || []).join("\n");
      const rawLabels =
        Array.isArray(st.sceneLayerLabels) && st.sceneLayerLabels.length
          ? st.sceneLayerLabels
          : st.brandingStudio &&
              Array.isArray(st.brandingStudio.sceneLayerLabels) &&
              st.brandingStudio.sceneLayerLabels.length
            ? st.brandingStudio.sceneLayerLabels
            : this.sceneLayerLabels;
      this.layerLabelsDraft = normalizeLayerLabels(rawLabels);
    },
    resetPendingUploads() {
      this.localError = "";
      this.pendingBase64 = makeSlotMap("");
      this.pendingPreviews = makeSlotMap("");
      this.clearSlots = makeSlotMap(false);
      this.legacyBase64 = "";
      this.legacyPreviewUrl = "";
      for (const slotKey of ALL_SLOT_KEYS) {
        const refEntry = this.$refs[this.slotInputRef(slotKey)];
        const inputEl = Array.isArray(refEntry) ? refEntry[0] : refEntry;
        if (inputEl) inputEl.value = "";
      }
      if (this.$refs.legacyFileInput) {
        this.$refs.legacyFileInput.value = "";
      }
    },
    resetKitDraft() {
      this.kitDraft = { name: "", description: "" };
      this.pendingImportBundle = null;
      if (this.$refs.kitImportFileInput) {
        this.$refs.kitImportFileInput.value = "";
      }
    },
    applyExtractedColors(palette) {
      if (!palette || typeof palette !== "object") return;
      const colA = normalizeHexColor(palette.colorA || palette.brandColorA);
      const colB = normalizeHexColor(palette.colorB || palette.brandColorB);
      const colS = normalizeHexColor(
        palette.surfaceColor || palette.brandColorSurface
      );
      if (colA) this.draft.brandColorA = colA;
      if (colB) this.draft.brandColorB = colB;
      if (colS) this.draft.brandColorSurface = colS;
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
          String(
            (this.brandingState && this.brandingState.idleBrandingVersion) ||
              "0"
          )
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
      this.draft.brandColorSurface = "";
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
      if (pal.surfaceColor) {
        this.draft.brandColorSurface = pal.surfaceColor;
      }
    },
    setSlotTransformField(field, value) {
      const slot = this.activeTransformSlot;
      if (!this.studio.slotTransforms[slot]) {
        this.$set(
          this.studio.slotTransforms,
          slot,
          defaultSlotTransform(slot)
        );
      }
      this.$set(this.studio.slotTransforms[slot], field, value);
    },
    toggleLogoTransparent(checked) {
      this.studio.logoBgMode = checked ? "transparent" : "studio";
    },
    addLineupEntry() {
      if (this.studio.boardConfig.lineupEntries.length >= 8) return;
      this.studio.boardConfig.lineupEntries.push({
        time: "",
        act: "",
        active: false,
      });
    },
    removeLineupEntry(idx) {
      if (idx < 0 || idx >= this.studio.boardConfig.lineupEntries.length) {
        return;
      }
      this.studio.boardConfig.lineupEntries.splice(idx, 1);
    },
    toggleAtmosphereAuto(field, isAuto, defaultVal) {
      this.studio.atmosphere[field] = isAuto ? 127 : defaultVal;
    },
    onLayerLabelInput(idx, value) {
      this.$set(this.layerLabelsDraft, idx, String(value || "").slice(0, 32));
      this.$emit(
        "update:scene-layer-labels",
        this.layerLabelsDraft.map((item) => String(item || "").trim().slice(0, 32))
      );
    },
    getSceneLayerState(idx) {
      const bit = 1 << idx;
      const overridden = (this.studio.sceneLayerOverrideMask & bit) !== 0;
      if (!overridden) return "auto";
      return (this.studio.sceneLayerMask & bit) !== 0 ? "on" : "off";
    },
    setSceneLayerState(idx, mode) {
      const bit = 1 << idx;
      if (mode === "auto") {
        this.studio.sceneLayerOverrideMask &= ~bit;
        this.studio.sceneLayerMask &= ~bit;
      } else if (mode === "on") {
        this.studio.sceneLayerOverrideMask |= bit;
        this.studio.sceneLayerMask |= bit;
      } else {
        this.studio.sceneLayerOverrideMask |= bit;
        this.studio.sceneLayerMask &= ~bit;
      }
    },
    buildStudioPayloadObject() {
      const rulesLines = String(this.rulesLinesText || "")
        .split(/\r?\n/)
        .map((line) => line.trim().slice(0, 96))
        .filter(Boolean)
        .slice(0, 6);
      const lineupEntries = (this.studio.boardConfig.lineupEntries || [])
        .slice(0, 8)
        .map((entry) => ({
          time: String(entry.time || "").trim().slice(0, 16),
          act: String(entry.act || "").trim().slice(0, 48),
          active: Boolean(entry.active),
        }))
        .filter((entry) => entry.time || entry.act);
      return {
        fontStyle: this.studio.fontStyle,
        frameStyle: this.studio.frameStyle,
        logoBgMode: this.studio.logoBgMode,
        posterMode: this.studio.posterMode,
        bannerMode: this.studio.bannerMode,
        slotTransforms: {
          logo: normalizeSlotTransform(this.studio.slotTransforms.logo, "logo"),
          poster: normalizeSlotTransform(
            this.studio.slotTransforms.poster,
            "poster"
          ),
          banner: normalizeSlotTransform(
            this.studio.slotTransforms.banner,
            "banner"
          ),
        },
        boardConfig: {
          lineupHeading: String(this.studio.boardConfig.lineupHeading || "")
            .trim()
            .slice(0, 48),
          lineup: lineupEntries,
          rulesHeading: String(this.studio.boardConfig.rulesHeading || "")
            .trim()
            .slice(0, 48),
          rulesLines,
          qrUrl: String(this.studio.boardConfig.qrUrl || "").trim().slice(0, 256),
          qrLabel: String(this.studio.boardConfig.qrLabel || "")
            .trim()
            .slice(0, 48),
        },
        atmosphere: {
          signageEffect: this.studio.atmosphere.signageEffect,
          roomBrightnessPct: clampAtmospherePct(
            this.studio.atmosphere.roomBrightnessPct
          ),
          neonIntensityPct: clampAtmospherePct(
            this.studio.atmosphere.neonIntensityPct
          ),
          fogDensityPct: clampAtmospherePct(
            this.studio.atmosphere.fogDensityPct
          ),
          goboEnabled: Boolean(this.studio.atmosphere.goboEnabled),
          goboRotate: Boolean(
            this.studio.atmosphere.goboEnabled &&
              this.studio.atmosphere.goboRotate
          ),
        },
        sceneLayerMask: this.studio.sceneLayerMask & 0xff,
        sceneLayerOverrideMask: this.studio.sceneLayerOverrideMask & 0xff,
        carouselSlides: Number(this.studio.carouselSlides) || 0,
        carouselIntervalSec: Number(this.studio.carouselIntervalSec) || 15,
        welcomeBannerEnabled: Boolean(this.studio.welcomeBannerEnabled),
        photoWallTileCount: Number(this.studio.photoWallTileCount) || 3,
      };
    },
    buildMetaPayload() {
      return {
        venueMode: this.draft.venueMode,
        brandColorA: normalizeHexColor(this.draft.brandColorA),
        brandColorB: normalizeHexColor(this.draft.brandColorB),
        brandColorSurface: normalizeHexColor(this.draft.brandColorSurface),
        eventTitle: String(this.draft.eventTitle || "").trim().slice(0, 80),
        eventTicker: String(this.draft.eventTicker || "").trim().slice(0, 160),
        brandingStudio: this.buildStudioPayloadObject(),
        sceneLayerLabels: this.layerLabelsDraft.map((item) =>
          String(item || "").trim().slice(0, 32)
        ),
      };
    },
    buildStudioWithSlotsPayload() {
      const payload = {
        ...this.buildMetaPayload(),
      };
      for (const slotKey of ALL_SLOT_KEYS) {
        if (this.pendingBase64[slotKey]) {
          payload[`${slotKey}Base64`] = this.pendingBase64[slotKey];
        }
      }
      const cleared = ALL_SLOT_KEYS.filter((k) => this.clearSlots[k]);
      if (cleared.length) {
        payload.clearSlots = cleared;
      }
      return payload;
    },
    emitSaveStudio() {
      this.clearErrors();
      this.$emit("save-studio", this.buildStudioWithSlotsPayload());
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
    emitExtractColors() {
      this.clearErrors();
      if (this.pendingBase64.logo) {
        this.$emit("extract-colors", { imageBase64: this.pendingBase64.logo });
        return;
      }
      if (this.serverSlots.logo && !this.clearSlots.logo) {
        this.$emit("extract-colors", {
          useServerLogo: true,
          slot: "logo",
          profileSlug: this.mode === "profile" ? this.profileSlug : "",
        });
      }
    },
    emitSaveKit() {
      this.clearErrors();
      const name = String(this.kitDraft.name || "").trim().slice(0, 64);
      if (!name) {
        this.localError = this.$t("settings.studio_kit_err_name");
        return;
      }
      this.$emit("save-kit", {
        ...this.buildStudioWithSlotsPayload(),
        name,
        description: String(this.kitDraft.description || "").trim().slice(0, 160),
        fromGlobal: true,
      });
    },
    onKitImportFileSelected(event) {
      this.clearErrors();
      this.$emit("clear-success");
      this.pendingImportBundle = null;
      const inputEl = event && event.target;
      const files = inputEl && inputEl.files;
      const file = files && files[0];
      if (!file) return;
      if (file.size > 6 * 1024 * 1024) {
        this.localError = this.$t("settings.studio_kit_err_file_size");
        if (inputEl) inputEl.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = JSON.parse(String(reader.result || ""));
          if (!parsed || typeof parsed !== "object") {
            throw new Error("invalid");
          }
          this.pendingImportBundle = parsed;
        } catch (_err) {
          this.localError = this.$t("settings.studio_kit_err_file_json");
          if (inputEl) inputEl.value = "";
        }
      };
      reader.onerror = () => {
        this.localError = this.$t("settings.studio_kit_err_file_json");
      };
      reader.readAsText(file, "utf-8");
    },
    emitImportKit() {
      if (!this.pendingImportBundle) return;
      this.clearErrors();
      this.$emit("import-kit", { bundle: this.pendingImportBundle });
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

.mg-top-xs {
  margin-top: $spacing-02;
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

.pill-teal {
  background: #007d79;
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

.studio-field-label {
  display: block;
  font-size: 0.78rem;
  color: #c6c6c6;
  margin-bottom: 4px;
}

.studio-slots-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: $spacing-04;
}

.studio-extra-slots-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: $spacing-03;
}

.studio-slot-tile {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
  padding: $spacing-03;
  border: 1px solid #525252;
  background: #161616;
}

.studio-slot-tile-sm {
  padding: $spacing-02;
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
  flex-shrink: 0;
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

.studio-slot-dropzone-sm {
  height: 82px;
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

.studio-chip-sm {
  padding: 4px 10px;
  font-size: 0.78rem;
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

.studio-v2-details {
  border: 1px solid #525252;
  background: #1c1c1c;
  padding: $spacing-03 $spacing-04;
}

.studio-v2-summary {
  cursor: pointer;
  font-size: 0.88rem;
  font-weight: 600;
  color: #f4f4f4;
  list-style-position: outside;
}

.studio-v2-body {
  margin-top: $spacing-04;
  padding-top: $spacing-03;
  border-top: 1px solid #393939;
}

.studio-subblock {
  padding-bottom: $spacing-03;
}

.studio-subblock + .studio-subblock {
  padding-top: $spacing-03;
  border-top: 1px solid #2e2e2e;
}

.studio-control-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: $spacing-04;
}

.studio-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.studio-field-align-end {
  justify-content: flex-end;
}

.studio-slider-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.studio-slider-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.studio-field input[type="range"] {
  width: 100%;
  accent-color: #4589ff;
}

.studio-check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 0.83rem;
  color: #f4f4f4;
  cursor: pointer;
}

.studio-check-compact {
  font-size: 0.78rem;
  white-space: nowrap;
}

.studio-board-editor {
  padding: $spacing-03;
  border: 1px solid #393939;
  background: #161616;
}

.studio-lineup-row {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  margin-bottom: $spacing-02;
  flex-wrap: wrap;
}

.studio-inline-input {
  background: #262626;
  color: #f4f4f4;
  border: 1px solid #525252;
  padding: 6px 10px;
  font-size: 0.84rem;
  flex: 1;
  min-width: 120px;
}

.studio-inline-time {
  flex: 0 0 96px;
  min-width: 84px;
}

.studio-inline-act {
  flex: 1 1 180px;
}

.studio-inline-select {
  background: #262626;
  color: #f4f4f4;
  border: 1px solid #525252;
  padding: 6px 8px;
  font-size: 0.8rem;
}

.studio-layers-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: $spacing-03;
}

.studio-layer-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.studio-layer-row {
  display: flex;
  gap: $spacing-02;
  align-items: center;
}

.studio-kits-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.studio-kits-list {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
}

.studio-kit-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-03;
  padding: $spacing-03;
  border: 1px solid #393939;
  background: #161616;
  flex-wrap: wrap;
}

.studio-kit-info {
  flex: 1;
  min-width: 200px;
}

.studio-kit-title-row {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.studio-kit-meta {
  font-size: 0.75rem;
  color: #8d8d8d;
  margin-top: 2px;
}

.studio-kit-actions {
  display: flex;
  gap: $spacing-02;
  align-items: center;
  flex-wrap: wrap;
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

.studio-fit-card-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: $spacing-02;
}

.studio-fit-card-btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 8px 10px;
  background: #262626;
  border: 1px solid #525252;
  color: #f4f4f4;
  cursor: pointer;
  text-align: left;
}

.studio-fit-card-btn.active {
  border-color: #4589ff;
  background: rgba(69, 137, 255, 0.16);
}

.studio-fit-card-title {
  font-size: 0.8rem;
  font-weight: 600;
}

.studio-fit-card-desc {
  font-size: 0.7rem;
  color: #a8a8a8;
}

.studio-field-muted {
  opacity: 0.55;
}
</style>
