<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("community.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="!host && !loading.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('server_lists.configure_host_first_title')"
          :description="$t('server_lists.configure_host_first_desc')"
          :showCloseButton="false"
        />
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
    <cv-row v-if="error.action">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('error.error')"
          :description="error.action"
          :showCloseButton="true"
          @close="error.action = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="successMsg">
      <cv-column>
        <NsInlineNotification
          kind="success"
          :title="successMsg"
          :showCloseButton="true"
          @close="successMsg = ''"
        />
      </cv-column>
    </cv-row>

    <!-- Settings Card -->
    <cv-row>
      <cv-column>
        <cv-tile light class="mg-bottom">
          <div class="section-header">
            <div>
              <h4>{{ $t("community.settings_title") }}</h4>
              <p class="hint-text">{{ $t("community.settings_desc") }}</p>
            </div>
            <NsButton
              v-if="appUrl"
              kind="ghost"
              :icon="Launch20"
              @click="openPublicPortal"
            >
              {{ $t("community.open_portal") }}
            </NsButton>
          </div>

          <cv-form @submit.prevent="saveCommunitySettings">
            <NsToggle
              value="communityEnabled"
              :label="$t('community.enabled_label')"
              v-model="communityEnabled"
              :disabled="!host || loading.getConfiguration || loading.save"
              class="mg-bottom"
            >
              <template slot="text-left">{{ $t("common.disabled") }}</template>
              <template slot="text-right">{{ $t("common.enabled") }}</template>
            </NsToggle>

            <NsTextInput
              :label="$t('community.playlist_title')"
              v-model.trim="communityPlaylistTitle"
              maxlength="120"
              :disabled="!host || loading.getConfiguration || loading.save"
            />
            <NsTextInput
              type="number"
              min="0"
              max="50000"
              :label="$t('community.max_entries')"
              :helper-text="$t('community.max_entries_hint')"
              v-model.number="communityMaxEntries"
              :disabled="!host || loading.getConfiguration || loading.save"
            />
            <NsTextInput
              type="number"
              min="1"
              max="60"
              :label="$t('community.burst_limit')"
              v-model.number="communityBurstLimitPerMinute"
              :disabled="!host || loading.getConfiguration || loading.save"
            />
            <NsTextInput
              type="number"
              min="1"
              max="120"
              :label="$t('community.rate_limit')"
              v-model.number="communityRateLimitPerHour"
              :disabled="!host || loading.getConfiguration || loading.save"
            />
            <NsTextInput
              type="number"
              min="10"
              max="2000"
              :label="$t('community.global_rate_limit')"
              :helper-text="$t('community.global_rate_limit_hint')"
              v-model.number="communityGlobalRateLimitPerHour"
              :disabled="!host || loading.getConfiguration || loading.save"
            />

            <div class="passcode-status mg-bottom">
              <span class="badge" :class="{ active: hasCommunityPasscode }">
                {{
                  hasCommunityPasscode
                    ? $t("community.passcode_active")
                    : $t("community.passcode_open")
                }}
              </span>
            </div>

            <NsTextInput
              type="password"
              :label="$t('community.new_passcode')"
              :placeholder="$t('community.new_passcode_placeholder')"
              v-model="newPasscode"
              maxlength="128"
              :disabled="!host || loading.getConfiguration || loading.save || clearPasscode"
            />

            <cv-checkbox
              v-if="hasCommunityPasscode"
              value="clearPasscode"
              :label="$t('community.clear_passcode')"
              v-model="clearPasscode"
              :disabled="!host || loading.getConfiguration || loading.save"
              class="mg-bottom"
            />

            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.save"
              :disabled="!host || loading.getConfiguration || loading.save"
            >
              {{ $t("common.save") }}
            </NsButton>
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Moderation Card -->
    <cv-row>
      <cv-column>
        <cv-tile light>
          <div class="section-header">
            <div>
              <h4>
                {{ $t("community.moderation_title") }} ({{ totalEntriesCount }} /
                {{ communityMaxEntries === 0 ? "∞" : communityMaxEntries }})
              </h4>
              <p class="hint-text">{{ $t("community.moderation_desc") }}</p>
              <p v-if="totalEntriesCount > entries.length" class="hint-text">
                {{
                  $t("community.showing_latest", {
                    shown: entries.length,
                    total: totalEntriesCount,
                  })
                }}
              </p>
            </div>
            <div class="header-actions">
              <NsButton
                kind="ghost"
                :icon="Renew20"
                :disabled="
                  loading.getConfiguration ||
                  loading.moderate ||
                  loading.checkLinks ||
                  loading.pruneDead
                "
                @click="getConfiguration"
              >
                {{ $t("community.refresh") }}
              </NsButton>
              <NsButton
                kind="secondary"
                :icon="CheckmarkOutline20"
                :loading="loading.checkLinks"
                :disabled="
                  !entries.length ||
                  loading.moderate ||
                  loading.checkLinks ||
                  loading.pruneDead
                "
                @click="checkLinks"
              >
                {{ $t("community.check_links") }}
              </NsButton>
              <NsButton
                kind="danger--ghost"
                :icon="TrashCan20"
                :loading="loading.pruneDead"
                :disabled="
                  !entries.length ||
                  loading.moderate ||
                  loading.checkLinks ||
                  loading.pruneDead
                "
                @click="pruneDeadLinks"
              >
                {{ $t("community.prune_dead") }}
              </NsButton>
              <NsButton
                kind="danger--tertiary"
                :icon="TrashCan20"
                :loading="loading.moderate"
                :disabled="
                  !entries.length ||
                  loading.moderate ||
                  loading.checkLinks ||
                  loading.pruneDead
                "
                @click="clearAllEntries"
              >
                {{ $t("community.clear_all") }}
              </NsButton>
            </div>
          </div>

          <NsEmptyState
            v-if="!loading.getConfiguration && !entries.length"
            :title="$t('community.empty_title')"
          />

          <div v-else>
            <NsTextInput
              :label="$t('community.search_entries')"
              :placeholder="$t('community.search_entries_placeholder')"
              v-model.trim="entryFilter"
              class="mg-bottom"
            />
            <div class="entry-list">
              <div
                v-for="entry in visibleEntries"
                :key="entry.id"
                class="entry-row"
              >
                <div class="entry-main">
                  <div class="entry-title">
                    <span class="type-badge">{{
                      (entry.mediaType || "video").toUpperCase()
                    }}</span>
                    <span
                      v-if="entry.linkStatus === 'ok'"
                      class="status-badge ok"
                      :title="entry.lastCheckedAt || ''"
                    >
                      {{ $t("community.link_status_ok") }}
                    </span>
                    <span
                      v-else-if="entry.linkStatus === 'dead'"
                      class="status-badge dead"
                      :title="entry.lastCheckedAt || ''"
                    >
                      {{ $t("community.link_status_dead") }}
                    </span>
                    <span
                      v-if="Number(entry.playCount || 0) > 0"
                      class="play-badge"
                      :title="
                        $t('community.plays_count', { count: entry.playCount })
                      "
                    >
                      &#9654; {{ entry.playCount }}
                    </span>
                    <strong>{{ entry.title }}</strong>
                  </div>
                  <div class="entry-meta">
                    <span>{{ entry.url }}</span>
                    <span v-if="entry.submittedBy"> · {{ entry.submittedBy }}</span>
                    <span v-if="entry.submittedAt"> · {{ entry.submittedAt }}</span>
                  </div>
                </div>
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  :icon="TrashCan20"
                  :disabled="loading.moderate"
                  @click="deleteEntry(entry.id)"
                >
                  {{ $t("server_lists.delete") }}
                </NsButton>
              </div>
            </div>
            <div v-if="filteredEntries.length > visibleEntries.length" class="load-more-row">
              <NsButton
                kind="ghost"
                size="small"
                @click="visibleEntriesLimit += 50"
              >
                {{
                  $t("community.show_more", {
                    remaining: filteredEntries.length - visibleEntries.length,
                  })
                }}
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
import TrashCan20 from "@carbon/icons-vue/es/trash-can/20";
import Launch20 from "@carbon/icons-vue/es/launch/20";
import Renew20 from "@carbon/icons-vue/es/renew/20";
import CheckmarkOutline20 from "@carbon/icons-vue/es/checkmark--outline/20";

export default {
  name: "Community",
  mixins: [TaskService, QueryParamService, UtilService, PageTitleService],
  pageTitle() {
    return this.$t("community.title") + " - " + this.appName;
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    filteredEntries() {
      const q = String(this.entryFilter || "").trim().toLowerCase();
      if (!q) return this.entries;
      return this.entries.filter((entry) => {
        const hay = `${entry.title || ""} ${entry.artist || ""} ${entry.url || ""} ${entry.submittedBy || ""}`.toLowerCase();
        return hay.includes(q);
      });
    },
    visibleEntries() {
      return this.filteredEntries.slice(0, this.visibleEntriesLimit);
    },
  },
  watch: {
    entryFilter() {
      this.visibleEntriesLimit = 50;
    },
  },
  data() {
    return {
      q: { page: "community" },
      urlCheckInterval: null,
      Save20,
      TrashCan20,
      Launch20,
      Renew20,
      CheckmarkOutline20,
      host: "",
      appUrl: "",
      currentConfig: {},
      communityEnabled: true,
      communityPlaylistTitle: "Community (Global)",
      communityMaxEntries: 0,
      communityBurstLimitPerMinute: 5,
      communityRateLimitPerHour: 10,
      communityGlobalRateLimitPerHour: 120,
      hasCommunityPasscode: false,
      newPasscode: "",
      clearPasscode: false,
      entries: [],
      totalEntriesCount: 0,
      entryFilter: "",
      visibleEntriesLimit: 50,
      successMsg: "",
      loading: {
        getConfiguration: false,
        save: false,
        moderate: false,
        checkLinks: false,
        pruneDead: false,
      },
      error: {
        getConfiguration: "",
        action: "",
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
    openPublicPortal() {
      if (this.appUrl) {
        window.open(this.appUrl, "_blank", "noopener");
      }
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.getConfiguration = this.$t("error.generic_error");
        this.loading.getConfiguration = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        const cfg = (res && res.output) || {};
        this.currentConfig = cfg;
        this.host = cfg.host || "";
        this.appUrl = cfg.app_url || "";
        this.communityEnabled =
          cfg.communityEnabled !== undefined ? Boolean(cfg.communityEnabled) : true;
        this.communityPlaylistTitle =
          cfg.communityPlaylistTitle || "Community (Global)";
        const rawMax = Number(cfg.communityMaxEntries);
        this.communityMaxEntries =
          cfg.communityMaxEntries !== undefined &&
          cfg.communityMaxEntries !== null &&
          Number.isFinite(rawMax)
            ? Math.max(0, Math.min(50000, Math.floor(rawMax)))
            : 0;
        this.communityBurstLimitPerMinute = Math.max(
          1,
          Math.min(60, Number(cfg.communityBurstLimitPerMinute) || 5)
        );
        this.communityRateLimitPerHour = Math.max(
          1,
          Math.min(120, Number(cfg.communityRateLimitPerHour) || 10)
        );
        this.communityGlobalRateLimitPerHour = Math.max(
          10,
          Math.min(2000, Number(cfg.communityGlobalRateLimitPerHour) || 120)
        );
        this.hasCommunityPasscode = Boolean(cfg.hasCommunityPasscode);
        this.entries = Array.isArray(cfg.communityEntries) ? cfg.communityEntries : [];
        this.totalEntriesCount =
          typeof cfg.communityTotalEntries === "number"
            ? cfg.communityTotalEntries
            : this.entries.length;
        this.visibleEntriesLimit = 50;
        this.newPasscode = "";
        this.clearPasscode = false;
        this.loading.getConfiguration = false;
      });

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
      if (res[0]) {
        this.error.getConfiguration = this.getErrorMessage(res[0]);
        this.loading.getConfiguration = false;
      }
    },
    async saveCommunitySettings() {
      if (!this.host) return;
      this.loading.save = true;
      this.error.action = "";
      this.successMsg = "";
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.action = this.$t("error.generic_error");
        this.loading.save = false;
      });
      this.core.$root.$once(`${taskAction}-validation-failed-${eventId}`, (errs) => {
        this.loading.save = false;
        this.error.action =
          (errs || []).map((e) => `${e.field}: ${e.error}`).join(", ") ||
          this.$t("error.validation_error");
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, () => {
        this.loading.save = false;
        this.successMsg = this.$t("community.saved_ok");
        this.getConfiguration();
      });

      const parsedMax = Number(this.communityMaxEntries);
      const safeMaxEntries = Number.isFinite(parsedMax)
        ? Math.max(0, Math.min(50000, Math.floor(parsedMax)))
        : 0;

      const payload = {
        host: this.host,
        lets_encrypt: Boolean(this.currentConfig.lets_encrypt),
        http2https:
          this.currentConfig.http2https !== undefined
            ? Boolean(this.currentConfig.http2https)
            : true,
        communityEnabled: this.communityEnabled,
        communityPlaylistTitle: this.communityPlaylistTitle || "Community (Global)",
        communityMaxEntries: safeMaxEntries,
        communityBurstLimitPerMinute: Math.max(
          1,
          Math.min(60, Math.floor(Number(this.communityBurstLimitPerMinute) || 5))
        ),
        communityRateLimitPerHour: Math.max(
          1,
          Math.min(120, Math.floor(Number(this.communityRateLimitPerHour) || 10))
        ),
        communityGlobalRateLimitPerHour: Math.max(
          10,
          Math.min(2000, Math.floor(Number(this.communityGlobalRateLimitPerHour) || 120))
        ),
      };
      if (this.clearPasscode) {
        payload.clearCommunityPasscode = true;
      } else if (this.newPasscode && this.newPasscode.trim()) {
        payload.communityPasscode = this.newPasscode.trim();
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
      if (res[0]) {
        this.error.action = this.getErrorMessage(res[0]);
        this.loading.save = false;
      }
    },
    async deleteEntry(id) {
      await this.runManageCommunity({ action: "delete", id });
    },
    async clearAllEntries() {
      await this.runManageCommunity({ action: "clear" });
    },
    async checkLinks() {
      await this.runManageCommunity({ action: "check-links" });
    },
    async pruneDeadLinks() {
      await this.runManageCommunity({ action: "prune-dead" });
    },
    async runManageCommunity(data) {
      const action = String((data && data.action) || "");
      const loadingKey =
        action === "check-links"
          ? "checkLinks"
          : action === "prune-dead"
          ? "pruneDead"
          : "moderate";
      this.loading[loadingKey] = true;
      this.error.action = "";
      this.successMsg = "";
      const taskAction = "manage-community";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.action = this.$t("error.generic_error");
        this.loading[loadingKey] = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, res) => {
        this.loading[loadingKey] = false;
        const out = (res && res.output) || {};
        if (out.ok === false) {
          this.error.action = out.error || this.$t("error.generic_error");
          return;
        }
        if (action === "check-links") {
          this.successMsg = this.$t("community.links_checked_ok", {
            checked: Number(out.checked || 0),
            alive: Number(out.alive || 0),
            dead: Number(out.dead || 0),
            unknown: Number(out.unknown || 0),
          });
        } else if (action === "prune-dead") {
          this.successMsg = this.$t("community.dead_pruned_ok", {
            removed: Number(out.removed || 0),
            remaining: Number(out.remaining || 0),
          });
        } else {
          this.successMsg = this.$t("community.moderated_ok");
        }
        this.getConfiguration();
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("action.manage-community"),
            description: this.$t("common.processing"),
            eventId,
          },
        })
      );
      if (res[0]) {
        this.error.action = this.getErrorMessage(res[0]);
        this.loading[loadingKey] = false;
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

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-04;
  margin-bottom: $spacing-05;
  flex-wrap: wrap;
}

.header-actions {
  display: flex;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.hint-text {
  color: #c6c6c6;
  font-size: 0.875rem;
  margin-top: $spacing-02;
}

.passcode-status .badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 600;
  background: #198038;
  color: #fff;
}

.passcode-status .badge.active {
  background: #0f62fe;
}

.entry-list {
  display: flex;
  flex-direction: column;
  gap: $spacing-03;
}

.entry-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-04;
  padding: $spacing-04;
  border: 1px solid #525252;
  flex-wrap: wrap;
}

.entry-title {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.type-badge {
  background: #393939;
  color: #f4f4f4;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 0.72rem;
  font-weight: 700;
}

.status-badge {
  padding: 2px 7px;
  border-radius: 10px;
  font-size: 0.72rem;
  font-weight: 700;
}

.status-badge.ok {
  background: #198038;
  color: #ffffff;
}

.status-badge.dead {
  background: #da1e28;
  color: #ffffff;
}

.play-badge {
  background: #8e6a00;
  color: #ffffff;
  padding: 2px 7px;
  border-radius: 10px;
  font-size: 0.72rem;
  font-weight: 700;
}

.entry-meta {
  color: #a8a8a8;
  font-size: 0.82rem;
  margin-top: $spacing-02;
  word-break: break-all;
}

.load-more-row {
  margin-top: $spacing-04;
  display: flex;
  justify-content: center;
}
</style>
