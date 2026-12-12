<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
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
              :disabled="loading || saving"
            />
            <NsToggle
              value="lets_encrypt"
              :label="$t('settings.lets_encrypt')"
              v-model="letsEncrypt"
              :disabled="loading || saving"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="http2https"
              :label="$t('settings.http2https')"
              v-model="http2https"
              :disabled="loading || saving"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="autoUpdateYtdlp"
              :label="$t('settings.auto_update_ytdlp')"
              v-model="autoUpdateYtdlp"
              :disabled="loading || saving"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsTextInput
              type="number"
              :label="$t('settings.ytdlp_interval_hours')"
              v-model.number="ytdlpUpdateIntervalHours"
              :disabled="loading || saving || !autoUpdateYtdlp"
            />
            <NsTextInput
              type="number"
              :label="$t('settings.max_height_pc')"
              v-model.number="maxVideoHeightPc"
              :disabled="loading || saving"
            />
            <NsTextInput
              type="number"
              :label="$t('settings.max_height_mobile')"
              v-model.number="maxVideoHeightMobile"
              :disabled="loading || saving"
            />
            <NsToggle
              value="relayEnabled"
              :label="$t('settings.relay_enabled')"
              v-model="relayEnabled"
              :disabled="loading || saving"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsToggle
              value="proxyMode"
              :label="$t('settings.proxy_mode')"
              v-model="proxyMode"
              :disabled="loading || saving"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>
            <NsTextInput
              :label="$t('settings.notice')"
              v-model.trim="notice"
              maxlength="240"
              :invalid-message="error.notice"
              :disabled="loading || saving"
            />
            <cv-text-area
              :label="$t('settings.playlists_json')"
              v-model="playlistsJson"
              :invalid-message="error.playlists"
              :rows="10"
              :disabled="loading || saving"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="saving"
              :disabled="loading || saving"
            >
              {{ $t("common.save") }}
            </NsButton>
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import Save20 from "@carbon/icons-vue/es/save/20";

export default {
  name: "Settings",
  mixins: [TaskService, UtilService],
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  data() {
    return {
      Save20,
      loading: true,
      saving: false,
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
      notice: "",
      playlistsJson: "[]",
      error: {
        host: "",
        notice: "",
        playlists: "",
      },
    };
  },
  created() {
    this.getConfiguration();
  },
  methods: {
    async getConfiguration() {
      this.loading = true;
      try {
        const taskAction = "get-configuration";
        const eventId = this.getUuid();
        this.$root.$once(`${taskAction}-aborted-${eventId}`, (err) => {
          this.loading = false;
          this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
        });
        this.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
          const cfg = res.output || {};
          this.host = cfg.host || "";
          this.letsEncrypt = Boolean(cfg.lets_encrypt);
          this.http2https = cfg.http2https !== undefined ? Boolean(cfg.http2https) : true;
          this.autoUpdateYtdlp = cfg.autoUpdateYtdlp !== undefined ? Boolean(cfg.autoUpdateYtdlp) : true;
          this.ytdlpUpdateIntervalHours = Number(cfg.ytdlpUpdateIntervalHours || 12);
          this.relayEnabled = cfg.relayEnabled !== undefined ? Boolean(cfg.relayEnabled) : true;
          this.proxyMode = Boolean(cfg.proxyMode);
          this.maxVideoHeightPc = Number(cfg.maxVideoHeightPc || 1080);
          this.maxVideoHeightMobile = Number(cfg.maxVideoHeightMobile || 720);
          this.notice = cfg.notice || "";
          this.playlistsJson = JSON.stringify(cfg.playlists || [], null, 2);
          this.loading = false;
        });
        await this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: { title: this.$t("action.get-configuration"), isNotificationHidden: true, eventId },
        });
      } catch (err) {
        this.loading = false;
        this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
      }
    },
    async saveSettings() {
      this.error.host = "";
      this.error.notice = "";
      this.error.playlists = "";
      this.savedSuccess = false;

      if (!this.host) {
        this.error.host = this.$t("error.host_required");
        return;
      }
      if (this.notice.length > 240) {
        this.error.notice = this.$t("error.notice_too_long");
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

      this.saving = true;
      try {
        const taskAction = "configure-module";
        const eventId = this.getUuid();
        this.$root.$once(`${taskAction}-aborted-${eventId}`, (err) => {
          this.saving = false;
          this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
        });
        this.$root.$once(`${taskAction}-validation-failed-${eventId}`, (validationErrors) => {
          this.saving = false;
          for (const err of validationErrors || []) {
            if (err.field === "host") {
              this.error.host = this.$t(`error.${err.error}`);
            } else if (err.field === "notice") {
              this.error.notice = this.$t(`error.${err.error}`);
            } else if (err.field === "playlists") {
              this.error.playlists = this.$t(`error.${err.error}`);
            }
          }
        });
        this.$root.$once(`${taskAction}-completed-${eventId}`, () => {
          this.saving = false;
          this.savedSuccess = true;
        });
        await this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            lets_encrypt: this.letsEncrypt,
            http2https: this.http2https,
            autoUpdateYtdlp: this.autoUpdateYtdlp,
            ytdlpUpdateIntervalHours: Math.max(1, Math.min(168, Number(this.ytdlpUpdateIntervalHours) || 12)),
            relayEnabled: this.relayEnabled,
            proxyMode: this.proxyMode,
            maxVideoHeightPc: Math.max(240, Math.min(2160, Number(this.maxVideoHeightPc) || 1080)),
            maxVideoHeightMobile: Math.max(240, Math.min(1080, Number(this.maxVideoHeightMobile) || 720)),
            notice: this.notice,
            playlists: parsedPlaylists,
          },
          extra: { title: this.$t("action.configure-module"), eventId },
        });
      } catch (err) {
        this.saving = false;
        this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
      }
    },
  },
};
</script>
