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
                (!enableMobileTranscode && !enableVocalReduction)
              "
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

    <!-- Idle Screen Event Branding Card -->
    <cv-row class="mg-top">
      <cv-column>
        <cv-tile light>
          <div class="branding-header">
            <div>
              <h4>{{ $t("settings.branding_title") }}</h4>
              <p class="hint-text mg-bottom-sm">
                {{ $t("settings.branding_desc") }}
              </p>
            </div>
            <span class="branding-badge" :class="{ active: hasIdleBranding }">
              {{
                hasIdleBranding
                  ? $t("settings.branding_status_active")
                  : $t("settings.branding_status_default")
              }}
            </span>
          </div>

          <NsInlineNotification
            v-if="error.manageBranding"
            kind="error"
            :title="$t('action.manage-branding')"
            :description="error.manageBranding"
            :showCloseButton="true"
            @close="error.manageBranding = ''"
            class="mg-bottom"
          />
          <NsInlineNotification
            v-if="brandingSuccessMsg"
            kind="success"
            :title="brandingSuccessMsg"
            :showCloseButton="true"
            @close="brandingSuccessMsg = ''"
            class="mg-bottom"
          />

          <div class="branding-upload-row mg-bottom">
            <label for="brandingFileInput" class="branding-file-label">
              {{ $t("settings.branding_file_label") }}
            </label>
            <input
              id="brandingFileInput"
              ref="brandingFileInput"
              type="file"
              accept="image/png,image/jpeg"
              class="branding-file-input"
              :disabled="loading.manageBranding"
              @change="onBrandingFileSelected"
            />
          </div>

          <div v-if="brandingPreviewUrl" class="branding-preview-wrap mg-bottom">
            <img
              :src="brandingPreviewUrl"
              alt=""
              class="branding-preview"
            />
          </div>

          <div class="branding-actions">
            <NsButton
              kind="primary"
              type="button"
              :icon="Upload20"
              :loading="loading.manageBranding"
              :disabled="!brandingBase64 || loading.manageBranding"
              @click="uploadIdleBranding"
            >
              {{ $t("settings.branding_upload_btn") }}
            </NsButton>
            <NsButton
              kind="danger--tertiary"
              type="button"
              :icon="Reset20"
              :disabled="!hasIdleBranding || loading.manageBranding"
              @click="clearIdleBranding"
            >
              {{ $t("settings.branding_reset_btn") }}
            </NsButton>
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

export default {
  name: "Settings",
  mixins: [TaskService, QueryParamService, UtilService, PageTitleService],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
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
      savedSuccess: false,
      host: "",
      letsEncrypt: false,
      http2https: true,
      autoUpdateYtdlp: true,
      ytdlpUpdateIntervalHours: 12,
      relayEnabled: true,
      proxyMode: false,
      maxVideoHeightPc: 1080,
      maxVideoHeightMobile: 720,
      enableSubtitles: true,
      enableSponsorBlock: false,
      enableMobileTranscode: false,
      maxConcurrentTranscodes: 2,
      preferredAudioLang: "auto",
      enablePublicSearch: true,
      enableWebRemoteRooms: true,
      abandonedRoomClearMinutes: 15,
      enableSpotifyBridge: true,
      enableKaraokeLyrics: true,
      twitchPreferMasterHls: false,
      enableRadioDirectory: true,
      enableVocalReduction: false,
      hasIdleBranding: false,
      brandingBase64: "",
      brandingPreviewUrl: "",
      brandingSuccessMsg: "",
      notice: "",
      playlistsJson: "[]",
      loading: {
        getConfiguration: false,
        configureModule: false,
        manageBranding: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        manageBranding: "",
        host: "",
        notice: "",
        playlists: "",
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
  },
  methods: {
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
      this.relayEnabled =
        cfg.relayEnabled !== undefined ? Boolean(cfg.relayEnabled) : true;
      this.proxyMode = Boolean(cfg.proxyMode);
      this.maxVideoHeightPc = Number(cfg.maxVideoHeightPc || 1080);
      this.maxVideoHeightMobile = Number(cfg.maxVideoHeightMobile || 720);
      this.enableSubtitles =
        cfg.enableSubtitles !== undefined ? Boolean(cfg.enableSubtitles) : true;
      this.enableSponsorBlock = Boolean(cfg.enableSponsorBlock);
      this.enableMobileTranscode = Boolean(cfg.enableMobileTranscode);
      this.maxConcurrentTranscodes = Math.max(
        1,
        Math.min(4, Number(cfg.maxConcurrentTranscodes) || 2)
      );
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
      this.enableVocalReduction = Boolean(cfg.enableVocalReduction);
      this.hasIdleBranding = Boolean(cfg.hasIdleBranding);
      this.notice = cfg.notice || "";
      this.playlistsJson = JSON.stringify(cfg.playlists || [], null, 2);
      this.loading.getConfiguration = false;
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
      this.error.playlists = "";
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

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            lets_encrypt: this.letsEncrypt,
            http2https: this.http2https,
            autoUpdateYtdlp: this.autoUpdateYtdlp,
            ytdlpUpdateIntervalHours: Math.max(
              1,
              Math.min(168, Number(this.ytdlpUpdateIntervalHours) || 12)
            ),
            relayEnabled: this.relayEnabled,
            proxyMode: this.proxyMode,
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
            maxConcurrentTranscodes: Math.max(
              1,
              Math.min(4, Math.round(Number(this.maxConcurrentTranscodes) || 2))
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
            enableSpotifyBridge: Boolean(this.enableSpotifyBridge),
            enableKaraokeLyrics: Boolean(this.enableKaraokeLyrics),
            twitchPreferMasterHls: Boolean(this.twitchPreferMasterHls),
            enableRadioDirectory: Boolean(this.enableRadioDirectory),
            enableVocalReduction: Boolean(this.enableVocalReduction),
            notice: this.notice,
            playlists: parsedPlaylists,
          },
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
        }
      }
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.savedSuccess = true;
      this.getConfiguration();
    },
    onBrandingFileSelected(event) {
      this.error.manageBranding = "";
      this.brandingSuccessMsg = "";
      this.brandingBase64 = "";
      this.brandingPreviewUrl = "";
      const files = event && event.target && event.target.files;
      const file = files && files[0];
      if (!file) return;

      const mime = String(file.type || "").toLowerCase();
      const name = String(file.name || "").toLowerCase();
      const validType =
        mime === "image/png" ||
        mime === "image/jpeg" ||
        name.endsWith(".png") ||
        name.endsWith(".jpg") ||
        name.endsWith(".jpeg");
      if (!validType) {
        this.error.manageBranding = this.$t("settings.branding_err_type");
        return;
      }
      if (file.size > 2 * 1024 * 1024) {
        this.error.manageBranding = this.$t("settings.branding_err_size");
        return;
      }

      const reader = new FileReader();
      reader.onload = () => {
        const result = String(reader.result || "");
        const idx = result.indexOf(",");
        const b64 = idx >= 0 ? result.slice(idx + 1).trim() : result.trim();
        if (!b64) {
          this.error.manageBranding = this.$t("settings.branding_err_read");
          return;
        }
        this.brandingBase64 = b64;
        this.brandingPreviewUrl = result;
      };
      reader.onerror = () => {
        this.error.manageBranding = this.$t("settings.branding_err_read");
      };
      reader.readAsDataURL(file);
    },
    async uploadIdleBranding() {
      if (!this.brandingBase64) return;
      await this.runManageBranding({
        action: "upload",
        imageBase64: this.brandingBase64,
      });
    },
    async clearIdleBranding() {
      await this.runManageBranding({ action: "clear" });
    },
    async runManageBranding(data) {
      this.loading.manageBranding = true;
      this.error.manageBranding = "";
      this.brandingSuccessMsg = "";
      const taskAction = "manage-branding";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.manageBrandingAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        (_ctx, taskResult) =>
          this.manageBrandingCompleted(data.action, taskResult)
      );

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
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.manageBranding = this.getErrorMessage(err);
        this.loading.manageBranding = false;
      }
    },
    manageBrandingAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.manageBranding = this.$t("error.generic_error");
      this.loading.manageBranding = false;
    },
    manageBrandingCompleted(action, taskResult) {
      this.loading.manageBranding = false;
      const out = (taskResult && taskResult.output) || {};
      if (out.ok === false) {
        this.error.manageBranding = out.error || this.$t("error.generic_error");
        return;
      }
      this.hasIdleBranding = Boolean(out.hasIdleBranding);
      if (action === "upload") {
        this.brandingBase64 = "";
        this.brandingPreviewUrl = "";
        if (this.$refs.brandingFileInput) {
          this.$refs.brandingFileInput.value = "";
        }
        this.brandingSuccessMsg = this.$t("settings.branding_uploaded_ok");
      } else {
        this.brandingSuccessMsg = this.$t("settings.branding_cleared_ok");
      }
      this.getConfiguration();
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

.mg-top {
  margin-top: $spacing-05;
}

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

.branding-actions {
  display: flex;
  gap: $spacing-03;
  flex-wrap: wrap;
}
</style>
