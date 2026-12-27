<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.configureModule">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.configure-module')"
          :description="error.configureModule"
          :showCloseButton="true"
          @close="error.configureModule = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="savedSuccess">
      <cv-column>
        <NsInlineNotification
          kind="success"
          :title="$t('settings.saved_ok')"
          :showCloseButton="true"
          @close="savedSuccess = false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="copiedToast">
      <cv-column>
        <NsInlineNotification
          kind="info"
          :title="copiedToast"
          :showCloseButton="true"
          @close="copiedToast = ''"
        />
      </cv-column>
    </cv-row>

    <!-- Card 1: Core Host, Relay, Media & Portal Settings -->
    <cv-row>
      <cv-column>
        <cv-tile light>
          <cv-form @submit.prevent="saveSettings">
            <NsTextInput
              :label="$t('settings.host')"
              :placeholder="$t('settings.host_placeholder')"
              v-model.trim="host"
              :invalid-message="error.host"
              :disabled="loading.getConfiguration || loading.configureModule"
              ref="host"
            />
            <NsToggle
              value="lets_encrypt"
              :label="$t('settings.lets_encrypt')"
              v-model="letsEncrypt"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="http2https"
              :label="$t('settings.http2https')"
              v-model="http2https"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="autoUpdateYtdlp"
              :label="$t('settings.auto_update_ytdlp')"
              v-model="autoUpdateYtdlp"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsTextInput
              type="number"
              :label="$t('settings.ytdlp_interval_hours')"
              v-model.number="ytdlpUpdateIntervalHours"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !autoUpdateYtdlp
              "
            />
            <NsTextInput
              type="number"
              min="5"
              max="1440"
              :label="$t('settings.playlist_refresh_minutes')"
              :helper-text="$t('settings.playlist_refresh_minutes_hint')"
              v-model.number="playlistRefreshMinutes"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            />
            <NsTextInput
              type="number"
              :label="$t('settings.max_height_pc')"
              v-model.number="maxVideoHeightPc"
              :disabled="loading.getConfiguration || loading.configureModule"
            />
            <NsTextInput
              type="number"
              :label="$t('settings.max_height_mobile')"
              v-model.number="maxVideoHeightMobile"
              :disabled="loading.getConfiguration || loading.configureModule"
            />
            <NsToggle
              value="relayEnabled"
              :label="$t('settings.relay_enabled')"
              v-model="relayEnabled"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="proxyMode"
              :label="$t('settings.proxy_mode')"
              v-model="proxyMode"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="enableCrossPlatformPrewarm"
              :label="$t('settings.enable_cross_platform_prewarm')"
              v-model="enableCrossPlatformPrewarm"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_cross_platform_prewarm_hint") }}
            </p>

            <h4 class="section-heading">
              {{ $t("settings.section_media_features") }}
            </h4>
            <NsToggle
              value="enableSubtitles"
              :label="$t('settings.enable_subtitles')"
              v-model="enableSubtitles"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="enableKaraokeLyrics"
              :label="$t('settings.enable_karaoke_lyrics')"
              v-model="enableKaraokeLyrics"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_karaoke_lyrics_hint") }}
            </p>
            <NsToggle
              value="enableSponsorBlock"
              :label="$t('settings.enable_sponsorblock')"
              v-model="enableSponsorBlock"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="twitchPreferMasterHls"
              :label="$t('settings.twitch_prefer_master_hls')"
              v-model="twitchPreferMasterHls"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.twitch_prefer_master_hls_hint") }}
            </p>
            <cv-select
              :label="$t('settings.preferred_audio_lang')"
              v-model="preferredAudioLang"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <cv-select-option value="auto">
                {{ $t("settings.audio_lang_auto") }}
              </cv-select-option>
              <cv-select-option value="deu">
                {{ $t("settings.audio_lang_deu") }}
              </cv-select-option>
              <cv-select-option value="eng">
                {{ $t("settings.audio_lang_eng") }}
              </cv-select-option>
            </cv-select>
            <NsToggle
              value="enableMobileTranscode"
              :label="$t('settings.enable_mobile_transcode')"
              v-model="enableMobileTranscode"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.mobile_transcode_cpu_hint") }}
            </p>
            <NsInlineNotification
              v-if="enableMobileTranscode"
              kind="warning"
              :title="$t('settings.mobile_transcode_cpu_title')"
              :description="$t('settings.mobile_transcode_cpu_notice')"
              :showCloseButton="false"
              class="mg-bottom"
            />
            <NsToggle
              value="enableLiveRestream"
              :label="$t('settings.enable_live_restream')"
              v-model="enableLiveRestream"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_live_restream_hint") }}
            </p>
            <NsToggle
              value="enableVocalReduction"
              :label="$t('settings.enable_vocal_reduction')"
              v-model="enableVocalReduction"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_vocal_reduction_hint") }}
            </p>
            <NsInlineNotification
              v-if="enableVocalReduction"
              kind="warning"
              :title="$t('settings.vocal_reduction_cpu_title')"
              :description="$t('settings.vocal_reduction_cpu_notice')"
              :showCloseButton="false"
              class="mg-bottom"
            />
            <NsTextInput
              type="number"
              min="1"
              max="4"
              :label="$t('settings.max_concurrent_transcodes')"
              v-model.number="maxConcurrentTranscodes"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                (!enableMobileTranscode &&
                  !enableLiveRestream &&
                  !enableVocalReduction &&
                  !enableAudioDsp &&
                  !enableAutoLoudnessNorm)
              "
            />

            <h4 class="section-heading">
              {{ $t("settings.section_program_mixer") }}
            </h4>
            <NsToggle
              value="enableProgramMixer"
              :label="$t('settings.enable_program_mixer')"
              v-model="enableProgramMixer"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_program_mixer_hint") }}
            </p>
            <NsTextInput
              type="number"
              min="1"
              max="4"
              :label="$t('settings.max_program_mixer_rooms')"
              :helper-text="$t('settings.max_program_mixer_rooms_hint')"
              :invalid-message="error.maxProgramMixerRooms"
              v-model.number="maxProgramMixerRooms"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !enableProgramMixer
              "
              ref="maxProgramMixerRooms"
              class="mg-bottom"
            />
            <NsInlineNotification
              v-if="enableProgramMixer && Number(maxProgramMixerRooms) > 2"
              kind="warning"
              :title="$t('settings.program_mixer_cpu_title')"
              :description="$t('settings.program_mixer_cpu_notice')"
              :showCloseButton="false"
              class="mg-bottom"
            />

            <h4 class="section-heading">
              {{ $t("settings.section_portal_remote") }}
            </h4>
            <NsToggle
              value="enablePublicSearch"
              :label="$t('settings.enable_public_search')"
              v-model="enablePublicSearch"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="enableWebRemoteRooms"
              :label="$t('settings.enable_web_remote_rooms')"
              v-model="enableWebRemoteRooms"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsTextInput
              type="number"
              min="5"
              max="720"
              :label="$t('settings.abandoned_room_clear_minutes')"
              :helper-text="$t('settings.abandoned_room_clear_hint')"
              v-model.number="abandonedRoomClearMinutes"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !enableWebRemoteRooms
              "
            />
            <NsToggle
              value="requirePinForHostControls"
              :label="$t('settings.require_pin_host')"
              v-model="requirePinForHostControls"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !enableWebRemoteRooms
              "
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.require_pin_host_hint") }}
            </p>
            <NsToggle
              value="enableAudienceReactions"
              :label="$t('settings.enable_audience_reactions')"
              v-model="enableAudienceReactions"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !enableWebRemoteRooms
              "
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_audience_reactions_hint") }}
            </p>
            <NsToggle
              value="enableSpotifyBridge"
              :label="$t('settings.enable_spotify_bridge')"
              v-model="enableSpotifyBridge"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_spotify_bridge_hint") }}
            </p>
            <NsToggle
              value="enableRadioDirectory"
              :label="$t('settings.enable_radio_directory')"
              v-model="enableRadioDirectory"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_radio_directory_hint") }}
            </p>

            <NsTextInput
              :label="$t('settings.donation_url_label')"
              :placeholder="$t('settings.donation_url_placeholder')"
              :helper-text="$t('settings.donation_url_hint')"
              v-model.trim="donationUrl"
              maxlength="512"
              :invalid-message="error.donationUrl"
              :disabled="loading.getConfiguration || loading.configureModule"
              ref="donationUrl"
              class="mg-bottom"
            />

            <NsTextInput
              :label="$t('settings.notice')"
              v-model.trim="notice"
              maxlength="240"
              :invalid-message="error.notice"
              :disabled="loading.getConfiguration || loading.configureModule"
              ref="notice"
            />
            <div class="playlists-toolbar mg-bottom-sm">
              <p class="hint-text">
                {{ $t("settings.playlists_vr_hint") }}
              </p>
              <NsButton
                kind="secondary"
                size="small"
                type="button"
                :icon="Add20"
                :disabled="loading.getConfiguration || loading.configureModule"
                @click="insertLiveChannelsTemplate"
              >
                {{ $t("settings.insert_live_channels_template") }}
              </NsButton>
            </div>
            <cv-text-area
              :label="$t('settings.playlists_json')"
              v-model="playlistsJson"
              :invalid-message="error.playlists"
              :rows="10"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
              ref="playlists"
            />

            <h4 class="section-heading">
              {{ $t("settings.val_section_title") }}
            </h4>
            <p class="hint-text mg-bottom">
              {{ $t("settings.val_section_desc") }}
            </p>
            <NsToggle
              value="validatorEnabled"
              :label="$t('settings.val_enabled')"
              v-model="validatorEnabled"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.val_enabled_hint") }}
            </p>
            <div class="form-grid-2">
              <NsTextInput
                type="number"
                min="1"
                max="8"
                :label="$t('settings.val_workers')"
                :helper-text="$t('settings.val_workers_hint')"
                :invalid-message="error.validatorWorkers"
                v-model.number="validatorWorkers"
                :disabled="loading.getConfiguration || loading.configureModule"
                ref="validatorWorkers"
                class="mg-bottom"
              />
              <NsTextInput
                type="number"
                min="15"
                max="300"
                :label="$t('settings.val_hard_timeout')"
                :helper-text="$t('settings.val_hard_timeout_hint')"
                :invalid-message="error.validatorHardTimeoutSeconds"
                v-model.number="validatorHardTimeoutSeconds"
                :disabled="loading.getConfiguration || loading.configureModule"
                ref="validatorHardTimeoutSeconds"
                class="mg-bottom"
              />
            </div>
            <NsInlineNotification
              v-if="Number(validatorWorkers) > 4"
              kind="warning"
              :title="$t('settings.val_workers_cpu_title')"
              :description="$t('settings.val_workers_cpu_notice')"
              :showCloseButton="false"
              class="mg-bottom"
            />
            <div class="form-grid-2">
              <NsTextInput
                type="number"
                min="30"
                max="900"
                :label="$t('settings.val_stall_threshold')"
                :helper-text="$t('settings.val_stall_threshold_hint')"
                :invalid-message="error.validatorStallThresholdSeconds"
                v-model.number="validatorStallThresholdSeconds"
                :disabled="loading.getConfiguration || loading.configureModule"
                ref="validatorStallThresholdSeconds"
                class="mg-bottom"
              />
              <NsTextInput
                type="number"
                min="0"
                max="5000"
                :label="$t('settings.val_check_delay')"
                :helper-text="$t('settings.val_check_delay_hint')"
                :invalid-message="error.validatorCheckDelayMs"
                v-model.number="validatorCheckDelayMs"
                :disabled="loading.getConfiguration || loading.configureModule"
                ref="validatorCheckDelayMs"
                class="mg-bottom"
              />
            </div>

            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="loading.getConfiguration || loading.configureModule"
            >
              {{ $t("common.save") }}
            </NsButton>
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 2: Audio DSP & 24/7 Auto-DJ -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.dsp_autodj_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.dsp_autodj_desc") }}
              </p>
            </div>
          </div>

          <NsToggle
            value="enableAudioDsp"
            :label="$t('settings.enable_audio_dsp')"
            v-model="enableAudioDsp"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom">
            {{ $t("settings.enable_audio_dsp_hint") }}
          </p>
          <NsInlineNotification
            v-if="enableAudioDsp || enableAutoLoudnessNorm"
            kind="warning"
            :title="$t('settings.audio_dsp_cpu_title')"
            :description="$t('settings.audio_dsp_cpu_notice')"
            :showCloseButton="false"
            class="mg-bottom"
          />

          <NsToggle
            value="enableAutoLoudnessNorm"
            :label="$t('settings.enable_auto_loudness_norm')"
            v-model="enableAutoLoudnessNorm"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom">
            {{ $t("settings.enable_auto_loudness_norm_hint") }}
          </p>

          <NsToggle
            value="enableAutoDj"
            :label="$t('settings.enable_auto_dj')"
            v-model="enableAutoDj"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom">
            {{ $t("settings.enable_auto_dj_hint") }}
          </p>

          <cv-select
            :label="$t('settings.auto_dj_preset_label')"
            v-model="selectedAutoDjPreset"
            :disabled="loading.getConfiguration || loading.configureModule"
            @change="applyAutoDjPreset"
            class="mg-bottom"
          >
            <cv-select-option value="">
              {{ $t("settings.auto_dj_preset_placeholder") }}
            </cv-select-option>
            <cv-select-option
              v-for="preset in autoDjRadioPresets"
              :key="preset.url"
              :value="preset.url"
            >
              {{ preset.label }}
            </cv-select-option>
          </cv-select>

          <NsTextInput
            :label="$t('settings.auto_dj_default_url')"
            :placeholder="$t('settings.auto_dj_default_url_placeholder')"
            v-model.trim="autoDjDefaultUrl"
            maxlength="2048"
            :disabled="loading.getConfiguration || loading.configureModule"
          />
          <NsTextInput
            :label="$t('settings.auto_dj_default_title')"
            placeholder="24/7 Auto-DJ"
            v-model.trim="autoDjDefaultTitle"
            maxlength="160"
            :disabled="loading.getConfiguration || loading.configureModule"
          />

          <div class="subform-box mg-top">
            <h5 class="mg-bottom-sm">
              {{ $t("settings.radio_catalog_subheading") }}
            </h5>
            <p class="hint-text mg-bottom">
              {{ $t("settings.radio_catalog_desc") }}
            </p>
            <NsToggle
              value="publishRadioCatalog"
              :label="$t('settings.publish_radio_catalog')"
              v-model="publishRadioCatalog"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <div class="form-grid-2">
              <NsTextInput
                :label="$t('settings.radio_catalog_title')"
                placeholder="Web Radio (24/7)"
                v-model.trim="radioCatalogTitle"
                maxlength="120"
                :disabled="
                  loading.getConfiguration ||
                  loading.configureModule ||
                  !publishRadioCatalog
                "
              />
              <NsTextInput
                type="number"
                min="8"
                max="48"
                :label="$t('settings.radio_catalog_max_items')"
                v-model.number="radioCatalogMaxItems"
                :disabled="
                  loading.getConfiguration ||
                  loading.configureModule ||
                  !publishRadioCatalog
                "
              />
            </div>

            <div class="mg-top-sm">
              <h6 class="mg-bottom-sm">
                {{ $t("settings.radio_custom_heading") }} ({{
                  radioCustomStations.length
                }}/32)
              </h6>
              <NsInlineNotification
                v-if="error.radioCustom"
                kind="error"
                :title="$t('error.validation_error')"
                :description="error.radioCustom"
                :showCloseButton="true"
                @close="error.radioCustom = ''"
                class="mg-bottom-sm"
              />
              <div v-if="radioCustomStations.length" class="item-list mg-bottom">
                <div
                  v-for="(st, idx) in radioCustomStations"
                  :key="st.url + '_' + idx"
                  class="item-row-card"
                >
                  <div class="item-row-main">
                    <div class="item-row-title">
                      <strong>{{ st.name }}</strong>
                      <span v-if="st.genre" class="meta-chip">{{
                        st.genre
                      }}</span>
                      <span v-if="st.country" class="meta-chip">{{
                        st.country
                      }}</span>
                    </div>
                    <div class="item-row-meta">
                      <code>{{ st.url }}</code>
                    </div>
                  </div>
                  <div class="item-row-actions">
                    <NsButton
                      kind="danger--ghost"
                      size="small"
                      type="button"
                      :icon="TrashCan20"
                      :disabled="
                        loading.getConfiguration || loading.configureModule
                      "
                      @click="removeCustomRadioStation(idx)"
                    >
                      {{ $t("settings.delete") }}
                    </NsButton>
                  </div>
                </div>
              </div>
              <p v-else class="hint-text mg-bottom">
                {{ $t("settings.radio_custom_empty") }}
              </p>

              <div class="form-grid-2">
                <NsTextInput
                  :label="$t('settings.radio_custom_name')"
                  placeholder="My Club Radio"
                  v-model.trim="radioCustomDraft.name"
                  maxlength="120"
                  :disabled="loading.getConfiguration || loading.configureModule"
                />
                <NsTextInput
                  :label="$t('settings.radio_custom_url')"
                  placeholder="https://stream.example.com/radio.mp3"
                  v-model.trim="radioCustomDraft.url"
                  maxlength="2048"
                  :disabled="loading.getConfiguration || loading.configureModule"
                />
              </div>
              <div class="form-grid-2">
                <NsTextInput
                  :label="$t('settings.radio_custom_genre')"
                  placeholder="synthwave"
                  v-model.trim="radioCustomDraft.genre"
                  maxlength="48"
                  :disabled="loading.getConfiguration || loading.configureModule"
                />
                <NsTextInput
                  :label="$t('settings.radio_custom_country')"
                  placeholder="DE"
                  v-model.trim="radioCustomDraft.country"
                  maxlength="48"
                  :disabled="loading.getConfiguration || loading.configureModule"
                />
              </div>
              <div class="inline-actions mg-bottom">
                <NsButton
                  kind="secondary"
                  size="small"
                  type="button"
                  :icon="Add20"
                  :disabled="
                    loading.getConfiguration ||
                    loading.configureModule ||
                    radioCustomStations.length >= 32
                  "
                  @click="addCustomRadioStation"
                >
                  {{ $t("settings.radio_custom_add_btn") }}
                </NsButton>
                <span v-if="radioCustomDirty" class="hint-text">
                  {{ $t("settings.radio_custom_save_hint") }}
                </span>
              </div>
            </div>
          </div>

          <NsButton
            kind="primary"
            type="button"
            :icon="Save20"
            :loading="loading.configureModule"
            :disabled="loading.getConfiguration || loading.configureModule"
            @click="saveSettings"
          >
            {{ $t("common.save") }}
          </NsButton>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 3: Self-Hosted DJ Live Channels -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.live_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.live_desc") }}
              </p>
            </div>
            <NsButton
              kind="ghost"
              size="small"
              type="button"
              :icon="Renew20"
              :loading="loading.manageLive"
              :disabled="loading.manageLive"
              @click="loadLiveChannels"
            >
              {{ $t("settings.refresh") }}
            </NsButton>
          </div>

          <NsToggle
            value="enableLiveIngest"
            :label="$t('settings.enable_live_ingest')"
            v-model="enableLiveIngest"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>

          <NsInlineNotification
            v-if="error.manageLive"
            kind="error"
            :title="$t('action.manage-live')"
            :description="error.manageLive"
            :showCloseButton="true"
            @close="error.manageLive = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="liveSuccessMsg"
            kind="success"
            :title="liveSuccessMsg"
            :showCloseButton="true"
            @close="liveSuccessMsg = ''"
            class="mg-bottom"
          />

          <!-- One-Time Stream Key & FFmpeg Command Reveal Box -->
          <div v-if="revealedLiveKey" class="secret-reveal-box mg-bottom">
            <div class="secret-reveal-head">
              <strong>
                {{
                  $t("settings.live_key_reveal_title", {
                    slug: revealedLiveKey.slug,
                  })
                }}
              </strong>
              <NsButton
                kind="ghost"
                size="small"
                type="button"
                @click="revealedLiveKey = null"
              >
                {{ $t("settings.dismiss") }}
              </NsButton>
            </div>
            <p class="hint-text mg-bottom-sm">
              {{ $t("settings.live_key_reveal_hint") }}
            </p>
            <div class="copy-code-row mg-bottom-sm">
              <code class="mono-code">{{ revealedLiveKey.streamKey }}</code>
              <NsButton
                kind="secondary"
                size="small"
                type="button"
                :icon="Copy20"
                @click="
                  copyToClipboard(
                    revealedLiveKey.streamKey,
                    $t('settings.live_key_copied')
                  )
                "
              >
                {{ $t("settings.copy_key") }}
              </NsButton>
            </div>
            <div v-if="revealedLiveKey.ffmpegPushCommand" class="copy-code-row">
              <code class="mono-code">{{
                revealedLiveKey.ffmpegPushCommand
              }}</code>
              <NsButton
                kind="secondary"
                size="small"
                type="button"
                :icon="Copy20"
                @click="
                  copyToClipboard(
                    revealedLiveKey.ffmpegPushCommand,
                    $t('settings.live_ffmpeg_copied')
                  )
                "
              >
                {{ $t("settings.copy_ffmpeg") }}
              </NsButton>
            </div>
          </div>

          <div v-if="liveChannels.length" class="item-list mg-bottom">
            <div
              v-for="ch in liveChannels"
              :key="ch.slug"
              class="item-row-card"
            >
              <div class="item-row-main">
                <div class="item-row-title">
                  <strong>{{ ch.title || ch.slug }}</strong>
                  <span
                    class="status-pill"
                    :class="ch.isLive ? 'pill-live' : 'pill-offline'"
                  >
                    {{
                      ch.isLive
                        ? $t("settings.live_on_air")
                        : $t("settings.live_offline")
                    }}
                  </span>
                  <span class="meta-chip">{{ ch.slug }}</span>
                  <span class="meta-chip">{{ ch.mode || "push" }}</span>
                </div>
                <div class="item-row-meta">
                  <code>{{ formatAbsoluteUrl(ch.playbackUrl) }}</code>
                </div>
                <div
                  v-if="ch.ffmpegPushCommand && (ch.mode || 'push') === 'push'"
                  class="item-row-meta"
                >
                  <code class="mono-code-inline">{{
                    ch.ffmpegPushCommand
                  }}</code>
                </div>
              </div>
              <div class="item-row-actions">
                <NsButton
                  kind="ghost"
                  size="small"
                  type="button"
                  :icon="Copy20"
                  @click="
                    copyToClipboard(
                      formatAbsoluteUrl(ch.playbackUrl),
                      $t('settings.url_copied')
                    )
                  "
                >
                  {{ $t("settings.copy_url") }}
                </NsButton>
                <NsButton
                  v-if="(ch.mode || 'push') === 'push'"
                  kind="secondary"
                  size="small"
                  type="button"
                  :icon="Reset20"
                  :disabled="loading.manageLive"
                  @click="rotateLiveChannelKey(ch.slug)"
                >
                  {{ $t("settings.live_rotate_key") }}
                </NsButton>
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  type="button"
                  :icon="TrashCan20"
                  :disabled="loading.manageLive"
                  @click="deleteLiveChannel(ch.slug)"
                >
                  {{ $t("settings.delete") }}
                </NsButton>
              </div>
            </div>
          </div>
          <p v-else class="hint-text mg-bottom">
            {{ $t("settings.live_empty") }}
          </p>

          <div class="subform-box">
            <h5 class="mg-bottom-sm">{{ $t("settings.live_create_heading") }}</h5>
            <div class="form-grid-3">
              <NsTextInput
                :label="$t('settings.live_slug')"
                placeholder="club-main"
                v-model.trim="liveDraft.slug"
                maxlength="32"
                :disabled="loading.manageLive"
              />
              <NsTextInput
                :label="$t('settings.live_channel_title')"
                placeholder="Club Main Stage"
                v-model.trim="liveDraft.title"
                maxlength="120"
                :disabled="loading.manageLive"
              />
              <NsTextInput
                :label="$t('settings.live_pull_url')"
                :placeholder="$t('settings.live_pull_url_placeholder')"
                :helper-text="$t('settings.live_pull_url_hint')"
                v-model.trim="liveDraft.pullUrl"
                maxlength="2048"
                :disabled="loading.manageLive"
              />
            </div>
            <div class="inline-actions">
              <NsButton
                kind="primary"
                type="button"
                :icon="Add20"
                :loading="loading.manageLive"
                :disabled="!liveDraft.slug || loading.manageLive"
                @click="createLiveChannel"
              >
                {{ $t("settings.live_create_btn") }}
              </NsButton>
              <NsButton
                kind="secondary"
                type="button"
                :icon="Save20"
                :loading="loading.configureModule"
                :disabled="loading.getConfiguration || loading.configureModule"
                @click="saveSettings"
              >
                {{ $t("settings.save_toggle_btn") }}
              </NsButton>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 4: Event Schedule / Timetable (UTC) -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.schedules_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.schedules_desc") }}
              </p>
            </div>
            <NsButton
              kind="ghost"
              size="small"
              type="button"
              :icon="Renew20"
              :loading="loading.manageSchedules"
              :disabled="loading.manageSchedules"
              @click="loadSchedules"
            >
              {{ $t("settings.refresh") }}
            </NsButton>
          </div>

          <NsInlineNotification
            v-if="error.manageSchedules"
            kind="error"
            :title="$t('action.manage-schedules')"
            :description="error.manageSchedules"
            :showCloseButton="true"
            @close="error.manageSchedules = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="schedulesSuccessMsg"
            kind="success"
            :title="schedulesSuccessMsg"
            :showCloseButton="true"
            @close="schedulesSuccessMsg = ''"
            class="mg-bottom"
          />

          <div v-if="schedules.length" class="item-list mg-bottom">
            <div
              v-for="rule in schedules"
              :key="rule.id"
              class="item-row-card"
            >
              <div class="item-row-main">
                <div class="item-row-title">
                  <strong>{{ rule.name || rule.title || rule.id }}</strong>
                  <span class="meta-chip">
                    {{ formatScheduleDay(rule.dayOfWeek) }} ·
                    {{ rule.startTime }} UTC
                  </span>
                  <span class="meta-chip">
                    {{ formatScheduleRoom(rule.roomId) }}
                  </span>
                  <span
                    v-if="rule.enableEventSync"
                    class="status-pill pill-accent"
                  >
                    Event-Sync
                  </span>
                </div>
                <div class="item-row-meta">
                  {{ rule.title ? rule.title + " · " : "" }}{{ rule.sourceUrl }}
                </div>
              </div>
              <div class="item-row-actions">
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  type="button"
                  :icon="TrashCan20"
                  :disabled="loading.manageSchedules"
                  @click="deleteSchedule(rule.id)"
                >
                  {{ $t("settings.delete") }}
                </NsButton>
              </div>
            </div>
          </div>
          <p v-else class="hint-text mg-bottom">
            {{ $t("settings.schedules_empty") }}
          </p>

          <div class="subform-box">
            <h5 class="mg-bottom-sm">
              {{ $t("settings.schedules_add_heading") }}
            </h5>
            <div class="form-grid-3">
              <NsTextInput
                :label="$t('settings.schedule_name')"
                placeholder="Friday Club Opening"
                v-model.trim="scheduleDraft.name"
                maxlength="120"
                :disabled="loading.manageSchedules"
              />
              <cv-select
                :label="$t('settings.schedule_day')"
                v-model="scheduleDraft.dayOfWeek"
                :disabled="loading.manageSchedules"
              >
                <cv-select-option value="*">{{
                  $t("settings.day_every")
                }}</cv-select-option>
                <cv-select-option value="0">{{
                  $t("settings.day_mon")
                }}</cv-select-option>
                <cv-select-option value="1">{{
                  $t("settings.day_tue")
                }}</cv-select-option>
                <cv-select-option value="2">{{
                  $t("settings.day_wed")
                }}</cv-select-option>
                <cv-select-option value="3">{{
                  $t("settings.day_thu")
                }}</cv-select-option>
                <cv-select-option value="4">{{
                  $t("settings.day_fri")
                }}</cv-select-option>
                <cv-select-option value="5">{{
                  $t("settings.day_sat")
                }}</cv-select-option>
                <cv-select-option value="6">{{
                  $t("settings.day_sun")
                }}</cv-select-option>
              </cv-select>
              <NsTextInput
                :label="$t('settings.schedule_time')"
                placeholder="20:00"
                v-model.trim="scheduleDraft.startTime"
                maxlength="5"
                :disabled="loading.manageSchedules"
              />
            </div>
            <div class="form-grid-3">
              <NsTextInput
                type="number"
                min="-1"
                max="511"
                :label="$t('settings.schedule_room_id')"
                :helper-text="$t('settings.schedule_room_id_hint')"
                v-model.number="scheduleDraft.roomId"
                :disabled="loading.manageSchedules"
              />
              <NsTextInput
                :label="$t('settings.schedule_url')"
                placeholder="https://..."
                v-model.trim="scheduleDraft.sourceUrl"
                maxlength="2048"
                :disabled="loading.manageSchedules"
              />
              <NsTextInput
                :label="$t('settings.schedule_media_title')"
                placeholder="DJ Set"
                v-model.trim="scheduleDraft.title"
                maxlength="160"
                :disabled="loading.manageSchedules"
              />
            </div>
            <div class="form-grid-2 mg-bottom-sm">
              <cv-select
                :label="$t('settings.schedule_media_type')"
                v-model="scheduleDraft.mediaType"
                :disabled="loading.manageSchedules"
              >
                <cv-select-option value="auto">Auto</cv-select-option>
                <cv-select-option value="video">Video</cv-select-option>
                <cv-select-option value="audio">Audio</cv-select-option>
                <cv-select-option value="live">Live</cv-select-option>
              </cv-select>
              <div class="checkbox-align">
                <cv-checkbox
                  value="scheduleEventSync"
                  :label="$t('settings.schedule_event_sync')"
                  v-model="scheduleDraft.enableEventSync"
                  :disabled="loading.manageSchedules"
                />
              </div>
            </div>
            <NsButton
              kind="primary"
              type="button"
              :icon="Add20"
              :loading="loading.manageSchedules"
              :disabled="
                !scheduleDraft.sourceUrl ||
                !scheduleDraft.startTime ||
                loading.manageSchedules
              "
              @click="saveSchedule"
            >
              {{ $t("settings.schedule_add_btn") }}
            </NsButton>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 5: YouTube Anti-Bot Diagnostics & Cookies -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.ytdlp_auth_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.ytdlp_auth_desc") }}
              </p>
            </div>
            <span
              class="branding-badge"
              :class="{ active: hasYtdlpCookies }"
            >
              {{
                hasYtdlpCookies
                  ? $t("settings.cookies_status_active")
                  : $t("settings.cookies_status_none")
              }}
            </span>
          </div>

          <NsInlineNotification
            v-if="error.manageYtdlpAuth"
            kind="error"
            :title="$t('action.manage-ytdlp-auth')"
            :description="error.manageYtdlpAuth"
            :showCloseButton="true"
            @close="error.manageYtdlpAuth = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="ytdlpAuthSuccessMsg"
            kind="success"
            :title="ytdlpAuthSuccessMsg"
            :showCloseButton="true"
            @close="ytdlpAuthSuccessMsg = ''"
            class="mg-bottom"
          />

          <div class="branding-upload-row mg-bottom">
            <label for="cookiesFileInput" class="branding-file-label">
              {{ $t("settings.cookies_file_label") }}
            </label>
            <input
              id="cookiesFileInput"
              ref="cookiesFileInput"
              type="file"
              accept=".txt,text/plain"
              class="branding-file-input"
              :disabled="loading.manageYtdlpAuth"
              @change="onCookiesFileSelected"
            />
          </div>
          <div class="inline-actions mg-bottom">
            <NsButton
              kind="primary"
              type="button"
              :icon="Upload20"
              :loading="loading.manageYtdlpAuth"
              :disabled="!cookiesFileText || loading.manageYtdlpAuth"
              @click="uploadYtdlpCookies"
            >
              {{ $t("settings.cookies_upload_btn") }}
            </NsButton>
            <NsButton
              kind="danger--tertiary"
              type="button"
              :icon="TrashCan20"
              :disabled="!hasYtdlpCookies || loading.manageYtdlpAuth"
              @click="clearYtdlpCookies"
            >
              {{ $t("settings.cookies_clear_btn") }}
            </NsButton>
          </div>

          <NsTextInput
            :label="$t('settings.ytdlp_potoken_url')"
            placeholder="http://127.0.0.1:4416"
            v-model.trim="ytdlpPoTokenProviderUrl"
            maxlength="512"
            :disabled="loading.getConfiguration || loading.configureModule"
          />
          <NsTextInput
            :label="$t('settings.ytdlp_proxy_url')"
            placeholder="socks5://user:pass@proxy.example.com:1080"
            v-model.trim="ytdlpProxyUrl"
            maxlength="512"
            :disabled="loading.getConfiguration || loading.configureModule"
          />
          <div class="inline-actions mg-bottom">
            <NsButton
              kind="secondary"
              type="button"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="loading.getConfiguration || loading.configureModule"
              @click="saveSettings"
            >
              {{ $t("common.save") }}
            </NsButton>
          </div>

          <div class="subform-box">
            <h5 class="mg-bottom-sm">
              {{ $t("settings.ytdlp_diag_heading") }}
            </h5>
            <NsTextInput
              :label="$t('settings.ytdlp_diag_url')"
              placeholder="https://www.youtube.com/watch?v=dQw4w9WgXcQ"
              v-model.trim="ytdlpTestUrl"
              maxlength="2048"
              :disabled="loading.manageYtdlpAuth"
            />
            <NsButton
              kind="primary"
              type="button"
              :icon="Play20"
              :loading="loading.manageYtdlpAuth"
              :disabled="!ytdlpTestUrl || loading.manageYtdlpAuth"
              @click="runYtdlpExtractionTest"
            >
              {{ $t("settings.ytdlp_diag_btn") }}
            </NsButton>

            <div v-if="ytdlpDiagResult" class="diag-result-box mg-top-sm">
              <div class="item-row-title mg-bottom-sm">
                <span
                  class="status-pill"
                  :class="ytdlpDiagResult.ok ? 'pill-ok' : 'pill-live'"
                >
                  {{
                    ytdlpDiagResult.ok
                      ? $t("settings.ytdlp_diag_ok")
                      : $t("settings.ytdlp_diag_fail")
                  }}
                </span>
                <span
                  v-if="ytdlpDiagResult.botDetectionSuspected"
                  class="status-pill pill-warn"
                >
                  {{ $t("settings.ytdlp_diag_bot_detected") }}
                </span>
              </div>
              <div class="diag-grid">
                <div v-if="ytdlpDiagResult.title">
                  <strong>{{ $t("settings.ytdlp_diag_field_title") }}:</strong>
                  {{ ytdlpDiagResult.title }}
                </div>
                <div>
                  <strong>{{ $t("settings.ytdlp_diag_field_formats") }}:</strong>
                  {{ ytdlpDiagResult.formatCount || 0 }}
                </div>
                <div>
                  <strong>yt-dlp:</strong>
                  {{ ytdlpDiagResult.ytdlpVersion || "-" }}
                </div>
                <div>
                  <strong>deno:</strong>
                  {{ ytdlpDiagResult.denoVersion || "-" }}
                </div>
                <div>
                  <strong>{{ $t("settings.ytdlp_diag_field_cookies") }}:</strong>
                  {{
                    ytdlpDiagResult.hasCookies
                      ? $t("common.enabled")
                      : $t("common.disabled")
                  }}
                </div>
              </div>
              <p v-if="ytdlpDiagResult.errorSummary" class="diag-error-text">
                {{ ytdlpDiagResult.errorSummary }}
              </p>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 6: Discord Webhooks -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.discord_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.discord_desc") }}
              </p>
            </div>
            <span
              class="branding-badge"
              :class="{ active: hasDiscordWebhook }"
            >
              {{
                hasDiscordWebhook
                  ? $t("settings.discord_status_active")
                  : $t("settings.discord_status_none")
              }}
            </span>
          </div>

          <NsInlineNotification
            v-if="error.manageWebhooks"
            kind="error"
            :title="$t('action.manage-webhooks')"
            :description="error.manageWebhooks"
            :showCloseButton="true"
            @close="error.manageWebhooks = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="webhookSuccessMsg"
            kind="success"
            :title="webhookSuccessMsg"
            :showCloseButton="true"
            @close="webhookSuccessMsg = ''"
            class="mg-bottom"
          />

          <NsTextInput
            type="password"
            :label="$t('settings.discord_webhook_url')"
            :placeholder="
              hasDiscordWebhook
                ? $t('settings.discord_webhook_masked_placeholder')
                : 'https://discord.com/api/webhooks/...'
            "
            v-model.trim="discordWebhookUrl"
            maxlength="512"
            :disabled="
              loading.getConfiguration ||
              loading.configureModule ||
              clearDiscordWebhook
            "
          />
          <cv-checkbox
            v-if="hasDiscordWebhook"
            value="clearDiscordWebhook"
            :label="$t('settings.discord_clear_webhook')"
            v-model="clearDiscordWebhook"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom"
          />

          <NsToggle
            value="discordNotifyEvents"
            :label="$t('settings.discord_notify_events')"
            v-model="discordNotifyEvents"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <NsToggle
            value="discordNotifyCommunity"
            :label="$t('settings.discord_notify_community')"
            v-model="discordNotifyCommunity"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <NsToggle
            value="discordNotifyAlerts"
            :label="$t('settings.discord_notify_alerts')"
            v-model="discordNotifyAlerts"
            :disabled="loading.getConfiguration || loading.configureModule"
            class="mg-bottom"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>

          <div class="inline-actions">
            <NsButton
              kind="primary"
              type="button"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="loading.getConfiguration || loading.configureModule"
              @click="saveSettings"
            >
              {{ $t("common.save") }}
            </NsButton>
            <NsButton
              kind="secondary"
              type="button"
              :icon="Send20"
              :loading="loading.manageWebhooks"
              :disabled="
                (!hasDiscordWebhook && !discordWebhookUrl) ||
                loading.manageWebhooks
              "
              @click="testDiscordWebhook"
            >
              {{ $t("settings.discord_test_btn") }}
            </NsButton>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 7: Idle Screen Event Branding Card (Global) -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <BrandingStudioCard
            ref="globalBrandingStudio"
            mode="global"
            :branding-state="globalBranding"
            :public-origin="publicOrigin"
            :loading="loading.manageBranding"
            :extracting-colors="loading.extractColors"
            :scene-layer-labels="defaultSceneLayerLabels"
            :brand-kits="brandKits"
            :kits-loading="loading.manageBrandKits"
            :error-msg="error.manageBranding"
            :success-msg="brandingSuccessMsg"
            @save-studio="saveGlobalStudio"
            @save-meta="saveGlobalMeta"
            @upload-legacy="uploadGlobalLegacyBranding"
            @clear="clearIdleBranding"
            @extract-colors="extractColorsForGlobal"
            @update:scene-layer-labels="onGlobalSceneLayerLabelsUpdated"
            @refresh-kits="loadBrandKits"
            @save-kit="saveBrandKit"
            @export-kit="exportBrandKit"
            @import-kit="importBrandKit"
            @delete-kit="deleteBrandKit"
            @clear-error="error.manageBranding = ''"
            @clear-success="brandingSuccessMsg = ''"
          />

          <div class="subform-box">
            <h5 class="mg-bottom-sm">
              {{ $t("settings.room_branding_subheading") }}
            </h5>
            <NsToggle
              value="enableRoomBranding"
              :label="$t('settings.enable_room_branding')"
              v-model="enableRoomBranding"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_room_branding_hint") }}
            </p>
            <NsToggle
              value="roomBrandingRequirePin"
              :label="$t('settings.room_branding_require_pin')"
              v-model="roomBrandingRequirePin"
              :disabled="
                loading.getConfiguration ||
                loading.configureModule ||
                !enableRoomBranding
              "
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.room_branding_require_pin_hint") }}
            </p>
            <NsToggle
              value="enableRoomBrandKits"
              :label="$t('settings.enable_room_brand_kits')"
              v-model="enableRoomBrandKits"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_room_brand_kits_hint") }}
            </p>
            <NsToggle
              value="enableBrandStinger"
              :label="$t('settings.enable_brand_stinger')"
              v-model="enableBrandStinger"
              :disabled="loading.getConfiguration || loading.configureModule"
              class="mg-bottom-sm"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <p class="hint-text mg-bottom">
              {{ $t("settings.enable_brand_stinger_hint") }}
            </p>
            <div class="inline-actions">
              <NsButton
                kind="secondary"
                type="button"
                :icon="Save20"
                :loading="loading.configureModule"
                :disabled="loading.getConfiguration || loading.configureModule"
                @click="saveSettings"
              >
                {{ $t("common.save") }}
              </NsButton>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 7b: Global Remote Moderation & Provider Staff Defaults -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <ModerationRosterCard
            ref="globalModerationCard"
            mode="global"
            :moderation-state="globalModeration"
            :loading="loading.manageModeration"
            :error-msg="error.manageModeration"
            :success-msg="globalModSuccessMsg"
            @save="saveGlobalModeration"
            @clear="clearGlobalModeration"
            @shutdown="shutdownGlobalModeration"
            @reopen="reopenGlobalModeration"
            @clear-error="error.manageModeration = ''"
            @clear-success="globalModSuccessMsg = ''"
          />
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Card 8: Multi-Tenant World Profiles -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="card-header-row">
            <div>
              <h4>{{ $t("settings.profiles_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.profiles_desc") }}
              </p>
            </div>
            <NsButton
              kind="ghost"
              size="small"
              type="button"
              :icon="Renew20"
              :loading="loading.manageProfiles"
              :disabled="loading.manageProfiles"
              @click="loadWorldProfiles"
            >
              {{ $t("settings.refresh") }}
            </NsButton>
          </div>

          <NsInlineNotification
            v-if="error.manageProfiles"
            kind="error"
            :title="$t('action.manage-profiles')"
            :description="error.manageProfiles"
            :showCloseButton="true"
            @close="error.manageProfiles = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="profilesSuccessMsg"
            kind="success"
            :title="profilesSuccessMsg"
            :showCloseButton="true"
            @close="profilesSuccessMsg = ''"
            class="mg-bottom"
          />

          <div v-if="worldProfiles.length" class="item-list mg-bottom">
            <div
              v-for="prof in worldProfiles"
              :key="prof.slug"
              class="item-row-card"
            >
              <div class="item-row-main">
                <div class="item-row-title">
                  <strong>{{ prof.name || prof.slug }}</strong>
                  <span class="meta-chip">{{ prof.slug }}</span>
                  <span
                    class="status-pill"
                    :class="
                      prof.hasIdleBranding
                        ? 'pill-ok'
                        : profileHasThemeOverride(prof)
                          ? 'pill-accent'
                          : 'pill-offline'
                    "
                  >
                    {{
                      prof.hasIdleBranding
                        ? prof.idleBrandingLayout === "atlas2048"
                          ? $t("settings.studio_layout_atlas")
                          : $t("settings.profile_branding_active")
                        : profileHasThemeOverride(prof)
                          ? $t("settings.profile_branding_theme_only")
                          : $t("settings.profile_branding_default")
                    }}
                  </span>
                  <span v-if="prof.venueMode" class="meta-chip">
                    {{ $t("settings.venue_mode_" + prof.venueMode) }}
                  </span>
                  <span
                    v-if="
                      prof.brandColorA ||
                      prof.brandColorB ||
                      prof.brandColorSurface
                    "
                    class="profile-color-dots"
                  >
                    <span
                      v-if="prof.brandColorA"
                      class="profile-color-dot"
                      :style="{ backgroundColor: prof.brandColorA }"
                      :title="prof.brandColorA"
                    ></span>
                    <span
                      v-if="prof.brandColorB"
                      class="profile-color-dot"
                      :style="{ backgroundColor: prof.brandColorB }"
                      :title="prof.brandColorB"
                    ></span>
                    <span
                      v-if="prof.brandColorSurface"
                      class="profile-color-dot"
                      :style="{ backgroundColor: prof.brandColorSurface }"
                      :title="prof.brandColorSurface"
                    ></span>
                  </span>
                  <span v-if="prof.defaultServerListId" class="meta-chip">
                    list: {{ prof.defaultServerListId }}
                  </span>
                  <span
                    v-if="profileHasModerationShutdown(prof)"
                    class="status-pill pill-live"
                  >
                    {{ $t("settings.mod_badge_shutdown") }}
                  </span>
                </div>
                <div v-if="prof.notice" class="item-row-meta">
                  {{ prof.notice }}
                </div>
                <div class="item-row-meta">
                  <strong>config.json:</strong>
                  <code>{{ profileConfigUrl(prof.slug) }}</code>
                </div>
                <div class="item-row-meta">
                  <strong>idle.jpg:</strong>
                  <code>{{ profileBrandingUrl(prof.slug) }}</code>
                </div>
              </div>
              <div class="item-row-actions">
                <NsButton
                  kind="ghost"
                  size="small"
                  type="button"
                  :icon="Copy20"
                  @click="
                    copyToClipboard(
                      profileConfigUrl(prof.slug),
                      $t('settings.profile_config_copied')
                    )
                  "
                >
                  config.json
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  type="button"
                  :icon="Copy20"
                  @click="
                    copyToClipboard(
                      profileBrandingUrl(prof.slug),
                      $t('settings.profile_branding_copied')
                    )
                  "
                >
                  idle.jpg
                </NsButton>
                <NsButton
                  :kind="
                    selectedBrandingProfileSlug === prof.slug
                      ? 'secondary'
                      : 'ghost'
                  "
                  size="small"
                  type="button"
                  :icon="ColorPalette20"
                  :disabled="loading.manageProfiles"
                  @click="toggleProfileStudio(prof.slug)"
                >
                  {{ $t("settings.profile_studio_btn") }}
                </NsButton>
                <NsButton
                  :kind="
                    selectedModerationProfileSlug === prof.slug
                      ? 'secondary'
                      : 'ghost'
                  "
                  size="small"
                  type="button"
                  :icon="Security20"
                  :disabled="loading.manageProfiles || loading.manageModeration"
                  @click="toggleProfileModeration(prof.slug)"
                >
                  {{ $t("settings.profile_moderation_btn") }}
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  type="button"
                  :icon="Edit20"
                  :disabled="loading.manageProfiles"
                  @click="editWorldProfile(prof)"
                >
                  {{ $t("settings.edit") }}
                </NsButton>
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  type="button"
                  :icon="TrashCan20"
                  :disabled="loading.manageProfiles"
                  @click="deleteWorldProfile(prof.slug)"
                >
                  {{ $t("settings.delete") }}
                </NsButton>
              </div>
            </div>
          </div>
          <p v-else class="hint-text mg-bottom">
            {{ $t("settings.profiles_empty") }}
          </p>

          <BrandingStudioCard
            v-if="selectedBrandingProfile"
            ref="profileBrandingStudio"
            mode="profile"
            :profile-slug="selectedBrandingProfile.slug"
            :profile-name="selectedBrandingProfile.name"
            :branding-state="selectedProfileBrandingState"
            :scene-layer-labels="selectedProfileSceneLayerLabels"
            :public-origin="publicOrigin"
            :loading="loading.manageProfiles"
            :extracting-colors="loading.extractColors"
            :error-msg="error.manageProfiles"
            :success-msg="profilesSuccessMsg"
            @save-studio="saveProfileStudio"
            @save-meta="saveProfileMeta"
            @upload-legacy="uploadProfileLegacyBranding"
            @clear="clearProfileBranding(selectedBrandingProfile.slug)"
            @extract-colors="extractColorsForProfile"
            @close="selectedBrandingProfileSlug = ''"
            @clear-error="error.manageProfiles = ''"
            @clear-success="profilesSuccessMsg = ''"
          />

          <ModerationRosterCard
            v-if="selectedModerationProfile"
            ref="profileModerationCard"
            mode="profile"
            :profile-slug="selectedModerationProfile.slug"
            :profile-name="selectedModerationProfile.name"
            :moderation-state="selectedProfileModerationState"
            :loading="loading.manageModeration"
            :error-msg="error.manageModeration"
            :success-msg="profileModSuccessMsg"
            @save="saveProfileModeration"
            @clear="clearProfileModeration"
            @shutdown="shutdownProfileModeration"
            @reopen="reopenProfileModeration"
            @close="selectedModerationProfileSlug = ''"
            @clear-error="error.manageModeration = ''"
            @clear-success="profileModSuccessMsg = ''"
          />

          <div class="subform-box">
            <h5 class="mg-bottom-sm">
              {{ $t("settings.profiles_form_heading") }}
            </h5>
            <div class="form-grid-2">
              <NsTextInput
                :label="$t('settings.profile_slug')"
                placeholder="club-neon"
                v-model.trim="profileDraft.slug"
                maxlength="32"
                :disabled="loading.manageProfiles"
              />
              <NsTextInput
                :label="$t('settings.profile_name')"
                placeholder="Club Neon"
                v-model.trim="profileDraft.name"
                maxlength="120"
                :disabled="loading.manageProfiles"
              />
            </div>
            <NsTextInput
              :label="$t('settings.profile_notice')"
              placeholder="Welcome to Club Neon!"
              v-model.trim="profileDraft.notice"
              maxlength="240"
              :disabled="loading.manageProfiles"
            />
            <div class="form-grid-2">
              <NsTextInput
                :label="$t('settings.profile_default_list')"
                placeholder="movies"
                v-model.trim="profileDraft.defaultServerListId"
                maxlength="64"
                :disabled="loading.manageProfiles"
              />
              <NsTextInput
                :label="$t('settings.profile_autodj_url')"
                placeholder="https://..."
                v-model.trim="profileDraft.autoDjUrl"
                maxlength="2048"
                :disabled="loading.manageProfiles"
              />
            </div>
            <div class="inline-actions">
              <NsButton
                kind="primary"
                type="button"
                :icon="Save20"
                :loading="loading.manageProfiles"
                :disabled="!profileDraft.slug || loading.manageProfiles"
                @click="saveWorldProfile"
              >
                {{ $t("settings.profile_save_btn") }}
              </NsButton>
              <NsButton
                v-if="profileDraft.slug || profileDraft.name"
                kind="ghost"
                type="button"
                @click="resetProfileDraft"
              >
                {{ $t("settings.cancel") }}
              </NsButton>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  TaskService,
  UtilService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import Save20 from "@carbon/icons-vue/es/save/20";
import Add20 from "@carbon/icons-vue/es/add/20";
import Upload20 from "@carbon/icons-vue/es/upload/20";
import Reset20 from "@carbon/icons-vue/es/reset/20";
import TrashCan20 from "@carbon/icons-vue/es/trash-can/20";
import Renew20 from "@carbon/icons-vue/es/renew/20";
import Copy20 from "@carbon/icons-vue/es/copy/20";
import Play20 from "@carbon/icons-vue/es/play/20";
import Edit20 from "@carbon/icons-vue/es/edit/20";
import Send20 from "@carbon/icons-vue/es/send/20";
import ColorPalette20 from "@carbon/icons-vue/es/color-palette/20";
import Security20 from "@carbon/icons-vue/es/security/20";
import BrandingStudioCard from "../components/BrandingStudioCard.vue";
import ModerationRosterCard from "../components/ModerationRosterCard.vue";

const BUILTIN_AUTO_DJ_RADIO_PRESETS = [
  {
    label: "SomaFM — Groove Salad (Chillout / Ambient)",
    title: "SomaFM: Groove Salad",
    url: "https://ice1.somafm.com/groovesalad-128-mp3",
  },
  {
    label: "Nightride FM (Synthwave / Retrowave)",
    title: "Nightride FM",
    url: "https://stream.nightride.fm/nightride.mp3",
  },
  {
    label: "Chillsynth FM (Chill Synthwave)",
    title: "Chillsynth FM",
    url: "https://stream.nightride.fm/chillsynth.mp3",
  },
  {
    label: "Datawave FM (Cyberpunk / Synthwave)",
    title: "Datawave FM",
    url: "https://stream.nightride.fm/datawave.mp3",
  },
  {
    label: "SomaFM — Drone Zone (Ambient / Space)",
    title: "SomaFM: Drone Zone",
    url: "https://ice1.somafm.com/dronezone-128-mp3",
  },
  {
    label: "SomaFM — Space Station Soma (Space Electronica)",
    title: "SomaFM: Space Station Soma",
    url: "https://ice1.somafm.com/spacestation-128-mp3",
  },
  {
    label: "SomaFM — DEF CON Radio (Club / Electronic)",
    title: "SomaFM: DEF CON Radio",
    url: "https://ice1.somafm.com/defcon-128-mp3",
  },
  {
    label: "SomaFM — Beat Blender (Deep House / Downtempo)",
    title: "SomaFM: Beat Blender",
    url: "https://ice1.somafm.com/beatblender-128-mp3",
  },
  {
    label: "SomaFM — Lush (Dreamy Vocals / Chill)",
    title: "SomaFM: Lush",
    url: "https://ice1.somafm.com/lush-128-mp3",
  },
  {
    label: "SomaFM — Secret Agent (Lounge / Jazz)",
    title: "SomaFM: Secret Agent",
    url: "https://ice1.somafm.com/secretagent-128-mp3",
  },
  {
    label: "SomaFM — Underground 80s (Synthpop / New Wave)",
    title: "SomaFM: Underground 80s",
    url: "https://ice1.somafm.com/u80s-128-mp3",
  },
  {
    label: "SomaFM — Indie Pop Rocks! (Indie / Rock)",
    title: "SomaFM: Indie Pop Rocks!",
    url: "https://ice1.somafm.com/indiepop-128-mp3",
  },
  {
    label: "Radio Paradise — Main Mix (Rock / Pop)",
    title: "Radio Paradise — Main Mix",
    url: "https://stream.radioparadise.com/mp3-192",
  },
  {
    label: "Radio Paradise — Mellow Mix (Chill / Acoustic)",
    title: "Radio Paradise — Mellow Mix",
    url: "https://stream.radioparadise.com/mellow-192",
  },
  {
    label: "REYFM — Lo-Fi (24/7 Lo-Fi Beats)",
    title: "REYFM — Lo-Fi",
    url: "https://listen.reyfm.de/lofi_192kbps.mp3",
  },
  {
    label: "Dance Wave! (EDM / Club Dance)",
    title: "Dance Wave!",
    url: "https://dancewave.online/dance.mp3",
  },
  {
    label: "Deutschlandfunk Nova (Deutsch / Pop & Kultur)",
    title: "Deutschlandfunk Nova",
    url: "https://st03.sslstream.dlf.de/dlf/03/128/mp3/stream.mp3",
  },
  {
    label: "R/a/dio (Anime / J-Pop)",
    title: "R/a/dio",
    url: "https://relay0.r-a-d.io/main.mp3",
  },
];

function emptyRadioCustomDraft() {
  return {
    name: "",
    url: "",
    genre: "",
    country: "",
  };
}

function emptyScheduleDraft() {
  return {
    name: "",
    dayOfWeek: "*",
    startTime: "20:00",
    roomId: 0,
    sourceUrl: "",
    title: "",
    mediaType: "auto",
    enableEventSync: false,
  };
}

function emptyProfileDraft() {
  return {
    slug: "",
    name: "",
    notice: "",
    defaultServerListId: "",
    autoDjUrl: "",
    sceneLayerLabels: null,
  };
}

const ALL_BRANDING_SLOT_KEYS = [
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

function normalizeSceneLayerLabelsList(raw) {
  const arr = Array.isArray(raw) ? raw : [];
  const out = [];
  for (let i = 0; i < 8; i += 1) {
    out.push(String(arr[i] || "").trim().slice(0, 32));
  }
  return out;
}

function emptyBrandingState(mode = "global") {
  const slots = {};
  const slotVersions = {};
  for (const key of ALL_BRANDING_SLOT_KEYS) {
    slots[key] = false;
    slotVersions[key] = "";
  }
  return {
    hasIdleBranding: false,
    idleBrandingVersion: "",
    brandingLayout: "single",
    brandingMediaType: "image/jpeg",
    venueMode: mode === "profile" ? "" : "default",
    brandColorA: "",
    brandColorB: "",
    brandColorSurface: "",
    eventTitle: "",
    eventTicker: "",
    brandingStudio: {},
    sceneLayerLabels: ["", "", "", "", "", "", "", ""],
    slots,
    slotVersions,
  };
}

function normalizeBrandingState(raw, mode = "global") {
  const src = raw && typeof raw === "object" ? raw : {};
  const rawSlots = src.slots !== undefined ? src.slots : src.brandingSlots;
  const rawVersions = src.slotVersions || {};
  const hasSlot = (key) => {
    if (Array.isArray(rawSlots)) {
      return rawSlots.indexOf(key) >= 0;
    }
    if (rawSlots && typeof rawSlots === "object") {
      return Boolean(rawSlots[key]);
    }
    return false;
  };
  const slots = {};
  const slotVersions = {};
  for (const key of ALL_BRANDING_SLOT_KEYS) {
    slots[key] = hasSlot(key);
    slotVersions[key] = String(rawVersions[key] || "");
  }
  const rawVm =
    src.venueMode !== undefined && src.venueMode !== null
      ? String(src.venueMode).trim().toLowerCase()
      : "";
  const brandingStudio =
    src.brandingStudio && typeof src.brandingStudio === "object"
      ? src.brandingStudio
      : {};
  return {
    hasIdleBranding: Boolean(src.hasIdleBranding),
    idleBrandingVersion: String(src.idleBrandingVersion || ""),
    brandingLayout:
      String(
        src.brandingLayout || src.idleBrandingLayout || "single"
      ).toLowerCase() === "atlas2048"
        ? "atlas2048"
        : "single",
    brandingMediaType: String(src.brandingMediaType || "image/jpeg"),
    venueMode: mode === "profile" ? rawVm : rawVm || "default",
    brandColorA: String(src.brandColorA || ""),
    brandColorB: String(src.brandColorB || ""),
    brandColorSurface: String(src.brandColorSurface || ""),
    eventTitle: String(src.eventTitle || ""),
    eventTicker: String(src.eventTicker || ""),
    brandingStudio,
    sceneLayerLabels: normalizeSceneLayerLabelsList(
      Array.isArray(src.sceneLayerLabels)
        ? src.sceneLayerLabels
        : brandingStudio.sceneLayerLabels
    ),
    slots,
    slotVersions,
  };
}

function emptyModerationState(mode = "global") {
  return {
    inheritGlobal: mode === "profile",
    matchMode: "hash",
    hashSalt: "",
    policy: {
      spawnProtectionDefault: false,
      controlBoothStaffOnlyDefault: true,
      masterFallbackAllowed: true,
      allowLocalPinUnlock: true,
      worldShutdown: false,
      shutdownMessage: "",
    },
    leadStaff: [],
    staff: [],
    vipAutoApprove: [],
    blockedUsers: [],
  };
}

function normalizeModerationState(raw, mode = "global") {
  const src = raw && typeof raw === "object" ? raw : {};
  const pol = src.policy && typeof src.policy === "object" ? src.policy : {};
  const pickList = (a, b) => (Array.isArray(a) ? a : Array.isArray(b) ? b : []);
  return {
    inheritGlobal:
      src.inheritGlobal !== undefined
        ? Boolean(src.inheritGlobal)
        : mode === "profile",
    matchMode:
      String(src.matchMode || "hash").trim().toLowerCase() === "plain"
        ? "plain"
        : "hash",
    hashSalt: String(src.hashSalt || ""),
    policy: {
      spawnProtectionDefault: Boolean(pol.spawnProtectionDefault),
      controlBoothStaffOnlyDefault:
        pol.controlBoothStaffOnlyDefault !== undefined
          ? Boolean(pol.controlBoothStaffOnlyDefault)
          : true,
      masterFallbackAllowed:
        pol.masterFallbackAllowed !== undefined
          ? Boolean(pol.masterFallbackAllowed)
          : true,
      allowLocalPinUnlock:
        pol.allowLocalPinUnlock !== undefined
          ? Boolean(pol.allowLocalPinUnlock)
          : true,
      worldShutdown: Boolean(pol.worldShutdown),
      shutdownMessage: String(pol.shutdownMessage || ""),
    },
    leadStaff: pickList(src.leadStaff, src.leadStaffNames),
    staff: pickList(src.staff, src.staffNames),
    vipAutoApprove: pickList(src.vipAutoApprove, src.vipNames),
    blockedUsers: pickList(src.blockedUsers, src.blockedNames),
  };
}

export default {
  name: "Settings",
  components: { BrandingStudioCard, ModerationRosterCard },
  mixins: [TaskService, QueryParamService, UtilService, PageTitleService],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    publicOrigin() {
      return this.host ? `https://${this.host}` : "";
    },
    selectedBrandingProfile() {
      if (!this.selectedBrandingProfileSlug) return null;
      return (
        this.worldProfiles.find(
          (p) => p.slug === this.selectedBrandingProfileSlug
        ) || null
      );
    },
    selectedProfileBrandingState() {
      if (!this.selectedBrandingProfile) {
        return emptyBrandingState("profile");
      }
      return normalizeBrandingState(this.selectedBrandingProfile, "profile");
    },
    selectedProfileSceneLayerLabels() {
      if (
        this.selectedBrandingProfile &&
        Array.isArray(this.selectedBrandingProfile.sceneLayerLabels) &&
        this.selectedBrandingProfile.sceneLayerLabels.some((x) =>
          String(x || "").trim()
        )
      ) {
        return normalizeSceneLayerLabelsList(
          this.selectedBrandingProfile.sceneLayerLabels
        );
      }
      return normalizeSceneLayerLabelsList(this.defaultSceneLayerLabels);
    },
    selectedModerationProfile() {
      if (!this.selectedModerationProfileSlug) return null;
      return (
        this.worldProfiles.find(
          (p) => p.slug === this.selectedModerationProfileSlug
        ) || null
      );
    },
    selectedProfileModerationState() {
      if (!this.selectedModerationProfileSlug) {
        return emptyModerationState("profile");
      }
      if (this.profileModerationCache[this.selectedModerationProfileSlug]) {
        return this.profileModerationCache[this.selectedModerationProfileSlug];
      }
      const prof = this.selectedModerationProfile;
      if (prof && prof.moderation && typeof prof.moderation === "object") {
        return normalizeModerationState(prof.moderation, "profile");
      }
      return emptyModerationState("profile");
    },
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      urlCheckInterval: null,
      Save20,
      Add20,
      Upload20,
      Reset20,
      TrashCan20,
      Renew20,
      Copy20,
      Play20,
      Edit20,
      Send20,
      ColorPalette20,
      Security20,
      savedSuccess: false,
      copiedToast: "",
      host: "",
      letsEncrypt: false,
      http2https: true,
      autoUpdateYtdlp: true,
      ytdlpUpdateIntervalHours: 12,
      playlistRefreshMinutes: 120,
      relayEnabled: true,
      proxyMode: false,
      enableCrossPlatformPrewarm: true,
      maxVideoHeightPc: 1080,
      maxVideoHeightMobile: 720,
      enableSubtitles: true,
      enableSponsorBlock: false,
      enableMobileTranscode: false,
      enableLiveRestream: true,
      maxConcurrentTranscodes: 2,
      enableProgramMixer: true,
      maxProgramMixerRooms: 2,
      preferredAudioLang: "auto",
      enablePublicSearch: true,
      enableWebRemoteRooms: true,
      abandonedRoomClearMinutes: 15,
      enableRoomBranding: true,
      roomBrandingRequirePin: false,
      enableRoomBrandKits: true,
      enableBrandStinger: true,
      defaultSceneLayerLabels: ["", "", "", "", "", "", "", ""],
      brandKits: [],
      requirePinForHostControls: false,
      enableAudienceReactions: true,
      enableSpotifyBridge: true,
      enableKaraokeLyrics: true,
      twitchPreferMasterHls: false,
      enableRadioDirectory: true,
      publishRadioCatalog: true,
      radioCatalogTitle: "Web Radio (24/7)",
      radioCatalogMaxItems: 24,
      radioCustomStations: [],
      radioCustomDraft: emptyRadioCustomDraft(),
      radioCustomDirty: false,
      autoDjRadioPresets: BUILTIN_AUTO_DJ_RADIO_PRESETS,
      selectedAutoDjPreset: "",
      enableVocalReduction: false,
      enableLiveIngest: true,
      enableAudioDsp: false,
      enableAutoLoudnessNorm: false,
      enableAutoDj: false,
      autoDjDefaultUrl: "",
      autoDjDefaultTitle: "24/7 Auto-DJ",
      ytdlpPoTokenProviderUrl: "",
      ytdlpProxyUrl: "",
      hasYtdlpCookies: false,
      cookiesFileText: "",
      ytdlpTestUrl: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
      ytdlpDiagResult: null,
      ytdlpAuthSuccessMsg: "",
      hasDiscordWebhook: false,
      discordWebhookUrl: "",
      clearDiscordWebhook: false,
      discordNotifyEvents: true,
      discordNotifyCommunity: false,
      discordNotifyAlerts: true,
      donationUrl:
        "https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76",
      webhookSuccessMsg: "",
      liveChannels: [],
      liveDraft: { slug: "", title: "", pullUrl: "" },
      revealedLiveKey: null,
      liveSuccessMsg: "",
      schedules: [],
      scheduleDraft: emptyScheduleDraft(),
      schedulesSuccessMsg: "",
      worldProfiles: [],
      profileDraft: emptyProfileDraft(),
      selectedBrandingProfileSlug: "",
      selectedModerationProfileSlug: "",
      profileModerationCache: {},
      profilesSuccessMsg: "",
      globalModeration: emptyModerationState("global"),
      globalModSuccessMsg: "",
      profileModSuccessMsg: "",
      hasIdleBranding: false,
      globalBranding: emptyBrandingState("global"),
      brandingSuccessMsg: "",
      notice: "",
      playlistsJson: "[]",
      validatorEnabled: true,
      validatorWorkers: 2,
      validatorHardTimeoutSeconds: 45,
      validatorStallThresholdSeconds: 120,
      validatorCheckDelayMs: 250,
      loading: {
        getConfiguration: false,
        configureModule: false,
        manageBranding: false,
        extractColors: false,
        manageBrandKits: false,
        manageModeration: false,
        manageLive: false,
        manageSchedules: false,
        manageYtdlpAuth: false,
        manageWebhooks: false,
        manageProfiles: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        manageBranding: "",
        manageModeration: "",
        manageLive: "",
        manageSchedules: "",
        manageYtdlpAuth: "",
        manageWebhooks: "",
        manageProfiles: "",
        host: "",
        notice: "",
        donationUrl: "",
        playlists: "",
        radioCustom: "",
        maxProgramMixerRooms: "",
        validatorWorkers: "",
        validatorHardTimeoutSeconds: "",
        validatorStallThresholdSeconds: "",
        validatorCheckDelayMs: "",
      },
    };
  },
  beforeRouteEnter(toRoute, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(toRoute, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  created() {
    this.getConfiguration();
    this.loadGlobalBranding();
    this.loadBrandKits();
    this.loadGlobalModeration();
    this.loadLiveChannels();
    this.loadSchedules();
    this.loadWorldProfiles();
  },
  methods: {
    formatAbsoluteUrl(relOrAbs) {
      const val = String(relOrAbs || "").trim();
      if (!val) return "";
      if (val.startsWith("http://") || val.startsWith("https://")) return val;
      return this.publicOrigin ? `${this.publicOrigin}${val}` : val;
    },
    profileConfigUrl(slug) {
      const path = `/api/v1/profiles/${slug}/config.json`;
      return this.publicOrigin ? `${this.publicOrigin}${path}` : path;
    },
    profileBrandingUrl(slug) {
      const path = `/api/v1/profiles/${slug}/branding/idle.jpg`;
      return this.publicOrigin ? `${this.publicOrigin}${path}` : path;
    },
    formatScheduleDay(day) {
      if (String(day) === "*") return this.$t("settings.day_every");
      const map = [
        "day_mon",
        "day_tue",
        "day_wed",
        "day_thu",
        "day_fri",
        "day_sat",
        "day_sun",
      ];
      const key = map[Number(day)];
      return key ? this.$t(`settings.${key}`) : String(day);
    },
    formatScheduleRoom(roomId) {
      const n = Number(roomId);
      if (n < 0) return this.$t("settings.schedule_all_idle_rooms");
      const num = String(n + 1).padStart(2, "0");
      return `Room ${num}`;
    },
    async copyToClipboard(text, message) {
      const val = String(text || "");
      if (!val) return;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(val);
        } else {
          const ta = document.createElement("textarea");
          ta.value = val;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        this.copiedToast = message || this.$t("settings.url_copied");
      } catch (_e) {
        this.copiedToast = "";
      }
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(_taskContext, taskResult) {
      const cfg = (taskResult && taskResult.output) || {};
      this.host = cfg.host || "";
      this.letsEncrypt = Boolean(cfg.lets_encrypt);
      this.http2https =
        cfg.http2https !== undefined ? Boolean(cfg.http2https) : true;
      this.autoUpdateYtdlp =
        cfg.autoUpdateYtdlp !== undefined ? Boolean(cfg.autoUpdateYtdlp) : true;
      this.ytdlpUpdateIntervalHours = Number(
        cfg.ytdlpUpdateIntervalHours || 12
      );
      this.playlistRefreshMinutes = Math.max(
        5,
        Math.min(1440, Math.round(Number(cfg.playlistRefreshMinutes) || 120))
      );
      this.relayEnabled =
        cfg.relayEnabled !== undefined ? Boolean(cfg.relayEnabled) : true;
      this.proxyMode = Boolean(cfg.proxyMode);
      this.enableCrossPlatformPrewarm =
        cfg.enableCrossPlatformPrewarm !== undefined
          ? Boolean(cfg.enableCrossPlatformPrewarm)
          : true;
      this.maxVideoHeightPc = Number(cfg.maxVideoHeightPc || 1080);
      this.maxVideoHeightMobile = Number(cfg.maxVideoHeightMobile || 720);
      this.enableSubtitles =
        cfg.enableSubtitles !== undefined ? Boolean(cfg.enableSubtitles) : true;
      this.enableSponsorBlock = Boolean(cfg.enableSponsorBlock);
      this.enableMobileTranscode = Boolean(cfg.enableMobileTranscode);
      this.enableLiveRestream =
        cfg.enableLiveRestream !== undefined
          ? Boolean(cfg.enableLiveRestream)
          : true;
      this.maxConcurrentTranscodes = Math.max(
        1,
        Math.min(4, Number(cfg.maxConcurrentTranscodes) || 2)
      );
      this.enableProgramMixer =
        cfg.enableProgramMixer !== undefined
          ? Boolean(cfg.enableProgramMixer)
          : true;
      const rawMaxMixerRooms = Number(cfg.maxProgramMixerRooms);
      this.maxProgramMixerRooms =
        cfg.maxProgramMixerRooms !== undefined &&
        cfg.maxProgramMixerRooms !== null &&
        cfg.maxProgramMixerRooms !== "" &&
        Number.isFinite(rawMaxMixerRooms)
          ? Math.max(1, Math.min(4, Math.round(rawMaxMixerRooms)))
          : 2;
      this.preferredAudioLang = ["auto", "deu", "eng"].includes(
        String(cfg.preferredAudioLang || "auto").toLowerCase()
      )
        ? String(cfg.preferredAudioLang || "auto").toLowerCase()
        : "auto";
      this.enablePublicSearch =
        cfg.enablePublicSearch !== undefined
          ? Boolean(cfg.enablePublicSearch)
          : true;
      this.enableWebRemoteRooms =
        cfg.enableWebRemoteRooms !== undefined
          ? Boolean(cfg.enableWebRemoteRooms)
          : true;
      this.abandonedRoomClearMinutes = Math.max(
        5,
        Math.min(720, Math.round(Number(cfg.abandonedRoomClearMinutes) || 15))
      );
      this.enableRoomBranding =
        cfg.enableRoomBranding !== undefined
          ? Boolean(cfg.enableRoomBranding)
          : true;
      this.roomBrandingRequirePin = Boolean(cfg.roomBrandingRequirePin);
      this.enableRoomBrandKits =
        cfg.enableRoomBrandKits !== undefined
          ? Boolean(cfg.enableRoomBrandKits)
          : true;
      this.enableBrandStinger =
        cfg.enableBrandStinger !== undefined
          ? Boolean(cfg.enableBrandStinger)
          : true;
      if (Array.isArray(cfg.defaultSceneLayerLabels)) {
        this.defaultSceneLayerLabels = normalizeSceneLayerLabelsList(
          cfg.defaultSceneLayerLabels
        );
      }
      this.requirePinForHostControls = Boolean(cfg.requirePinForHostControls);
      this.enableAudienceReactions =
        cfg.enableAudienceReactions !== undefined
          ? Boolean(cfg.enableAudienceReactions)
          : true;
      this.enableSpotifyBridge =
        cfg.enableSpotifyBridge !== undefined
          ? Boolean(cfg.enableSpotifyBridge)
          : true;
      this.enableKaraokeLyrics =
        cfg.enableKaraokeLyrics !== undefined
          ? Boolean(cfg.enableKaraokeLyrics)
          : true;
      this.twitchPreferMasterHls = Boolean(cfg.twitchPreferMasterHls);
      this.enableRadioDirectory =
        cfg.enableRadioDirectory !== undefined
          ? Boolean(cfg.enableRadioDirectory)
          : true;
      this.publishRadioCatalog =
        cfg.publishRadioCatalog !== undefined
          ? Boolean(cfg.publishRadioCatalog)
          : true;
      this.radioCatalogTitle =
        String(cfg.radioCatalogTitle || "").trim() || "Web Radio (24/7)";
      this.radioCatalogMaxItems = Math.max(
        8,
        Math.min(48, Math.round(Number(cfg.radioCatalogMaxItems) || 24))
      );
      this.radioCustomStations = Array.isArray(cfg.radioCustomStations)
        ? cfg.radioCustomStations
            .filter(
              (item) =>
                item &&
                typeof item === "object" &&
                typeof item.name === "string" &&
                typeof item.url === "string"
            )
            .slice(0, 32)
            .map((item) => ({
              name: String(item.name || "").trim().slice(0, 120),
              url: String(item.url || "").trim().slice(0, 2048),
              genre: String(item.genre || "").trim().slice(0, 48),
              country: String(item.country || "").trim().slice(0, 48),
            }))
        : [];
      this.radioCustomDirty = false;
      this.enableVocalReduction = Boolean(cfg.enableVocalReduction);
      this.enableLiveIngest =
        cfg.enableLiveIngest !== undefined ? Boolean(cfg.enableLiveIngest) : true;
      this.enableAudioDsp = Boolean(cfg.enableAudioDsp);
      this.enableAutoLoudnessNorm = Boolean(cfg.enableAutoLoudnessNorm);
      this.enableAutoDj = Boolean(cfg.enableAutoDj);
      this.autoDjDefaultUrl = cfg.autoDjDefaultUrl || "";
      this.autoDjDefaultTitle = cfg.autoDjDefaultTitle || "24/7 Auto-DJ";
      const matchedPreset = this.autoDjRadioPresets.find(
        (p) => p.url === this.autoDjDefaultUrl
      );
      this.selectedAutoDjPreset = matchedPreset ? matchedPreset.url : "";
      this.ytdlpPoTokenProviderUrl = cfg.ytdlpPoTokenProviderUrl || "";
      this.ytdlpProxyUrl = cfg.ytdlpProxyUrl || "";
      this.hasYtdlpCookies = Boolean(cfg.hasYtdlpCookies);
      this.hasDiscordWebhook = Boolean(cfg.hasDiscordWebhook);
      this.discordNotifyEvents =
        cfg.discordNotifyEvents !== undefined
          ? Boolean(cfg.discordNotifyEvents)
          : true;
      this.discordNotifyCommunity = Boolean(cfg.discordNotifyCommunity);
      this.discordNotifyAlerts =
        cfg.discordNotifyAlerts !== undefined
          ? Boolean(cfg.discordNotifyAlerts)
          : true;
      this.donationUrl =
        typeof cfg.donationUrl === "string"
          ? cfg.donationUrl
          : "https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76";
      if (cfg.globalBranding && typeof cfg.globalBranding === "object") {
        this.globalBranding = normalizeBrandingState(cfg.globalBranding, "global");
        this.hasIdleBranding = Boolean(this.globalBranding.hasIdleBranding);
      } else {
        this.hasIdleBranding = Boolean(cfg.hasIdleBranding);
        this.globalBranding = {
          ...this.globalBranding,
          hasIdleBranding: Boolean(cfg.hasIdleBranding),
        };
      }
      this.notice = cfg.notice || "";
      this.playlistsJson = JSON.stringify(cfg.playlists || [], null, 2);
      this.validatorEnabled =
        cfg.validatorEnabled !== undefined ? Boolean(cfg.validatorEnabled) : true;
      const rawWorkers = Number(cfg.validatorWorkers);
      this.validatorWorkers =
        cfg.validatorWorkers !== undefined &&
        cfg.validatorWorkers !== null &&
        cfg.validatorWorkers !== "" &&
        Number.isFinite(rawWorkers)
          ? Math.max(1, Math.min(8, Math.round(rawWorkers)))
          : 2;
      const rawHardTimeout = Number(cfg.validatorHardTimeoutSeconds);
      this.validatorHardTimeoutSeconds =
        cfg.validatorHardTimeoutSeconds !== undefined &&
        cfg.validatorHardTimeoutSeconds !== null &&
        cfg.validatorHardTimeoutSeconds !== "" &&
        Number.isFinite(rawHardTimeout)
          ? Math.max(15, Math.min(300, Math.round(rawHardTimeout)))
          : 45;
      const rawStall = Number(cfg.validatorStallThresholdSeconds);
      this.validatorStallThresholdSeconds =
        cfg.validatorStallThresholdSeconds !== undefined &&
        cfg.validatorStallThresholdSeconds !== null &&
        cfg.validatorStallThresholdSeconds !== "" &&
        Number.isFinite(rawStall)
          ? Math.max(30, Math.min(900, Math.round(rawStall)))
          : 120;
      const rawDelay = Number(cfg.validatorCheckDelayMs);
      this.validatorCheckDelayMs =
        cfg.validatorCheckDelayMs !== undefined &&
        cfg.validatorCheckDelayMs !== null &&
        cfg.validatorCheckDelayMs !== "" &&
        Number.isFinite(rawDelay)
          ? Math.max(0, Math.min(5000, Math.round(rawDelay)))
          : 250;
      this.loading.getConfiguration = false;
    },
    applyAutoDjPreset(selectedUrl) {
      const targetUrl = String(
        selectedUrl !== undefined ? selectedUrl : this.selectedAutoDjPreset || ""
      ).trim();
      if (!targetUrl) return;
      const preset = this.autoDjRadioPresets.find((p) => p.url === targetUrl);
      if (!preset) return;
      this.autoDjDefaultUrl = preset.url;
      this.autoDjDefaultTitle = preset.title;
    },
    addCustomRadioStation() {
      this.error.radioCustom = "";
      if (this.radioCustomStations.length >= 32) {
        this.error.radioCustom = this.$t("settings.radio_custom_err_limit");
        return;
      }
      const name = String(this.radioCustomDraft.name || "").trim().slice(0, 120);
      const url = String(this.radioCustomDraft.url || "").trim().slice(0, 2048);
      const genre = String(this.radioCustomDraft.genre || "").trim().slice(0, 48);
      const country = String(this.radioCustomDraft.country || "")
        .trim()
        .slice(0, 48);
      if (!name) {
        this.error.radioCustom = this.$t("settings.radio_custom_err_name");
        return;
      }
      if (!/^https?:\/\/\S+$/i.test(url)) {
        this.error.radioCustom = this.$t("settings.radio_custom_err_url");
        return;
      }
      const exists = this.radioCustomStations.some(
        (st) => String(st.url || "").toLowerCase() === url.toLowerCase()
      );
      if (exists) {
        this.error.radioCustom = this.$t("settings.radio_custom_err_duplicate");
        return;
      }
      this.radioCustomStations.push({ name, url, genre, country });
      this.radioCustomDraft = emptyRadioCustomDraft();
      this.radioCustomDirty = true;
    },
    removeCustomRadioStation(index) {
      if (index < 0 || index >= this.radioCustomStations.length) return;
      this.radioCustomStations.splice(index, 1);
      this.radioCustomDirty = true;
    },
    insertLiveChannelsTemplate() {
      this.error.playlists = "";
      const raw = String(this.playlistsJson || "").trim();
      let arr = [];
      if (raw) {
        try {
          arr = JSON.parse(raw);
          if (!Array.isArray(arr)) {
            throw new Error("not-array");
          }
        } catch (_e) {
          this.error.playlists = this.$t("settings.playlists_json_invalid");
          return;
        }
      }

      const exists = arr.some(
        (item) => item && typeof item === "object" && item.id === "live-channels"
      );
      if (!exists) {
        arr.push({
          id: "live-channels",
          title: "Live Channels (Twitch & YouTube)",
          kind: "live",
          preferredBackend: "avpro",
          entries: [
            {
              url: "https://www.twitch.tv/bobross",
              title: "Bob Ross 24/7 (Twitch Live)",
              mediaType: "live",
            },
            {
              url: "https://www.youtube.com/@LofiGirl/live",
              title: "Lofi Girl Radio (YouTube Live)",
              mediaType: "live",
            },
          ],
        });
      }

      this.playlistsJson = JSON.stringify(arr, null, 2);
      this.error.playlists = "";
    },
    async saveSettings() {
      this.error.host = "";
      this.error.notice = "";
      this.error.donationUrl = "";
      this.error.playlists = "";
      this.error.maxProgramMixerRooms = "";
      this.error.validatorWorkers = "";
      this.error.validatorHardTimeoutSeconds = "";
      this.error.validatorStallThresholdSeconds = "";
      this.error.validatorCheckDelayMs = "";
      this.error.configureModule = "";
      this.savedSuccess = false;

      if (!this.host) {
        this.error.host = this.$t("error.host_required");
        this.focusElement("host");
        return;
      }
      if (this.notice.length > 240) {
        this.error.notice = this.$t("error.notice_too_long");
        this.focusElement("notice");
        return;
      }
      const cleanDonationUrl = String(this.donationUrl || "").trim();
      if (cleanDonationUrl && !/^https:\/\/\S+$/i.test(cleanDonationUrl)) {
        this.error.donationUrl = this.$t("error.donation_url_invalid_https");
        this.focusElement("donationUrl");
        return;
      }

      let parsedPlaylists = [];
      try {
        parsedPlaylists = JSON.parse(this.playlistsJson || "[]");
        if (!Array.isArray(parsedPlaylists)) {
          throw new Error("not-array");
        }
      } catch (_e) {
        this.error.playlists = this.$t("settings.playlists_json_invalid");
        return;
      }

      const isBlank = (v) => v === "" || v === null || v === undefined;
      const valMaxMixerRooms = Number(this.maxProgramMixerRooms);
      if (
        isBlank(this.maxProgramMixerRooms) ||
        !Number.isFinite(valMaxMixerRooms) ||
        valMaxMixerRooms < 1 ||
        valMaxMixerRooms > 4
      ) {
        this.error.maxProgramMixerRooms = this.$t(
          "error.max_program_mixer_rooms_range"
        );
        this.focusElement("maxProgramMixerRooms");
        return;
      }
      const valWorkers = Number(this.validatorWorkers);
      if (
        isBlank(this.validatorWorkers) ||
        !Number.isFinite(valWorkers) ||
        valWorkers < 1 ||
        valWorkers > 8
      ) {
        this.error.validatorWorkers = this.$t("error.validator_workers_range");
        this.focusElement("validatorWorkers");
        return;
      }
      const valHardTimeout = Number(this.validatorHardTimeoutSeconds);
      if (
        isBlank(this.validatorHardTimeoutSeconds) ||
        !Number.isFinite(valHardTimeout) ||
        valHardTimeout < 15 ||
        valHardTimeout > 300
      ) {
        this.error.validatorHardTimeoutSeconds = this.$t(
          "error.validator_hard_timeout_range"
        );
        this.focusElement("validatorHardTimeoutSeconds");
        return;
      }
      const valStallThreshold = Number(this.validatorStallThresholdSeconds);
      if (
        isBlank(this.validatorStallThresholdSeconds) ||
        !Number.isFinite(valStallThreshold) ||
        valStallThreshold < 30 ||
        valStallThreshold > 900
      ) {
        this.error.validatorStallThresholdSeconds = this.$t(
          "error.validator_stall_threshold_range"
        );
        this.focusElement("validatorStallThresholdSeconds");
        return;
      }
      const valCheckDelay = Number(this.validatorCheckDelayMs);
      if (
        isBlank(this.validatorCheckDelayMs) ||
        !Number.isFinite(valCheckDelay) ||
        valCheckDelay < 0 ||
        valCheckDelay > 5000
      ) {
        this.error.validatorCheckDelayMs = this.$t(
          "error.validator_check_delay_range"
        );
        this.focusElement("validatorCheckDelayMs");
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );

      const payload = {
        host: this.host,
        lets_encrypt: this.letsEncrypt,
        http2https: this.http2https,
        autoUpdateYtdlp: this.autoUpdateYtdlp,
        ytdlpUpdateIntervalHours: Math.max(
          1,
          Math.min(168, Number(this.ytdlpUpdateIntervalHours) || 12)
        ),
        playlistRefreshMinutes: Math.max(
          5,
          Math.min(1440, Math.round(Number(this.playlistRefreshMinutes) || 120))
        ),
        relayEnabled: this.relayEnabled,
        proxyMode: this.proxyMode,
        enableCrossPlatformPrewarm: Boolean(this.enableCrossPlatformPrewarm),
        maxVideoHeightPc: Math.max(
          240,
          Math.min(2160, Number(this.maxVideoHeightPc) || 1080)
        ),
        maxVideoHeightMobile: Math.max(
          240,
          Math.min(1080, Number(this.maxVideoHeightMobile) || 720)
        ),
        enableSubtitles: Boolean(this.enableSubtitles),
        enableSponsorBlock: Boolean(this.enableSponsorBlock),
        enableMobileTranscode: Boolean(this.enableMobileTranscode),
        enableLiveRestream: Boolean(this.enableLiveRestream),
        maxConcurrentTranscodes: Math.max(
          1,
          Math.min(4, Math.round(Number(this.maxConcurrentTranscodes) || 2))
        ),
        enableProgramMixer: Boolean(this.enableProgramMixer),
        maxProgramMixerRooms: Math.max(
          1,
          Math.min(4, Math.round(valMaxMixerRooms))
        ),
        preferredAudioLang: ["auto", "deu", "eng"].includes(
          this.preferredAudioLang
        )
          ? this.preferredAudioLang
          : "auto",
        enablePublicSearch: Boolean(this.enablePublicSearch),
        enableWebRemoteRooms: Boolean(this.enableWebRemoteRooms),
        abandonedRoomClearMinutes: Math.max(
          5,
          Math.min(720, Math.round(Number(this.abandonedRoomClearMinutes) || 15))
        ),
        enableRoomBranding: Boolean(this.enableRoomBranding),
        roomBrandingRequirePin: Boolean(this.roomBrandingRequirePin),
        enableRoomBrandKits: Boolean(this.enableRoomBrandKits),
        enableBrandStinger: Boolean(this.enableBrandStinger),
        defaultSceneLayerLabels: normalizeSceneLayerLabelsList(
          this.defaultSceneLayerLabels
        ),
        requirePinForHostControls: Boolean(this.requirePinForHostControls),
        enableAudienceReactions: Boolean(this.enableAudienceReactions),
        enableSpotifyBridge: Boolean(this.enableSpotifyBridge),
        enableKaraokeLyrics: Boolean(this.enableKaraokeLyrics),
        twitchPreferMasterHls: Boolean(this.twitchPreferMasterHls),
        enableRadioDirectory: Boolean(this.enableRadioDirectory),
        publishRadioCatalog: Boolean(this.publishRadioCatalog),
        radioCatalogTitle:
          String(this.radioCatalogTitle || "").trim().slice(0, 120) ||
          "Web Radio (24/7)",
        radioCatalogMaxItems: Math.max(
          8,
          Math.min(48, Math.round(Number(this.radioCatalogMaxItems) || 24))
        ),
        radioCustomStations: (this.radioCustomStations || [])
          .slice(0, 32)
          .map((st) => ({
            name: String(st.name || "").trim().slice(0, 120),
            url: String(st.url || "").trim().slice(0, 2048),
            genre: String(st.genre || "").trim().slice(0, 48),
            country: String(st.country || "").trim().slice(0, 48),
          }))
          .filter((st) => st.name && /^https?:\/\/\S+$/i.test(st.url)),
        enableVocalReduction: Boolean(this.enableVocalReduction),
        enableLiveIngest: Boolean(this.enableLiveIngest),
        enableAudioDsp: Boolean(this.enableAudioDsp),
        enableAutoLoudnessNorm: Boolean(this.enableAutoLoudnessNorm),
        enableAutoDj: Boolean(this.enableAutoDj),
        autoDjDefaultUrl: String(this.autoDjDefaultUrl || "").trim(),
        autoDjDefaultTitle:
          String(this.autoDjDefaultTitle || "").trim() || "24/7 Auto-DJ",
        ytdlpPoTokenProviderUrl: String(
          this.ytdlpPoTokenProviderUrl || ""
        ).trim(),
        ytdlpProxyUrl: String(this.ytdlpProxyUrl || "").trim(),
        discordNotifyEvents: Boolean(this.discordNotifyEvents),
        discordNotifyCommunity: Boolean(this.discordNotifyCommunity),
        discordNotifyAlerts: Boolean(this.discordNotifyAlerts),
        donationUrl: String(this.donationUrl || "").trim().slice(0, 512),
        notice: this.notice,
        playlists: parsedPlaylists,
        validatorEnabled: Boolean(this.validatorEnabled),
        validatorWorkers: Math.max(1, Math.min(8, Math.round(valWorkers))),
        validatorHardTimeoutSeconds: Math.max(
          15,
          Math.min(300, Math.round(valHardTimeout))
        ),
        validatorStallThresholdSeconds: Math.max(
          30,
          Math.min(900, Math.round(valStallThreshold))
        ),
        validatorCheckDelayMs: Math.max(
          0,
          Math.min(5000, Math.round(valCheckDelay))
        ),
      };
      if (this.clearDiscordWebhook) {
        payload.clearDiscordWebhook = true;
      } else if (String(this.discordWebhookUrl || "").trim()) {
        payload.discordWebhookUrl = String(this.discordWebhookUrl).trim();
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: payload,
          extra: {
            title: this.$t("settings.configure_instance", {
              instance: this.instanceName,
            }),
            description: this.$t("common.processing"),
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      for (const err of validationErrors || []) {
        if (err.field === "host") {
          this.error.host = this.$t(`error.${err.error}`);
        } else if (err.field === "notice") {
          this.error.notice = this.$t(`error.${err.error}`);
        } else if (err.field === "playlists") {
          this.error.playlists = this.$t(`error.${err.error}`);
        } else if (err.field === "maxProgramMixerRooms") {
          this.error.maxProgramMixerRooms =
            this.$t(`error.${err.error}`) ||
            this.$t("error.max_program_mixer_rooms_range");
        } else if (err.field === "validatorWorkers") {
          this.error.validatorWorkers =
            this.$t(`error.${err.error}`) ||
            this.$t("error.validator_workers_range");
        } else if (err.field === "validatorHardTimeoutSeconds") {
          this.error.validatorHardTimeoutSeconds =
            this.$t(`error.${err.error}`) ||
            this.$t("error.validator_hard_timeout_range");
        } else if (err.field === "validatorStallThresholdSeconds") {
          this.error.validatorStallThresholdSeconds =
            this.$t(`error.${err.error}`) ||
            this.$t("error.validator_stall_threshold_range");
        } else if (err.field === "validatorCheckDelayMs") {
          this.error.validatorCheckDelayMs =
            this.$t(`error.${err.error}`) ||
            this.$t("error.validator_check_delay_range");
        }
      }
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.savedSuccess = true;
      this.discordWebhookUrl = "";
      this.clearDiscordWebhook = false;
      this.getConfiguration();
    },

    // ---- Live DJ Channels (manage-live) ----
    async runManageLive(data, silent = false) {
      this.loading.manageLive = true;
      this.error.manageLive = "";
      if (!silent) this.liveSuccessMsg = "";
      const taskAction = "manage-live";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageLive = this.$t("error.generic_error");
        this.loading.manageLive = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageLive = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          if (!silent || !out.offline) {
            this.error.manageLive = out.error || this.$t("error.generic_error");
          }
          return;
        }
        if (data.action === "list") {
          this.liveChannels = Array.isArray(out.channels) ? out.channels : [];
        } else if (data.action === "create") {
          this.liveDraft = { slug: "", title: "", pullUrl: "" };
          if (out.streamKey) {
            this.revealedLiveKey = {
              slug: (out.channel && out.channel.slug) || data.slug,
              streamKey: out.streamKey,
              ffmpegPushCommand: out.ffmpegPushCommand || "",
            };
          }
          this.liveSuccessMsg = this.$t("settings.live_created_ok");
          this.loadLiveChannels();
        } else if (data.action === "rotate-key") {
          if (out.streamKey) {
            this.revealedLiveKey = {
              slug: out.slug || data.slug,
              streamKey: out.streamKey,
              ffmpegPushCommand: out.ffmpegPushCommand || "",
            };
          }
          this.liveSuccessMsg = this.$t("settings.live_rotated_ok");
          this.loadLiveChannels();
        } else if (data.action === "delete") {
          if (this.revealedLiveKey && this.revealedLiveKey.slug === data.slug) {
            this.revealedLiveKey = null;
          }
          this.liveSuccessMsg = this.$t("settings.live_deleted_ok");
          this.loadLiveChannels();
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        this.error.manageLive = this.getErrorMessage(res[0]);
        this.loading.manageLive = false;
      }
    },
    loadLiveChannels() {
      const payload = { action: "list" };
      if (this.publicOrigin) {
        payload.publicBaseUrl = this.publicOrigin;
      }
      this.runManageLive(payload, true);
    },
    createLiveChannel() {
      const slug = String(this.liveDraft.slug || "").trim().toLowerCase();
      if (!slug) return;
      this.runManageLive({
        action: "create",
        slug,
        title: String(this.liveDraft.title || "").trim() || slug,
        pullUrl: String(this.liveDraft.pullUrl || "").trim(),
        publicBaseUrl: this.publicOrigin,
      });
    },
    rotateLiveChannelKey(slug) {
      this.runManageLive({
        action: "rotate-key",
        slug,
        publicBaseUrl: this.publicOrigin,
      });
    },
    deleteLiveChannel(slug) {
      this.runManageLive({ action: "delete", slug });
    },

    // ---- Event Schedule / Timetable (manage-schedules) ----
    async runManageSchedules(data, silent = false) {
      this.loading.manageSchedules = true;
      this.error.manageSchedules = "";
      if (!silent) this.schedulesSuccessMsg = "";
      const taskAction = "manage-schedules";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageSchedules = this.$t("error.generic_error");
        this.loading.manageSchedules = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageSchedules = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          if (!silent || !out.offline) {
            this.error.manageSchedules =
              out.error || this.$t("error.generic_error");
          }
          return;
        }
        if (Array.isArray(out.schedules)) {
          this.schedules = out.schedules;
        }
        if (data.action === "save") {
          this.scheduleDraft = emptyScheduleDraft();
          this.schedulesSuccessMsg = this.$t("settings.schedule_saved_ok");
          if (!Array.isArray(out.schedules)) this.loadSchedules();
        } else if (data.action === "delete") {
          this.schedulesSuccessMsg = this.$t("settings.schedule_deleted_ok");
          this.loadSchedules();
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        this.error.manageSchedules = this.getErrorMessage(res[0]);
        this.loading.manageSchedules = false;
      }
    },
    loadSchedules() {
      this.runManageSchedules({ action: "list" }, true);
    },
    saveSchedule() {
      const d = this.scheduleDraft;
      if (!d.sourceUrl || !d.startTime) return;
      this.runManageSchedules({
        action: "save",
        name: String(d.name || "").trim() || String(d.title || "").trim() || "Scheduled Set",
        enabled: true,
        dayOfWeek: d.dayOfWeek === "*" ? "*" : Number(d.dayOfWeek),
        startTime: String(d.startTime || "").trim(),
        roomId: Number(d.roomId),
        sourceUrl: String(d.sourceUrl || "").trim(),
        title: String(d.title || "").trim(),
        mediaType: d.mediaType || "auto",
        enableEventSync: Boolean(d.enableEventSync),
      });
    },
    deleteSchedule(id) {
      this.runManageSchedules({ action: "delete", id });
    },

    // ---- YouTube Cookies & Diagnostics (manage-ytdlp-auth) ----
    onCookiesFileSelected(event) {
      this.error.manageYtdlpAuth = "";
      this.ytdlpAuthSuccessMsg = "";
      this.cookiesFileText = "";
      const files = event && event.target && event.target.files;
      const file = files && files[0];
      if (!file) return;
      if (file.size > 512 * 1024) {
        this.error.manageYtdlpAuth = this.$t("settings.cookies_err_size");
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        this.cookiesFileText = String(reader.result || "");
      };
      reader.onerror = () => {
        this.error.manageYtdlpAuth = this.$t("settings.cookies_err_read");
      };
      reader.readAsText(file, "utf-8");
    },
    async runManageYtdlpAuth(data) {
      this.loading.manageYtdlpAuth = true;
      this.error.manageYtdlpAuth = "";
      this.ytdlpAuthSuccessMsg = "";
      const taskAction = "manage-ytdlp-auth";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageYtdlpAuth = this.$t("error.generic_error");
        this.loading.manageYtdlpAuth = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageYtdlpAuth = false;
        const out = (res && res.output) || {};
        if (data.action === "test-extraction") {
          if (out.offline) {
            this.error.manageYtdlpAuth =
              out.error || this.$t("error.generic_error");
            return;
          }
          this.ytdlpDiagResult = out;
          return;
        }
        if (out.ok === false) {
          this.error.manageYtdlpAuth =
            out.error || this.$t("error.generic_error");
          return;
        }
        this.hasYtdlpCookies = Boolean(out.hasYtdlpCookies);
        if (data.action === "upload-cookies") {
          this.cookiesFileText = "";
          if (this.$refs.cookiesFileInput) {
            this.$refs.cookiesFileInput.value = "";
          }
          this.ytdlpAuthSuccessMsg = this.$t("settings.cookies_uploaded_ok");
        } else if (data.action === "clear-cookies") {
          this.ytdlpAuthSuccessMsg = this.$t("settings.cookies_cleared_ok");
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            description: this.$t("common.processing"),
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        this.error.manageYtdlpAuth = this.getErrorMessage(res[0]);
        this.loading.manageYtdlpAuth = false;
      }
    },
    uploadYtdlpCookies() {
      if (!this.cookiesFileText) return;
      this.runManageYtdlpAuth({
        action: "upload-cookies",
        cookies: this.cookiesFileText,
      });
    },
    clearYtdlpCookies() {
      this.runManageYtdlpAuth({ action: "clear-cookies" });
    },
    runYtdlpExtractionTest() {
      if (!this.ytdlpTestUrl) return;
      this.ytdlpDiagResult = null;
      this.runManageYtdlpAuth({
        action: "test-extraction",
        url: this.ytdlpTestUrl,
      });
    },

    // ---- Discord Webhooks (manage-webhooks) ----
    async testDiscordWebhook() {
      this.loading.manageWebhooks = true;
      this.error.manageWebhooks = "";
      this.webhookSuccessMsg = "";
      const taskAction = "manage-webhooks";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageWebhooks = this.$t("error.generic_error");
        this.loading.manageWebhooks = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageWebhooks = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          this.error.manageWebhooks =
            out.error || out.message || this.$t("error.generic_error");
          return;
        }
        this.webhookSuccessMsg = this.$t("settings.discord_test_ok");
      });

      const data = { action: "test" };
      if (String(this.discordWebhookUrl || "").trim()) {
        data.webhookUrl = String(this.discordWebhookUrl).trim();
      }
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            description: this.$t("common.processing"),
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        this.error.manageWebhooks = this.getErrorMessage(res[0]);
        this.loading.manageWebhooks = false;
      }
    },

    // ---- Multi-Tenant World Profiles (manage-profiles) ----
    resetProfileDraft() {
      this.profileDraft = emptyProfileDraft();
    },
    editWorldProfile(prof) {
      this.profileDraft = {
        slug: prof.slug || "",
        name: prof.name || "",
        notice: prof.notice || "",
        defaultServerListId: prof.defaultServerListId || "",
        autoDjUrl: prof.autoDjUrl || "",
        sceneLayerLabels: Array.isArray(prof.sceneLayerLabels)
          ? prof.sceneLayerLabels.slice(0, 8)
          : null,
      };
    },
    profileHasThemeOverride(prof) {
      if (!prof) return false;
      return Boolean(
        String(prof.venueMode || "").trim() ||
          String(prof.brandColorA || "").trim() ||
          String(prof.brandColorB || "").trim() ||
          String(prof.brandColorSurface || "").trim() ||
          String(prof.eventTitle || "").trim() ||
          String(prof.eventTicker || "").trim()
      );
    },
    toggleProfileStudio(slug) {
      this.error.manageProfiles = "";
      this.profilesSuccessMsg = "";
      this.selectedBrandingProfileSlug =
        this.selectedBrandingProfileSlug === slug ? "" : slug;
    },
    saveProfileStudio(payload) {
      if (!this.selectedBrandingProfileSlug) return;
      this.runManageProfiles({
        action: "save-branding-studio",
        slug: this.selectedBrandingProfileSlug,
        ...payload,
      });
    },
    saveProfileMeta(payload) {
      if (!this.selectedBrandingProfileSlug) return;
      this.runManageProfiles({
        action: "save-branding-meta",
        slug: this.selectedBrandingProfileSlug,
        ...payload,
      });
    },
    uploadProfileLegacyBranding(payload) {
      if (!this.selectedBrandingProfileSlug || !payload || !payload.imageBase64) {
        return;
      }
      this.runManageProfiles({
        action: "upload-branding",
        slug: this.selectedBrandingProfileSlug,
        imageBase64: payload.imageBase64,
      });
    },
    async runManageProfiles(data, silent = false) {
      this.loading.manageProfiles = true;
      this.error.manageProfiles = "";
      if (!silent) this.profilesSuccessMsg = "";
      const taskAction = "manage-profiles";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageProfiles = this.$t("error.generic_error");
        this.loading.manageProfiles = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageProfiles = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          if (!silent || !out.offline) {
            this.error.manageProfiles =
              out.error || this.$t("error.generic_error");
          }
          return;
        }
        if (Array.isArray(out.profiles)) {
          this.worldProfiles = out.profiles;
        }
        if (data.action === "save") {
          this.resetProfileDraft();
          this.profilesSuccessMsg = this.$t("settings.profile_saved_ok");
          if (!Array.isArray(out.profiles)) this.loadWorldProfiles();
        } else if (data.action === "delete") {
          if (data.slug === this.selectedBrandingProfileSlug) {
            this.selectedBrandingProfileSlug = "";
          }
          if (data.slug === this.selectedModerationProfileSlug) {
            this.selectedModerationProfileSlug = "";
          }
          this.profilesSuccessMsg = this.$t("settings.profile_deleted_ok");
          this.loadWorldProfiles();
        } else if (data.action === "save-branding-studio") {
          if (this.$refs.profileBrandingStudio) {
            this.$refs.profileBrandingStudio.resetPendingUploads();
          }
          this.profilesSuccessMsg = this.$t("settings.studio_atlas_saved_ok");
          this.loadWorldProfiles();
        } else if (data.action === "save-branding-meta") {
          this.profilesSuccessMsg = this.$t("settings.studio_meta_saved_ok");
          this.loadWorldProfiles();
        } else if (data.action === "upload-branding") {
          if (this.$refs.profileBrandingStudio) {
            this.$refs.profileBrandingStudio.resetPendingUploads();
          }
          this.profilesSuccessMsg = this.$t(
            "settings.profile_branding_uploaded_ok"
          );
          this.loadWorldProfiles();
        } else if (data.action === "clear-branding") {
          if (this.$refs.profileBrandingStudio) {
            this.$refs.profileBrandingStudio.resetPendingUploads();
          }
          this.profilesSuccessMsg = this.$t(
            "settings.profile_branding_cleared_ok"
          );
          this.loadWorldProfiles();
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        this.error.manageProfiles = this.getErrorMessage(res[0]);
        this.loading.manageProfiles = false;
      }
    },
    loadWorldProfiles() {
      this.runManageProfiles({ action: "list" }, true);
    },
    saveWorldProfile() {
      const slug = String(this.profileDraft.slug || "").trim().toLowerCase();
      if (!slug) return;
      const payload = {
        action: "save",
        slug,
        name: String(this.profileDraft.name || "").trim() || slug,
        notice: String(this.profileDraft.notice || "").trim(),
        defaultServerListId: String(
          this.profileDraft.defaultServerListId || ""
        ).trim(),
        autoDjUrl: String(this.profileDraft.autoDjUrl || "").trim(),
      };
      if (Array.isArray(this.profileDraft.sceneLayerLabels)) {
        payload.sceneLayerLabels = normalizeSceneLayerLabelsList(
          this.profileDraft.sceneLayerLabels
        );
      }
      this.runManageProfiles(payload);
    },
    deleteWorldProfile(slug) {
      this.runManageProfiles({ action: "delete", slug });
    },
    clearProfileBranding(slug) {
      this.runManageProfiles({ action: "clear-branding", slug });
    },

    // ---- Global Idle Branding Studio (manage-branding) ----
    onGlobalSceneLayerLabelsUpdated(labels) {
      this.defaultSceneLayerLabels = normalizeSceneLayerLabelsList(labels);
    },
    loadGlobalBranding() {
      this.runManageBranding({ action: "get" }, true);
    },
    saveGlobalStudio(payload) {
      if (payload && Array.isArray(payload.sceneLayerLabels)) {
        this.defaultSceneLayerLabels = normalizeSceneLayerLabelsList(
          payload.sceneLayerLabels
        );
      }
      this.runManageBranding({
        action: "save-studio",
        ...payload,
      });
    },
    saveGlobalMeta(payload) {
      if (payload && Array.isArray(payload.sceneLayerLabels)) {
        this.defaultSceneLayerLabels = normalizeSceneLayerLabelsList(
          payload.sceneLayerLabels
        );
      }
      this.runManageBranding({
        action: "save-meta",
        ...payload,
      });
    },
    uploadGlobalLegacyBranding(payload) {
      if (!payload || !payload.imageBase64) return;
      this.runManageBranding({
        action: "upload",
        imageBase64: payload.imageBase64,
      });
    },
    async clearIdleBranding() {
      await this.runManageBranding({ action: "clear" });
    },
    extractColorsForGlobal(payload) {
      this.runExtractColors(payload, "global");
    },
    extractColorsForProfile(payload) {
      this.runExtractColors(payload, "profile");
    },
    async runExtractColors(payload, targetMode = "global") {
      this.loading.extractColors = true;
      if (targetMode === "profile") {
        this.error.manageProfiles = "";
        this.profilesSuccessMsg = "";
      } else {
        this.error.manageBranding = "";
        this.brandingSuccessMsg = "";
      }
      const taskAction = "manage-branding";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        if (targetMode === "profile") {
          this.error.manageProfiles = this.$t("error.generic_error");
        } else {
          this.error.manageBranding = this.$t("error.generic_error");
        }
        this.loading.extractColors = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.extractColors = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          const msg = out.error || this.$t("error.generic_error");
          if (targetMode === "profile") {
            this.error.manageProfiles = msg;
          } else {
            this.error.manageBranding = msg;
          }
          return;
        }
        const studioRef =
          targetMode === "profile"
            ? this.$refs.profileBrandingStudio
            : this.$refs.globalBrandingStudio;
        if (studioRef && typeof studioRef.applyExtractedColors === "function") {
          studioRef.applyExtractedColors(out);
        }
        if (targetMode === "profile") {
          this.profilesSuccessMsg = this.$t("settings.studio_colors_extracted_ok");
        } else {
          this.brandingSuccessMsg = this.$t("settings.studio_colors_extracted_ok");
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            action: "extract-colors",
            ...(payload || {}),
          },
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        const msg = this.getErrorMessage(res[0]);
        if (targetMode === "profile") {
          this.error.manageProfiles = msg;
        } else {
          this.error.manageBranding = msg;
        }
        this.loading.extractColors = false;
      }
    },
    downloadBrandKitJson(bundle, nameHint) {
      try {
        const cleanSlug =
          String(nameHint || "brand-kit")
            .toLowerCase()
            .replace(/[^a-z0-9_-]+/g, "-")
            .replace(/^-+|-+$/g, "")
            .slice(0, 48) || "brand-kit";
        const blob = new Blob([JSON.stringify(bundle, null, 2)], {
          type: "application/json;charset=utf-8",
        });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `${cleanSlug}.vrbrand.json`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      } catch (err) {
        console.error("Failed to download .vrbrand.json", err);
      }
    },
    loadBrandKits() {
      this.runManageBrandKits({ action: "list-kits" }, true);
    },
    saveBrandKit(payload) {
      this.runManageBrandKits({ action: "save-kit", ...(payload || {}) }, false);
    },
    deleteBrandKit(payload) {
      if (!payload || !payload.kitId) return;
      this.runManageBrandKits(
        { action: "delete-kit", kitId: payload.kitId },
        false
      );
    },
    exportBrandKit(payload) {
      if (!payload || !payload.kitId) return;
      this.runManageBrandKits(
        { action: "export-kit", kitId: payload.kitId },
        false,
        payload.kitName || payload.kitId
      );
    },
    importBrandKit(payload) {
      if (!payload || !payload.bundle) return;
      this.runManageBrandKits(
        { action: "import-kit", bundle: payload.bundle },
        false
      );
    },
    async runManageBrandKits(data, silent = false, exportNameHint = "") {
      this.loading.manageBrandKits = true;
      if (!silent) {
        this.error.manageBranding = "";
        this.brandingSuccessMsg = "";
      }
      const taskAction = "manage-branding";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        if (!silent) {
          this.error.manageBranding = this.$t("error.generic_error");
        }
        this.loading.manageBrandKits = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageBrandKits = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          if (!silent || !out.offline) {
            this.error.manageBranding =
              out.error || this.$t("error.generic_error");
          }
          return;
        }
        if (data.action === "list-kits") {
          this.brandKits = Array.isArray(out.kits) ? out.kits : [];
          return;
        }
        if (data.action === "save-kit") {
          if (this.$refs.globalBrandingStudio) {
            this.$refs.globalBrandingStudio.resetKitDraft();
          }
          this.brandingSuccessMsg = this.$t("settings.studio_kit_saved_ok");
          this.loadBrandKits();
          return;
        }
        if (data.action === "delete-kit") {
          this.brandingSuccessMsg = this.$t("settings.studio_kit_deleted_ok");
          this.loadBrandKits();
          return;
        }
        if (data.action === "export-kit") {
          const bundle =
            out.bundle && typeof out.bundle === "object" ? out.bundle : out;
          this.downloadBrandKitJson(
            bundle,
            exportNameHint || (bundle && bundle.name) || data.kitId
          );
          this.brandingSuccessMsg = this.$t("settings.studio_kit_exported_ok");
          return;
        }
        if (data.action === "import-kit") {
          if (this.$refs.globalBrandingStudio) {
            this.$refs.globalBrandingStudio.resetKitDraft();
          }
          this.brandingSuccessMsg = this.$t("settings.studio_kit_imported_ok");
          this.loadBrandKits();
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            description: this.$t("common.processing"),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        if (!silent) {
          this.error.manageBranding = this.getErrorMessage(res[0]);
        }
        this.loading.manageBrandKits = false;
      }
    },
    async runManageBranding(data, silent = false) {
      this.loading.manageBranding = true;
      this.error.manageBranding = "";
      if (!silent) this.brandingSuccessMsg = "";
      const taskAction = "manage-branding";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.manageBrandingAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        (_ctx, taskResult) =>
          this.manageBrandingCompleted(data.action, taskResult, silent)
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            description: this.$t("common.processing"),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        if (!silent) {
          this.error.manageBranding = this.getErrorMessage(err);
        }
        this.loading.manageBranding = false;
      }
    },
    manageBrandingAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.manageBranding = this.$t("error.generic_error");
      this.loading.manageBranding = false;
    },
    manageBrandingCompleted(action, taskResult, silent = false) {
      this.loading.manageBranding = false;
      const out = (taskResult && taskResult.output) || {};
      if (out.ok === false) {
        if (!silent || !out.offline) {
          this.error.manageBranding =
            out.error || this.$t("error.generic_error");
        }
        return;
      }
      if (action === "upload") {
        const clearedSlots = {};
        const clearedVersions = {};
        for (const key of ALL_BRANDING_SLOT_KEYS) {
          clearedSlots[key] = false;
          clearedVersions[key] = "";
        }
        this.globalBranding = {
          ...this.globalBranding,
          hasIdleBranding: Boolean(out.hasIdleBranding),
          idleBrandingVersion: String(out.idleBrandingVersion || ""),
          brandingLayout:
            String(out.brandingLayout || "single").toLowerCase() === "atlas2048"
              ? "atlas2048"
              : "single",
          brandingMediaType: String(out.brandingMediaType || "image/jpeg"),
          slots: clearedSlots,
          slotVersions: clearedVersions,
        };
        this.hasIdleBranding = Boolean(this.globalBranding.hasIdleBranding);
        if (this.$refs.globalBrandingStudio) {
          this.$refs.globalBrandingStudio.resetPendingUploads();
        }
        this.brandingSuccessMsg = this.$t("settings.branding_uploaded_ok");
        this.getConfiguration();
        return;
      }
      this.globalBranding = normalizeBrandingState(out, "global");
      this.hasIdleBranding = Boolean(this.globalBranding.hasIdleBranding);
      if (action === "get") {
        return;
      }
      if (action === "save-studio") {
        if (this.$refs.globalBrandingStudio) {
          this.$refs.globalBrandingStudio.resetPendingUploads();
        }
        this.brandingSuccessMsg = this.$t("settings.studio_atlas_saved_ok");
      } else if (action === "save-meta") {
        this.brandingSuccessMsg = this.$t("settings.studio_meta_saved_ok");
      } else if (action === "clear") {
        if (this.$refs.globalBrandingStudio) {
          this.$refs.globalBrandingStudio.resetPendingUploads();
        }
        this.brandingSuccessMsg = this.$t("settings.branding_cleared_ok");
      }
      this.getConfiguration();
    },

    // ---- Remote Moderation & Kill-Switch (manage-moderation) ----
    profileHasModerationShutdown(prof) {
      if (!prof || !prof.moderation || typeof prof.moderation !== "object") {
        return false;
      }
      const pol = prof.moderation.policy;
      if (pol && typeof pol === "object" && pol.worldShutdown !== undefined) {
        return Boolean(pol.worldShutdown);
      }
      return Boolean(prof.moderation.worldShutdown);
    },
    loadGlobalModeration() {
      this.runManageModeration({ action: "get", slug: "" }, true);
    },
    saveGlobalModeration(payload) {
      this.runManageModeration({ action: "save", slug: "", ...payload });
    },
    clearGlobalModeration() {
      this.runManageModeration({ action: "clear", slug: "" });
    },
    shutdownGlobalModeration(payload) {
      const msg =
        (payload && payload.policy && payload.policy.shutdownMessage) || "";
      this.runManageModeration({
        action: "shutdown-profile",
        slug: "",
        shutdownMessage: msg,
        reason: msg,
      });
    },
    reopenGlobalModeration() {
      this.runManageModeration({ action: "reopen-profile", slug: "" });
    },
    toggleProfileModeration(slug) {
      this.error.manageModeration = "";
      this.profileModSuccessMsg = "";
      if (this.selectedModerationProfileSlug === slug) {
        this.selectedModerationProfileSlug = "";
        return;
      }
      this.selectedModerationProfileSlug = slug;
      this.runManageModeration({ action: "get", slug }, true);
    },
    saveProfileModeration(payload) {
      if (!this.selectedModerationProfileSlug) return;
      this.runManageModeration({
        action: "save",
        slug: this.selectedModerationProfileSlug,
        ...payload,
      });
    },
    clearProfileModeration() {
      if (!this.selectedModerationProfileSlug) return;
      this.runManageModeration({
        action: "clear",
        slug: this.selectedModerationProfileSlug,
      });
    },
    shutdownProfileModeration(payload) {
      if (!this.selectedModerationProfileSlug) return;
      const msg =
        (payload && payload.policy && payload.policy.shutdownMessage) || "";
      this.runManageModeration({
        action: "shutdown-profile",
        slug: this.selectedModerationProfileSlug,
        shutdownMessage: msg,
        reason: msg,
      });
    },
    reopenProfileModeration() {
      if (!this.selectedModerationProfileSlug) return;
      this.runManageModeration({
        action: "reopen-profile",
        slug: this.selectedModerationProfileSlug,
      });
    },
    async runManageModeration(data, silent = false) {
      const slug = String((data && data.slug) || "").trim().toLowerCase();
      const isProfile = Boolean(slug);
      this.loading.manageModeration = true;
      this.error.manageModeration = "";
      if (!silent) {
        if (isProfile) {
          this.profileModSuccessMsg = "";
        } else {
          this.globalModSuccessMsg = "";
        }
      }
      const taskAction = "manage-moderation";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.manageModeration = this.$t("error.generic_error");
        this.loading.manageModeration = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading.manageModeration = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          if (!silent || !out.offline) {
            this.error.manageModeration =
              out.error || this.$t("error.generic_error");
          }
          return;
        }
        const normalized = normalizeModerationState(
          out,
          isProfile ? "profile" : "global"
        );
        if (isProfile) {
          this.$set(this.profileModerationCache, slug, normalized);
        } else {
          this.globalModeration = normalized;
        }
        if (data.action === "get") {
          return;
        }
        let okKey = "settings.mod_saved_ok";
        if (data.action === "clear") {
          okKey = "settings.mod_cleared_ok";
        } else if (data.action === "shutdown-profile") {
          okKey = "settings.mod_shutdown_ok";
        } else if (data.action === "reopen-profile") {
          okKey = "settings.mod_reopened_ok";
        }
        if (isProfile) {
          this.profileModSuccessMsg = this.$t(okKey);
          this.loadWorldProfiles();
        } else {
          this.globalModSuccessMsg = this.$t(okKey);
        }
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action." + taskAction),
            description: this.$t("common.processing"),
            isNotificationHidden: silent,
            eventId,
          },
        })
      );
      if (res[0]) {
        console.error(`error creating task ${taskAction}`, res[0]);
        if (!silent) {
          this.error.manageModeration = this.getErrorMessage(res[0]);
        }
        this.loading.manageModeration = false;
      }
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.mg-bottom {
  margin-bottom: $spacing-05;
}

.mg-bottom-sm {
  margin-bottom: $spacing-02;
}

.mg-top {
  margin-top: $spacing-05;
}

.mg-top-sm {
  margin-top: $spacing-03;
}

.section-heading {
  margin-top: $spacing-06;
  margin-bottom: $spacing-04;
  padding-top: $spacing-04;
  border-top: 1px solid #393939;
}

.hint-text {
  color: #c6c6c6;
  font-size: 0.85rem;
  line-height: 1.4;
}

.playlists-toolbar {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: $spacing-03;
  margin-top: $spacing-05;
}

.card-header-row,
.branding-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-04;
  flex-wrap: wrap;
  margin-bottom: $spacing-04;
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

.status-pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 0.75rem;
  font-weight: 700;
}

.pill-live {
  background: #da1e28;
  color: #ffffff;
}

.pill-offline {
  background: #525252;
  color: #e0e0e0;
}

.pill-ok {
  background: #198038;
  color: #ffffff;
}

.pill-warn {
  background: #f1c21b;
  color: #161616;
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

.item-list {
  display: flex;
  flex-direction: column;
  gap: $spacing-03;
}

.item-row-card {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-04;
  padding: $spacing-04;
  border: 1px solid #525252;
  flex-wrap: wrap;
}

.item-row-main {
  flex: 1;
  min-width: 240px;
}

.item-row-title {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.item-row-meta {
  color: #c6c6c6;
  font-size: 0.82rem;
  margin-top: $spacing-02;
  word-break: break-all;
}

.item-row-actions {
  display: flex;
  gap: $spacing-02;
  align-items: center;
  flex-wrap: wrap;
}

.subform-box {
  padding-top: $spacing-04;
  border-top: 1px solid #393939;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: $spacing-04;
}

.form-grid-3 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: $spacing-04;
}

.checkbox-align {
  display: flex;
  align-items: center;
  padding-top: $spacing-05;
}

.inline-actions,
.branding-actions {
  display: flex;
  gap: $spacing-03;
  flex-wrap: wrap;
  align-items: center;
}

.secret-reveal-box {
  padding: $spacing-04;
  border: 1px solid #4589ff;
  background: rgba(15, 98, 254, 0.12);
}

.secret-reveal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-03;
  margin-bottom: $spacing-02;
}

.copy-code-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.mono-code {
  flex: 1;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.8rem;
  color: #a6c8ff;
  background: #161616;
  padding: 6px 8px;
  word-break: break-all;
}

.mono-code-inline {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.78rem;
  color: #a6c8ff;
  word-break: break-all;
}

.diag-result-box {
  padding: $spacing-04;
  border: 1px solid #525252;
  background: #161616;
}

.diag-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: $spacing-03;
  font-size: 0.85rem;
  color: #f4f4f4;
}

.diag-error-text {
  margin-top: $spacing-03;
  color: #ff8389;
  font-size: 0.85rem;
  word-break: break-word;
}

.profile-color-dots {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.profile-color-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.4);
  display: inline-block;
}
</style>
