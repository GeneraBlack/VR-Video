<template>
  <div id="vrvideo-app">
    <Status v-if="activeTab === 'status'" />
    <Settings v-else />
  </div>
</template>

<script>
import Status from "./views/Status.vue";
import Settings from "./views/Settings.vue";

export default {
  name: "App",
  components: {
    Status,
    Settings,
  },
  data() {
    return {
      activeTab: window.location.hash.includes("settings") ? "settings" : "status",
    };
  },
};
</script>
