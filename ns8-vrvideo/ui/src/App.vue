<template>
  <div id="vrvideo-app">
    <nav class="app-nav">
      <router-link to="/status">{{ $t("status.title") }}</router-link>
      <router-link to="/settings">{{ $t("settings.title") }}</router-link>
    </nav>
    <router-view />
  </div>
</template>

<script>
import { QueryParamService } from "@nethserver/ns8-ui-lib";

export default {
  name: "App",
  mixins: [QueryParamService],
  created() {
    const core = window.parent && window.parent.core ? window.parent.core : this.$root;
    this.$store.commit("setCore", core);

    const hashMatch = window.location.hash.match(/\/apps\/([^/?#]+)/);
    const params = new URLSearchParams(window.location.search);
    const instanceName = params.get("instance") || (hashMatch ? hashMatch[1] : "vrvideo1");
    this.$store.commit("setInstanceName", instanceName);
  },
};
</script>
