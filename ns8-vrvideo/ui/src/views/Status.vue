<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("status.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="updateMessage">
      <cv-column>
        <NsInlineNotification
          kind="success"
          :title="$t('status.ytdlp_updated')"
          :description="updateMessage"
          :showCloseButton="true"
          @close="updateMessage = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="config.app_url || $t('status.not_configured')"
          :description="$t('status.service_url')"
          :icon="Globe20"
          :loading="loading"
        >
          <template slot="content">
            <div class="card-actions">
              <NsButton
                kind="secondary"
                :icon="Renew20"
                :loading="updatingYtdlp"
                :disabled="updatingYtdlp"
                @click="triggerYtdlpUpdate"
              >
                {{ $t("status.update_ytdlp_now") }}
              </NsButton>
            </div>
          </template>
        </NsInfoCard>
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="String((config.playlists || []).length)"
          :description="$t('status.playlists_configured')"
          :icon="Application32"
          :loading="loading"
        />
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="status.node ? String(status.node) : '-'"
          :description="$t('status.node')"
          :icon="Chip32"
          :loading="loading"
        />
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import Globe20 from "@carbon/icons-vue/es/globe/20";
import Renew20 from "@carbon/icons-vue/es/renew/20";
import Application32 from "@carbon/icons-vue/es/application/32";
import Chip32 from "@carbon/icons-vue/es/chip/32";

export default {
  name: "Status",
  mixins: [TaskService, UtilService],
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  data() {
    return {
      Globe20,
      Renew20,
      Application32,
      Chip32,
      loading: true,
      updatingYtdlp: false,
      updateMessage: "",
      status: {},
      config: {},
    };
  },
  created() {
    this.loadStatus();
    this.loadConfig();
  },
  methods: {
    async loadStatus() {
      this.loading = true;
      try {
        const taskAction = "get-status";
        const eventId = this.getUuid();
        this.$root.$once(`${taskAction}-aborted-${eventId}`, (err) => {
          this.loading = false;
          this.createErrorNotificationForApp(err, this.$t("error.cannot_retrieve_module_info"));
        });
        this.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
          this.status = res.output || {};
          this.loading = false;
        });
        await this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: { title: this.$t("action.get-status"), isNotificationHidden: true, eventId },
        });
      } catch (err) {
        this.loading = false;
        this.createErrorNotificationForApp(err, this.$t("error.cannot_retrieve_module_info"));
      }
    },
    async loadConfig() {
      try {
        const taskAction = "get-configuration";
        const eventId = this.getUuid();
        this.$root.$once(`${taskAction}-aborted-${eventId}`, (err) => {
          this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
        });
        this.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
          this.config = res.output || {};
        });
        await this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: { title: this.$t("action.get-configuration"), isNotificationHidden: true, eventId },
        });
      } catch (err) {
        this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
      }
    },
    async triggerYtdlpUpdate() {
      this.updatingYtdlp = true;
      this.updateMessage = "";
      try {
        const taskAction = "update-ytdlp";
        const eventId = this.getUuid();
        this.$root.$once(`${taskAction}-aborted-${eventId}`, (err) => {
          this.updatingYtdlp = false;
          this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
        });
        this.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
          this.updatingYtdlp = false;
          const out = res.output || {};
          this.updateMessage = out.currentVersion
            ? `yt-dlp: ${out.previousVersion} -> ${out.currentVersion}`
            : this.$t("status.ytdlp_updated");
        });
        await this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: { title: this.$t("action.update-ytdlp"), eventId },
        });
      } catch (err) {
        this.updatingYtdlp = false;
        this.createErrorNotificationForApp(err, this.$t("error.generic_error"));
      }
    },
  },
};
</script>
