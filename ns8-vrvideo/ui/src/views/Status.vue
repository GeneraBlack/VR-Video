<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("status.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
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
    <cv-row v-if="error.updateYtdlp">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.update-ytdlp')"
          :description="error.updateYtdlp"
          :showCloseButton="true"
          @close="error.updateYtdlp = ''"
        />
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
    <cv-row v-if="error.manageRooms">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.manage-rooms')"
          :description="error.manageRooms"
          :showCloseButton="true"
          @close="error.manageRooms = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="roomsMessage">
      <cv-column>
        <NsInlineNotification
          kind="success"
          :title="roomsMessage"
          :showCloseButton="true"
          @close="roomsMessage = ''"
        />
      </cv-column>
    </cv-row>

    <!-- 1-click maintenance announcement strip -->
    <cv-row>
      <cv-column>
        <cv-tile
          light
          class="maint-card mg-bottom-sm"
          :class="{ 'maint-card-active': maintenance.active }"
        >
          <NsInlineNotification
            v-if="error.manageMaintenance"
            kind="error"
            :title="$t('action.manage-maintenance')"
            :description="error.manageMaintenance"
            :showCloseButton="true"
            @close="error.manageMaintenance = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="maintenanceFeedback"
            kind="success"
            :title="maintenanceFeedback"
            :showCloseButton="true"
            @close="maintenanceFeedback = ''"
            class="mg-bottom-sm"
          />
          <div class="maint-strip-header">
            <div class="maint-strip-meta">
              <div class="maint-title-row">
                <h4>{{ $t("status.maint_title") }}</h4>
                <span
                  class="room-pill"
                  :class="maintenance.active ? 'maint-pill-active' : 'idle'"
                >
                  {{
                    maintenance.active
                      ? $t("status.maint_active_pill")
                      : $t("status.maint_inactive_pill")
                  }}
                </span>
                <span
                  v-if="maintenance.active && maintenance.autoClearOnUpdate"
                  class="room-pill maint-pill-autoclear"
                >
                  {{ $t("status.maint_autoclear_badge") }}
                </span>
              </div>
              <p
                v-if="!maintenance.active"
                class="hint-text maint-subtitle"
              >
                {{ $t("status.maint_inactive_desc") }}
              </p>
              <template v-else>
                <div class="maint-active-message">
                  <strong>{{ $t("status.maint_active_message_label") }}</strong>
                  {{ maintenance.message }}
                </div>
                <div class="maint-active-meta">
                  <span class="maint-expire-text">
                    {{ maintenanceRemainingLabel }}
                  </span>
                </div>
                <p class="maint-propagation-hint">
                  {{ $t("status.maint_propagation_hint") }}
                </p>
              </template>
            </div>
            <div class="maint-strip-actions">
              <NsButton
                v-if="!maintenance.active"
                kind="primary"
                :icon="Information20"
                :loading="loading.manageMaintenance"
                :disabled="loading.manageMaintenance"
                @click="announceMaintenance"
              >
                {{ $t("status.maint_announce_btn") }}
              </NsButton>
              <NsButton
                v-else
                kind="primary"
                :icon="CheckmarkOutline20"
                :loading="loading.manageMaintenance"
                :disabled="loading.manageMaintenance"
                @click="endMaintenance"
              >
                {{ $t("status.maint_end_btn") }}
              </NsButton>
              <NsButton
                kind="ghost"
                size="small"
                :icon="Edit20"
                :disabled="loading.manageMaintenance"
                @click="maintenanceEditorOpen = !maintenanceEditorOpen"
              >
                {{
                  maintenanceEditorOpen
                    ? $t("status.maint_hide_editor_btn")
                    : $t("status.maint_customize_btn")
                }}
              </NsButton>
            </div>
          </div>

          <div v-if="maintenanceEditorOpen" class="maint-editor">
            <div class="maint-presets-row">
              <span class="maint-presets-label">{{
                $t("status.maint_presets_label")
              }}</span>
              <div class="maint-presets-btns">
                <NsButton
                  v-for="preset in maintenancePresets"
                  :key="preset.id"
                  kind="tertiary"
                  size="small"
                  :disabled="loading.manageMaintenance"
                  @click="applyMaintenancePreset(preset)"
                >
                  {{ $t(preset.labelKey) }}
                </NsButton>
              </div>
            </div>
            <cv-text-area
              :label="
                $t('status.maint_message_label', {
                  count: (maintenanceForm.message || '').length,
                })
              "
              v-model="maintenanceForm.message"
              :rows="2"
              maxlength="240"
              :disabled="loading.manageMaintenance"
            />
            <p class="hint-text maint-english-hint">
              {{ $t("status.maint_english_hint") }}
            </p>
            <div class="maint-editor-controls">
              <NsToggle
                value="maintenanceAutoClearOnUpdate"
                :label="$t('status.maint_autoclear_toggle')"
                v-model="maintenanceForm.autoClearOnUpdate"
                :disabled="loading.manageMaintenance"
              >
                <template slot="text-left">{{ $t("common.disabled") }}</template>
                <template slot="text-right">{{ $t("common.enabled") }}</template>
              </NsToggle>
              <cv-select
                :label="$t('status.maint_expire_label')"
                v-model="maintenanceForm.autoExpireMinutes"
                :disabled="loading.manageMaintenance"
                class="maint-expire-select"
              >
                <cv-select-option value="15">{{
                  $t("status.maint_expire_15m")
                }}</cv-select-option>
                <cv-select-option value="30">{{
                  $t("status.maint_expire_30m")
                }}</cv-select-option>
                <cv-select-option value="60">{{
                  $t("status.maint_expire_60m")
                }}</cv-select-option>
                <cv-select-option value="0">{{
                  $t("status.maint_expire_manual")
                }}</cv-select-option>
                <cv-select-option
                  v-if="customMaintenanceExpireOption"
                  :value="customMaintenanceExpireOption"
                >
                  {{ customMaintenanceExpireOption }} min
                </cv-select-option>
              </cv-select>
            </div>
            <div class="maint-editor-actions">
              <NsButton
                kind="secondary"
                size="small"
                :icon="Save20"
                :loading="loading.manageMaintenance"
                :disabled="loading.manageMaintenance"
                @click="updateMaintenanceSettings"
              >
                {{
                  maintenance.active
                    ? $t("status.maint_update_btn")
                    : $t("status.maint_save_defaults_btn")
                }}
              </NsButton>
              <NsButton
                kind="ghost"
                size="small"
                :disabled="loading.manageMaintenance"
                @click="resetMaintenancePresetDefault"
              >
                {{ $t("status.maint_reset_text_btn") }}
              </NsButton>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <cv-row>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="config.app_url || $t('status.not_configured')"
          :description="$t('status.service_url')"
          :icon="Globe32"
          :loading="loading.getConfiguration"
          class="min-height-card"
        >
          <template slot="content">
            <div class="card-actions">
              <NsButton
                v-if="!config.app_url"
                kind="ghost"
                :icon="Settings20"
                @click="goToAppPage(instanceName, 'settings')"
              >
                {{ $t("status.configure_now") }}
              </NsButton>
              <template v-else>
                <NsButton
                  kind="ghost"
                  :icon="Launch20"
                  @click="openPublicPortal"
                >
                  {{ $t("community.open_portal") }}
                </NsButton>
                <NsButton
                  kind="secondary"
                  :icon="Renew20"
                  :loading="loading.updateYtdlp"
                  :disabled="loading.updateYtdlp"
                  @click="triggerYtdlpUpdate"
                >
                  {{ $t("status.update_ytdlp_now") }}
                </NsButton>
              </template>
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
          :loading="loading.getConfiguration"
          class="min-height-card"
        />
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="String((config.serverLists || []).length)"
          :description="$t('status.server_lists_configured')"
          :icon="Catalog32"
          :loading="loading.getConfiguration"
          class="min-height-card"
        >
          <template slot="content">
            <div class="card-actions">
              <NsButton
                kind="ghost"
                @click="goToAppPage(instanceName, 'server-lists')"
              >
                {{ $t("server_lists.manage") }}
              </NsButton>
            </div>
          </template>
        </NsInfoCard>
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsInfoCard
          light
          :title="installationNodeTitle"
          :titleTooltip="installationNodeTitleTooltip"
          :description="$t('status.installation_node')"
          :icon="Chip32"
          :loading="loading.getStatus"
          class="min-height-card"
        />
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsBackupCard
          :title="core.$t('backup.title')"
          :noBackupMessage="core.$t('backup.no_backup_configured')"
          :goToBackupLabel="core.$t('backup.go_to_backup')"
          :repositoryLabel="core.$t('backup.repository')"
          :statusLabel="core.$t('common.status')"
          :statusSuccessLabel="core.$t('common.success')"
          :statusNotRunLabel="core.$t('backup.backup_has_not_run_yet')"
          :statusErrorLabel="core.$t('error.error')"
          :completedLabel="core.$t('backup.completed')"
          :durationLabel="core.$t('backup.duration')"
          :totalSizeLabel="core.$t('backup.total_size')"
          :totalFileCountLabel="core.$t('backup.total_file_count')"
          :backupDisabledLabel="core.$t('common.disabled')"
          :showMoreLabel="core.$t('common.show_more')"
          :multipleUncertainStatusLabel="
            core.$t('backup.some_backups_failed_or_are_pending')
          "
          :moduleId="instanceName"
          :moduleUiName="instanceLabel"
          :repositories="backupRepositories"
          :backups="backups"
          :loading="loading.listBackupRepositories || loading.listBackups"
          :coreContext="core"
          light
        />
      </cv-column>
      <cv-column :md="4" :max="4">
        <NsSystemLogsCard
          :title="core.$t('system_logs.card_title')"
          :description="
            core.$t('system_logs.card_description', {
              name: instanceLabel || instanceName,
            })
          "
          :buttonLabel="core.$t('system_logs.card_button_label')"
          :router="core.$router"
          context="module"
          :moduleId="instanceName"
          light
        />
      </cv-column>
    </cv-row>

    <!-- privacy-safe usage analytics -->
    <cv-row>
      <cv-column class="page-subtitle rooms-header-row">
        <h4>{{ $t("status.analytics_title") }}</h4>
        <NsButton
          kind="ghost"
          size="small"
          :icon="Renew20"
          :loading="loading.getAnalytics"
          :disabled="loading.getAnalytics"
          @click="getAnalytics"
        >
          {{ $t("status.analytics_refresh") }}
        </NsButton>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <NsInlineNotification
            v-if="error.getAnalytics"
            kind="error"
            :title="$t('action.get-analytics')"
            :description="error.getAnalytics"
            :showCloseButton="true"
            @close="error.getAnalytics = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="analyticsOfflineMessage"
            kind="info"
            :title="$t('status.analytics_offline')"
            :description="analyticsOfflineMessage"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="!analyticsOfflineMessage && analytics.ytdlpErrorRatePct > 15"
            kind="warning"
            :title="$t('status.analytics_error_warning')"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <cv-skeleton-text
            v-if="loading.getAnalytics && !analyticsLoaded"
            :paragraph="true"
            :line-count="3"
          />
          <div v-else>
            <div class="analytics-grid">
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.analytics_streams_7d") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ analytics.last7Days.totalResolves }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.analytics_room_enqueues_7d", {
                      count: analytics.last7Days.roomEnqueues,
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.analytics_streams_today") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ analytics.today.totalResolves }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.analytics_transcode_jobs_7d", {
                      transcode: analytics.last7Days.transcodeJobs,
                      vocal: analytics.last7Days.vocalReduceJobs,
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.analytics_cache_hit_rate") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ formatPercent(analytics.cacheHitRatePct) }}
                </div>
              </div>
              <div
                class="analytics-kpi"
                :class="{ 'kpi-warn': analytics.ytdlpErrorRatePct > 15 }"
              >
                <div class="analytics-kpi-label">
                  {{ $t("status.analytics_ytdlp_error_rate") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ formatPercent(analytics.ytdlpErrorRatePct) }}
                </div>
              </div>
            </div>
            <div class="analytics-sources-wrap">
              <span class="analytics-sources-label">{{
                $t("status.analytics_sources_heading")
              }}</span>
              <div class="analytics-sources">
                <span
                  v-for="src in analyticsSourceList"
                  :key="src.name"
                  class="room-pill"
                  :class="src.count > 0 ? 'label' : 'idle'"
                >
                  {{ src.label }}: {{ src.count }}
                </span>
              </div>
            </div>
            <p class="analytics-privacy-note">
              {{ $t("status.analytics_privacy_note") }}
            </p>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- live server telemetry, cache savings, latency percentiles & upstream error feed -->
    <cv-row v-if="telemetry">
      <cv-column class="page-subtitle rooms-header-row">
        <div class="val-header-title-wrap">
          <h4>{{ $t("status.tel_title") }}</h4>
          <span
            class="room-pill"
            :class="
              telemetry.live.offloadFactor > 1.2 ? 'tel-pill-ok' : 'idle'
            "
          >
            {{
              $t("status.tel_offload_pill", {
                factor: telemetry.live.offloadFactor,
                pct: formatPercent(telemetry.live.bandwidthSavedPct),
              })
            }}
          </span>
        </div>
        <NsButton
          kind="ghost"
          size="small"
          :icon="Renew20"
          :loading="loading.getAnalytics"
          :disabled="loading.getAnalytics"
          @click="getAnalytics"
        >
          {{ $t("status.analytics_refresh") }}
        </NsButton>
      </cv-column>
    </cv-row>
    <cv-row v-if="telemetry">
      <cv-column>
        <cv-tile light>
          <div class="analytics-grid">
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_throughput_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ telemetry.live.egressMbps }} Mbit/s
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_throughput_sub", {
                    egress: formatBytes(telemetry.live.totalEgressBytes),
                    saved: formatBytes(telemetry.live.totalSavedBytes),
                  })
                }}
              </div>
            </div>
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_active_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ telemetry.live.activeStreams }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_active_sub", {
                    sse: telemetry.live.sseClients,
                    radioCh: telemetry.caches.radioFanout.activeChannels,
                    radioSubs: telemetry.caches.radioFanout.subscribers,
                    ffmpeg:
                      telemetry.live.activeTranscodes +
                      telemetry.live.activeProgramMixers,
                  })
                }}
              </div>
            </div>
            <div
              class="analytics-kpi"
              :class="{ 'kpi-warn': telemetry.live.errorRate5mPct > 5 }"
            >
              <div class="analytics-kpi-label">
                {{ $t("status.tel_requests_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ telemetry.live.requestsPerMin }} /min
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_requests_sub", {
                    ok: telemetry.statusCounts["2xx"],
                    notMod: telemetry.statusCounts["304"],
                    err5xx: telemetry.statusCounts["5xx"],
                    errPct: formatPercent(telemetry.live.errorRate5mPct),
                  })
                }}
              </div>
            </div>
            <div
              class="analytics-kpi"
              :class="{
                'kpi-warn': telemetry.system.eventLoopLagMax5mMs > 100,
              }"
            >
              <div class="analytics-kpi-label">
                {{ $t("status.tel_system_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{
                  telemetry.system.memoryBytes > 0
                    ? formatBytes(telemetry.system.memoryBytes)
                    : telemetry.system.cpuPercent + "%"
                }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_system_sub", {
                    cpu: telemetry.system.cpuPercent,
                    lag: telemetry.system.eventLoopLagMs,
                    lagMax: telemetry.system.eventLoopLagMax5mMs,
                    fds: telemetry.system.openFds,
                    uptime: formatDurationShort(telemetry.system.uptimeSeconds),
                  })
                }}
              </div>
            </div>
          </div>

          <div class="analytics-grid mg-top-sm">
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_hls_cache_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ formatPercent(telemetry.caches.hls.hitRatePct) }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_hls_cache_sub", {
                    ram: formatBytes(telemetry.caches.hls.bytes),
                    coalesced: telemetry.caches.hls.coalesced,
                    saved: formatBytes(telemetry.caches.hls.bytesSaved),
                  })
                }}
              </div>
            </div>
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_vod_cache_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ formatPercent(telemetry.caches.vodRange.hitRatePct) }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_vod_cache_sub", {
                    ram: formatBytes(telemetry.caches.vodRange.bytes),
                    entries: telemetry.caches.vodRange.entries,
                    saved: formatBytes(telemetry.caches.vodRange.bytesSaved),
                  })
                }}
              </div>
            </div>
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_dns_json_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ formatPercent(telemetry.caches.dns.hitRatePct) }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_dns_json_sub", {
                    dnsHosts: telemetry.caches.dns.entries,
                    jsonPct: formatPercent(telemetry.caches.json.hitRatePct),
                    probes: telemetry.caches.probeEntries,
                  })
                }}<template v-if="telemetryDnsStaleHits !== null">
                  &middot;
                  {{
                    $t("status.tel_dns_stale_hits", {
                      count: telemetryDnsStaleHits,
                    })
                  }}
                </template>
              </div>
            </div>
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_thumbnails_label") }}
              </div>
              <div class="analytics-kpi-value">
                {{ formatBytes(telemetryThumbnails.bytes) }}
              </div>
              <div class="analytics-kpi-sub">
                {{
                  $t("status.tel_thumbnails_sub", {
                    entries: telemetryThumbnails.entries,
                    pillow: telemetryThumbnails.pillowConversions,
                    ffmpeg: telemetryThumbnails.ffmpegConversions,
                    cooldowns: telemetryThumbnails.cooldownSkips,
                    hydrated: telemetryThumbnails.diskHydrated,
                  })
                }}
              </div>
            </div>
            <div class="analytics-kpi">
              <div class="analytics-kpi-label">
                {{ $t("status.tel_latency_label") }}
              </div>
              <div class="tel-latency-list">
                <div
                  v-for="row in telemetryLatencyRows"
                  :key="row.key"
                  class="tel-latency-row"
                >
                  <span>{{ row.label }}</span>
                  <span class="tel-latency-val"
                    >p50 {{ row.p50Ms }}ms · p95 {{ row.p95Ms }}ms</span
                  >
                </div>
              </div>
            </div>
          </div>

          <div class="tel-errors-section">
            <div class="tel-errors-header">
              <div class="val-header-title-wrap">
                <span class="analytics-sources-label">{{
                  $t("status.tel_errors_title")
                }}</span>
                <span
                  class="room-pill"
                  :class="
                    telemetryHasAnyErrors ? 'tel-pill-err' : 'tel-pill-ok'
                  "
                >
                  {{ telemetryErrorBadgeText }}
                </span>
                <div
                  class="tel-view-toggle"
                  role="group"
                  :aria-label="$t('status.tel_err_view_toggle_aria')"
                >
                  <button
                    type="button"
                    class="tel-toggle-btn"
                    :class="{ active: telemetryErrorView === 'grouped' }"
                    :aria-pressed="
                      telemetryErrorView === 'grouped' ? 'true' : 'false'
                    "
                    @click="telemetryErrorView = 'grouped'"
                  >
                    {{ $t("status.tel_err_view_grouped") }} ({{
                      telemetryRecentErrors.length
                    }})
                  </button>
                  <button
                    type="button"
                    class="tel-toggle-btn"
                    :class="{ active: telemetryErrorView === 'timeline' }"
                    :aria-pressed="
                      telemetryErrorView === 'timeline' ? 'true' : 'false'
                    "
                    @click="telemetryErrorView = 'timeline'"
                  >
                    {{ $t("status.tel_err_view_timeline") }} ({{
                      telemetryErrorEvents.length
                    }})
                  </button>
                </div>
              </div>
              <div v-if="telemetryHasAnyErrors" class="tel-errors-actions">
                <NsButton
                  kind="tertiary"
                  size="small"
                  :icon="Copy20"
                  :disabled="filteredTelemetryErrors.length === 0"
                  @click="copyTelemetryErrorsMarkdown"
                >
                  {{ $t("status.tel_err_copy_md_btn") }}
                </NsButton>
                <NsButton
                  kind="secondary"
                  size="small"
                  :icon="Download20"
                  :disabled="filteredTelemetryErrors.length === 0"
                  @click="exportTelemetryErrorsJson"
                >
                  {{ $t("status.tel_err_export_json_btn") }}
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  :icon="TrashCan20"
                  :loading="loading.cacheClear && cacheClearScope === 'errors'"
                  :disabled="loading.cacheClear || loading.getAnalytics"
                  @click="clearTelemetryErrors"
                >
                  {{ $t("status.tel_errors_clear_btn") }}
                </NsButton>
              </div>
            </div>

            <NsInlineNotification
              v-if="telemetryErrorFeedback"
              :kind="telemetryErrorFeedbackKind"
              :title="telemetryErrorFeedback"
              :showCloseButton="true"
              @close="telemetryErrorFeedback = ''"
              class="mg-bottom-sm"
            />

            <div v-if="telemetryHasAnyErrors" class="tel-err-toolbar">
              <div class="tel-err-filters" role="group">
                <button
                  v-for="pill in telemetryErrorFilterPills"
                  :key="pill.id"
                  type="button"
                  class="tel-filter-pill"
                  :class="{ active: telemetryErrorFilter === pill.id }"
                  :aria-pressed="
                    telemetryErrorFilter === pill.id ? 'true' : 'false'
                  "
                  @click="telemetryErrorFilter = pill.id"
                >
                  <span>{{ pill.label }}</span>
                  <span v-if="pill.count > 0" class="tel-filter-count">{{
                    pill.count
                  }}</span>
                </button>
              </div>
              <div class="tel-err-search-wrap">
                <input
                  type="search"
                  class="tel-err-search-input"
                  v-model.trim="telemetryErrorSearch"
                  :placeholder="$t('status.tel_err_search_placeholder')"
                  :aria-label="$t('status.tel_err_search_placeholder')"
                />
                <button
                  v-if="telemetryErrorSearch"
                  type="button"
                  class="tel-err-search-clear"
                  :title="$t('status.tel_err_search_clear')"
                  :aria-label="$t('status.tel_err_search_clear')"
                  @click="telemetryErrorSearch = ''"
                >
                  &times;
                </button>
              </div>
            </div>

            <p
              v-if="!telemetryHasAnyErrors"
              class="hint-text tel-errors-empty"
            >
              {{ $t("status.tel_errors_empty") }}
            </p>
            <p
              v-else-if="activeTelemetryErrorList.length === 0"
              class="hint-text tel-errors-empty"
            >
              {{
                telemetryErrorView === "timeline"
                  ? $t("status.tel_err_timeline_empty")
                  : $t("status.tel_errors_empty")
              }}
            </p>
            <div
              v-else-if="filteredTelemetryErrors.length === 0"
              class="tel-err-no-matches"
            >
              <span class="hint-text">{{
                $t("status.tel_err_no_matches")
              }}</span>
              <NsButton
                kind="ghost"
                size="small"
                @click="resetTelemetryErrorFilters"
              >
                {{ $t("status.tel_err_reset_filters") }}
              </NsButton>
            </div>
            <div v-else class="tel-errors-list">
              <div
                v-for="errItem in filteredTelemetryErrors"
                :key="errItem._uiKey"
                class="tel-error-card"
                :class="[
                  errorCardSeverityClass(errItem),
                  { 'tel-error-card-expanded': isErrorExpanded(errItem) },
                ]"
              >
                <button
                  type="button"
                  class="tel-error-item"
                  :aria-expanded="isErrorExpanded(errItem) ? 'true' : 'false'"
                  @click="toggleTelemetryError(errItem)"
                >
                  <span class="tel-error-chevron" aria-hidden="true">{{
                    isErrorExpanded(errItem) ? "▾" : "▸"
                  }}</span>
                  <span
                    class="room-pill"
                    :class="errorStatusPillClass(errItem)"
                  >
                    {{
                      errItem.statusCode > 0
                        ? "HTTP " + errItem.statusCode
                        : (errItem.severity || "ERR").toUpperCase()
                    }}
                  </span>
                  <span
                    v-if="
                      errItem.upstreamStatus &&
                      errItem.upstreamStatus !== errItem.statusCode
                    "
                    class="room-pill tel-pill-upstream"
                  >
                    {{
                      $t("status.tel_err_upstream_pill", {
                        status: errItem.upstreamStatus,
                      })
                    }}
                  </span>
                  <span class="room-pill label">{{ errItem.source }}</span>
                  <span
                    v-if="errItem.platformLabel"
                    class="room-pill tel-pill-platform"
                  >
                    {{ errItem.platformLabel }}
                  </span>
                  <span
                    v-if="errItem.routeDisplay"
                    class="tel-error-route"
                    :title="errItem.routeDisplay"
                  >
                    {{ errItem.routeDisplay }}
                  </span>
                  <span v-if="errItem.host" class="tel-error-host">{{
                    errItem.host
                  }}</span>
                  <span class="tel-error-msg">{{ errItem.message }}</span>
                  <span class="tel-error-meta">
                    <template v-if="telemetryErrorView === 'grouped'">
                      &times;{{ errItem.count }} &middot;
                      {{ formatRelativeUnix(errItem.lastSeenUnix) }}
                    </template>
                    <template v-else>
                      {{ formatExactTime(errItem.timestampUnix) }} &middot;
                      {{ formatRelativeUnix(errItem.timestampUnix) }}
                    </template>
                  </span>
                </button>

                <div
                  v-if="isErrorExpanded(errItem)"
                  class="tel-error-drawer"
                >
                  <div class="tel-err-meta-grid">
                    <template v-if="telemetryErrorView === 'grouped'">
                      <div class="tel-err-meta-cell">
                        <span class="tel-err-meta-label">{{
                          $t("status.tel_err_meta_first_seen")
                        }}</span>
                        <span class="tel-err-meta-val">{{
                          formatExactDateTime(errItem.firstSeenUnix)
                        }}</span>
                      </div>
                      <div class="tel-err-meta-cell">
                        <span class="tel-err-meta-label">{{
                          $t("status.tel_err_meta_last_seen")
                        }}</span>
                        <span class="tel-err-meta-val">{{
                          formatExactDateTime(errItem.lastSeenUnix)
                        }}</span>
                      </div>
                      <div class="tel-err-meta-cell">
                        <span class="tel-err-meta-label">{{
                          $t("status.tel_err_meta_count")
                        }}</span>
                        <span class="tel-err-meta-val"
                          >&times;{{ errItem.count }}</span
                        >
                      </div>
                    </template>
                    <template v-else>
                      <div class="tel-err-meta-cell">
                        <span class="tel-err-meta-label">{{
                          $t("status.tel_err_meta_timestamp")
                        }}</span>
                        <span class="tel-err-meta-val">{{
                          formatExactDateTime(errItem.timestampUnix)
                        }}</span>
                      </div>
                    </template>
                    <div
                      v-if="errItem.durationMs > 0"
                      class="tel-err-meta-cell"
                    >
                      <span class="tel-err-meta-label">{{
                        $t("status.tel_err_meta_duration")
                      }}</span>
                      <span class="tel-err-meta-val">{{
                        formatDurationMs(errItem.durationMs)
                      }}</span>
                    </div>
                    <div
                      v-if="errItem.platformLabel"
                      class="tel-err-meta-cell"
                    >
                      <span class="tel-err-meta-label">{{
                        $t("status.tel_err_meta_platform")
                      }}</span>
                      <span class="tel-err-meta-val">{{
                        errItem.platformLabel
                      }}</span>
                    </div>
                    <div v-if="errItem.errorType" class="tel-err-meta-cell">
                      <span class="tel-err-meta-label">{{
                        $t("status.tel_err_meta_error_type")
                      }}</span>
                      <span class="tel-err-meta-val tel-err-mono">{{
                        errItem.errorType
                      }}</span>
                    </div>
                    <div
                      v-if="
                        errItem.upstreamStatus &&
                        errItem.upstreamStatus !== errItem.statusCode
                      "
                      class="tel-err-meta-cell"
                    >
                      <span class="tel-err-meta-label">{{
                        $t("status.tel_err_meta_upstream")
                      }}</span>
                      <span class="tel-err-meta-val"
                        >HTTP {{ errItem.upstreamStatus }}</span
                      >
                    </div>
                  </div>

                  <div v-if="errItem.routeDisplay" class="tel-err-field">
                    <span class="tel-err-field-label">{{
                      $t("status.tel_err_field_route")
                    }}</span>
                    <code class="tel-err-mono-box">{{
                      errItem.routeDisplay
                    }}</code>
                  </div>

                  <div v-if="errItem.targetUrl" class="tel-err-field">
                    <span class="tel-err-field-label">{{
                      $t("status.tel_err_field_target_url")
                    }}</span>
                    <code class="tel-err-mono-box">{{
                      errItem.targetUrl
                    }}</code>
                  </div>

                  <div
                    v-if="
                      errItem.detail &&
                      errItem.detail.trim() !== (errItem.message || '').trim()
                    "
                    class="tel-err-field"
                  >
                    <span class="tel-err-field-label">{{
                      $t("status.tel_err_field_detail")
                    }}</span>
                    <div class="tel-err-detail-box">{{ errItem.detail }}</div>
                  </div>

                  <div v-if="errItem.hint" class="tel-err-hint-callout">
                    <span class="tel-err-hint-title">{{
                      $t("status.tel_err_field_hint")
                    }}</span>
                    <p class="tel-err-hint-body">{{ errItem.hint }}</p>
                  </div>

                  <div v-if="errItem.traceback" class="tel-err-field">
                    <span class="tel-err-field-label">{{
                      $t("status.tel_err_field_traceback")
                    }}</span>
                    <pre class="tel-err-traceback">{{ errItem.traceback }}</pre>
                  </div>
                </div>
              </div>
            </div>

            <p v-if="telemetryHasAnyErrors" class="analytics-privacy-note">
              {{ $t("status.tel_err_privacy_note") }}
            </p>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- catalog & web radio validator -->
    <cv-row>
      <cv-column class="page-subtitle rooms-header-row">
        <div class="val-header-title-wrap">
          <h4>{{ $t("status.val_title") }}</h4>
          <span class="room-pill" :class="validatorStatePillClass">
            {{ validatorStateLabel }}
          </span>
          <span class="room-pill val-pill-workers">
            {{
              $t("status.val_workers_pill", {
                active: validator.activeWorkers,
                configured: validator.workers,
              })
            }}
          </span>
          <span
            class="room-pill"
            :class="validator.stalled ? 'val-pill-stalled' : 'val-pill-watchdog-ok'"
          >
            {{
              validator.stalled
                ? $t("status.val_watchdog_stalled")
                : $t("status.val_watchdog_ok")
            }}
          </span>
        </div>
        <div class="val-header-actions">
          <NsButton
            kind="ghost"
            size="small"
            :icon="Settings20"
            @click="goToAppPage(instanceName, 'settings')"
          >
            {{ $t("status.val_settings_btn") }}
          </NsButton>
          <NsButton
            kind="ghost"
            size="small"
            :icon="Renew20"
            :loading="loading.validatorStatus"
            :disabled="loading.validatorStatus || loading.validatorAction"
            @click="getValidatorStatus({ silent: false })"
          >
            {{ $t("status.val_refresh_btn") }}
          </NsButton>
        </div>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light class="val-tile">
          <p class="hint-text mg-bottom-sm">
            {{ $t("status.val_subtitle") }}
          </p>
          <NsInlineNotification
            v-if="error.manageValidator"
            kind="error"
            :title="$t('action.manage-validator')"
            :description="error.manageValidator"
            :showCloseButton="true"
            @close="error.manageValidator = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="validatorFeedback"
            kind="success"
            :title="validatorFeedback"
            :showCloseButton="true"
            @close="validatorFeedback = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="validatorOfflineMessage"
            kind="info"
            :title="$t('status.val_offline')"
            :description="validatorOfflineMessage"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="
              !validatorOfflineMessage &&
              (validator.stalled || validator.lastRestartReason || validator.lastError)
            "
            :kind="validator.stalled || validator.lastError ? 'warning' : 'info'"
            :title="
              validator.stalled
                ? $t('status.val_stalled_banner_title')
                : $t('status.val_restart_notice_title')
            "
            :description="validatorNoticeText"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <cv-skeleton-text
            v-if="loading.validatorStatus && !validatorLoaded"
            :paragraph="true"
            :line-count="3"
          />
          <div v-else>
            <div class="analytics-grid">
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.val_kpi_checked") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ validatorCheckedCount }} / {{ validator.total }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.val_kpi_session", {
                      count: validator.checkedThisSession,
                      cached: validator.cachedTotal,
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.val_kpi_results") }}
                </div>
                <div class="analytics-kpi-value">
                  <span class="val-kpi-pass">{{ validator.passed }}</span>
                  /
                  <span class="val-kpi-fail">{{ validator.failed }}</span>
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.val_kpi_results_sub", {
                      passed: validator.passed,
                      failed: validator.failed,
                      waiting: validator.waiting,
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.val_kpi_speed_eta") }}
                </div>
                <div class="analytics-kpi-value">
                  {{
                    $t("status.val_speed_per_min", {
                      rate: formatChecksPerMinute(validator.checksPerMinute),
                    })
                  }}
                </div>
                <div class="analytics-kpi-sub">
                  {{ validatorEtaText }}
                </div>
              </div>
              <div
                class="analytics-kpi"
                :class="{
                  'kpi-warn': validator.stalled || validator.watchdogRestarts > 0,
                }"
              >
                <div class="analytics-kpi-label">
                  {{ $t("status.val_kpi_watchdog") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ validator.activeWorkers }} / {{ validator.workers }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.val_kpi_watchdog_sub", {
                      restarts: validator.watchdogRestarts,
                      timeouts: validator.watchdogTimeouts,
                    })
                  }}
                </div>
              </div>
            </div>

            <!-- progress bar -->
            <div class="val-progress-wrap">
              <div class="val-progress-head">
                <span class="val-progress-label">{{
                  $t("status.val_progress_label")
                }}</span>
                <span class="val-progress-pct"
                  >{{ validatorProgressPct.toFixed(1) }}%</span
                >
              </div>
              <div class="val-progress-track">
                <div
                  class="val-progress-fill"
                  :class="'val-progress-' + validatorEffectiveState"
                  :style="{ width: validatorProgressPct.toFixed(1) + '%' }"
                ></div>
              </div>
            </div>

            <!-- live stream + heartbeat strip -->
            <div class="val-live-strip">
              <div class="val-live-current">
                <template v-if="validator.currentTitle || validator.currentListId">
                  <span class="val-live-label">{{
                    $t("status.val_current_checking")
                  }}</span>
                  <strong class="val-live-stream">{{
                    validator.currentTitle || validator.currentListId
                  }}</strong>
                  <span v-if="validator.currentListId" class="room-pill idle">
                    {{ validator.currentListId }}
                  </span>
                  <span class="room-pill val-pill-elapsed">
                    {{ validatorLiveElapsedSeconds }}s
                  </span>
                </template>
                <span v-else class="hint-text">
                  {{ $t("status.val_current_idle") }}
                </span>
              </div>
              <div class="val-live-meta">
                <span>{{ validatorLastHeartbeatLabel }}</span>
                <span>&middot;</span>
                <span>{{ validatorLastCompletedLabel }}</span>
              </div>
            </div>

            <!-- per-catalog breakdown chips -->
            <div
              v-if="validator.listsBreakdown && validator.listsBreakdown.length"
              class="analytics-sources-wrap mg-top-sm"
            >
              <span class="analytics-sources-label">{{
                $t("status.val_catalogs_heading")
              }}</span>
              <div class="analytics-sources">
                <button
                  v-for="cat in validator.listsBreakdown"
                  :key="cat.listId"
                  type="button"
                  class="room-pill val-catalog-chip val-catalog-chip-btn"
                  :class="[
                    cat.failed > 0
                      ? 'val-catalog-warn'
                      : cat.total > 0 && cat.passed === cat.total
                        ? 'connected'
                        : 'idle',
                    {
                      'val-catalog-chip-active':
                        validatorReportListId === cat.listId,
                    },
                  ]"
                  :aria-pressed="
                    validatorReportListId === cat.listId ? 'true' : 'false'
                  "
                  :aria-label="
                    $t('status.val_report_chip_select_hint', {
                      title: cat.title || cat.listId,
                      passed: cat.passed,
                      total: cat.total,
                      failed: cat.failed,
                      waiting: cat.waiting,
                    })
                  "
                  :title="
                    $t('status.val_report_chip_select_hint', {
                      title: cat.title || cat.listId,
                      passed: cat.passed,
                      total: cat.total,
                      failed: cat.failed,
                      waiting: cat.waiting,
                    })
                  "
                  @click="selectValidatorReportList(cat.listId)"
                >
                  {{
                    $t("status.val_catalog_chip", {
                      title: cat.title || cat.listId,
                      passed: cat.passed,
                      total: cat.total,
                    })
                  }}
                  <template v-if="cat.failed > 0">
                    &middot;
                    {{
                      $t("status.val_catalog_chip_failed", {
                        count: cat.failed,
                      })
                    }}
                  </template>
                </button>
              </div>
            </div>

            <!-- error report & export sub-panel -->
            <div class="val-report-panel">
              <div class="val-report-header">
                <span class="val-report-heading">{{
                  $t("status.val_report_heading")
                }}</span>
                <p class="hint-text val-report-hint">
                  {{ $t("status.val_report_hint") }}
                </p>
              </div>
              <div class="val-report-controls">
                <cv-select
                  :label="$t('status.val_report_list_label')"
                  v-model="validatorReportListId"
                  :disabled="loading.validatorAction"
                  class="val-report-select"
                >
                  <cv-select-option value="all">
                    {{ $t("status.val_report_list_all") }}
                  </cv-select-option>
                  <cv-select-option
                    v-for="cat in validator.listsBreakdown"
                    :key="cat.listId"
                    :value="cat.listId"
                  >
                    {{
                      $t("status.val_report_list_option", {
                        title: cat.title || cat.listId,
                        passed: cat.passed,
                        total: cat.total,
                        failed: cat.failed,
                      })
                    }}
                  </cv-select-option>
                </cv-select>
                <cv-select
                  :label="$t('status.val_report_status_label')"
                  v-model="validatorReportStatus"
                  :disabled="loading.validatorAction"
                  class="val-report-select val-report-status-select"
                >
                  <cv-select-option value="failed">
                    {{ $t("status.val_report_status_failed") }}
                  </cv-select-option>
                  <cv-select-option value="all">
                    {{ $t("status.val_report_status_all") }}
                  </cv-select-option>
                  <cv-select-option value="passed">
                    {{ $t("status.val_report_status_passed") }}
                  </cv-select-option>
                  <cv-select-option value="waiting">
                    {{ $t("status.val_report_status_waiting") }}
                  </cv-select-option>
                </cv-select>
              </div>
              <div class="val-report-actions">
                <NsButton
                  kind="secondary"
                  size="small"
                  :icon="DocumentDownload20"
                  :loading="
                    loading.validatorAction &&
                    validatorActiveAction === 'export-markdown'
                  "
                  :disabled="loading.validatorAction"
                  @click="exportValidatorReport('markdown', { copy: false })"
                >
                  {{ $t("status.val_report_download_md_btn") }}
                </NsButton>
                <NsButton
                  kind="secondary"
                  size="small"
                  :icon="Download20"
                  :loading="
                    loading.validatorAction &&
                    validatorActiveAction === 'export-csv'
                  "
                  :disabled="loading.validatorAction"
                  @click="exportValidatorReport('csv', { copy: false })"
                >
                  {{ $t("status.val_report_download_csv_btn") }}
                </NsButton>
                <NsButton
                  kind="secondary"
                  size="small"
                  :icon="Download20"
                  :loading="
                    loading.validatorAction &&
                    validatorActiveAction === 'export-json'
                  "
                  :disabled="loading.validatorAction"
                  @click="exportValidatorReport('json', { copy: false })"
                >
                  {{ $t("status.val_report_download_json_btn") }}
                </NsButton>
                <NsButton
                  kind="tertiary"
                  size="small"
                  :icon="Copy20"
                  :loading="
                    loading.validatorAction &&
                    validatorActiveAction === 'export-copy'
                  "
                  :disabled="loading.validatorAction"
                  @click="exportValidatorReport('markdown', { copy: true })"
                >
                  {{ $t("status.val_report_copy_md_btn") }}
                </NsButton>
              </div>
            </div>

            <!-- control toolbar -->
            <div class="val-controls-bar">
              <NsButton
                kind="primary"
                size="small"
                :icon="PlayOutline20"
                :loading="loading.validatorAction && validatorActiveAction === 'sample'"
                :disabled="loading.validatorAction"
                @click="runValidatorControl('sample', { maxChecks: 25 })"
              >
                {{ $t("status.val_sample_btn") }}
              </NsButton>
              <NsButton
                v-if="!validator.paused"
                kind="secondary"
                size="small"
                :icon="PauseOutline20"
                :loading="loading.validatorAction && validatorActiveAction === 'pause'"
                :disabled="loading.validatorAction || !validator.enabled"
                @click="runValidatorControl('pause')"
              >
                {{ $t("status.val_pause_btn") }}
              </NsButton>
              <NsButton
                v-else
                kind="secondary"
                size="small"
                :icon="PlayOutline20"
                :loading="loading.validatorAction && validatorActiveAction === 'resume'"
                :disabled="loading.validatorAction"
                @click="runValidatorControl('resume')"
              >
                {{ $t("status.val_resume_btn") }}
              </NsButton>
              <NsButton
                kind="tertiary"
                size="small"
                :icon="WarningAlt20"
                :loading="
                  loading.validatorAction &&
                  validatorActiveAction === 'recheck-failed'
                "
                :disabled="loading.validatorAction"
                @click="runValidatorControl('recheck-failed')"
              >
                {{ $t("status.val_recheck_failed_btn") }}
              </NsButton>
              <NsButton
                kind="danger--ghost"
                size="small"
                :icon="Restart20"
                :loading="loading.validatorAction && validatorActiveAction === 'restart'"
                :disabled="loading.validatorAction"
                @click="runValidatorControl('restart')"
              >
                {{ $t("status.val_restart_btn") }}
              </NsButton>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- cache & storage inspector -->
    <cv-row>
      <cv-column class="page-subtitle rooms-header-row">
        <div class="val-header-title-wrap">
          <h4>{{ $t("status.cache_title") }}</h4>
          <span class="room-pill cache-pill-total">
            {{
              $t("status.cache_total_pill", {
                size: formatBytes(cache.totalBytes),
              })
            }}
          </span>
          <span
            v-if="cache.ramTotalBytes > 0"
            class="room-pill tel-pill-ok"
          >
            {{
              $t("status.cache_ram_pill", {
                size: formatBytes(cache.ramTotalBytes),
              })
            }}
          </span>
        </div>
        <NsButton
          kind="ghost"
          size="small"
          :icon="Renew20"
          :loading="loading.cacheStatus"
          :disabled="loading.cacheStatus || loading.cacheClear"
          @click="getCacheStatus({ silent: false })"
        >
          {{ $t("status.cache_refresh_btn") }}
        </NsButton>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <p class="hint-text mg-bottom-sm">
            {{ $t("status.cache_subtitle") }}
          </p>
          <NsInlineNotification
            v-if="error.manageCache"
            kind="error"
            :title="$t('action.manage-cache')"
            :description="error.manageCache"
            :showCloseButton="true"
            @close="error.manageCache = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="cacheFeedback"
            kind="success"
            :title="cacheFeedback"
            :showCloseButton="true"
            @close="cacheFeedback = ''"
            class="mg-bottom-sm"
          />
          <NsInlineNotification
            v-if="cacheOfflineMessage"
            kind="info"
            :title="$t('status.cache_offline')"
            :description="cacheOfflineMessage"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <cv-skeleton-text
            v-if="loading.cacheStatus && !cacheLoaded"
            :paragraph="true"
            :line-count="2"
          />
          <div v-else>
            <div class="analytics-grid">
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.cache_transcode_label") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ formatBytes(cache.transcodeBytes) }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.cache_files_sub", {
                      count: cache.transcodeFiles,
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.cache_resolver_label") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ cache.resolverEntries }}
                </div>
                <div class="analytics-kpi-sub">
                  {{ $t("status.cache_entries_sub") }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.cache_catalogs_label") }}
                </div>
                <div class="analytics-kpi-value">
                  {{
                    formatBytes(cache.radioCacheBytes + cache.serverListsBytes)
                  }}
                </div>
                <div class="analytics-kpi-sub">
                  {{
                    $t("status.cache_catalogs_sub", {
                      radio: formatBytes(cache.radioCacheBytes),
                      lists: formatBytes(cache.serverListsBytes),
                    })
                  }}
                </div>
              </div>
              <div class="analytics-kpi">
                <div class="analytics-kpi-label">
                  {{ $t("status.cache_validator_label") }}
                </div>
                <div class="analytics-kpi-value">
                  {{ formatBytes(cache.validatorCacheBytes) }}
                </div>
                <div class="analytics-kpi-sub">
                  {{ $t("status.cache_validator_preserved_sub") }}
                </div>
              </div>
            </div>

            <div class="val-controls-bar">
              <NsButton
                kind="secondary"
                size="small"
                :icon="TrashCan20"
                :loading="
                  loading.cacheClear && cacheClearScope === 'all_non_validator'
                "
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('all_non_validator')"
              >
                {{ $t("status.cache_clear_all_btn") }}
              </NsButton>
              <NsButton
                kind="danger--ghost"
                size="small"
                :icon="TrashCan20"
                :loading="loading.cacheClear && cacheClearScope === 'transcode'"
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('transcode')"
              >
                {{ $t("status.cache_clear_transcode_btn") }}
              </NsButton>
              <NsButton
                kind="tertiary"
                size="small"
                :icon="Clean20"
                :loading="loading.cacheClear && cacheClearScope === 'trim_heap'"
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('trim_heap')"
              >
                {{ $t("status.cache_trim_heap_btn") }}
              </NsButton>
              <NsButton
                kind="tertiary"
                size="small"
                :icon="Renew20"
                :loading="loading.cacheClear && cacheClearScope === 'dns'"
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('dns')"
              >
                {{ $t("status.cache_clear_dns_btn") }}
              </NsButton>
              <NsButton
                kind="tertiary"
                size="small"
                :icon="TrashCan20"
                :loading="loading.cacheClear && cacheClearScope === 'negative'"
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('negative')"
              >
                {{ $t("status.cache_clear_negative_btn") }}
              </NsButton>
              <NsButton
                kind="tertiary"
                size="small"
                :icon="TrashCan20"
                :loading="loading.cacheClear && cacheClearScope === 'thumbnails'"
                :disabled="loading.cacheClear || loading.cacheStatus"
                @click="clearCache('thumbnails')"
              >
                {{ $t("status.cache_clear_thumbnails_btn") }}
              </NsButton>
            </div>
            <p class="hint-text cache-preserve-note">
              {{ $t("status.cache_preserve_notice") }}
            </p>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- active VRChat rooms -->
    <cv-row>
      <cv-column class="page-subtitle rooms-header-row">
        <h4>{{ $t("status.active_rooms") }} ({{ activeRooms.length }})</h4>
        <NsButton
          kind="ghost"
          size="small"
          :icon="Renew20"
          :loading="loading.manageRooms"
          :disabled="loading.manageRooms || loading.clearRoom"
          @click="listActiveRooms"
        >
          {{ $t("status.refresh_rooms") }}
        </NsButton>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <NsInlineNotification
            v-if="roomsOfflineMessage"
            kind="info"
            :title="$t('status.rooms_backend_offline')"
            :description="roomsOfflineMessage"
            :showCloseButton="false"
            class="mg-bottom-sm"
          />
          <cv-skeleton-text
            v-if="loading.manageRooms && !activeRooms.length"
            :paragraph="true"
            :line-count="3"
          />
          <NsEmptyState
            v-else-if="!activeRooms.length"
            :title="$t('status.no_active_rooms')"
            :description="$t('status.no_active_rooms_desc')"
          />
          <cv-structured-list v-else>
            <template slot="headings">
              <cv-structured-list-heading>{{
                $t("status.room_col_room")
              }}</cv-structured-list-heading>
              <cv-structured-list-heading>{{
                $t("status.room_col_status")
              }}</cv-structured-list-heading>
              <cv-structured-list-heading>{{
                $t("status.room_col_queue")
              }}</cv-structured-list-heading>
              <cv-structured-list-heading>{{
                $t("status.room_col_actions")
              }}</cv-structured-list-heading>
            </template>
            <template slot="items">
              <cv-structured-list-item
                v-for="rm in activeRooms"
                :key="rm.room"
              >
                <cv-structured-list-data>
                  <div class="room-cell-main">
                    <strong>{{ formatRoomDisplay(rm.room) }}</strong>
                    <span
                      v-if="rm.roomShutdown"
                      class="room-pill room-shutdown"
                      :title="rm.roomShutdownReason || ''"
                    >{{ $t("status.room_shutdown_badge") }}</span>
                    <span
                      v-if="rm.adminRoomStaff && rm.adminRoomStaff.length"
                      class="room-pill admin-staff"
                      :title="rm.adminRoomStaff.join(', ')"
                    >{{
                      $t("status.room_admin_staff_badge", {
                        count: rm.adminRoomStaff.length,
                      })
                    }}</span>
                    <span v-if="rm.roomLabel" class="room-pill label">{{
                      rm.roomLabel
                    }}</span>
                    <span v-if="rm.pinProtected" class="room-pill pin">{{
                      $t("status.room_pin_protected")
                    }}</span>
                    <span
                      v-if="rm.brandingMode === 'custom'"
                      class="room-pill branding-custom"
                    >{{ $t("status.room_branding_custom") }}</span>
                    <span
                      v-else-if="rm.brandingMode === 'none'"
                      class="room-pill branding-none"
                    >{{ $t("status.room_branding_none") }}</span>
                    <span
                      v-if="rm.autoDjActive"
                      class="room-pill autodj-active"
                    >{{
                      $t("status.room_autodj_active", {
                        title:
                          rm.autoDjEffectiveTitle ||
                          rm.autoDjTitle ||
                          "24/7 Auto-DJ",
                      })
                    }}</span>
                    <span
                      v-else-if="rm.autoDjMode === 'off'"
                      class="room-pill autodj-off"
                    >{{ $t("status.room_autodj_off") }}</span>
                    <span
                      v-if="rm.roomShutdown && rm.roomShutdownReason"
                      class="room-shutdown-reason"
                    >
                      {{ rm.roomShutdownReason }}
                    </span>
                  </div>
                </cv-structured-list-data>
                <cv-structured-list-data>
                  <div class="room-status-stack">
                    <span
                      class="room-pill"
                      :class="rm.worldConnected ? 'connected' : 'idle'"
                    >
                      {{ formatRoomConnection(rm) }}
                    </span>
                    <span
                      v-if="formatRoomAutoClear(rm)"
                      class="room-clear-meta"
                      :class="{ imminent: isAutoClearImminent(rm) }"
                    >
                      {{ formatRoomAutoClear(rm) }}
                    </span>
                  </div>
                </cv-structured-list-data>
                <cv-structured-list-data class="break-word">
                  <div>
                    <strong>{{ rm.queueCount || 0 }}</strong>
                    <span v-if="rm.latestTitle" class="room-latest-title">
                      &middot; {{ rm.latestTitle }}
                    </span>
                  </div>
                </cv-structured-list-data>
                <cv-structured-list-data>
                  <div class="room-actions-cell">
                    <NsButton
                      v-if="!rm.roomShutdown"
                      kind="danger--ghost"
                      size="small"
                      :icon="Locked20"
                      :disabled="loading.roomAction || loading.clearRoom"
                      @click="openRoomShutdownPanel(rm)"
                    >
                      {{ $t("status.shutdown_room") }}
                    </NsButton>
                    <NsButton
                      v-else
                      kind="secondary"
                      size="small"
                      :icon="Unlocked20"
                      :disabled="loading.roomAction || loading.clearRoom"
                      @click="reopenActiveRoom(rm.room)"
                    >
                      {{ $t("status.reopen_room") }}
                    </NsButton>
                    <NsButton
                      kind="ghost"
                      size="small"
                      :icon="UserAdmin20"
                      :disabled="loading.roomAction || loading.clearRoom"
                      @click="openRoomStaffPanel(rm)"
                    >
                      {{ $t("status.admin_staff_btn") }}
                    </NsButton>
                    <NsButton
                      kind="danger--ghost"
                      size="small"
                      :icon="TrashCan20"
                      :disabled="loading.clearRoom || loading.roomAction"
                      @click="clearActiveRoom(rm.room)"
                    >
                      {{ $t("status.clear_room") }}
                    </NsButton>
                  </div>
                </cv-structured-list-data>
              </cv-structured-list-item>
            </template>
          </cv-structured-list>

          <!-- Inline Action Panel for Room Shutdown / Admin-Staff -->
          <div v-if="roomActionPanel" class="room-action-panel mg-top-sm">
            <template v-if="roomActionPanel.mode === 'shutdown'">
              <h5 class="mg-bottom-sm">
                {{
                  $t("status.shutdown_panel_title", {
                    room: formatRoomDisplay(roomActionPanel.room),
                  })
                }}
              </h5>
              <p class="hint-text mg-bottom-sm">
                {{ $t("status.shutdown_panel_desc") }}
              </p>
              <NsTextInput
                :label="$t('status.shutdown_reason_label')"
                :placeholder="$t('status.shutdown_reason_placeholder')"
                v-model.trim="roomActionPanel.reason"
                maxlength="160"
                :disabled="loading.roomAction"
              />
              <div class="room-action-panel-btns mg-top-sm">
                <NsButton
                  kind="danger"
                  size="small"
                  :icon="Locked20"
                  :loading="loading.roomAction"
                  :disabled="loading.roomAction"
                  @click="confirmRoomShutdown"
                >
                  {{ $t("status.shutdown_confirm_btn") }}
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  :disabled="loading.roomAction"
                  @click="roomActionPanel = null"
                >
                  {{ $t("settings.cancel") }}
                </NsButton>
              </div>
            </template>
            <template v-else-if="roomActionPanel.mode === 'staff'">
              <h5 class="mg-bottom-sm">
                {{
                  $t("status.admin_staff_panel_title", {
                    room: formatRoomDisplay(roomActionPanel.room),
                  })
                }}
              </h5>
              <p class="hint-text mg-bottom-sm">
                {{ $t("status.admin_staff_panel_desc") }}
              </p>
              <cv-text-area
                :label="$t('status.admin_staff_label')"
                :placeholder="$t('settings.mod_names_placeholder')"
                v-model="roomActionPanel.staffText"
                :rows="4"
                :disabled="loading.roomAction"
              />
              <div class="room-action-panel-btns mg-top-sm">
                <NsButton
                  kind="primary"
                  size="small"
                  :icon="UserAdmin20"
                  :loading="loading.roomAction"
                  :disabled="loading.roomAction"
                  @click="confirmRoomAdminStaff"
                >
                  {{ $t("common.save") }}
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  :disabled="loading.roomAction"
                  @click="roomActionPanel = null"
                >
                  {{ $t("settings.cancel") }}
                </NsButton>
              </div>
            </template>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- services -->
    <cv-row>
      <cv-column class="page-subtitle">
        <h4>{{ $tc("status.services", 2) }}</h4>
      </cv-column>
    </cv-row>
    <cv-row v-if="!loading.getStatus">
      <cv-column v-if="!(status.services || []).length">
        <cv-tile light>
          <NsEmptyState :title="$t('status.no_services')" />
        </cv-tile>
      </cv-column>
      <cv-column
        v-else
        v-for="(service, index) in status.services"
        :key="index"
        :md="4"
        :max="4"
      >
        <NsSystemdServiceCard
          light
          class="min-height-card"
          :serviceName="service.name"
          :active="service.active"
          :failed="service.failed"
          :enabled="service.enabled"
          :icon="Cube32"
        />
      </cv-column>
    </cv-row>
    <cv-row v-else>
      <cv-column :md="4" :max="4">
        <cv-tile light>
          <cv-skeleton-text :paragraph="true" :line-count="4" />
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- images -->
    <cv-row>
      <cv-column class="page-subtitle">
        <h4>{{ $tc("status.app_images", 2) }}</h4>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <div v-if="!loading.getStatus">
            <NsEmptyState
              v-if="!(status.images || []).length"
              :title="$t('status.no_images')"
            />
            <cv-structured-list v-else>
              <template slot="headings">
                <cv-structured-list-heading>{{
                  $t("status.name")
                }}</cv-structured-list-heading>
                <cv-structured-list-heading>{{
                  $t("status.size")
                }}</cv-structured-list-heading>
                <cv-structured-list-heading>{{
                  $t("status.created")
                }}</cv-structured-list-heading>
              </template>
              <template slot="items">
                <cv-structured-list-item
                  v-for="(image, index) in status.images"
                  :key="index"
                >
                  <cv-structured-list-data class="break-word">{{
                    image.name
                  }}</cv-structured-list-data>
                  <cv-structured-list-data>{{
                    typeof image.size === "number"
                      ? $options.filters.byteFormat(image.size)
                      : image.size
                  }}</cv-structured-list-data>
                  <cv-structured-list-data class="break-word">{{
                    image.created
                  }}</cv-structured-list-data>
                </cv-structured-list-item>
              </template>
            </cv-structured-list>
          </div>
          <cv-skeleton-text v-else :paragraph="true" :line-count="5" />
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- volumes -->
    <cv-row>
      <cv-column class="page-subtitle">
        <h4>{{ $tc("status.app_volumes", 2) }}</h4>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <div v-if="!loading.getStatus">
            <NsEmptyState
              v-if="!(status.volumes || []).length"
              :title="$t('status.no_volumes')"
            />
            <cv-structured-list v-else>
              <template slot="headings">
                <cv-structured-list-heading>{{
                  $t("status.name")
                }}</cv-structured-list-heading>
                <cv-structured-list-heading>{{
                  $t("status.mount")
                }}</cv-structured-list-heading>
                <cv-structured-list-heading>{{
                  $t("status.created")
                }}</cv-structured-list-heading>
              </template>
              <template slot="items">
                <cv-structured-list-item
                  v-for="(volume, index) in status.volumes"
                  :key="index"
                >
                  <cv-structured-list-data>{{
                    volume.name
                  }}</cv-structured-list-data>
                  <cv-structured-list-data class="break-word">{{
                    volume.mount
                  }}</cv-structured-list-data>
                  <cv-structured-list-data>{{
                    volume.created
                  }}</cv-structured-list-data>
                </cv-structured-list-item>
              </template>
            </cv-structured-list>
          </div>
          <cv-skeleton-text v-else :paragraph="true" :line-count="5" />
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
import Globe32 from "@carbon/icons-vue/es/globe/32";
import Renew20 from "@carbon/icons-vue/es/renew/20";
import Launch20 from "@carbon/icons-vue/es/launch/20";
import Settings20 from "@carbon/icons-vue/es/settings/20";
import Application32 from "@carbon/icons-vue/es/application/32";
import Catalog32 from "@carbon/icons-vue/es/catalog/32";
import Chip32 from "@carbon/icons-vue/es/chip/32";
import Cube32 from "@carbon/icons-vue/es/cube/32";
import TrashCan20 from "@carbon/icons-vue/es/trash-can/20";
import Locked20 from "@carbon/icons-vue/es/locked/20";
import Unlocked20 from "@carbon/icons-vue/es/unlocked/20";
import UserAdmin20 from "@carbon/icons-vue/es/user--admin/20";
import Information20 from "@carbon/icons-vue/es/information/20";
import Edit20 from "@carbon/icons-vue/es/edit/20";
import Save20 from "@carbon/icons-vue/es/save/20";
import CheckmarkOutline20 from "@carbon/icons-vue/es/checkmark--outline/20";
import PauseOutline20 from "@carbon/icons-vue/es/pause--outline/20";
import PlayOutline20 from "@carbon/icons-vue/es/play--outline/20";
import Restart20 from "@carbon/icons-vue/es/restart/20";
import WarningAlt20 from "@carbon/icons-vue/es/warning--alt/20";
import Download20 from "@carbon/icons-vue/es/download/20";
import DocumentDownload20 from "@carbon/icons-vue/es/document--download/20";
import Copy20 from "@carbon/icons-vue/es/copy/20";
import Clean20 from "@carbon/icons-vue/es/clean/20";

const DEFAULT_MAINTENANCE_MESSAGE =
  "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption). Currently playing videos continue; new links will work again shortly.";

const CORE_ANALYTICS_SOURCES = [
  "youtube",
  "twitch",
  "jellyfin",
  "soundcloud",
  "spotify",
  "radio",
  "direct",
];

const EXTRA_ANALYTICS_SOURCES = [
  "peertube",
  "bandcamp",
  "mixcloud",
  "archive_org",
  "podcast",
  "kick",
  "live_restream",
];

function emptyAnalyticsSources() {
  const sources = {};
  for (const name of CORE_ANALYTICS_SOURCES) sources[name] = 0;
  for (const name of EXTRA_ANALYTICS_SOURCES) sources[name] = 0;
  return sources;
}

export default {
  name: "Status",
  mixins: [TaskService, QueryParamService, UtilService, PageTitleService],
  pageTitle() {
    return this.$t("status.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "status",
      },
      urlCheckInterval: null,
      Globe32,
      Renew20,
      Launch20,
      Settings20,
      Application32,
      Catalog32,
      Chip32,
      Cube32,
      TrashCan20,
      Locked20,
      Unlocked20,
      UserAdmin20,
      Information20,
      Edit20,
      Save20,
      CheckmarkOutline20,
      PauseOutline20,
      PlayOutline20,
      Restart20,
      WarningAlt20,
      Download20,
      DocumentDownload20,
      Copy20,
      Clean20,
      roomActionPanel: null,
      maintenanceEditorOpen: false,
      maintenanceFeedback: "",
      maintenance: {
        active: false,
        message: DEFAULT_MAINTENANCE_MESSAGE,
        startedAtUnix: 0,
        expiresAtUnix: 0,
        autoClearOnUpdate: true,
        autoExpireMinutes: 30,
      },
      maintenanceForm: {
        message: DEFAULT_MAINTENANCE_MESSAGE,
        autoClearOnUpdate: true,
        autoExpireMinutes: "30",
      },
      maintenancePresets: [
        {
          id: "ns8_update",
          labelKey: "status.maint_preset_ns8_update",
          message: DEFAULT_MAINTENANCE_MESSAGE,
        },
        {
          id: "quick_restart",
          labelKey: "status.maint_preset_quick_restart",
          message:
            "Brief server restart in progress (~1 min). Playback continues; please retry new links in a moment.",
        },
        {
          id: "extended",
          labelKey: "status.maint_preset_extended",
          message:
            "Extended backend maintenance in progress. Existing queues stay saved; new stream resolves may pause briefly.",
        },
        {
          id: "ytdlp",
          labelKey: "status.maint_preset_ytdlp",
          message:
            "Updating media extractors in the background. New YouTube/stream links may briefly retry.",
        },
      ],
      status: {
        instance: "",
        node: null,
        node_ui_name: "",
        services: [],
        images: [],
        volumes: [],
      },
      config: {},
      backupRepositories: [],
      backups: [],
      activeRooms: [],
      roomsFetchedAtMs: 0,
      roomsNowMs: Date.now(),
      roomsTickInterval: null,
      roomsMessage: "",
      roomsOfflineMessage: "",
      analyticsLoaded: false,
      analyticsOfflineMessage: "",
      validatorLoaded: false,
      validatorOfflineMessage: "",
      validatorFeedback: "",
      validatorActiveAction: "",
      validatorReportListId: "all",
      validatorReportStatus: "failed",
      validatorFetchedAtMs: 0,
      validatorNowMs: Date.now(),
      validatorRefreshInterval: null,
      validatorRefreshTickCount: 0,
      validatorClockInterval: null,
      cacheLoaded: false,
      cacheOfflineMessage: "",
      cacheFeedback: "",
      cacheClearScope: "",
      cache: {
        transcodeBytes: 0,
        transcodeFiles: 0,
        resolverEntries: 0,
        radioCacheBytes: 0,
        serverListsBytes: 0,
        validatorCacheBytes: 0,
        totalBytes: 0,
        hlsRamBytes: 0,
        vodRangeBytes: 0,
        localSegBytes: 0,
        ramTotalBytes: 0,
      },
      telemetry: null,
      telemetryErrorView: "grouped",
      telemetryErrorFilter: "all",
      telemetryErrorSearch: "",
      telemetryExpandedIds: {},
      telemetryErrorFeedback: "",
      telemetryErrorFeedbackKind: "success",
      validator: {
        total: 0,
        passed: 0,
        failed: 0,
        waiting: 0,
        running: false,
        enabled: true,
        workers: 2,
        activeWorkers: 0,
        loopState: "idle",
        paused: false,
        stalled: false,
        hardTimeoutSeconds: 45,
        stallThresholdSeconds: 120,
        checkDelayMs: 250,
        checksPerMinute: 0,
        estimatedRemainingSeconds: 0,
        currentTitle: "",
        currentListId: "",
        currentElapsedSeconds: 0,
        lastHeartbeatAt: 0,
        lastCompletedAt: 0,
        checkedThisSession: 0,
        cachedTotal: 0,
        watchdogRestarts: 0,
        watchdogTimeouts: 0,
        lastRestartAt: 0,
        lastRestartReason: "",
        lastError: "",
        listsBreakdown: [],
      },
      analytics: {
        today: {
          totalResolves: 0,
          cacheHits: 0,
          cacheMisses: 0,
          ytdlpErrors: 0,
          transcodeJobs: 0,
          vocalReduceJobs: 0,
          roomEnqueues: 0,
        },
        last7Days: {
          totalResolves: 0,
          cacheHits: 0,
          cacheMisses: 0,
          ytdlpErrors: 0,
          transcodeJobs: 0,
          vocalReduceJobs: 0,
          roomEnqueues: 0,
        },
        cacheHitRatePct: 0,
        ytdlpErrorRatePct: 0,
        sources: emptyAnalyticsSources(),
      },
      updateMessage: "",
      loading: {
        getStatus: false,
        getConfiguration: false,
        listBackupRepositories: false,
        listBackups: false,
        updateYtdlp: false,
        manageRooms: false,
        clearRoom: false,
        roomAction: false,
        getAnalytics: false,
        manageMaintenance: false,
        validatorStatus: false,
        validatorAction: false,
        cacheStatus: false,
        cacheClear: false,
      },
      error: {
        getStatus: "",
        getConfiguration: "",
        listBackupRepositories: "",
        listBackups: "",
        updateYtdlp: "",
        manageRooms: "",
        getAnalytics: "",
        manageMaintenance: "",
        manageValidator: "",
        manageCache: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "instanceLabel", "core", "appName"]),
    installationNodeTitle() {
      if (this.status && this.status.node) {
        if (this.status.node_ui_name) {
          return this.status.node_ui_name;
        }
        return this.$t("status.node") + " " + this.status.node;
      }
      return "-";
    },
    installationNodeTitleTooltip() {
      if (this.status && this.status.node_ui_name) {
        return this.$t("status.node") + " " + this.status.node;
      }
      return "";
    },
    analyticsSourceList() {
      const coreLabels = {
        youtube: "YouTube",
        twitch: "Twitch",
        jellyfin: "Jellyfin",
        soundcloud: "SoundCloud",
        spotify: "Spotify",
        radio: "Radio",
        direct: "Direct",
      };
      const src = (this.analytics && this.analytics.sources) || {};
      const items = CORE_ANALYTICS_SOURCES.map((name) => ({
        name,
        label: coreLabels[name] || name,
        count: Math.max(0, Number(src[name] || 0) || 0),
      }));
      const known = new Set([...CORE_ANALYTICS_SOURCES, ...EXTRA_ANALYTICS_SOURCES]);
      for (const name of EXTRA_ANALYTICS_SOURCES) {
        const count = Math.max(0, Number(src[name] || 0) || 0);
        if (count > 0) {
          items.push({
            name,
            label: this.$t(`status.source_${name}`),
            count,
          });
        }
      }
      for (const [name, rawVal] of Object.entries(src)) {
        if (known.has(name)) continue;
        const count = Math.max(0, Number(rawVal || 0) || 0);
        if (count > 0) {
          items.push({
            name,
            label: name,
            count,
          });
        }
      }
      return items;
    },
    telemetryLatencyRows() {
      const lat =
        this.telemetry &&
        this.telemetry.latency &&
        typeof this.telemetry.latency === "object"
          ? this.telemetry.latency
          : {};
      const groups = [
        { key: "hls_proxy", label: "HLS Proxy" },
        { key: "media_resolve", label: "Resolve" },
        { key: "transcode", label: "Transcode" },
        { key: "catalog_api", label: "API / Cat" },
      ];
      return groups.map((g) => {
        const entry = lat[g.key] || {};
        return {
          key: g.key,
          label: g.label,
          p50Ms: Number(entry.p50Ms || 0) || 0,
          p95Ms: Number(entry.p95Ms || 0) || 0,
          count5m: Number(entry.count5m || 0) || 0,
        };
      });
    },
    telemetryThumbnails() {
      const raw =
        this.telemetry &&
        this.telemetry.caches &&
        this.telemetry.caches.thumbnails &&
        typeof this.telemetry.caches.thumbnails === "object"
          ? this.telemetry.caches.thumbnails
          : {};
      return {
        entries: Math.max(0, Number(raw.entries || 0) || 0),
        bytes: Math.max(0, Number(raw.bytes || 0) || 0),
        hotRamBytes: Math.max(0, Number(raw.hotRamBytes || 0) || 0),
        pillowConversions: Math.max(
          0,
          Number(raw.pillowConversions || 0) || 0
        ),
        ffmpegConversions: Math.max(
          0,
          Number(raw.ffmpegConversions || 0) || 0
        ),
        cooldownSkips: Math.max(0, Number(raw.cooldownSkips || 0) || 0),
        negCacheHits: Math.max(0, Number(raw.negCacheHits || 0) || 0),
        diskHydrated: Math.max(0, Number(raw.diskHydrated || 0) || 0),
      };
    },
    telemetryDnsStaleHits() {
      const dns =
        this.telemetry &&
        this.telemetry.caches &&
        this.telemetry.caches.dns &&
        typeof this.telemetry.caches.dns === "object"
          ? this.telemetry.caches.dns
          : null;
      if (!dns || dns.staleHits === undefined || dns.staleHits === null) {
        return null;
      }
      const num = Number(dns.staleHits);
      return Number.isFinite(num) ? Math.max(0, Math.round(num)) : 0;
    },
    telemetryRecentErrors() {
      const raw =
        this.telemetry && Array.isArray(this.telemetry.recentErrors)
          ? this.telemetry.recentErrors
          : [];
      return raw.map((item, idx) =>
        this.normalizeTelemetryErrorItem(item, "grouped", idx)
      );
    },
    telemetryErrorEvents() {
      const raw =
        this.telemetry && Array.isArray(this.telemetry.errorEvents)
          ? this.telemetry.errorEvents
          : [];
      return raw.map((item, idx) =>
        this.normalizeTelemetryErrorItem(item, "timeline", idx)
      );
    },
    telemetryHasAnyErrors() {
      return (
        this.telemetryRecentErrors.length > 0 ||
        this.telemetryErrorEvents.length > 0
      );
    },
    activeTelemetryErrorList() {
      return this.telemetryErrorView === "timeline"
        ? this.telemetryErrorEvents
        : this.telemetryRecentErrors;
    },
    telemetryErrorFilterPills() {
      const list = this.activeTelemetryErrorList;
      const defs = [
        { id: "all", label: this.$t("status.tel_err_filter_all") },
        { id: "5xx", label: this.$t("status.tel_err_filter_5xx") },
        { id: "4xx", label: this.$t("status.tel_err_filter_4xx") },
        { id: "hls", label: this.$t("status.tel_err_filter_hls") },
        { id: "stream", label: this.$t("status.tel_err_filter_stream") },
        { id: "ytdlp", label: this.$t("status.tel_err_filter_ytdlp") },
      ];
      return defs.map((d) => ({
        id: d.id,
        label: d.label,
        count:
          d.id === "all"
            ? list.length
            : list.filter((it) => this.matchesTelemetryErrorFilter(it, d.id))
                .length,
      }));
    },
    filteredTelemetryErrors() {
      const list = this.activeTelemetryErrorList;
      const filterId = this.telemetryErrorFilter || "all";
      const query = this.telemetryErrorSearch || "";
      return list.filter(
        (item) =>
          this.matchesTelemetryErrorFilter(item, filterId) &&
          this.matchesTelemetryErrorSearch(item, query)
      );
    },
    telemetryErrorBadgeText() {
      if (!this.telemetryHasAnyErrors) {
        return this.$t("status.tel_errors_none_pill");
      }
      const total = this.activeTelemetryErrorList.length;
      const shown = this.filteredTelemetryErrors.length;
      if (
        this.telemetryErrorFilter !== "all" ||
        String(this.telemetryErrorSearch || "").trim() !== ""
      ) {
        return this.$t("status.tel_err_count_filtered", { shown, total });
      }
      return String(total);
    },
    customMaintenanceExpireOption() {
      const val = String(this.maintenanceForm.autoExpireMinutes || "30");
      if (["0", "15", "30", "60"].includes(val)) {
        return "";
      }
      return val;
    },
    maintenanceRemainingLabel() {
      if (!this.maintenance || !this.maintenance.active) {
        return "";
      }
      const exp = Number(this.maintenance.expiresAtUnix || 0);
      if (!Number.isFinite(exp) || exp <= 0) {
        return this.$t("status.maint_manual_only_active");
      }
      const rem = Math.max(0, Math.round(exp - this.roomsNowMs / 1000));
      if (rem <= 0) {
        return this.$t("status.maint_expiring_soon");
      }
      return this.$t("status.maint_expires_in", {
        time: this.formatDurationShort(rem),
      });
    },
    validatorEffectiveState() {
      const v = this.validator || {};
      const explicit = String(v.loopState || "").trim().toLowerCase();
      if (["running", "paused", "idle", "stalled", "disabled"].includes(explicit)) {
        return explicit;
      }
      if (!v.enabled) return "disabled";
      if (v.stalled) return "stalled";
      if (v.paused) return "paused";
      if (v.running || Number(v.activeWorkers || 0) > 0) return "running";
      return "idle";
    },
    validatorStateLabel() {
      return this.$t("status.val_state_" + this.validatorEffectiveState);
    },
    validatorStatePillClass() {
      const map = {
        running: "val-pill-running",
        paused: "val-pill-paused",
        stalled: "val-pill-stalled",
        disabled: "val-pill-disabled",
        idle: "val-pill-idle",
      };
      return map[this.validatorEffectiveState] || "val-pill-idle";
    },
    validatorCheckedCount() {
      const v = this.validator || {};
      return Math.max(0, Number(v.passed || 0) + Number(v.failed || 0));
    },
    validatorProgressPct() {
      const total = Number((this.validator && this.validator.total) || 0);
      if (!Number.isFinite(total) || total <= 0) return 0;
      return Math.max(
        0,
        Math.min(100, (this.validatorCheckedCount / total) * 100)
      );
    },
    validatorEtaText() {
      const v = this.validator || {};
      const total = Number(v.total || 0);
      const waiting = Number(v.waiting || 0);
      if (total > 0 && waiting === 0) {
        return this.$t("status.val_eta_complete");
      }
      const eta = Number(v.estimatedRemainingSeconds || 0);
      if (!Number.isFinite(eta) || eta <= 0) {
        return this.$t("status.val_eta_unknown");
      }
      return this.$t("status.val_eta_remaining", {
        time: this.formatDurationShort(eta),
      });
    },
    validatorLiveElapsedSeconds() {
      const v = this.validator || {};
      if (!v.currentTitle && !v.currentListId && Number(v.activeWorkers || 0) <= 0) {
        return 0;
      }
      const base = Number(v.currentElapsedSeconds || 0) || 0;
      if (this.validatorEffectiveState !== "running" || !this.validatorFetchedAtMs) {
        return Math.max(0, Math.round(base));
      }
      const delta = Math.max(0, (this.validatorNowMs - this.validatorFetchedAtMs) / 1000);
      return Math.max(0, Math.round(base + delta));
    },
    validatorLastHeartbeatLabel() {
      const ts = Number((this.validator && this.validator.lastHeartbeatAt) || 0);
      if (!Number.isFinite(ts) || ts <= 0) {
        return this.$t("status.val_last_heartbeat", {
          time: this.$t("status.val_never"),
        });
      }
      const age = Math.max(0, Math.round(this.validatorNowMs / 1000 - ts));
      return this.$t("status.val_last_heartbeat", {
        time: this.formatDurationShort(age),
      });
    },
    validatorLastCompletedLabel() {
      const ts = Number((this.validator && this.validator.lastCompletedAt) || 0);
      if (!Number.isFinite(ts) || ts <= 0) {
        return this.$t("status.val_last_completed", {
          time: this.$t("status.val_never"),
        });
      }
      const age = Math.max(0, Math.round(this.validatorNowMs / 1000 - ts));
      return this.$t("status.val_last_completed", {
        time: this.formatDurationShort(age),
      });
    },
    validatorNoticeText() {
      const v = this.validator || {};
      const parts = [];
      if (v.lastRestartReason) {
        let restartPart = String(v.lastRestartReason);
        if (Number(v.lastRestartAt || 0) > 0) {
          const age = Math.max(
            0,
            Math.round(this.validatorNowMs / 1000 - Number(v.lastRestartAt))
          );
          restartPart += ` (${this.$t("status.val_last_restart_ago", {
            time: this.formatDurationShort(age),
          })})`;
        }
        parts.push(restartPart);
      }
      if (v.lastError) {
        parts.push(`${this.$t("status.val_last_error_prefix")} ${v.lastError}`);
      }
      return parts.join(" · ");
    },
  },
  beforeRouteEnter(toRoute, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(toRoute, from, next) {
    clearInterval(this.urlCheckInterval);
    clearInterval(this.roomsTickInterval);
    clearInterval(this.validatorRefreshInterval);
    clearInterval(this.validatorClockInterval);
    next();
  },
  beforeDestroy() {
    clearInterval(this.roomsTickInterval);
    clearInterval(this.validatorRefreshInterval);
    clearInterval(this.validatorClockInterval);
  },
  created() {
    this.getStatus();
    this.getConfiguration();
    this.getMaintenance();
    this.listBackupRepositories();
    this.getAnalytics();
    this.getValidatorStatus({ silent: true });
    this.getCacheStatus({ silent: true });
    this.listActiveRooms();
    this.roomsTickInterval = setInterval(() => {
      if (
        (this.activeRooms && this.activeRooms.length) ||
        (this.maintenance && this.maintenance.active)
      ) {
        this.roomsNowMs = Date.now();
      }
    }, 5000);
    // Adaptive polling: 5s while actively running, 30s (every 6th tick) when idle/paused/disabled
    this.validatorRefreshInterval = setInterval(() => {
      if (this.loading.validatorStatus || this.loading.validatorAction) {
        return;
      }
      if (this.validatorEffectiveState === "running") {
        this.validatorRefreshTickCount = 0;
        this.getValidatorStatus({ silent: true });
        return;
      }
      this.validatorRefreshTickCount += 1;
      if (this.validatorRefreshTickCount >= 6) {
        this.validatorRefreshTickCount = 0;
        this.getValidatorStatus({ silent: true });
      }
    }, 5000);
    this.validatorClockInterval = setInterval(() => {
      if (
        this.validatorLoaded &&
        !this.validatorOfflineMessage &&
        (this.validatorEffectiveState === "running" ||
          Number(this.validator.lastHeartbeatAt || 0) > 0 ||
          Number(this.validator.lastCompletedAt || 0) > 0)
      ) {
        this.validatorNowMs = Date.now();
      }
    }, 1000);
  },
  methods: {
    applyMaintenancePreset(preset) {
      if (preset && preset.message) {
        this.maintenanceForm.message = String(preset.message).slice(0, 240);
      }
    },
    resetMaintenancePresetDefault() {
      this.maintenanceForm.message = DEFAULT_MAINTENANCE_MESSAGE;
    },
    applyMaintenancePayload(out, syncForm = true) {
      const msg =
        String(out.maintenanceMessage || "").trim().slice(0, 240) ||
        DEFAULT_MAINTENANCE_MESSAGE;
      const rawExpire = Number(out.maintenanceAutoExpireMinutes);
      const expireMins =
        Number.isFinite(rawExpire) && rawExpire >= 0
          ? Math.min(240, Math.round(rawExpire))
          : 30;
      const autoClear =
        out.maintenanceAutoClearOnUpdate === undefined
          ? true
          : Boolean(out.maintenanceAutoClearOnUpdate);
      this.maintenance = {
        active: Boolean(out.maintenanceActive),
        message: msg,
        startedAtUnix: Number(out.maintenanceStartedAtUnix || 0) || 0,
        expiresAtUnix: Number(out.maintenanceExpiresAtUnix || 0) || 0,
        autoClearOnUpdate: autoClear,
        autoExpireMinutes: expireMins,
      };
      this.roomsNowMs = Date.now();
      if (syncForm) {
        this.maintenanceForm = {
          message: msg,
          autoClearOnUpdate: autoClear,
          autoExpireMinutes: String(expireMins),
        };
      }
    },
    async getMaintenance() {
      await this.runMaintenanceAction({ action: "get" }, { silent: true });
    },
    async announceMaintenance() {
      const msg =
        String(this.maintenanceForm.message || "").trim().slice(0, 240) ||
        DEFAULT_MAINTENANCE_MESSAGE;
      const rawExpire = Number(this.maintenanceForm.autoExpireMinutes);
      const autoExpireMinutes =
        Number.isFinite(rawExpire) && rawExpire >= 0
          ? Math.min(240, Math.round(rawExpire))
          : 30;
      await this.runMaintenanceAction(
        {
          action: "start",
          message: msg,
          autoClearOnUpdate: Boolean(this.maintenanceForm.autoClearOnUpdate),
          autoExpireMinutes,
        },
        { feedbackKey: "status.maint_started_ok" }
      );
    },
    async endMaintenance() {
      await this.runMaintenanceAction(
        { action: "stop" },
        { feedbackKey: "status.maint_ended_ok" }
      );
    },
    async updateMaintenanceSettings() {
      const msg =
        String(this.maintenanceForm.message || "").trim().slice(0, 240) ||
        DEFAULT_MAINTENANCE_MESSAGE;
      const rawExpire = Number(this.maintenanceForm.autoExpireMinutes);
      const autoExpireMinutes =
        Number.isFinite(rawExpire) && rawExpire >= 0
          ? Math.min(240, Math.round(rawExpire))
          : 30;
      await this.runMaintenanceAction(
        {
          action: "update",
          message: msg,
          autoClearOnUpdate: Boolean(this.maintenanceForm.autoClearOnUpdate),
          autoExpireMinutes,
        },
        { feedbackKey: "status.maint_updated_ok" }
      );
    },
    async runMaintenanceAction(payload, options = {}) {
      const silent = Boolean(options.silent);
      const feedbackKey = options.feedbackKey || "";
      this.loading.manageMaintenance = true;
      this.error.manageMaintenance = "";
      if (!silent) {
        this.maintenanceFeedback = "";
      }
      const taskAction = "manage-maintenance";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        (taskResult, taskContext) => {
          console.error(`${taskContext.action} aborted`, taskResult);
          this.error.manageMaintenance = this.$t("error.generic_error");
          this.loading.manageMaintenance = false;
        }
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        (_ctx, taskResult) => {
          this.loading.manageMaintenance = false;
          const out = (taskResult && taskResult.output) || {};
          if (out.ok === false) {
            this.error.manageMaintenance =
              out.error || this.$t("error.generic_error");
            return;
          }
          this.applyMaintenancePayload(
            out,
            silent ? !this.maintenanceEditorOpen : true
          );
          if (feedbackKey) {
            this.maintenanceFeedback = this.$t(feedbackKey);
          }
        }
      );

      const extra = {
        title: this.$t("action." + taskAction),
        eventId,
      };
      if (silent) {
        extra.isNotificationHidden = true;
      } else {
        extra.description = this.$t("common.processing");
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: payload,
          extra,
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.manageMaintenance = this.getErrorMessage(err);
        this.loading.manageMaintenance = false;
      }
    },
    formatPercent(val) {
      const num = Number(val || 0);
      return Number.isFinite(num) ? `${num.toFixed(1)}%` : "0.0%";
    },
    formatChecksPerMinute(val) {
      const num = Number(val || 0);
      return Number.isFinite(num) && num >= 0 ? num.toFixed(1) : "0.0";
    },
    formatBytes(rawBytes) {
      const num = Math.max(0, Number(rawBytes || 0) || 0);
      if (num === 0) return "0 B";
      if (
        this.$options &&
        this.$options.filters &&
        typeof this.$options.filters.byteFormat === "function"
      ) {
        return this.$options.filters.byteFormat(num);
      }
      if (num < 1024) return `${Math.round(num)} B`;
      const units = ["KB", "MB", "GB", "TB"];
      let val = num / 1024;
      let idx = 0;
      while (val >= 1024 && idx < units.length - 1) {
        val /= 1024;
        idx += 1;
      }
      return `${val.toFixed(1)} ${units[idx]}`;
    },
    applyCachePayload(out) {
      const src = out && typeof out === "object" ? out : {};
      const transcodeBytes = Math.max(0, Number(src.transcodeBytes || 0) || 0);
      const transcodeFiles = Math.max(0, Number(src.transcodeFiles || 0) || 0);
      const resolverEntries = Math.max(0, Number(src.resolverEntries || 0) || 0);
      const radioCacheBytes = Math.max(0, Number(src.radioCacheBytes || 0) || 0);
      const serverListsBytes = Math.max(
        0,
        Number(src.serverListsBytes || 0) || 0
      );
      const validatorCacheBytes = Math.max(
        0,
        Number(src.validatorCacheBytes || 0) || 0
      );
      const computedTotal =
        transcodeBytes +
        radioCacheBytes +
        serverListsBytes +
        validatorCacheBytes;
      const totalBytes =
        src.totalBytes !== undefined && src.totalBytes !== null
          ? Math.max(0, Number(src.totalBytes) || 0)
          : computedTotal;
      const hlsRamBytes = Math.max(0, Number(src.hlsRamBytes || 0) || 0);
      const vodRangeBytes = Math.max(0, Number(src.vodRangeBytes || 0) || 0);
      const localSegBytes = Math.max(0, Number(src.localSegBytes || 0) || 0);
      this.cache = {
        transcodeBytes,
        transcodeFiles,
        resolverEntries,
        radioCacheBytes,
        serverListsBytes,
        validatorCacheBytes,
        totalBytes,
        hlsRamBytes,
        vodRangeBytes,
        localSegBytes,
        ramTotalBytes: hlsRamBytes + vodRangeBytes + localSegBytes,
      };
      this.cacheLoaded = true;
    },
    async getCacheStatus(options = {}) {
      if (this.loading.cacheStatus) return;
      await this.runCacheTask(
        { action: "status" },
        { isStatus: true, silent: options.silent !== false }
      );
    },
    async clearCache(scope = "all_non_validator") {
      if (this.loading.cacheClear) return;
      const cleanScope = [
        "transcode",
        "resolver",
        "all_non_validator",
        "errors",
        "dns",
        "negative",
        "thumbnails",
        "trim_heap",
      ].includes(scope)
        ? scope
        : "all_non_validator";
      this.cacheClearScope = cleanScope;
      await this.runCacheTask(
        { action: "clear", scope: cleanScope },
        { isStatus: false, silent: false }
      );
    },
    async clearTelemetryErrors() {
      this.telemetryErrorFeedback = "";
      await this.clearCache("errors");
    },
    async runCacheTask(payload, options = {}) {
      const isStatus = Boolean(options.isStatus);
      const silent = Boolean(options.silent);
      if (isStatus) {
        this.loading.cacheStatus = true;
      } else {
        this.loading.cacheClear = true;
        this.cacheFeedback = "";
      }
      this.error.manageCache = "";
      const taskAction = "manage-cache";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        (taskResult, taskContext) => {
          console.error(`${taskContext.action} aborted`, taskResult);
          const errMsg = this.$t("error.generic_error");
          this.error.manageCache = errMsg;
          if (!isStatus && payload && payload.scope === "errors") {
            this.telemetryErrorFeedbackKind = "error";
            this.telemetryErrorFeedback = errMsg;
          }
          if (isStatus) {
            this.loading.cacheStatus = false;
            this.cacheLoaded = true;
          } else {
            this.loading.cacheClear = false;
            this.cacheClearScope = "";
          }
        }
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        (_ctx, taskResult) => {
          if (isStatus) {
            this.loading.cacheStatus = false;
          } else {
            this.loading.cacheClear = false;
            this.cacheClearScope = "";
          }
          const out = (taskResult && taskResult.output) || {};
          if (out.ok === false && out.offline) {
            const offMsg = out.error || this.$t("status.cache_offline");
            this.cacheOfflineMessage = offMsg;
            if (!isStatus && payload && payload.scope === "errors") {
              this.telemetryErrorFeedbackKind = "error";
              this.telemetryErrorFeedback = offMsg;
            }
            this.cacheLoaded = true;
            return;
          }
          if (out.ok === false) {
            const errMsg = out.error || this.$t("error.generic_error");
            this.error.manageCache = errMsg;
            if (!isStatus && payload && payload.scope === "errors") {
              this.telemetryErrorFeedbackKind = "error";
              this.telemetryErrorFeedback = errMsg;
            }
            this.cacheLoaded = true;
            return;
          }
          this.cacheOfflineMessage = "";
          this.applyCachePayload(out);
          if (!isStatus) {
            const cleared =
              out.cleared && typeof out.cleared === "object" ? out.cleared : {};
            const activeScope = payload && payload.scope ? payload.scope : "";
            if (activeScope === "errors") {
              if (this.telemetry && typeof this.telemetry === "object") {
                this.telemetry = Object.assign({}, this.telemetry, {
                  recentErrors: [],
                  errorEvents: [],
                  recentErrorCount: 0,
                  errorEventCount: 0,
                });
              }
              this.telemetryExpandedIds = {};
              this.telemetryErrorFeedbackKind = "success";
              this.telemetryErrorFeedback = this.$t("status.tel_err_cleared_ok");
              this.getAnalytics();
            } else if (activeScope === "trim_heap") {
              const heapInfo =
                out.heapTrim && typeof out.heapTrim === "object"
                  ? out.heapTrim
                  : {};
              const rawBefore =
                out.rssBeforeBytes !== undefined
                  ? out.rssBeforeBytes
                  : cleared.rssBeforeBytes !== undefined
                    ? cleared.rssBeforeBytes
                    : heapInfo.rssBeforeBytes;
              const rawAfter =
                out.rssAfterBytes !== undefined
                  ? out.rssAfterBytes
                  : cleared.rssAfterBytes !== undefined
                    ? cleared.rssAfterBytes
                    : heapInfo.rssAfterBytes;
              const rawFreed =
                out.freedBytes !== undefined
                  ? out.freedBytes
                  : cleared.freedBytes !== undefined
                    ? cleared.freedBytes
                    : heapInfo.freedBytes;
              const rssBefore = Number(rawBefore);
              const rssAfter = Number(rawAfter);
              const freed = Number(rawFreed);
              if (
                (rawBefore !== undefined &&
                  Number.isFinite(rssBefore) &&
                  rssBefore > 0) ||
                (rawFreed !== undefined && Number.isFinite(freed) && freed > 0)
              ) {
                const safeBefore =
                  Number.isFinite(rssBefore) && rssBefore > 0 ? rssBefore : 0;
                const safeFreed =
                  Number.isFinite(freed) && freed >= 0
                    ? freed
                    : Number.isFinite(rssAfter) && safeBefore > 0
                      ? Math.max(0, safeBefore - rssAfter)
                      : 0;
                const safeAfter =
                  Number.isFinite(rssAfter) && rssAfter > 0
                    ? rssAfter
                    : Math.max(0, safeBefore - safeFreed);
                this.cacheFeedback = this.$t(
                  "status.cache_trim_heap_feedback_rss",
                  {
                    freed: this.formatBytes(safeFreed),
                    before: this.formatBytes(safeBefore),
                    after: this.formatBytes(safeAfter),
                  }
                );
              } else {
                this.cacheFeedback = this.$t("status.cache_trim_heap_feedback");
              }
              this.getAnalytics();
            } else if (activeScope === "dns") {
              const clearedDns = Math.max(
                0,
                Number(
                  cleared.dnsEntries !== undefined
                    ? cleared.dnsEntries
                    : cleared.dns !== undefined
                      ? cleared.dns
                      : 0
                ) || 0
              );
              this.cacheFeedback = this.$t("status.cache_cleared_dns_feedback", {
                count: clearedDns,
              });
              this.getAnalytics();
            } else if (activeScope === "negative") {
              const clearedNeg = Math.max(
                0,
                Number(
                  cleared.negativeEntries !== undefined
                    ? cleared.negativeEntries
                    : cleared.negativeCacheEntries !== undefined
                      ? cleared.negativeCacheEntries
                      : cleared.negative !== undefined
                        ? cleared.negative
                        : 0
                ) || 0
              );
              this.cacheFeedback = this.$t(
                "status.cache_cleared_negative_feedback",
                {
                  count: clearedNeg,
                }
              );
              this.getAnalytics();
            } else if (activeScope === "thumbnails") {
              const clearedThumbs = Math.max(
                0,
                Number(
                  cleared.thumbnailEntries !== undefined
                    ? cleared.thumbnailEntries
                    : cleared.thumbnails !== undefined
                      ? cleared.thumbnails
                      : 0
                ) || 0
              );
              this.cacheFeedback = this.$t(
                "status.cache_cleared_thumbnails_feedback",
                {
                  count: clearedThumbs,
                }
              );
              this.getAnalytics();
            } else {
              this.cacheFeedback = this.$t("status.cache_cleared_feedback", {
                files: Math.max(0, Number(cleared.transcodeFiles || 0) || 0),
                size: this.formatBytes(cleared.transcodeBytes || 0),
                entries: Math.max(0, Number(cleared.resolverEntries || 0) || 0),
              });
              this.getAnalytics();
            }
          }
        }
      );

      const extra = {
        title: this.$t("action." + taskAction),
        eventId,
      };
      if (silent || isStatus) {
        extra.isNotificationHidden = true;
      } else {
        extra.description = this.$t("common.processing");
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: payload,
          extra,
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.manageCache = this.getErrorMessage(err);
        if (isStatus) {
          this.loading.cacheStatus = false;
          this.cacheLoaded = true;
        } else {
          this.loading.cacheClear = false;
          this.cacheClearScope = "";
        }
      }
    },
    applyValidatorPayload(out) {
      const src =
        out && out.summary && typeof out.summary === "object"
          ? out.summary
          : out || {};
      const breakdown = Array.isArray(src.listsBreakdown)
        ? src.listsBreakdown
            .filter((item) => item && typeof item === "object")
            .map((item) => ({
              listId: String(item.listId || ""),
              title: String(item.title || item.listId || ""),
              total: Math.max(0, Number(item.total || 0) || 0),
              passed: Math.max(0, Number(item.passed || 0) || 0),
              failed: Math.max(0, Number(item.failed || 0) || 0),
              waiting: Math.max(0, Number(item.waiting || 0) || 0),
            }))
        : [];
      this.validator = {
        total: Math.max(0, Number(src.total || 0) || 0),
        passed: Math.max(0, Number(src.passed || 0) || 0),
        failed: Math.max(0, Number(src.failed || 0) || 0),
        waiting: Math.max(0, Number(src.waiting || 0) || 0),
        running: Boolean(src.running),
        enabled: src.enabled !== undefined ? Boolean(src.enabled) : true,
        workers: Math.max(1, Number(src.workers || 2) || 2),
        activeWorkers: Math.max(0, Number(src.activeWorkers || 0) || 0),
        loopState: String(src.loopState || "").trim().toLowerCase(),
        paused: Boolean(src.paused),
        stalled: Boolean(src.stalled),
        hardTimeoutSeconds: Math.max(
          15,
          Number(src.hardTimeoutSeconds || 45) || 45
        ),
        stallThresholdSeconds: Math.max(
          30,
          Number(src.stallThresholdSeconds || 120) || 120
        ),
        checkDelayMs: Math.max(0, Number(src.checkDelayMs || 0) || 0),
        checksPerMinute: Math.max(0, Number(src.checksPerMinute || 0) || 0),
        estimatedRemainingSeconds: Math.max(
          0,
          Number(src.estimatedRemainingSeconds || 0) || 0
        ),
        currentTitle: String(src.currentTitle || ""),
        currentListId: String(src.currentListId || ""),
        currentElapsedSeconds: Math.max(
          0,
          Number(src.currentElapsedSeconds || 0) || 0
        ),
        lastHeartbeatAt: Math.max(0, Number(src.lastHeartbeatAt || 0) || 0),
        lastCompletedAt: Math.max(0, Number(src.lastCompletedAt || 0) || 0),
        checkedThisSession: Math.max(
          0,
          Number(src.checkedThisSession || 0) || 0
        ),
        cachedTotal: Math.max(0, Number(src.cachedTotal || 0) || 0),
        watchdogRestarts: Math.max(0, Number(src.watchdogRestarts || 0) || 0),
        watchdogTimeouts: Math.max(0, Number(src.watchdogTimeouts || 0) || 0),
        lastRestartAt: Math.max(0, Number(src.lastRestartAt || 0) || 0),
        lastRestartReason: String(src.lastRestartReason || ""),
        lastError: String(src.lastError || ""),
        listsBreakdown: breakdown,
      };
      this.validatorLoaded = true;
      this.validatorFetchedAtMs = Date.now();
      this.validatorNowMs = this.validatorFetchedAtMs;
      this.validatorRefreshTickCount = 0;
      if (
        this.validatorReportListId !== "all" &&
        breakdown.length > 0 &&
        !breakdown.some((item) => item.listId === this.validatorReportListId)
      ) {
        this.validatorReportListId = "all";
      }
    },
    selectValidatorReportList(listId) {
      const cleaned = String(listId || "").trim();
      this.validatorReportListId = cleaned || "all";
    },
    async getValidatorStatus(options = {}) {
      if (this.loading.validatorStatus) return;
      await this.runValidatorTask(
        { action: "status" },
        { isStatus: true, silent: options.silent !== false }
      );
    },
    async runValidatorControl(actionName, extraPayload = {}) {
      if (this.loading.validatorAction) return;
      this.validatorActiveAction = actionName;
      await this.runValidatorTask(
        { action: actionName, ...extraPayload },
        { isStatus: false, silent: false }
      );
    },
    async exportValidatorReport(format = "markdown", options = {}) {
      if (this.loading.validatorAction) return;
      const cleanFormat = ["markdown", "csv", "json"].includes(format)
        ? format
        : "markdown";
      const copyToClipboard = Boolean(options.copy);
      this.validatorActiveAction = copyToClipboard
        ? "export-copy"
        : `export-${cleanFormat}`;
      await this.runValidatorTask(
        {
          action: "export-report",
          listId: this.validatorReportListId || "all",
          reportFormat: cleanFormat,
          reportStatus: this.validatorReportStatus || "failed",
          limit: 1000,
          offset: 0,
        },
        {
          isStatus: false,
          silent: false,
          exportFormat: cleanFormat,
          copyToClipboard,
        }
      );
    },
    triggerBrowserDownload(content, filename, mimeType) {
      const blob = new Blob([content], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", filename);
      link.style.display = "none";
      document.body.appendChild(link);
      try {
        link.click();
      } finally {
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
      }
    },
    async copyTextToClipboard(text) {
      const val = String(text || "");
      if (!val) return false;
      if (
        typeof navigator !== "undefined" &&
        navigator.clipboard &&
        typeof navigator.clipboard.writeText === "function"
      ) {
        try {
          await navigator.clipboard.writeText(val);
          return true;
        } catch (_err) {
          // Fallback to hidden textarea + execCommand('copy')
        }
      }
      if (typeof document === "undefined") {
        return false;
      }
      const textarea = document.createElement("textarea");
      textarea.value = val;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.top = "-9999px";
      textarea.style.left = "-9999px";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      let copied = false;
      try {
        copied = Boolean(document.execCommand("copy"));
      } catch (_err) {
        copied = false;
      } finally {
        document.body.removeChild(textarea);
      }
      return copied;
    },
    async handleValidatorExportResult(out, options = {}) {
      const cleanFormat = ["markdown", "csv", "json"].includes(
        options.exportFormat
      )
        ? options.exportFormat
        : String(out.format || "markdown").toLowerCase();
      const copyToClipboard = Boolean(options.copyToClipboard);
      const returnedCount = Number(
        out.returnedCount !== undefined
          ? out.returnedCount
          : Array.isArray(out.items)
            ? out.items.length
            : 0
      );
      const totalMatching = Number(
        out.totalMatching !== undefined ? out.totalMatching : returnedCount
      );
      const truncated = Boolean(out.truncated);
      const extMap = { markdown: "md", csv: "csv", json: "json" };
      const mimeMap = {
        markdown: "text/markdown;charset=utf-8",
        csv: "text/csv;charset=utf-8",
        json: "application/json;charset=utf-8",
      };
      const listSlug =
        String(out.listId || this.validatorReportListId || "all").replace(
          /[^a-zA-Z0-9._-]+/g,
          "-"
        ) || "all";
      const statusSlug = String(
        out.status || this.validatorReportStatus || "failed"
      );
      const filename =
        String(out.filename || "").trim() ||
        `vrvideo-validator-${listSlug}-${statusSlug}.${extMap[cleanFormat] || "txt"}`;
      const mimeType =
        String(out.mimeType || "").trim() ||
        mimeMap[cleanFormat] ||
        "text/plain;charset=utf-8";

      let content = typeof out.content === "string" ? out.content : "";
      if (cleanFormat === "json" && !content) {
        content = JSON.stringify(out, null, 2);
      }

      if (copyToClipboard) {
        if (!content || !content.trim()) {
          this.error.manageValidator = this.$t(
            "status.val_report_empty_clipboard"
          );
          return;
        }
        const copied = await this.copyTextToClipboard(content);
        if (!copied) {
          this.error.manageValidator = this.$t("status.val_report_copy_failed");
          return;
        }
        let msg = this.$t("status.val_report_copied_ok", {
          count: returnedCount,
          total: totalMatching,
        });
        if (truncated) {
          msg +=
            " " +
            this.$t("status.val_report_truncated_notice", {
              count: returnedCount,
              total: totalMatching,
            });
        }
        this.validatorFeedback = msg;
        return;
      }

      this.triggerBrowserDownload(content, filename, mimeType);
      let msg = this.$t("status.val_report_downloaded_ok", {
        count: returnedCount,
        total: totalMatching,
        filename,
      });
      if (truncated) {
        msg +=
          " " +
          this.$t("status.val_report_truncated_notice", {
            count: returnedCount,
            total: totalMatching,
          });
      }
      this.validatorFeedback = msg;
    },
    async runValidatorTask(payload, options = {}) {
      const isStatus = Boolean(options.isStatus);
      const silent = Boolean(options.silent);
      if (isStatus) {
        this.loading.validatorStatus = true;
      } else {
        this.loading.validatorAction = true;
        this.validatorFeedback = "";
      }
      this.error.manageValidator = "";
      const taskAction = "manage-validator";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        (taskResult, taskContext) => {
          console.error(`${taskContext.action} aborted`, taskResult);
          this.error.manageValidator = this.$t("error.generic_error");
          if (isStatus) {
            this.loading.validatorStatus = false;
            this.validatorLoaded = true;
          } else {
            this.loading.validatorAction = false;
            this.validatorActiveAction = "";
          }
        }
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        async (_ctx, taskResult) => {
          if (isStatus) {
            this.loading.validatorStatus = false;
          } else {
            this.loading.validatorAction = false;
            this.validatorActiveAction = "";
          }
          const out = (taskResult && taskResult.output) || {};
          if (out.ok === false && out.offline) {
            this.validatorOfflineMessage =
              out.error || this.$t("status.val_offline");
            this.validatorLoaded = true;
            return;
          }
          if (out.ok === false) {
            this.error.manageValidator =
              out.error || this.$t("error.generic_error");
            this.validatorLoaded = true;
            return;
          }
          this.validatorOfflineMessage = "";
          const act = payload && payload.action;
          const isExportReport = act === "export-report";
          const hasSummaryFields =
            !isExportReport &&
            ((out.summary && typeof out.summary === "object") ||
              out.total !== undefined ||
              out.loopState !== undefined);
          if (hasSummaryFields) {
            this.applyValidatorPayload(out);
          } else {
            this.validatorLoaded = true;
          }

          if (!isStatus) {
            if (isExportReport) {
              await this.handleValidatorExportResult(out, options);
              return;
            }
            const resObj =
              out.batchReport && typeof out.batchReport === "object"
                ? out.batchReport
                : out.result && typeof out.result === "object"
                  ? out.result
                  : out;
            if (act === "sample") {
              this.validatorFeedback = this.$t("status.val_feedback_sample", {
                checked: Number(resObj.checked || 0),
                passed: Number(resObj.passed || 0),
                failed: Number(resObj.failed || 0),
              });
            } else if (act === "recheck-failed") {
              this.validatorFeedback = this.$t("status.val_feedback_recheck", {
                checked: Number(resObj.checked || 0),
                passed: Number(resObj.passed || 0),
                failed: Number(resObj.failed || 0),
              });
            } else if (act === "pause") {
              this.validatorFeedback = this.$t("status.val_feedback_paused");
            } else if (act === "resume") {
              this.validatorFeedback = this.$t("status.val_feedback_resumed");
            } else if (act === "restart") {
              this.validatorFeedback = this.$t("status.val_feedback_restarted");
            }
            if (!hasSummaryFields) {
              this.getValidatorStatus({ silent: true });
            }
          }
        }
      );

      const extra = {
        title: this.$t("action." + taskAction),
        eventId,
      };
      if (silent || isStatus) {
        extra.isNotificationHidden = true;
      } else {
        extra.description = this.$t("common.processing");
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: payload,
          extra,
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.manageValidator = this.getErrorMessage(err);
        if (isStatus) {
          this.loading.validatorStatus = false;
          this.validatorLoaded = true;
        } else {
          this.loading.validatorAction = false;
          this.validatorActiveAction = "";
        }
      }
    },
    async getAnalytics() {
      this.loading.getAnalytics = true;
      this.error.getAnalytics = "";
      this.analyticsOfflineMessage = "";
      const taskAction = "get-analytics";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getAnalyticsAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getAnalyticsCompleted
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
        this.error.getAnalytics = this.getErrorMessage(err);
        this.loading.getAnalytics = false;
      }
    },
    getAnalyticsAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getAnalytics = this.$t("error.generic_error");
      this.loading.getAnalytics = false;
    },
    getAnalyticsCompleted(_taskContext, taskResult) {
      this.loading.getAnalytics = false;
      this.analyticsLoaded = true;
      const out = (taskResult && taskResult.output) || {};
      const emptyBucket = {
        totalResolves: 0,
        cacheHits: 0,
        cacheMisses: 0,
        ytdlpErrors: 0,
        transcodeJobs: 0,
        vocalReduceJobs: 0,
        roomEnqueues: 0,
      };
      this.analytics = {
        today: Object.assign({}, emptyBucket, out.today || {}),
        last7Days: Object.assign({}, emptyBucket, out.last7Days || {}),
        cacheHitRatePct: Number(out.cacheHitRatePct || 0) || 0,
        ytdlpErrorRatePct: Number(out.ytdlpErrorRatePct || 0) || 0,
        sources: Object.assign(emptyAnalyticsSources(), out.sources || {}),
      };
      if (out.telemetry && typeof out.telemetry === "object") {
        const recentErrors = Array.isArray(out.telemetry.recentErrors)
          ? out.telemetry.recentErrors
          : [];
        const errorEvents = Array.isArray(out.telemetry.errorEvents)
          ? out.telemetry.errorEvents
          : [];
        const rawCaches =
          out.telemetry.caches && typeof out.telemetry.caches === "object"
            ? out.telemetry.caches
            : {};
        const rawThumbs =
          rawCaches.thumbnails && typeof rawCaches.thumbnails === "object"
            ? rawCaches.thumbnails
            : {};
        const normalizedCaches = Object.assign({}, rawCaches, {
          thumbnails: {
            entries: Math.max(0, Number(rawThumbs.entries || 0) || 0),
            bytes: Math.max(0, Number(rawThumbs.bytes || 0) || 0),
            hotRamBytes: Math.max(0, Number(rawThumbs.hotRamBytes || 0) || 0),
            pillowConversions: Math.max(
              0,
              Number(rawThumbs.pillowConversions || 0) || 0
            ),
            ffmpegConversions: Math.max(
              0,
              Number(rawThumbs.ffmpegConversions || 0) || 0
            ),
            cooldownSkips: Math.max(
              0,
              Number(rawThumbs.cooldownSkips || 0) || 0
            ),
            negCacheHits: Math.max(
              0,
              Number(rawThumbs.negCacheHits || 0) || 0
            ),
            diskHydrated: Math.max(
              0,
              Number(rawThumbs.diskHydrated || 0) || 0
            ),
          },
        });
        this.telemetry = Object.assign({}, out.telemetry, {
          caches: normalizedCaches,
          recentErrors,
          errorEvents,
        });
        if (recentErrors.length === 0 && errorEvents.length === 0) {
          this.telemetryExpandedIds = {};
        }
      } else {
        this.telemetry = null;
        this.telemetryExpandedIds = {};
      }
      if (out.ok === false && out.offline) {
        this.analyticsOfflineMessage =
          out.error || this.$t("status.analytics_offline");
      } else if (out.ok === false && out.error) {
        this.error.getAnalytics = out.error;
      }
    },
    formatErrorPlatform(platform) {
      const clean = String(platform || "").trim();
      if (!clean) return "";
      const lower = clean.toLowerCase();
      if (lower === "pc") return "PC";
      if (lower === "android") return "Android";
      if (lower === "ios") return "iOS";
      if (lower === "quest") return "Quest";
      return clean;
    },
    normalizeTelemetryErrorItem(raw, mode, idx) {
      const src = raw && typeof raw === "object" ? raw : {};
      const statusCode = Math.max(
        0,
        Math.round(Number(src.statusCode || 0) || 0)
      );
      const upstreamStatus = Math.max(
        0,
        Math.round(Number(src.upstreamStatus || 0) || 0)
      );
      const source = String(src.source || "backend").trim() || "backend";
      const severity = String(src.severity || "").trim().toLowerCase();
      const method = String(src.method || "").trim().toUpperCase();
      const route = String(src.route || "").trim();
      const host = String(src.host || "").trim();
      const targetUrl = String(src.targetUrl || "").trim();
      const platform = String(src.platform || "").trim();
      const platformLabel = this.formatErrorPlatform(platform);
      const routeDisplay = method && route ? `${method} ${route}` : route;
      const rawDur = Number(src.durationMs);
      const durationMs = Number.isFinite(rawDur) && rawDur > 0 ? rawDur : 0;
      const errorType = String(src.errorType || "").trim();
      const message = String(src.message || "").trim() || "-";
      const detail = String(src.detail || "").trim();
      const traceback = String(src.traceback || "").trim();
      const hint = String(src.hint || "").trim();
      const count = Math.max(1, Math.round(Number(src.count || 1) || 1));
      const firstSeenUnix = Math.max(0, Number(src.firstSeenUnix || 0) || 0);
      const lastSeenUnix = Math.max(0, Number(src.lastSeenUnix || 0) || 0);
      const timestampUnix = Math.max(
        0,
        Number(src.timestampUnix || lastSeenUnix || firstSeenUnix || 0) || 0
      );
      const rawId =
        src.id !== undefined && src.id !== null ? String(src.id).trim() : "";
      const prefix = mode === "timeline" ? "ev" : "grp";
      const uiKey = rawId
        ? `${prefix}:${rawId}`
        : mode === "timeline"
          ? `${prefix}:${timestampUnix}:${source}:${statusCode}:${host}:${idx}`
          : `${prefix}:${source}:${statusCode}:${host}:${message}:${firstSeenUnix || idx}`;

      return {
        id: rawId,
        severity,
        source,
        statusCode,
        upstreamStatus,
        host,
        targetUrl,
        method,
        route,
        routeDisplay,
        platform,
        platformLabel,
        durationMs,
        errorType,
        message,
        detail,
        traceback,
        hint,
        count,
        firstSeenUnix,
        lastSeenUnix,
        timestampUnix,
        _uiKey: uiKey,
      };
    },
    matchesTelemetryErrorFilter(item, filterId) {
      if (!filterId || filterId === "all") return true;
      const code = Number((item && item.statusCode) || 0);
      const up = Number((item && item.upstreamStatus) || 0);
      const src = String((item && item.source) || "")
        .trim()
        .toLowerCase();
      if (filterId === "5xx") {
        return code >= 500 || up >= 500;
      }
      if (filterId === "4xx") {
        return (code >= 400 && code < 500) || (up >= 400 && up < 500);
      }
      if (filterId === "hls") {
        return src === "hls-proxy" || src === "hls_proxy" || src.startsWith("hls");
      }
      if (filterId === "stream") {
        return (
          src === "stream-proxy" ||
          src === "vod-range-proxy" ||
          src === "live-audio-fanout" ||
          src.startsWith("stream") ||
          src.startsWith("vod") ||
          src.startsWith("live-audio")
        );
      }
      if (filterId === "ytdlp") {
        return (
          src === "yt-dlp" ||
          src === "ytdlp" ||
          src === "resolver" ||
          src.startsWith("resolver:") ||
          src.includes("yt-dlp") ||
          src.includes("ytdlp")
        );
      }
      return true;
    },
    matchesTelemetryErrorSearch(item, rawQuery) {
      const q = String(rawQuery || "")
        .trim()
        .toLowerCase();
      if (!q) return true;
      const tokens = q.split(/\s+/).filter(Boolean);
      if (!tokens.length) return true;
      const haystack = [
        item.host,
        item.route,
        item.method,
        item.targetUrl,
        item.message,
        item.detail,
        item.errorType,
        item.source,
        item.platform,
        item.platformLabel,
        item.hint,
        item.statusCode > 0 ? `http ${item.statusCode}` : "",
        item.upstreamStatus > 0 ? `upstream ${item.upstreamStatus}` : "",
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return tokens.every((tok) => haystack.includes(tok));
    },
    isErrorExpanded(item) {
      if (!item || !item._uiKey) return false;
      return Boolean(this.telemetryExpandedIds[item._uiKey]);
    },
    toggleTelemetryError(item) {
      if (!item || !item._uiKey) return;
      const key = item._uiKey;
      if (this.telemetryExpandedIds[key]) {
        this.$delete(this.telemetryExpandedIds, key);
      } else {
        this.$set(this.telemetryExpandedIds, key, true);
      }
    },
    resetTelemetryErrorFilters() {
      this.telemetryErrorFilter = "all";
      this.telemetryErrorSearch = "";
    },
    errorStatusPillClass(item) {
      const code = Number((item && item.statusCode) || 0);
      const sev = String((item && item.severity) || "").toLowerCase();
      if (code >= 500 || sev === "critical") {
        return "tel-pill-err";
      }
      if ((code >= 400 && code < 500) || sev === "warning" || sev === "warn") {
        return "tel-pill-warn";
      }
      if (sev === "info") {
        return "idle";
      }
      return "tel-pill-err";
    },
    errorCardSeverityClass(item) {
      const code = Number((item && item.statusCode) || 0);
      const sev = String((item && item.severity) || "").toLowerCase();
      if (code >= 500 || sev === "critical") {
        return "tel-error-card-5xx";
      }
      if ((code >= 400 && code < 500) || sev === "warning" || sev === "warn") {
        return "tel-error-card-4xx";
      }
      return "tel-error-card-5xx";
    },
    formatExactTime(unixSec) {
      const ts = Number(unixSec || 0);
      if (!Number.isFinite(ts) || ts <= 0) return "-";
      const d = new Date(ts * 1000);
      if (Number.isNaN(d.getTime())) return "-";
      const pad = (n) => (n < 10 ? "0" + n : String(n));
      return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
    },
    formatExactDateTime(unixSec) {
      const ts = Number(unixSec || 0);
      if (!Number.isFinite(ts) || ts <= 0) return "-";
      const d = new Date(ts * 1000);
      if (Number.isNaN(d.getTime())) return "-";
      const pad = (n) => (n < 10 ? "0" + n : String(n));
      return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
    },
    formatDurationMs(rawMs) {
      const ms = Number(rawMs || 0);
      if (!Number.isFinite(ms) || ms <= 0) return "-";
      if (ms < 10) return `${ms.toFixed(1)} ms`;
      return `${Math.round(ms)} ms`;
    },
    buildTelemetryErrorsMarkdown(items) {
      const isTimeline = this.telemetryErrorView === "timeline";
      const lines = [
        "# VR-Video Diagnostic Error Log",
        "",
        `- **Instance:** ${this.instanceName || "vrvideo"}`,
        `- **Exported:** ${this.formatExactDateTime(Date.now() / 1000)}`,
        `- **View:** ${isTimeline ? "Timeline" : "Grouped"} (${items.length} shown / ${this.activeTelemetryErrorList.length} total)`,
        `- **Filter:** ${this.telemetryErrorFilter || "all"}${this.telemetryErrorSearch ? ` · Search: \`${this.telemetryErrorSearch}\`` : ""}`,
        "",
      ];
      items.forEach((item, idx) => {
        const statusLabel =
          item.statusCode > 0
            ? `HTTP ${item.statusCode}`
            : (item.severity || "ERR").toUpperCase();
        const upstreamPart =
          item.upstreamStatus && item.upstreamStatus !== item.statusCode
            ? ` (Upstream ${item.upstreamStatus})`
            : "";
        const metaParts = [`\`${item.source}\``];
        if (item.platformLabel) metaParts.push(item.platformLabel);
        if (item.host) metaParts.push(`\`${item.host}\``);
        lines.push(
          `## ${idx + 1}. [${statusLabel}]${upstreamPart} ${metaParts.join(" · ")}`
        );
        lines.push(`- **Message:** ${item.message}`);
        if (isTimeline) {
          lines.push(
            `- **Timestamp:** ${this.formatExactDateTime(item.timestampUnix)}`
          );
        } else {
          lines.push(
            `- **Count:** ×${item.count} · **First Seen:** ${this.formatExactDateTime(item.firstSeenUnix)} · **Last Seen:** ${this.formatExactDateTime(item.lastSeenUnix)}`
          );
        }
        const extraMeta = [];
        if (item.durationMs > 0) {
          extraMeta.push(`**Duration:** ${this.formatDurationMs(item.durationMs)}`);
        }
        if (item.errorType) {
          extraMeta.push(`**Error Type:** \`${item.errorType}\``);
        }
        if (extraMeta.length) {
          lines.push(`- ${extraMeta.join(" · ")}`);
        }
        if (item.routeDisplay) {
          lines.push(`- **Route:** \`${item.routeDisplay}\``);
        }
        if (item.targetUrl) {
          lines.push(`- **Target URL (redacted):** \`${item.targetUrl}\``);
        }
        if (item.detail && item.detail.trim() !== (item.message || "").trim()) {
          lines.push(`- **Detail:** ${item.detail}`);
        }
        if (item.hint) {
          lines.push(`- **Diagnostic Hint:** ${item.hint}`);
        }
        if (item.traceback) {
          lines.push("- **Stack Trace:**");
          lines.push("```text");
          lines.push(item.traceback);
          lines.push("```");
        }
        lines.push("");
      });
      return lines.join("\n").trim() + "\n";
    },
    async copyTelemetryErrorsMarkdown() {
      const items = this.filteredTelemetryErrors;
      if (!items.length) {
        this.telemetryErrorFeedbackKind = "warning";
        this.telemetryErrorFeedback = this.$t("status.tel_err_nothing_to_export");
        return;
      }
      const md = this.buildTelemetryErrorsMarkdown(items);
      const copied = await this.copyTextToClipboard(md);
      if (!copied) {
        this.telemetryErrorFeedbackKind = "error";
        this.telemetryErrorFeedback = this.$t("status.tel_err_copy_failed");
        return;
      }
      this.telemetryErrorFeedbackKind = "success";
      this.telemetryErrorFeedback = this.$t("status.tel_err_copied_ok", {
        count: items.length,
      });
    },
    exportTelemetryErrorsJson() {
      const items = this.filteredTelemetryErrors;
      if (!items.length) {
        this.telemetryErrorFeedbackKind = "warning";
        this.telemetryErrorFeedback = this.$t("status.tel_err_nothing_to_export");
        return;
      }
      const now = new Date();
      const pad = (n) => (n < 10 ? "0" + n : String(n));
      const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
      const viewSlug =
        this.telemetryErrorView === "timeline" ? "timeline" : "grouped";
      const filename = `vrvideo-errors-${viewSlug}-${stamp}.json`;
      const stripUiFields = (list) =>
        list.map((entry) => {
          const copy = Object.assign({}, entry);
          delete copy._uiKey;
          delete copy.platformLabel;
          delete copy.routeDisplay;
          return copy;
        });
      const payload = {
        exportedAt: now.toISOString(),
        instance: this.instanceName || "vrvideo",
        view: this.telemetryErrorView,
        filter: this.telemetryErrorFilter,
        search: this.telemetryErrorSearch || "",
        groupedCount: this.telemetryRecentErrors.length,
        timelineCount: this.telemetryErrorEvents.length,
        filteredCount: items.length,
        items: stripUiFields(items),
        recentErrors: stripUiFields(this.telemetryRecentErrors),
        errorEvents: stripUiFields(this.telemetryErrorEvents),
      };
      const content = JSON.stringify(payload, null, 2);
      this.triggerBrowserDownload(
        content,
        filename,
        "application/json;charset=utf-8"
      );
      this.telemetryErrorFeedbackKind = "success";
      this.telemetryErrorFeedback = this.$t("status.tel_err_exported_ok", {
        count: items.length,
        filename,
      });
    },
    formatRoomDisplay(roomId) {
      const n = Math.max(1, Number(roomId || 0) + 1);
      return "Room " + (n < 10 ? "0" + n : String(n));
    },
    formatRelativeUnix(unixSec) {
      const ts = Number(unixSec || 0);
      if (!Number.isFinite(ts) || ts <= 0) return "-";
      const age = Math.max(0, Math.round(Date.now() / 1000 - ts));
      return this.$t("status.tel_ago", { time: this.formatDurationShort(age) });
    },
    formatDurationShort(totalSeconds) {
      const secs = Math.max(0, Math.round(Number(totalSeconds) || 0));
      if (secs < 60) {
        return this.$t("status.time_seconds", { count: secs });
      }
      const totalMins = Math.floor(secs / 60);
      if (totalMins < 60) {
        return this.$t("status.time_minutes", { count: totalMins });
      }
      const hours = Math.floor(totalMins / 60);
      const remMins = totalMins % 60;
      return this.$t("status.time_hours_minutes", { hours, minutes: remMins });
    },
    getElapsedSinceRoomsFetchSeconds() {
      if (!this.roomsFetchedAtMs) {
        return 0;
      }
      return Math.max(0, Math.floor((this.roomsNowMs - this.roomsFetchedAtMs) / 1000));
    },
    getRemainingClearSeconds(rm) {
      if (!rm || typeof rm.autoClearInSeconds !== "number" || !Number.isFinite(rm.autoClearInSeconds)) {
        return null;
      }
      return Math.max(0, Math.round(rm.autoClearInSeconds) - this.getElapsedSinceRoomsFetchSeconds());
    },
    isAutoClearImminent(rm) {
      if (!rm || rm.worldConnected) {
        return false;
      }
      const rem = this.getRemainingClearSeconds(rm);
      return rem !== null && rem <= 180;
    },
    formatRoomConnection(rm) {
      if (rm && rm.worldConnected) {
        if (
          typeof rm.lastPollAgoSeconds === "number" &&
          Number.isFinite(rm.lastPollAgoSeconds)
        ) {
          return this.$t("status.room_connected_ago", {
            seconds: Math.max(0, Math.round(rm.lastPollAgoSeconds)),
          });
        }
        return this.$t("status.room_connected");
      }
      if (rm && (rm.autoClearReason === "web_only" || rm.everPolled === false)) {
        return this.$t("status.room_web_only");
      }
      if (
        rm &&
        typeof rm.lastPollAgoSeconds === "number" &&
        Number.isFinite(rm.lastPollAgoSeconds)
      ) {
        const agoSecs = Math.max(0, Math.round(rm.lastPollAgoSeconds) + this.getElapsedSinceRoomsFetchSeconds());
        return this.$t("status.room_idle_ago", {
          time: this.formatDurationShort(agoSecs),
        });
      }
      return this.$t("status.room_idle");
    },
    formatRoomAutoClear(rm) {
      if (!rm) {
        return "";
      }
      if (rm.worldConnected) {
        const mins = Math.max(1, Math.round(Number(rm.abandonedClearMinutes || 15) || 15));
        return this.$t("status.room_autoclear_after_leave", { minutes: mins });
      }
      const rem = this.getRemainingClearSeconds(rm);
      if (rem === null) {
        return "";
      }
      if (rem <= 0) {
        return this.$t("status.room_autoclear_pending");
      }
      return this.$t("status.room_autoclear_in", {
        time: this.formatDurationShort(rem),
      });
    },
    async listActiveRooms() {
      this.loading.manageRooms = true;
      this.error.manageRooms = "";
      this.roomsOfflineMessage = "";
      const taskAction = "manage-rooms";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.listActiveRoomsAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.listActiveRoomsCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: { action: "list" },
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
        this.error.manageRooms = this.getErrorMessage(err);
        this.loading.manageRooms = false;
      }
    },
    listActiveRoomsAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.manageRooms = this.$t("error.generic_error");
      this.loading.manageRooms = false;
    },
    listActiveRoomsCompleted(_taskContext, taskResult) {
      this.loading.manageRooms = false;
      const out = (taskResult && taskResult.output) || {};
      if (out.ok === false && out.offline) {
        this.activeRooms = [];
        this.roomsOfflineMessage =
          out.error || this.$t("status.rooms_backend_offline");
        return;
      }
      if (out.ok === false) {
        this.error.manageRooms = out.error || this.$t("error.generic_error");
        return;
      }
      this.activeRooms = Array.isArray(out.rooms) ? out.rooms : [];
      this.roomsFetchedAtMs = Date.now();
      this.roomsNowMs = this.roomsFetchedAtMs;
    },
    async clearActiveRoom(roomId) {
      this.loading.clearRoom = true;
      this.error.manageRooms = "";
      this.roomsMessage = "";
      const taskAction = "manage-rooms";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.clearActiveRoomAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        (_ctx, taskResult) => this.clearActiveRoomCompleted(roomId, taskResult)
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: { action: "clear", room: Number(roomId) },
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
        this.error.manageRooms = this.getErrorMessage(err);
        this.loading.clearRoom = false;
      }
    },
    clearActiveRoomAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.manageRooms = this.$t("error.generic_error");
      this.loading.clearRoom = false;
    },
    clearActiveRoomCompleted(roomId, taskResult) {
      this.loading.clearRoom = false;
      const out = (taskResult && taskResult.output) || {};
      if (out.ok === false) {
        this.error.manageRooms = out.error || this.$t("error.generic_error");
        return;
      }
      this.roomsMessage = this.$t("status.room_cleared", {
        room: this.formatRoomDisplay(roomId),
        count: Number(out.cleared || 0),
      });
      this.listActiveRooms();
    },
    openRoomShutdownPanel(rm) {
      this.error.manageRooms = "";
      this.roomsMessage = "";
      this.roomActionPanel = {
        mode: "shutdown",
        room: Number(rm.room),
        reason: String(rm.roomShutdownReason || ""),
      };
    },
    openRoomStaffPanel(rm) {
      this.error.manageRooms = "";
      this.roomsMessage = "";
      const list = Array.isArray(rm.adminRoomStaff) ? rm.adminRoomStaff : [];
      this.roomActionPanel = {
        mode: "staff",
        room: Number(rm.room),
        staffText: list.join("\n"),
      };
    },
    async confirmRoomShutdown() {
      if (!this.roomActionPanel || this.roomActionPanel.mode !== "shutdown") return;
      const roomId = Number(this.roomActionPanel.room);
      const reason = String(this.roomActionPanel.reason || "").trim().slice(0, 160);
      await this.runRoomModAction(
        { action: "shutdown", room: roomId, reason },
        () => {
          this.roomActionPanel = null;
          this.roomsMessage = this.$t("status.room_shutdown_ok", {
            room: this.formatRoomDisplay(roomId),
          });
        }
      );
    },
    async reopenActiveRoom(roomId) {
      const rid = Number(roomId);
      await this.runRoomModAction(
        { action: "reopen", room: rid },
        () => {
          if (this.roomActionPanel && Number(this.roomActionPanel.room) === rid) {
            this.roomActionPanel = null;
          }
          this.roomsMessage = this.$t("status.room_reopened_ok", {
            room: this.formatRoomDisplay(rid),
          });
        }
      );
    },
    async confirmRoomAdminStaff() {
      if (!this.roomActionPanel || this.roomActionPanel.mode !== "staff") return;
      const roomId = Number(this.roomActionPanel.room);
      const seen = new Set();
      const staff = [];
      for (const rawLine of String(this.roomActionPanel.staffText || "").split(/\r?\n/)) {
        const cleaned = rawLine.trim().slice(0, 64);
        if (!cleaned) continue;
        const key = cleaned.toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        staff.push(cleaned);
        if (staff.length >= 32) break;
      }
      await this.runRoomModAction(
        { action: "staff", room: roomId, staff },
        () => {
          this.roomActionPanel = null;
          this.roomsMessage = this.$t("status.room_admin_staff_ok", {
            room: this.formatRoomDisplay(roomId),
            count: staff.length,
          });
        }
      );
    },
    async runRoomModAction(data, onSuccess) {
      this.loading.roomAction = true;
      this.error.manageRooms = "";
      this.roomsMessage = "";
      const taskAction = "manage-rooms";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (taskResult, taskContext) => {
        console.error(`${taskContext.action} aborted`, taskResult);
        this.error.manageRooms = this.$t("error.generic_error");
        this.loading.roomAction = false;
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, (_ctx, taskResult) => {
        this.loading.roomAction = false;
        const out = (taskResult && taskResult.output) || {};
        if (out.ok === false) {
          this.error.manageRooms = out.error || this.$t("error.generic_error");
          return;
        }
        onSuccess(out);
        this.listActiveRooms();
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
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.manageRooms = this.getErrorMessage(err);
        this.loading.roomAction = false;
      }
    },
    openPublicPortal() {
      if (this.config && this.config.app_url) {
        window.open(this.config.app_url, "_blank", "noopener");
      }
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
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
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(_taskContext, taskResult) {
      this.status = taskResult.output || {};
      this.loading.getStatus = false;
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
      this.config = taskResult.output || {};
      this.loading.getConfiguration = false;
    },
    async triggerYtdlpUpdate() {
      this.loading.updateYtdlp = true;
      this.error.updateYtdlp = "";
      this.updateMessage = "";
      const taskAction = "update-ytdlp";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.updateYtdlpAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.updateYtdlpCompleted
      );

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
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
        this.error.updateYtdlp = this.getErrorMessage(err);
        this.loading.updateYtdlp = false;
      }
    },
    updateYtdlpAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.updateYtdlp = this.$t("error.generic_error");
      this.loading.updateYtdlp = false;
    },
    updateYtdlpCompleted(_taskContext, taskResult) {
      this.loading.updateYtdlp = false;
      const out = (taskResult && taskResult.output) || {};
      this.updateMessage = out.currentVersion
        ? `yt-dlp: ${out.previousVersion} -> ${out.currentVersion}`
        : this.$t("status.ytdlp_updated");
    },
    async listBackupRepositories() {
      this.loading.listBackupRepositories = true;
      this.error.listBackupRepositories = "";
      const taskAction = "list-backup-repositories";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.listBackupRepositoriesAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.listBackupRepositoriesCompleted
      );

      const res = await to(
        this.createClusterTaskForApp({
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
        this.error.listBackupRepositories = this.getErrorMessage(err);
        this.loading.listBackupRepositories = false;
      }
    },
    listBackupRepositoriesAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.listBackupRepositories = this.$t("error.generic_error");
      this.loading.listBackupRepositories = false;
    },
    listBackupRepositoriesCompleted(_taskContext, taskResult) {
      const repos =
        (taskResult && taskResult.output && taskResult.output.repositories) || [];
      this.backupRepositories = repos.sort(this.sortByProperty("name"));
      this.loading.listBackupRepositories = false;
      this.listBackups();
    },
    async listBackups() {
      this.loading.listBackups = true;
      this.error.listBackups = "";
      const taskAction = "list-backups";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.listBackupsAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.listBackupsCompleted
      );

      const res = await to(
        this.createClusterTaskForApp({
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
        this.error.listBackups = this.getErrorMessage(err);
        this.loading.listBackups = false;
      }
    },
    listBackupsAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.listBackups = this.$t("error.generic_error");
      this.loading.listBackups = false;
    },
    listBackupsCompleted(_taskContext, taskResult) {
      const backups =
        (taskResult && taskResult.output && taskResult.output.backups) || [];
      backups.sort(this.sortByProperty("name"));
      for (const backup of backups) {
        const repo = this.backupRepositories.find(
          (r) => r.id == backup.repository
        );
        if (repo) {
          backup.repoName = repo.name;
        }
      }
      this.backups = backups;
      this.loading.listBackups = false;
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.break-word {
  word-wrap: break-word;
  max-width: 30vw;
}

.card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-03;
  justify-content: center;
  margin-top: $spacing-04;
}

.rooms-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.room-cell-main {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.room-pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 0.75rem;
  font-weight: 600;
  background: #393939;
  color: #f4f4f4;
}

.room-pill.connected {
  background: #198038;
  color: #ffffff;
}

.room-pill.idle {
  background: #525252;
  color: #e0e0e0;
}

.room-pill.label {
  background: #0043ce;
  color: #ffffff;
}

.room-pill.pin {
  background: #8e6a00;
  color: #ffffff;
}

.room-pill.branding-custom {
  background: #6929c4;
  color: #ffffff;
}

.room-pill.branding-none {
  background: #393939;
  color: #c6c6c6;
  border: 1px solid #6f6f6f;
}

.room-pill.autodj-active {
  background: #007d79;
  color: #ffffff;
}

.room-pill.autodj-off {
  background: #393939;
  color: #c6c6c6;
  border: 1px solid #6f6f6f;
}

.room-pill.room-shutdown {
  background: #da1e28;
  color: #ffffff;
}

.room-pill.admin-staff {
  background: #0f62fe;
  color: #ffffff;
}

.room-shutdown-reason {
  display: block;
  width: 100%;
  font-size: 0.78rem;
  color: #ff8389;
  margin-top: 2px;
}

.room-actions-cell {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-02;
  align-items: center;
}

.room-action-panel {
  margin-top: $spacing-04;
  padding: $spacing-04;
  border: 1px solid #525252;
  background: #161616;
}

.room-action-panel-btns {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-03;
  align-items: center;
}

.hint-text {
  color: #c6c6c6;
  font-size: 0.85rem;
  line-height: 1.4;
}

.mg-top-sm {
  margin-top: $spacing-03;
}

.room-status-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
}

.room-clear-meta {
  font-size: 0.75rem;
  color: #525252;
}

.room-clear-meta.imminent {
  color: #8e6a00;
  font-weight: 600;
}

.room-latest-title {
  color: #c6c6c6;
  font-size: 0.84rem;
}

.mg-bottom-sm {
  margin-bottom: $spacing-04;
}

.analytics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: $spacing-04;
  margin-bottom: $spacing-05;
}

.analytics-kpi {
  padding: $spacing-04;
  border: 1px solid #525252;
  background: #262626;
}

.analytics-kpi.kpi-warn {
  border-color: #f1c21b;
}

.analytics-kpi-label {
  font-size: 0.8rem;
  color: #c6c6c6;
  margin-bottom: $spacing-02;
}

.analytics-kpi-value {
  font-size: 1.65rem;
  font-weight: 600;
  color: #f4f4f4;
  line-height: 1.2;
}

.analytics-kpi-sub {
  font-size: 0.78rem;
  color: #a8a8a8;
  margin-top: $spacing-02;
}

.analytics-sources-wrap {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-03;
}

.analytics-sources-label {
  font-size: 0.82rem;
  font-weight: 600;
  color: #c6c6c6;
}

.analytics-sources {
  display: flex;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.analytics-privacy-note {
  font-size: 0.78rem;
  color: #a8a8a8;
  margin-top: $spacing-02;
}

.val-header-title-wrap {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.val-header-actions {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.val-pill-running {
  background: #198038;
  color: #ffffff;
}

.val-pill-paused {
  background: #f1c21b;
  color: #161616;
}

.val-pill-stalled {
  background: #da1e28;
  color: #ffffff;
}

.val-pill-idle {
  background: #007d79;
  color: #ffffff;
}

.val-pill-disabled {
  background: #393939;
  color: #c6c6c6;
  border: 1px solid #6f6f6f;
}

.val-pill-workers {
  background: #0043ce;
  color: #ffffff;
}

.val-pill-watchdog-ok {
  background: #393939;
  color: #a7f0ba;
  border: 1px solid #24a148;
}

.val-pill-elapsed {
  background: #0f62fe;
  color: #ffffff;
}

.val-kpi-pass {
  color: #42be65;
}

.val-kpi-fail {
  color: #ff8389;
}

.val-progress-wrap {
  margin-bottom: $spacing-04;
}

.val-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: $spacing-02;
  font-size: 0.82rem;
  color: #c6c6c6;
}

.val-progress-pct {
  font-weight: 600;
  color: #f4f4f4;
}

.val-progress-track {
  width: 100%;
  height: 8px;
  background: #393939;
  border-radius: 4px;
  overflow: hidden;
}

.val-progress-fill {
  height: 100%;
  background: #0f62fe;
  transition: width 0.35s ease;
}

.val-progress-fill.val-progress-running {
  background: #24a148;
}

.val-progress-fill.val-progress-paused {
  background: #f1c21b;
}

.val-progress-fill.val-progress-stalled {
  background: #da1e28;
}

.val-progress-fill.val-progress-disabled {
  background: #6f6f6f;
}

.val-live-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-03;
  flex-wrap: wrap;
  padding: $spacing-03 $spacing-04;
  background: #161616;
  border: 1px solid #393939;
  margin-bottom: $spacing-04;
}

.val-live-current {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
  min-width: 0;
}

.val-live-label {
  font-size: 0.8rem;
  color: #a8a8a8;
}

.val-live-stream {
  color: #f4f4f4;
  font-size: 0.86rem;
  word-break: break-word;
}

.val-live-meta {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
  font-size: 0.78rem;
  color: #a8a8a8;
}

.val-catalog-warn {
  background: #8e6a00;
  color: #ffffff;
}

.val-catalog-chip-btn {
  border: 1px solid transparent;
  cursor: pointer;
  transition: transform 0.12s ease, box-shadow 0.12s ease, border-color 0.12s ease;
}

.val-catalog-chip-btn:hover {
  border-color: #f4f4f4;
  transform: translateY(-1px);
}

.val-catalog-chip-btn:focus-visible {
  outline: 2px solid #ffffff;
  outline-offset: 2px;
}

.val-catalog-chip-active {
  border-color: #ffffff;
  box-shadow: 0 0 0 2px #0f62fe;
}

.val-report-panel {
  margin-top: $spacing-04;
  padding: $spacing-04;
  background: #161616;
  border: 1px solid #393939;
}

.val-report-header {
  margin-bottom: $spacing-03;
}

.val-report-heading {
  display: block;
  font-size: 0.88rem;
  font-weight: 600;
  color: #f4f4f4;
  margin-bottom: $spacing-01;
}

.val-report-hint {
  margin: 0;
  font-size: 0.8rem;
}

.val-report-controls {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: $spacing-04;
  margin-bottom: $spacing-03;
}

.val-report-select {
  min-width: 0;
}

.val-report-actions {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.val-controls-bar {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-top: $spacing-04;
  padding-top: $spacing-04;
  border-top: 1px solid #393939;
}

.maint-card {
  border-left: 4px solid #525252;
}

.maint-card-active {
  border-left: 4px solid #f1c21b;
  background: rgba(241, 194, 27, 0.06);
}

.maint-strip-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: $spacing-04;
  flex-wrap: wrap;
}

.maint-strip-meta {
  flex: 1 1 360px;
  min-width: 0;
}

.maint-title-row {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-02;
}

.maint-pill-active {
  background: #f1c21b;
  color: #161616;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.maint-pill-autoclear {
  background: #007d79;
  color: #ffffff;
}

.maint-subtitle {
  margin: 0;
}

.maint-active-message {
  color: #f4f4f4;
  font-size: 0.92rem;
  line-height: 1.45;
  margin-top: $spacing-02;
  padding: $spacing-02 $spacing-03;
  background: #161616;
  border-left: 3px solid #f1c21b;
  word-break: break-word;
}

.maint-active-meta {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-top: $spacing-02;
}

.maint-expire-text {
  font-size: 0.84rem;
  font-weight: 600;
  color: #f1c21b;
}

.maint-propagation-hint {
  margin-top: $spacing-02;
  margin-bottom: 0;
  font-size: 0.8rem;
  color: #c6c6c6;
}

.maint-strip-actions {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.maint-editor {
  margin-top: $spacing-04;
  padding-top: $spacing-04;
  border-top: 1px solid #393939;
}

.maint-presets-row {
  margin-bottom: $spacing-03;
}

.maint-presets-label {
  display: block;
  font-size: 0.8rem;
  font-weight: 600;
  color: #c6c6c6;
  margin-bottom: $spacing-02;
}

.maint-presets-btns {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-02;
}

.maint-english-hint {
  margin-top: $spacing-02;
  margin-bottom: $spacing-03;
}

.maint-editor-controls {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: $spacing-04;
  align-items: end;
  margin-bottom: $spacing-03;
}

.maint-expire-select {
  max-width: 280px;
}

.maint-editor-actions {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-03;
  align-items: center;
}

.cache-pill-total {
  background: #0043ce;
  color: #ffffff;
}

.cache-preserve-note {
  margin-top: $spacing-03;
  margin-bottom: 0;
}

.tel-pill-ok {
  background: #198038;
  color: #ffffff;
}

.tel-pill-err {
  background: #da1e28;
  color: #ffffff;
}

.tel-pill-warn {
  background: #f1c21b;
  color: #161616;
}

.tel-pill-upstream {
  background: #491d8b;
  color: #e8daff;
}

.tel-pill-platform {
  background: #262626;
  color: #d0e2ff;
  border: 1px solid #4589ff;
}

.tel-latency-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 4px;
  font-size: 0.78rem;
}

.tel-latency-row {
  display: flex;
  justify-content: space-between;
  gap: $spacing-02;
  color: #c6c6c6;
}

.tel-latency-val {
  font-family: monospace;
  color: #f4f4f4;
}

.tel-errors-section {
  margin-top: $spacing-04;
  padding-top: $spacing-03;
  border-top: 1px solid #393939;
}

.tel-errors-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-03;
}

.tel-errors-actions {
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
}

.tel-view-toggle {
  display: inline-flex;
  border: 1px solid #525252;
  border-radius: 4px;
  overflow: hidden;
  background: #161616;
}

.tel-toggle-btn {
  appearance: none;
  border: none;
  background: transparent;
  color: #c6c6c6;
  font-size: 0.76rem;
  font-weight: 600;
  padding: 4px 10px;
  cursor: pointer;
  transition: background 0.12s ease, color 0.12s ease;
}

.tel-toggle-btn:hover {
  background: #353535;
  color: #f4f4f4;
}

.tel-toggle-btn.active {
  background: #0f62fe;
  color: #ffffff;
}

.tel-toggle-btn:focus-visible {
  outline: 2px solid #ffffff;
  outline-offset: -2px;
}

.tel-err-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-03;
  padding: $spacing-02 $spacing-03;
  background: #161616;
  border: 1px solid #393939;
}

.tel-err-filters {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.tel-filter-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 12px;
  border: 1px solid #525252;
  background: #262626;
  color: #e0e0e0;
  font-size: 0.76rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.12s ease, border-color 0.12s ease, color 0.12s ease;
}

.tel-filter-pill:hover {
  border-color: #8d8d8d;
  color: #ffffff;
}

.tel-filter-pill.active {
  background: #0f62fe;
  border-color: #0f62fe;
  color: #ffffff;
}

.tel-filter-pill:focus-visible {
  outline: 2px solid #ffffff;
  outline-offset: 2px;
}

.tel-filter-count {
  font-size: 0.7rem;
  padding: 0 5px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.16);
  color: inherit;
}

.tel-err-search-wrap {
  position: relative;
  flex: 1 1 220px;
  max-width: 360px;
  min-width: 180px;
}

.tel-err-search-input {
  width: 100%;
  box-sizing: border-box;
  padding: 5px 28px 5px 10px;
  background: #262626;
  color: #f4f4f4;
  border: 1px solid #525252;
  border-radius: 2px;
  font-size: 0.8rem;
}

.tel-err-search-input::placeholder {
  color: #a8a8a8;
}

.tel-err-search-input:focus {
  outline: none;
  border-color: #4589ff;
  box-shadow: 0 0 0 1px #4589ff;
}

.tel-err-search-clear {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
  background: transparent;
  border: none;
  color: #c6c6c6;
  font-size: 1rem;
  line-height: 1;
  padding: 2px 6px;
  cursor: pointer;
}

.tel-err-search-clear:hover {
  color: #ffffff;
}

.tel-errors-empty {
  margin: 0;
}

.tel-err-no-matches {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: $spacing-03;
  flex-wrap: wrap;
  padding: $spacing-03;
  background: #161616;
  border: 1px solid #393939;
}

.tel-errors-list {
  display: flex;
  flex-direction: column;
  gap: $spacing-02;
  max-height: 520px;
  overflow-y: auto;
}

.tel-error-card {
  background: #161616;
  border: 1px solid #393939;
  border-left: 3px solid #da1e28;
}

.tel-error-card.tel-error-card-4xx {
  border-left-color: #f1c21b;
}

.tel-error-card.tel-error-card-expanded {
  border-color: #525252;
}

.tel-error-card.tel-error-card-4xx.tel-error-card-expanded {
  border-left-color: #f1c21b;
}

.tel-error-card.tel-error-card-5xx.tel-error-card-expanded {
  border-left-color: #da1e28;
}

.tel-error-item {
  width: 100%;
  text-align: left;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: $spacing-02;
  flex-wrap: wrap;
  padding: $spacing-02 $spacing-03;
  font-size: 0.82rem;
  font-family: inherit;
}

.tel-error-item:hover {
  background: rgba(255, 255, 255, 0.04);
}

.tel-error-item:focus-visible {
  outline: 2px solid #4589ff;
  outline-offset: -2px;
}

.tel-error-chevron {
  color: #a8a8a8;
  font-size: 0.82rem;
  width: 12px;
  flex: 0 0 12px;
  text-align: center;
}

.tel-error-route {
  font-family: monospace;
  font-size: 0.76rem;
  color: #a6c8ff;
  background: #262626;
  padding: 1px 6px;
  border-radius: 3px;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tel-error-host {
  font-family: monospace;
  color: #78a9ff;
}

.tel-error-msg {
  color: #f4f4f4;
  flex: 1 1 200px;
  word-break: break-word;
}

.tel-error-meta {
  color: #c6c6c6;
  font-size: 0.76rem;
  white-space: nowrap;
  margin-left: auto;
}

.tel-error-drawer {
  padding: $spacing-03 $spacing-04 $spacing-04;
  border-top: 1px solid #393939;
  background: #1e1e1e;
  display: flex;
  flex-direction: column;
  gap: $spacing-03;
}

.tel-err-meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: $spacing-02 $spacing-04;
}

.tel-err-meta-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tel-err-meta-label {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #a8a8a8;
}

.tel-err-meta-val {
  font-size: 0.82rem;
  color: #f4f4f4;
  font-weight: 500;
  user-select: text;
}

.tel-err-mono {
  font-family: monospace;
}

.tel-err-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tel-err-field-label {
  font-size: 0.74rem;
  font-weight: 600;
  color: #c6c6c6;
}

.tel-err-mono-box {
  display: block;
  padding: 6px 10px;
  background: #121212;
  border: 1px solid #393939;
  color: #d0e2ff;
  font-family: monospace;
  font-size: 0.78rem;
  line-height: 1.45;
  word-break: break-all;
  user-select: text;
}

.tel-err-detail-box {
  padding: 8px 10px;
  background: #121212;
  border: 1px solid #393939;
  color: #f4f4f4;
  font-size: 0.8rem;
  line-height: 1.45;
  white-space: pre-wrap;
  word-break: break-word;
  user-select: text;
}

.tel-err-hint-callout {
  padding: $spacing-03;
  background: rgba(15, 98, 254, 0.12);
  border: 1px solid #0f62fe;
  border-left: 4px solid #4589ff;
}

.tel-err-hint-title {
  display: block;
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #78a9ff;
  margin-bottom: 4px;
}

.tel-err-hint-body {
  margin: 0;
  font-size: 0.82rem;
  color: #f4f4f4;
  line-height: 1.45;
  user-select: text;
}

.tel-err-traceback {
  margin: 0;
  padding: 10px 12px;
  background: #0f0f0f;
  border: 1px solid #393939;
  color: #ffb3b8;
  font-family: monospace;
  font-size: 0.75rem;
  line-height: 1.45;
  max-height: 240px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-word;
  user-select: text;
}
</style>
