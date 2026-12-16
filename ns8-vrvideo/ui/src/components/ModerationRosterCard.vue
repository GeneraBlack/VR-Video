<template>
  <div class="moderation-roster-card" :class="{ 'is-profile': mode === 'profile' }">
    <div class="studio-header">
      <div class="studio-header-main">
        <div class="studio-title-row">
          <h4 v-if="mode === 'global'">{{ $t("settings.mod_global_title") }}</h4>
          <h5 v-else>
            {{
              $t("settings.mod_profile_title", {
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
              ? $t("settings.mod_profile_desc")
              : $t("settings.mod_global_desc")
          }}
        </p>
      </div>
      <div class="studio-header-badges">
        <span
          v-if="serverShutdownActive"
          class="status-pill pill-shutdown"
        >
          {{ $t("settings.mod_badge_shutdown") }}
        </span>
        <span
          class="branding-badge"
          :class="{ active: serverHashMode }"
        >
          {{
            serverHashMode
              ? $t("settings.mod_badge_hash")
              : $t("settings.mod_badge_plain")
          }}
        </span>
        <span class="meta-chip">
          {{
            $t("settings.mod_counts_summary", {
              lead: serverCounts.lead,
              staff: serverCounts.staff,
              vip: serverCounts.vip,
              blocked: serverCounts.blocked,
            })
          }}
        </span>
        <NsButton
          v-if="mode === 'profile'"
          kind="ghost"
          size="small"
          type="button"
          :icon="Close20"
          @click="$emit('close')"
        >
          {{ $t("settings.mod_profile_close") }}
        </NsButton>
      </div>
    </div>

    <NsInlineNotification
      v-if="localError || errorMsg"
      kind="error"
      :title="$t('action.manage-moderation')"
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

    <!-- Profile Inheritance Toggle -->
    <div v-if="mode === 'profile'" class="mod-section mg-bottom">
      <NsToggle
        :value="idPrefix + '_inheritGlobal'"
        :label="$t('settings.mod_inherit_global')"
        v-model="draft.inheritGlobal"
        :disabled="isBusy"
        class="mg-bottom-sm"
      >
        <template slot="text-left">{{ $t("common.disabled") }}</template>
        <template slot="text-right">{{ $t("common.enabled") }}</template>
      </NsToggle>
      <p class="hint-text">
        {{ $t("settings.mod_inherit_global_hint") }}
      </p>
    </div>

    <!-- Roster Lists (1 VRChat DisplayName per line) -->
    <div class="mod-roster-grid mg-bottom">
      <div>
        <cv-text-area
          :label="$t('settings.mod_lead_staff_label')"
          :placeholder="$t('settings.mod_names_placeholder')"
          v-model="draft.leadStaffText"
          :rows="5"
          :disabled="isBusy"
        />
        <p class="hint-text mg-top-xs">
          {{ $t("settings.mod_lead_staff_hint") }}
        </p>
      </div>
      <div>
        <cv-text-area
          :label="$t('settings.mod_staff_label')"
          :placeholder="$t('settings.mod_names_placeholder')"
          v-model="draft.staffText"
          :rows="5"
          :disabled="isBusy"
        />
        <p class="hint-text mg-top-xs">
          {{ $t("settings.mod_staff_hint") }}
        </p>
      </div>
      <div>
        <cv-text-area
          :label="$t('settings.mod_vip_label')"
          :placeholder="$t('settings.mod_names_placeholder')"
          v-model="draft.vipText"
          :rows="5"
          :disabled="isBusy"
        />
        <p class="hint-text mg-top-xs">
          {{ $t("settings.mod_vip_hint") }}
        </p>
      </div>
      <div>
        <cv-text-area
          :label="$t('settings.mod_blocked_label')"
          :placeholder="$t('settings.mod_names_placeholder')"
          v-model="draft.blockedText"
          :rows="5"
          :disabled="isBusy"
        />
        <p class="hint-text mg-top-xs">
          {{ $t("settings.mod_blocked_hint") }}
        </p>
      </div>
    </div>

    <!-- Privacy Hash & Hash Salt -->
    <div class="mod-section mg-bottom">
      <div class="form-grid-2">
        <div>
          <NsToggle
            :value="idPrefix + '_privacyHashMode'"
            :label="$t('settings.mod_privacy_hash_label')"
            v-model="draft.privacyHashMode"
            :disabled="isBusy"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("settings.mod_mode_plain") }}</template>
            <template slot="text-right">{{ $t("settings.mod_mode_hash") }}</template>
          </NsToggle>
          <p class="hint-text">
            {{ $t("settings.mod_privacy_hash_hint") }}
          </p>
        </div>
        <div>
          <NsTextInput
            :label="$t('settings.mod_hash_salt_label')"
            :placeholder="$t('settings.mod_hash_salt_placeholder')"
            v-model.trim="draft.hashSalt"
            maxlength="64"
            :disabled="isBusy || !draft.privacyHashMode"
          />
          <p class="hint-text">
            {{ $t("settings.mod_hash_salt_hint") }}
          </p>
        </div>
      </div>
    </div>

    <!-- Default Policy Toggles -->
    <div class="mod-section mg-bottom">
      <h6 class="mod-subheading mg-bottom-sm">
        {{ $t("settings.mod_policies_heading") }}
      </h6>
      <div class="form-grid-2">
        <div>
          <NsToggle
            :value="idPrefix + '_spawnProtectionDefault'"
            :label="$t('settings.mod_policy_spawn_protection')"
            v-model="draft.spawnProtectionDefault"
            :disabled="isBusy"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom-sm">
            {{ $t("settings.mod_policy_spawn_protection_hint") }}
          </p>
        </div>
        <div>
          <NsToggle
            :value="idPrefix + '_controlBoothStaffOnlyDefault'"
            :label="$t('settings.mod_policy_control_booth')"
            v-model="draft.controlBoothStaffOnlyDefault"
            :disabled="isBusy"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom-sm">
            {{ $t("settings.mod_policy_control_booth_hint") }}
          </p>
        </div>
        <div>
          <NsToggle
            :value="idPrefix + '_masterFallbackAllowed'"
            :label="$t('settings.mod_policy_master_fallback')"
            v-model="draft.masterFallbackAllowed"
            :disabled="isBusy"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom-sm">
            {{ $t("settings.mod_policy_master_fallback_hint") }}
          </p>
        </div>
        <div>
          <NsToggle
            :value="idPrefix + '_allowLocalPinUnlock'"
            :label="$t('settings.mod_policy_local_pin')"
            v-model="draft.allowLocalPinUnlock"
            :disabled="isBusy"
            class="mg-bottom-sm"
          >
            <template slot="text-left">{{ $t("common.disabled") }}</template>
            <template slot="text-right">{{ $t("common.enabled") }}</template>
          </NsToggle>
          <p class="hint-text mg-bottom-sm">
            {{ $t("settings.mod_policy_local_pin_hint") }}
          </p>
        </div>
      </div>
    </div>

    <!-- Emergency World Shutdown (Creator Kill-Switch) -->
    <div
      class="mod-shutdown-box mg-bottom"
      :class="{ 'is-active': draft.worldShutdown || serverShutdownActive }"
    >
      <div class="mod-shutdown-head">
        <div>
          <h6 class="mod-subheading">{{ $t("settings.mod_shutdown_heading") }}</h6>
          <p class="hint-text">{{ $t("settings.mod_shutdown_desc") }}</p>
        </div>
        <span
          v-if="serverShutdownActive"
          class="status-pill pill-shutdown"
        >
          {{ $t("settings.mod_badge_shutdown") }}
        </span>
      </div>

      <NsInlineNotification
        v-if="serverShutdownActive"
        kind="error"
        :title="$t('settings.mod_shutdown_active_alert')"
        :description="serverShutdownMessage || $t('settings.mod_shutdown_default_msg')"
        :showCloseButton="false"
        class="mg-bottom-sm"
      />

      <NsToggle
        :value="idPrefix + '_worldShutdown'"
        :label="$t('settings.mod_shutdown_toggle')"
        v-model="draft.worldShutdown"
        :disabled="isBusy"
        class="mg-bottom-sm"
      >
        <template slot="text-left">{{ $t("common.disabled") }}</template>
        <template slot="text-right">{{ $t("common.enabled") }}</template>
      </NsToggle>

      <NsTextInput
        :label="$t('settings.mod_shutdown_message_label')"
        :placeholder="$t('settings.mod_shutdown_message_placeholder')"
        v-model.trim="draft.shutdownMessage"
        maxlength="160"
        :disabled="isBusy"
      />

      <div class="inline-actions mg-top-sm">
        <NsButton
          v-if="!serverShutdownActive"
          kind="danger"
          size="small"
          type="button"
          :icon="Locked20"
          :loading="loading"
          :disabled="isBusy"
          @click="emitEmergencyShutdown"
        >
          {{ $t("settings.mod_shutdown_trigger_btn") }}
        </NsButton>
        <NsButton
          v-else
          kind="secondary"
          size="small"
          type="button"
          :icon="Unlocked20"
          :loading="loading"
          :disabled="isBusy"
          @click="emitReopenWorld"
        >
          {{ $t("settings.mod_shutdown_reopen_btn") }}
        </NsButton>
      </div>
    </div>

    <!-- Primary Actions -->
    <div class="studio-actions">
      <NsButton
        kind="primary"
        type="button"
        :icon="Save20"
        :loading="loading"
        :disabled="isBusy"
        @click="emitSave"
      >
        {{ $t("settings.mod_save_btn") }}
      </NsButton>
      <NsButton
        kind="danger--tertiary"
        type="button"
        :icon="Reset20"
        :disabled="isBusy"
        @click="$emit('clear')"
      >
        {{
          mode === "profile"
            ? $t("settings.mod_profile_reset_btn")
            : $t("settings.mod_global_reset_btn")
        }}
      </NsButton>
    </div>
  </div>
</template>

<script>
import Save20 from "@carbon/icons-vue/es/save/20";
import Reset20 from "@carbon/icons-vue/es/reset/20";
import Close20 from "@carbon/icons-vue/es/close/20";
import Locked20 from "@carbon/icons-vue/es/locked/20";
import Unlocked20 from "@carbon/icons-vue/es/unlocked/20";

function parseNameLines(rawText, maxCount) {
  const seen = new Set();
  const out = [];
  const lines = String(rawText || "").split(/\r?\n/);
  for (const rawLine of lines) {
    const cleaned = rawLine.trim().slice(0, 64);
    if (!cleaned) continue;
    const key = cleaned.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(cleaned);
    if (out.length >= maxCount) break;
  }
  return out;
}

function formatNameLines(arr) {
  if (!Array.isArray(arr)) return "";
  return arr
    .map((item) => String(item || "").trim())
    .filter(Boolean)
    .join("\n");
}

export default {
  name: "ModerationRosterCard",
  props: {
    mode: {
      type: String,
      default: "global",
      validator: (val) => val === "global" || val === "profile",
    },
    moderationState: {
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
      Reset20,
      Close20,
      Locked20,
      Unlocked20,
      localError: "",
      draft: {
        inheritGlobal: true,
        privacyHashMode: true,
        hashSalt: "",
        spawnProtectionDefault: false,
        controlBoothStaffOnlyDefault: true,
        masterFallbackAllowed: true,
        allowLocalPinUnlock: true,
        worldShutdown: false,
        shutdownMessage: "",
        leadStaffText: "",
        staffText: "",
        vipText: "",
        blockedText: "",
      },
    };
  },
  computed: {
    isBusy() {
      return Boolean(this.loading || this.disabled);
    },
    idPrefix() {
      return this.mode === "profile"
        ? `mod_profile_${this.profileSlug || "unknown"}`
        : "mod_global";
    },
    policyObj() {
      const st = this.moderationState || {};
      return st.policy && typeof st.policy === "object" ? st.policy : st;
    },
    serverHashMode() {
      const st = this.moderationState || {};
      const mm = String(st.matchMode || "hash").trim().toLowerCase();
      return mm !== "plain";
    },
    serverShutdownActive() {
      const st = this.moderationState || {};
      const pol = this.policyObj;
      return Boolean(
        pol.worldShutdown !== undefined ? pol.worldShutdown : st.worldShutdown
      );
    },
    serverShutdownMessage() {
      const st = this.moderationState || {};
      const pol = this.policyObj;
      return String(
        pol.shutdownMessage !== undefined
          ? pol.shutdownMessage
          : st.shutdownMessage || ""
      ).trim();
    },
    serverCounts() {
      const st = this.moderationState || {};
      const pickArr = (a, b) =>
        Array.isArray(a) ? a : Array.isArray(b) ? b : [];
      return {
        lead: pickArr(st.leadStaffNames, st.leadStaff).length,
        staff: pickArr(st.staffNames, st.staff).length,
        vip: pickArr(st.vipNames, st.vipAutoApprove).length,
        blocked: pickArr(st.blockedNames, st.blockedUsers).length,
      };
    },
  },
  watch: {
    profileSlug() {
      this.localError = "";
      this.syncDraftFromState();
    },
    moderationState: {
      deep: true,
      immediate: true,
      handler() {
        this.syncDraftFromState();
      },
    },
  },
  methods: {
    clearErrors() {
      this.localError = "";
      this.$emit("clear-error");
    },
    syncDraftFromState() {
      const st = this.moderationState || {};
      const pol = st.policy && typeof st.policy === "object" ? st.policy : st;
      const pickArr = (a, b) =>
        Array.isArray(a) ? a : Array.isArray(b) ? b : [];
      const matchMode = String(st.matchMode || "hash").trim().toLowerCase();

      this.draft = {
        inheritGlobal:
          st.inheritGlobal !== undefined ? Boolean(st.inheritGlobal) : true,
        privacyHashMode: matchMode !== "plain",
        hashSalt: String(st.hashSalt || ""),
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
        worldShutdown: Boolean(
          pol.worldShutdown !== undefined ? pol.worldShutdown : st.worldShutdown
        ),
        shutdownMessage: String(
          pol.shutdownMessage !== undefined
            ? pol.shutdownMessage
            : st.shutdownMessage || ""
        ).slice(0, 160),
        leadStaffText: formatNameLines(pickArr(st.leadStaffNames, st.leadStaff)),
        staffText: formatNameLines(pickArr(st.staffNames, st.staff)),
        vipText: formatNameLines(pickArr(st.vipNames, st.vipAutoApprove)),
        blockedText: formatNameLines(pickArr(st.blockedNames, st.blockedUsers)),
      };
    },
    buildPayload(overrideShutdown) {
      const leadList = parseNameLines(this.draft.leadStaffText, 32);
      const staffList = parseNameLines(this.draft.staffText, 64);
      const vipList = parseNameLines(this.draft.vipText, 64);
      const blockedList = parseNameLines(this.draft.blockedText, 128);
      const shutdownFlag =
        overrideShutdown !== undefined
          ? Boolean(overrideShutdown)
          : Boolean(this.draft.worldShutdown);
      const shutdownMsg = String(this.draft.shutdownMessage || "")
        .trim()
        .slice(0, 160);

      const policy = {
        spawnProtectionDefault: Boolean(this.draft.spawnProtectionDefault),
        controlBoothStaffOnlyDefault: Boolean(
          this.draft.controlBoothStaffOnlyDefault
        ),
        masterFallbackAllowed: Boolean(this.draft.masterFallbackAllowed),
        allowLocalPinUnlock: Boolean(this.draft.allowLocalPinUnlock),
        worldShutdown: shutdownFlag,
        shutdownMessage: shutdownMsg,
      };

      const payload = {
        matchMode: this.draft.privacyHashMode ? "hash" : "plain",
        hashSalt: String(this.draft.hashSalt || "").trim().slice(0, 64),
        policy,
        leadStaff: leadList,
        staff: staffList,
        vipAutoApprove: vipList,
        blockedUsers: blockedList,
      };
      if (this.mode === "profile") {
        payload.inheritGlobal = Boolean(this.draft.inheritGlobal);
      }
      return payload;
    },
    emitSave() {
      this.clearErrors();
      this.$emit("save", this.buildPayload());
    },
    emitEmergencyShutdown() {
      this.clearErrors();
      this.draft.worldShutdown = true;
      this.$emit("shutdown", this.buildPayload(true));
    },
    emitReopenWorld() {
      this.clearErrors();
      this.draft.worldShutdown = false;
      this.$emit("reopen", this.buildPayload(false));
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.moderation-roster-card.is-profile {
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

.mg-top-sm {
  margin-top: $spacing-03;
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

.pill-shutdown {
  background: #da1e28;
  color: #ffffff;
}

.meta-chip {
  color: #c6c6c6;
  font-size: 0.8rem;
  background: #393939;
  padding: 2px 8px;
  border-radius: 8px;
}

.mod-section {
  padding-top: $spacing-04;
  border-top: 1px solid #393939;
}

.mod-subheading {
  font-size: 0.88rem;
  font-weight: 600;
  color: #f4f4f4;
}

.mod-roster-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: $spacing-04;
}

.form-grid-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: $spacing-04;
}

.mod-shutdown-box {
  padding: $spacing-04;
  border: 1px solid #6f6f6f;
  background: rgba(218, 30, 40, 0.06);
}

.mod-shutdown-box.is-active {
  border-color: #da1e28;
  background: rgba(218, 30, 40, 0.14);
}

.mod-shutdown-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: $spacing-03;
  flex-wrap: wrap;
  margin-bottom: $spacing-03;
}

.inline-actions,
.studio-actions {
  display: flex;
  gap: $spacing-03;
  flex-wrap: wrap;
  align-items: center;
}
</style>
