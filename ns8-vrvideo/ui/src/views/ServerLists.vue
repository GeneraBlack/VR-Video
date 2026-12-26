<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("server_lists.title") }}</h2>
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
    <cv-row v-if="error.save">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.configure-module')"
          :description="error.save"
          :showCloseButton="true"
          @close="error.save = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="savedSuccess">
      <cv-column>
        <NsInlineNotification
          kind="success"
          :title="$t('server_lists.saved_ok')"
          :showCloseButton="true"
          @close="savedSuccess = false"
        />
      </cv-column>
    </cv-row>

    <!-- Configured Server Lists -->
    <cv-row>
      <cv-column>
        <cv-tile light class="mg-bottom">
          <div class="section-header">
            <div>
              <h4>{{ $t("server_lists.configured_title") }}</h4>
              <p class="hint-text">{{ $t("server_lists.subtitle") }}</p>
            </div>
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.save"
              :disabled="!host || loading.getConfiguration || loading.save"
              @click="saveAllServerLists"
            >
              {{ $t("common.save") }}
            </NsButton>
          </div>

          <NsEmptyState
            v-if="!loading.getConfiguration && !serverLists.length"
            :title="$t('server_lists.empty_title')"
          />

          <div v-else class="list-cards">
            <div
              v-for="(item, idx) in serverLists"
              :key="item.id + '-' + idx"
              class="list-item-row"
            >
              <div class="list-item-main">
                <div class="list-item-title">
                  <strong>{{ item.title }}</strong>
                  <span class="kind-badge">{{ item.kind }}</span>
                  <span class="meta-chip">id: {{ item.id }}</span>
                  <span class="meta-chip">max: {{ item.maxItems || 500 }}</span>
                </div>
                <div class="list-item-meta">
                  <span v-if="item.kind === 'jellyfin'">
                    {{ item.baseUrl }} · {{ item.itemTypes || "Movie" }}
                    <span v-if="item.genres"> · {{ item.genres }}</span>
                  </span>
                  <span v-else-if="item.kind === 'plex'">
                    {{ item.baseUrl }}
                    <span v-if="item.sectionId"> · Section {{ item.sectionId }}</span>
                    <span v-if="item.apiKey"> · {{ $t("server_lists.token_configured") }}</span>
                  </span>
                  <span v-else-if="item.kind === 'subsonic'">
                    {{ item.baseUrl }}
                    <span v-if="item.username"> · {{ item.username }}</span>
                    <span v-if="item.apiKey"> · {{ $t("server_lists.token_configured") }}</span>
                  </span>
                  <span v-else-if="item.kind === 'xtream'">
                    {{ item.baseUrl }}
                    <span v-if="item.username"> · {{ item.username }}</span>
                    <span v-if="item.itemTypes"> · {{ item.itemTypes }}</span>
                    <span v-if="item.sectionId"> · {{ $t("server_lists.xtream_category_prefix", { id: item.sectionId }) }}</span>
                    <span v-if="item.apiKey"> · <span class="meta-chip">{{ $t("server_lists.password_masked_chip") }}</span></span>
                  </span>
                  <span v-else-if="isSourceUrlCatalogKind(item.kind)">
                    {{ item.sourceUrl }}
                    <span v-if="item.itemTypes && item.itemTypes !== 'Movie'"> · {{ item.itemTypes }}</span>
                  </span>
                  <span v-else-if="item.kind === 'json_catalog' || item.kind === 'm3u_catalog'">
                    {{ item.sourceUrl || ((item.entries || []).length + " imported entries") }}
                  </span>
                  <span v-else>
                    {{ (item.entries || []).length }} URLs
                  </span>
                </div>
              </div>
              <div class="list-item-actions">
                <NsButton
                  kind="ghost"
                  size="small"
                  :disabled="idx === 0"
                  @click="moveList(idx, -1)"
                >
                  ↑
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  :disabled="idx === serverLists.length - 1"
                  @click="moveList(idx, 1)"
                >
                  ↓
                </NsButton>
                <NsButton
                  kind="ghost"
                  size="small"
                  :icon="Edit20"
                  @click="editList(idx)"
                >
                  {{ $t("server_lists.edit") }}
                </NsButton>
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  :icon="TrashCan20"
                  @click="removeList(idx)"
                >
                  {{ $t("server_lists.delete") }}
                </NsButton>
              </div>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Public CDN & Catalog Presets (1-Click Add) -->
    <cv-row>
      <cv-column>
        <cv-tile light class="mg-bottom">
          <div class="section-header">
            <div>
              <h4>{{ $t("server_lists.presets_title") }}</h4>
              <p class="hint-text">{{ $t("server_lists.presets_subtitle") }}</p>
            </div>
            <NsButton
              kind="secondary"
              :icon="Add20"
              @click="addRecommendedPresets"
            >
              {{ $t("server_lists.presets_add_bundle") }}
            </NsButton>
          </div>
          <NsInlineNotification
            v-if="presetsToast"
            kind="info"
            :title="presetsToast"
            :showCloseButton="true"
            @close="presetsToast = ''"
            class="mg-bottom"
          />
          <div class="preset-grid">
            <div
              v-for="preset in publicPresets"
              :key="preset.id"
              class="preset-card"
            >
              <div class="list-item-title">
                <strong>{{ preset.title }}</strong>
                <span class="kind-badge">{{ preset.kind }}</span>
                <span class="meta-chip">max: {{ preset.maxItems }}</span>
              </div>
              <p class="list-item-meta">{{ preset.sourceUrl }}</p>
              <div class="preset-actions">
                <NsButton
                  v-if="!hasListId(preset.id)"
                  kind="tertiary"
                  size="small"
                  :icon="Add20"
                  @click="addPreset(preset)"
                >
                  {{ $t("server_lists.presets_add_one") }}
                </NsButton>
                <span v-else class="meta-chip">{{ $t("server_lists.presets_added") }}</span>
              </div>
            </div>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>

    <!-- Add / Edit Server List Form -->
    <cv-row>
      <cv-column>
        <cv-tile light>
          <h4 class="mg-bottom">
            {{
              editingIndex >= 0
                ? $t("server_lists.edit_heading")
                : $t("server_lists.add_heading")
            }}
          </h4>
          <cv-form @submit.prevent="applyDraftToLists">
            <NsTextInput
              :label="$t('server_lists.field_title')"
              :placeholder="$t('server_lists.field_title_placeholder')"
              v-model.trim="draft.title"
              :invalid-message="draftError.title"
            />
            <NsTextInput
              :label="$t('server_lists.field_id')"
              placeholder="movies"
              v-model.trim="draft.id"
              :invalid-message="draftError.id"
            />
            <cv-select
              :label="$t('server_lists.field_kind')"
              v-model="draft.kind"
              class="mg-bottom"
            >
              <cv-select-option value="jellyfin">
                {{ $t("server_lists.kind_jellyfin") }}
              </cv-select-option>
              <cv-select-option value="plex">
                {{ $t("server_lists.kind_plex") }}
              </cv-select-option>
              <cv-select-option value="subsonic">
                {{ $t("server_lists.kind_subsonic") }}
              </cv-select-option>
              <cv-select-option value="json_catalog">
                {{ $t("server_lists.kind_json_catalog") }}
              </cv-select-option>
              <cv-select-option value="m3u_catalog">
                {{ $t("server_lists.kind_m3u_catalog") }}
              </cv-select-option>
              <cv-select-option value="rss_feed">
                {{ $t("server_lists.kind_rss_feed") }}
              </cv-select-option>
              <cv-select-option value="archive_org">
                {{ $t("server_lists.kind_archive_org") }}
              </cv-select-option>
              <cv-select-option value="http_index">
                {{ $t("server_lists.kind_http_index") }}
              </cv-select-option>
              <cv-select-option value="peertube">
                {{ $t("server_lists.kind_peertube") }}
              </cv-select-option>
              <cv-select-option value="funkwhale">
                {{ $t("server_lists.kind_funkwhale") }}
              </cv-select-option>
              <cv-select-option value="xtream">
                {{ $t("server_lists.kind_xtream") }}
              </cv-select-option>
              <cv-select-option value="manual">
                {{ $t("server_lists.kind_manual") }}
              </cv-select-option>
            </cv-select>

            <!-- Jellyfin fields -->
            <template v-if="draft.kind === 'jellyfin'">
              <NsTextInput
                :label="$t('server_lists.jellyfin_url')"
                placeholder="https://media.example.com"
                v-model.trim="draft.baseUrl"
                :invalid-message="draftError.source"
              />
              <cv-select
                :label="$t('server_lists.jellyfin_types')"
                v-model="draft.itemTypes"
                class="mg-bottom"
              >
                <cv-select-option value="Movie">Movie (Filme)</cv-select-option>
                <cv-select-option value="Episode">Episode (Serien-Episoden)</cv-select-option>
                <cv-select-option value="Audio">Audio (Musik / Visualizer)</cv-select-option>
                <cv-select-option value="Movie,Episode">Movie + Episode</cv-select-option>
              </cv-select>
              <NsTextInput
                :label="$t('server_lists.jellyfin_genres')"
                placeholder="Action, Sci-Fi"
                v-model.trim="draft.genres"
              />
              <NsTextInput
                :label="$t('server_lists.jellyfin_search')"
                placeholder=""
                v-model.trim="draft.searchTerm"
              />
              <cv-select
                :label="$t('server_lists.jellyfin_sort')"
                v-model="draft.sortBy"
                class="mg-bottom"
              >
                <cv-select-option value="SortName">A-Z (SortName)</cv-select-option>
                <cv-select-option value="DateCreated">Neueste (DateCreated)</cv-select-option>
                <cv-select-option value="ProductionYear">Jahr (ProductionYear)</cv-select-option>
                <cv-select-option value="CommunityRating">Bewertung (CommunityRating)</cv-select-option>
              </cv-select>
              <NsTextInput
                :label="$t('server_lists.jellyfin_apikey')"
                placeholder=""
                v-model.trim="draft.apiKey"
              />
            </template>

            <!-- Plex fields -->
            <template v-else-if="draft.kind === 'plex'">
              <NsTextInput
                :label="$t('server_lists.plex_url')"
                placeholder="https://plex.example.com:32400"
                v-model.trim="draft.baseUrl"
                :invalid-message="draftError.source"
              />
              <NsTextInput
                type="password"
                :label="$t('server_lists.plex_token')"
                :placeholder="$t('server_lists.plex_token_placeholder')"
                v-model.trim="draft.apiKey"
              />
              <NsTextInput
                :label="$t('server_lists.plex_section_id')"
                :placeholder="$t('server_lists.plex_section_placeholder')"
                v-model.trim="draft.sectionId"
              />
            </template>

            <!-- Subsonic / Navidrome fields -->
            <template v-else-if="draft.kind === 'subsonic'">
              <NsTextInput
                :label="$t('server_lists.subsonic_url')"
                placeholder="https://music.example.com"
                v-model.trim="draft.baseUrl"
                :invalid-message="draftError.source"
              />
              <NsTextInput
                :label="$t('server_lists.subsonic_username')"
                placeholder="vrvideo"
                v-model.trim="draft.username"
              />
              <NsTextInput
                type="password"
                :label="$t('server_lists.subsonic_password')"
                :placeholder="$t('server_lists.subsonic_password_placeholder')"
                v-model.trim="draft.apiKey"
              />
            </template>

            <!-- JSON / M3U / CDNBean catalog fields -->
            <template v-else-if="draft.kind === 'json_catalog' || draft.kind === 'm3u_catalog'">
              <NsTextInput
                :label="
                  draft.kind === 'm3u_catalog'
                    ? $t('server_lists.m3u_url')
                    : $t('server_lists.json_url')
                "
                :placeholder="
                  draft.kind === 'm3u_catalog'
                    ? 'https://iptv-org.github.io/iptv/categories/movies.m3u'
                    : 'https://example.com/movies_catalog.json'
                "
                v-model.trim="draft.sourceUrl"
                :invalid-message="draftError.source"
              />
              <div class="upload-box mg-bottom">
                <label class="bx--label">{{ $t("server_lists.json_file_import") }}</label>
                <input
                  type="file"
                  accept=".json,.csv,.m3u,.m3u8"
                  @change="onImportCatalogFile"
                />
                <p class="hint-text" v-if="importSummary">{{ importSummary }}</p>
              </div>
            </template>

            <!-- Source-URL-based catalog adapters (RSS, Archive.org, HTTP Index, PeerTube, Funkwhale) -->
            <template v-else-if="isSourceUrlCatalogKind(draft.kind)">
              <NsTextInput
                :label="sourceUrlLabel(draft.kind)"
                :placeholder="sourceUrlPlaceholder(draft.kind)"
                v-model.trim="draft.sourceUrl"
                :invalid-message="draftError.source"
              />
              <p class="hint-text mg-bottom">
                {{ sourceUrlHint(draft.kind) }}
              </p>
            </template>

            <!-- Xtream Codes Live / VOD / Series -->
            <template v-else-if="draft.kind === 'xtream'">
              <NsTextInput
                :label="$t('server_lists.xtream_url')"
                placeholder="https://iptv.example.com:8080"
                v-model.trim="draft.baseUrl"
                :invalid-message="draftError.source"
              />
              <NsTextInput
                :label="$t('server_lists.xtream_username')"
                placeholder="username"
                v-model.trim="draft.username"
              />
              <NsTextInput
                type="password"
                :label="$t('server_lists.xtream_password')"
                :placeholder="$t('server_lists.xtream_password_placeholder')"
                v-model.trim="draft.apiKey"
              />
              <cv-select
                :label="$t('server_lists.xtream_types')"
                v-model="draft.itemTypes"
                class="mg-bottom"
              >
                <cv-select-option value="Live">
                  {{ $t("server_lists.xtream_type_live") }}
                </cv-select-option>
                <cv-select-option value="VOD">
                  {{ $t("server_lists.xtream_type_vod") }}
                </cv-select-option>
                <cv-select-option value="Series">
                  {{ $t("server_lists.xtream_type_series") }}
                </cv-select-option>
                <cv-select-option value="Live,VOD">
                  {{ $t("server_lists.xtream_type_live_vod") }}
                </cv-select-option>
              </cv-select>
              <NsTextInput
                :label="$t('server_lists.xtream_section_id')"
                :placeholder="$t('server_lists.xtream_section_placeholder')"
                v-model.trim="draft.sectionId"
              />
            </template>

            <!-- Manual URLs -->
            <template v-else>
              <cv-text-area
                :label="$t('server_lists.manual_lines')"
                :placeholder="$t('server_lists.manual_lines_placeholder')"
                v-model="draft.manualLines"
                :rows="8"
                :invalid-message="draftError.source"
                class="mg-bottom"
              />
            </template>

            <NsTextInput
              type="number"
              :label="$t('server_lists.max_items')"
              v-model.number="draft.maxItems"
            />

            <div class="form-actions">
              <NsButton kind="secondary" :icon="Add20">
                {{
                  editingIndex >= 0
                    ? $t("server_lists.update_btn")
                    : $t("server_lists.add_btn")
                }}
              </NsButton>
              <NsButton
                v-if="editingIndex >= 0"
                kind="ghost"
                type="button"
                @click="resetDraft"
              >
                {{ $t("server_lists.cancel") }}
              </NsButton>
            </div>
          </cv-form>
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
import Edit20 from "@carbon/icons-vue/es/edit/20";
import TrashCan20 from "@carbon/icons-vue/es/trash-can/20";

const PUBLIC_CDN_PRESETS = [
  {
    id: "karamoe-top",
    title: "Karaoke Mugen Full Catalog (24k+ Hardsub MP4)",
    kind: "json_catalog",
    sourceUrl: "https://kara.moe/api/karas/search?size=1000&order=played",
    maxItems: 50000,
    recommended: true,
  },
  {
    id: "karamoe-favorites",
    title: "Karaoke Mugen Favorites (Full 24k+ Hardsub MP4)",
    kind: "json_catalog",
    sourceUrl: "https://kara.moe/api/karas/search?size=1000&order=favorited",
    maxItems: 50000,
    recommended: false,
  },
  {
    id: "freetv-world",
    title: "Free-TV World (Curated HD)",
    kind: "m3u_catalog",
    sourceUrl: "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8",
    maxItems: 450,
    recommended: true,
  },
  {
    id: "freetv-de",
    title: "Free-TV Germany (DE)",
    kind: "m3u_catalog",
    sourceUrl: "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_germany.m3u8",
    maxItems: 150,
    recommended: true,
  },
  {
    id: "iptv-movies",
    title: "iptv-org Movies (Free-to-Air)",
    kind: "m3u_catalog",
    sourceUrl: "https://iptv-org.github.io/iptv/categories/movies.m3u",
    maxItems: 300,
    recommended: true,
  },
  {
    id: "iptv-music",
    title: "iptv-org Music TV",
    kind: "m3u_catalog",
    sourceUrl: "https://iptv-org.github.io/iptv/categories/music.m3u",
    maxItems: 250,
    recommended: true,
  },
  {
    id: "iptv-docs",
    title: "iptv-org Documentary",
    kind: "m3u_catalog",
    sourceUrl: "https://iptv-org.github.io/iptv/categories/documentary.m3u",
    maxItems: 250,
    recommended: false,
  },
  {
    id: "iptv-deu",
    title: "iptv-org Deutsch (DE)",
    kind: "m3u_catalog",
    sourceUrl: "https://iptv-org.github.io/iptv/languages/deu.m3u",
    maxItems: 250,
    recommended: false,
  },
  {
    id: "blender-open-movies",
    title: "Blender Open Movies (PeerTube)",
    kind: "json_catalog",
    sourceUrl: "https://video.blender.org/api/v1/video-channels/blender_open_movies/videos?count=50",
    maxItems: 50,
    recommended: true,
  },
  {
    id: "somafm-channels",
    title: "SomaFM Radio Channels",
    kind: "json_catalog",
    sourceUrl: "https://somafm.com/channels.json",
    maxItems: 64,
    recommended: true,
  },
  {
    id: "peertube-blender",
    title: "PeerTube: Blender Open Movies",
    kind: "peertube",
    sourceUrl: "https://video.blender.org/c/blender_open_movies",
    maxItems: 50,
    recommended: false,
  },
  {
    id: "peertube-tilvids",
    title: "PeerTube: TILvids (Edutainment)",
    kind: "peertube",
    sourceUrl: "https://tilvids.com",
    maxItems: 50,
    recommended: false,
  },
  {
    id: "peertube-framatube",
    title: "PeerTube: Framatube (Open Culture)",
    kind: "peertube",
    sourceUrl: "https://framatube.org",
    maxItems: 50,
    recommended: false,
  },
  {
    id: "archive-classic-cinema",
    title: "Internet Archive: Classic Cinema",
    kind: "archive_org",
    sourceUrl: "https://archive.org/details/feature_films",
    maxItems: 100,
    recommended: false,
  },
];

const SOURCE_URL_CATALOG_KINDS = [
  "rss_feed",
  "archive_org",
  "http_index",
  "peertube",
  "funkwhale",
];
const JELLYFIN_ITEM_TYPES = ["Movie", "Episode", "Audio", "Movie,Episode"];
const XTREAM_ITEM_TYPES = ["Live", "VOD", "Series", "Live,VOD"];

function emptyDraft() {
  return {
    id: "",
    title: "",
    kind: "jellyfin",
    baseUrl: "",
    apiKey: "",
    username: "",
    sectionId: "",
    sourceUrl: "",
    itemTypes: "Movie",
    genres: "",
    searchTerm: "",
    sortBy: "SortName",
    sortOrder: "Ascending",
    maxItems: 1000,
    entries: [],
    manualLines: "",
  };
}

export default {
  name: "ServerLists",
  mixins: [TaskService, QueryParamService, UtilService, PageTitleService],
  pageTitle() {
    return this.$t("server_lists.title") + " - " + this.appName;
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
  },
  watch: {
    "draft.kind"(nextKind) {
      this.draftError.source = "";
      if (nextKind === "xtream" && !XTREAM_ITEM_TYPES.includes(this.draft.itemTypes)) {
        this.draft.itemTypes = "Live";
      } else if (nextKind === "jellyfin" && !JELLYFIN_ITEM_TYPES.includes(this.draft.itemTypes)) {
        this.draft.itemTypes = "Movie";
      }
    },
  },
  data() {
    return {
      q: { page: "server-lists" },
      urlCheckInterval: null,
      Save20,
      Add20,
      Edit20,
      TrashCan20,
      host: "",
      currentConfig: {},
      serverLists: [],
      publicPresets: PUBLIC_CDN_PRESETS,
      presetsToast: "",
      editingIndex: -1,
      draft: emptyDraft(),
      importSummary: "",
      savedSuccess: false,
      loading: {
        getConfiguration: false,
        save: false,
      },
      error: {
        getConfiguration: "",
        save: "",
      },
      draftError: {
        id: "",
        title: "",
        source: "",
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
    isSourceUrlCatalogKind(kind) {
      return SOURCE_URL_CATALOG_KINDS.includes(kind);
    },
    sourceUrlLabel(kind) {
      return this.$t(`server_lists.${kind}_url`);
    },
    sourceUrlPlaceholder(kind) {
      return this.$t(`server_lists.${kind}_url_placeholder`);
    },
    sourceUrlHint(kind) {
      return this.$t(`server_lists.${kind}_hint`);
    },
    slugify(text) {
      return String(text || "")
        .toLowerCase()
        .replace(/[^a-z0-9_-]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 48);
    },
    hasListId(id) {
      return this.serverLists.some((s) => s && s.id === id);
    },
    addPreset(preset) {
      if (!preset || this.hasListId(preset.id)) return;
      this.serverLists.push({
        id: preset.id,
        title: preset.title,
        kind: preset.kind,
        sourceUrl: preset.sourceUrl,
        maxItems: preset.maxItems,
      });
      this.presetsToast = this.$t("server_lists.presets_added_toast", { count: 1 });
    },
    addRecommendedPresets() {
      let added = 0;
      for (const preset of this.publicPresets) {
        if (!preset.recommended || this.hasListId(preset.id)) continue;
        this.serverLists.push({
          id: preset.id,
          title: preset.title,
          kind: preset.kind,
          sourceUrl: preset.sourceUrl,
          maxItems: preset.maxItems,
        });
        added += 1;
      }
      if (added > 0) {
        this.presetsToast = this.$t("server_lists.presets_added_toast", { count: added });
      }
    },
    resetDraft() {
      this.editingIndex = -1;
      this.draft = emptyDraft();
      this.importSummary = "";
      this.draftError = { id: "", title: "", source: "" };
    },
    onImportCatalogFile(evt) {
      const file = evt.target.files && evt.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const text = String(reader.result || "");
          let parsedEntries = [];
          const lowName = file.name.toLowerCase();
          if (lowName.endsWith(".m3u") || lowName.endsWith(".m3u8")) {
            const lines = text.split(/\r?\n/);
            let pendingTitle = "";
            let pendingGroup = "";
            for (const rawLine of lines) {
              const line = rawLine.trim();
              if (!line) continue;
              if (line.startsWith("#")) {
                if (line.toUpperCase().startsWith("#EXTINF:")) {
                  const commaIdx = line.lastIndexOf(",");
                  pendingTitle = commaIdx >= 0 ? line.slice(commaIdx + 1).trim() : "";
                  const grpMatch = line.match(/group-title="([^"]*)"/i);
                  pendingGroup = grpMatch ? grpMatch[1].trim() : "";
                }
                continue;
              }
              if (/^https?:\/\//i.test(line)) {
                parsedEntries.push({
                  url: line,
                  title: (pendingTitle || line).slice(0, 140),
                  subtitle: pendingGroup.slice(0, 80),
                  duration: 0,
                  mediaType: "live",
                });
              }
              pendingTitle = "";
              pendingGroup = "";
            }
          } else if (lowName.endsWith(".json")) {
            const raw = JSON.parse(text);
            const arr = Array.isArray(raw)
              ? raw
              : raw.items || raw.Items || raw.entries || raw.data || raw.channels || raw.streams || [];
            parsedEntries = arr
              .map((row) => {
                if (!row || typeof row !== "object") return null;
                const url = String(row.url || row.StreamUrl || row.DownloadUrl || "").trim();
                if (!/^https?:\/\//i.test(url)) return null;
                const series = String(row.SeriesName || "").trim();
                let title = String(row.title || row.Title || row.Name || url).trim();
                if (series) {
                  const s = Number.isInteger(row.SeasonNumber) ? `S${String(row.SeasonNumber).padStart(2, "0")}` : "";
                  const e = Number.isInteger(row.EpisodeNumber) ? `E${String(row.EpisodeNumber).padStart(2, "0")}` : "";
                  const epTitle = String(row.EpisodeTitle || "").trim();
                  title = `${series} ${s}${e}${epTitle ? " - " + epTitle : ""}`.trim();
                } else if (row.Year && !title.includes(`(${row.Year})`)) {
                  title = `${title} (${row.Year})`;
                }
                const durMin = Number(row.DurationMinutes || 0);
                const duration = Number(row.duration || (durMin > 0 ? Math.round(durMin * 60) : 0));
                const genres = typeof row.Genres === "string" ? row.Genres : "";
                return {
                  url,
                  title: title.slice(0, 140),
                  subtitle: genres.slice(0, 80),
                  duration,
                  mediaType: row.mediaType || (url.includes("/Audio/") ? "audio" : "video"),
                };
              })
              .filter(Boolean);
          } else {
            // Simple CSV import (detects Title + StreamUrl/DownloadUrl columns)
            const lines = text.split(/\r?\n/).filter((l) => l.trim());
            if (lines.length > 1) {
              const headers = lines[0].split(",").map((h) => h.replace(/^"|"$/g, "").trim());
              const urlCol = headers.findIndex((h) => /^(StreamUrl|DownloadUrl|url)$/i.test(h));
              const titleCol = headers.findIndex((h) => /^(Title|EpisodeTitle|Name|title)$/i.test(h));
              if (urlCol >= 0) {
                for (let i = 1; i < lines.length; i++) {
                  const cols = lines[i].split(",").map((c) => c.replace(/^"|"$/g, "").trim());
                  const url = cols[urlCol] || "";
                  if (/^https?:\/\//i.test(url)) {
                    parsedEntries.push({
                      url,
                      title: (titleCol >= 0 && cols[titleCol] ? cols[titleCol] : url).slice(0, 140),
                      subtitle: "",
                      duration: 0,
                      mediaType: "video",
                    });
                  }
                }
              }
            }
          }
          // Cap inline entries to 400 so NS8 Redis task payload stays fast & compact
          const capped = parsedEntries.slice(0, 400);
          this.draft.entries = capped;
          this.draft.maxItems = Math.min(50000, Math.max(capped.length, 1));
          this.importSummary =
            parsedEntries.length > 400
              ? `${capped.length} / ${parsedEntries.length} Einträge importiert (Tipp: für 1.000+ Einträge den Live-Jellyfin-Modus nutzen).`
              : `${capped.length} Einträge aus ${file.name} importiert.`;
        } catch (err) {
          this.importSummary = `Import-Fehler: ${err.message || err}`;
        }
      };
      reader.readAsText(file, "utf-8");
    },
    applyDraftToLists() {
      this.draftError = { id: "", title: "", source: "" };
      if (!this.draft.title) {
        this.draftError.title = this.$t("common.required");
        return;
      }
      const id = this.draft.id || this.slugify(this.draft.title) || `list-${this.serverLists.length + 1}`;
      if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(id)) {
        this.draftError.id = "a-z, 0-9, -, _";
        return;
      }

      const obj = {
        id,
        title: this.draft.title,
        kind: this.draft.kind,
        maxItems: Math.max(1, Math.min(50000, Number(this.draft.maxItems) || 500)),
      };

      if (this.draft.kind === "jellyfin") {
        if (!/^https?:\/\//i.test(this.draft.baseUrl || "")) {
          this.draftError.source = this.$t("error.host_invalid_fqdn");
          return;
        }
        obj.baseUrl = this.draft.baseUrl.replace(/\/+$/, "");
        obj.itemTypes = this.draft.itemTypes || "Movie";
        obj.genres = this.draft.genres || "";
        obj.searchTerm = this.draft.searchTerm || "";
        obj.sortBy = this.draft.sortBy || "SortName";
        obj.sortOrder = this.draft.sortOrder || "Ascending";
        if (this.draft.apiKey) obj.apiKey = this.draft.apiKey;
      } else if (this.draft.kind === "plex") {
        if (!/^https?:\/\//i.test(this.draft.baseUrl || "")) {
          this.draftError.source = this.$t("error.host_invalid_fqdn");
          return;
        }
        obj.baseUrl = this.draft.baseUrl.replace(/\/+$/, "");
        if (this.draft.sectionId) obj.sectionId = this.draft.sectionId;
        if (this.draft.apiKey) obj.apiKey = this.draft.apiKey;
      } else if (this.draft.kind === "subsonic") {
        if (!/^https?:\/\//i.test(this.draft.baseUrl || "")) {
          this.draftError.source = this.$t("error.host_invalid_fqdn");
          return;
        }
        obj.baseUrl = this.draft.baseUrl.replace(/\/+$/, "");
        if (this.draft.username) obj.username = this.draft.username;
        if (this.draft.apiKey) obj.apiKey = this.draft.apiKey;
      } else if (this.draft.kind === "json_catalog" || this.draft.kind === "m3u_catalog") {
        if (this.draft.sourceUrl) {
          if (!/^https?:\/\//i.test(this.draft.sourceUrl)) {
            this.draftError.source = this.$t("error.host_invalid_fqdn");
            return;
          }
          obj.sourceUrl = this.draft.sourceUrl;
        } else if (this.draft.entries && this.draft.entries.length) {
          obj.entries = this.draft.entries;
        } else {
          this.draftError.source = this.$t("common.required");
          return;
        }
      } else if (this.isSourceUrlCatalogKind(this.draft.kind)) {
        if (!this.draft.sourceUrl) {
          this.draftError.source = this.$t("common.required");
          return;
        }
        if (!/^https?:\/\//i.test(this.draft.sourceUrl)) {
          this.draftError.source = this.$t("server_lists.invalid_http_url");
          return;
        }
        obj.sourceUrl = this.draft.sourceUrl;
      } else if (this.draft.kind === "xtream") {
        if (!this.draft.baseUrl) {
          this.draftError.source = this.$t("common.required");
          return;
        }
        if (!/^https?:\/\//i.test(this.draft.baseUrl)) {
          this.draftError.source = this.$t("server_lists.invalid_http_url");
          return;
        }
        obj.baseUrl = this.draft.baseUrl.replace(/\/+$/, "");
        obj.itemTypes = XTREAM_ITEM_TYPES.includes(this.draft.itemTypes)
          ? this.draft.itemTypes
          : "Live";
        if (this.draft.username) obj.username = this.draft.username;
        if (this.draft.apiKey) obj.apiKey = this.draft.apiKey;
        if (this.draft.sectionId) obj.sectionId = this.draft.sectionId;
      } else {
        const lines = String(this.draft.manualLines || "")
          .split(/\r?\n/)
          .map((l) => l.trim())
          .filter(Boolean);
        const entries = [];
        for (const line of lines) {
          const parts = line.split("|").map((p) => p.trim());
          const url = parts.length >= 2 ? parts[1] : parts[0];
          const title = parts.length >= 2 ? parts[0] : url;
          if (/^https?:\/\//i.test(url)) {
            entries.push({ url, title: title.slice(0, 140), subtitle: "", duration: 0 });
          }
        }
        if (!entries.length) {
          this.draftError.source = this.$t("common.required");
          return;
        }
        obj.entries = entries;
      }

      if (this.editingIndex >= 0) {
        this.$set(this.serverLists, this.editingIndex, obj);
      } else {
        this.serverLists.push(obj);
      }
      this.resetDraft();
    },
    editList(idx) {
      const item = this.serverLists[idx];
      if (!item) return;
      this.editingIndex = idx;
      this.draftError = { id: "", title: "", source: "" };
      this.draft = {
        ...emptyDraft(),
        ...item,
        manualLines: (item.entries || [])
          .map((e) => (e.title && e.title !== e.url ? `${e.title} | ${e.url}` : e.url))
          .join("\n"),
      };
      if (item.kind === "xtream" && !XTREAM_ITEM_TYPES.includes(this.draft.itemTypes)) {
        this.draft.itemTypes = "Live";
      } else if (item.kind === "jellyfin" && !JELLYFIN_ITEM_TYPES.includes(this.draft.itemTypes)) {
        this.draft.itemTypes = "Movie";
      }
      this.importSummary =
        (item.kind === "json_catalog" || item.kind === "m3u_catalog") && item.entries && item.entries.length
          ? `${item.entries.length} Einträge geladen.`
          : "";
    },
    removeList(idx) {
      this.serverLists.splice(idx, 1);
      if (this.editingIndex === idx) this.resetDraft();
    },
    moveList(idx, delta) {
      const target = idx + delta;
      if (target < 0 || target >= this.serverLists.length) return;
      const copy = [...this.serverLists];
      const moved = copy.splice(idx, 1)[0];
      copy.splice(target, 0, moved);
      this.serverLists = copy;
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
        this.serverLists = Array.isArray(cfg.serverLists) ? [...cfg.serverLists] : [];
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
    async saveAllServerLists() {
      if (!this.host) return;
      this.loading.save = true;
      this.error.save = "";
      this.savedSuccess = false;
      const taskAction = "configure-module";
      const eventId = this.getUuid();

      this.core.$root.$once(`${taskAction}-aborted-${eventId}`, (res, ctx) => {
        console.error(`${ctx.action} aborted`, res);
        this.error.save = this.$t("error.generic_error");
        this.loading.save = false;
      });
      this.core.$root.$once(`${taskAction}-validation-failed-${eventId}`, (errs) => {
        this.loading.save = false;
        this.error.save =
          (errs || []).map((e) => `${e.field}: ${e.error}`).join(", ") ||
          this.$t("error.validation_error");
      });
      this.core.$root.$once(`${taskAction}-completed-${eventId}`, () => {
        this.loading.save = false;
        this.savedSuccess = true;
        this.getConfiguration();
      });

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            lets_encrypt: Boolean(this.currentConfig.lets_encrypt),
            http2https:
              this.currentConfig.http2https !== undefined
                ? Boolean(this.currentConfig.http2https)
                : true,
            serverLists: this.serverLists,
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
      if (res[0]) {
        this.error.save = this.getErrorMessage(res[0]);
        this.loading.save = false;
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
  gap: $spacing-05;
  margin-bottom: $spacing-05;
  flex-wrap: wrap;
}

.hint-text {
  color: #c6c6c6;
  font-size: 0.875rem;
  margin-top: $spacing-02;
}

.list-cards {
  display: flex;
  flex-direction: column;
  gap: $spacing-03;
}

.list-item-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: $spacing-04;
  padding: $spacing-04;
  border: 1px solid #525252;
  flex-wrap: wrap;
}

.list-item-title {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  flex-wrap: wrap;
}

.kind-badge {
  background: #0f62fe;
  color: #fff;
  font-size: 0.75rem;
  padding: 2px 8px;
  border-radius: 10px;
}

.meta-chip {
  color: #c6c6c6;
  font-size: 0.8rem;
}

.list-item-meta {
  color: #a8a8a8;
  font-size: 0.85rem;
  margin-top: $spacing-02;
  word-break: break-all;
}

.list-item-actions {
  display: flex;
  gap: $spacing-02;
  align-items: center;
}

.form-actions {
  display: flex;
  gap: $spacing-03;
  margin-top: $spacing-04;
}

.upload-box input[type="file"] {
  display: block;
  margin-top: $spacing-02;
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: $spacing-03;
}

.preset-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: $spacing-02;
  padding: $spacing-04;
  border: 1px solid #525252;
}

.preset-actions {
  margin-top: $spacing-02;
}
</style>
