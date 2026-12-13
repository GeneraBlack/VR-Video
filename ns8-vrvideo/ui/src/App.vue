<template>
  <div id="ns8-app">
    <cv-content id="main-content" class="app-content">
      <AppSideMenu />
      <AppMobileSideMenu />
      <router-view />
    </cv-content>
  </div>
</template>

<script>
import AppSideMenu from "./components/AppSideMenu";
import AppMobileSideMenu from "./components/AppMobileSideMenu";
import { mapState, mapActions } from "vuex";
import {
  QueryParamService,
  TaskService,
  UtilService,
} from "@nethserver/ns8-ui-lib";
import to from "await-to-js";

export default {
  name: "App",
  components: { AppSideMenu, AppMobileSideMenu },
  mixins: [QueryParamService, TaskService, UtilService],
  computed: {
    ...mapState(["instanceName", "instanceLabel", "core"]),
  },
  created() {
    const core = window.parent && window.parent.core ? window.parent.core : this.$root;
    this.setCoreInStore(core);

    const parentHash =
      window.parent && window.parent.location
        ? window.parent.location.hash || ""
        : "";
    const match = /#\/apps\/([a-zA-Z0-9_-]+)/.exec(parentHash);
    const params = new URLSearchParams(window.location.search);
    const instanceName = (match && match[1]) || params.get("instance") || "vrvideo1";
    this.setInstanceNameInStore(instanceName);
    this.setAppName();
    this.getInstanceLabel();

    // Listen to route changes triggered from NS8 Core (e.g. "Configure" notification button)
    const context = this;
    window.addEventListener(
      "changeRoute",
      function (e) {
        const requestedPage = e.detail;
        if (requestedPage && context.$route.path !== "/" + requestedPage) {
          context.$router.replace(requestedPage).catch(() => {});
        }
      },
      false
    );

    // Configure global shortcuts in NS8 Core
    if (core && core.$root) {
      core.$root.$emit("configureKeyboardShortcuts", window);
    }

    const queryParams = this.getQueryParamsForApp();
    const requestedPage = queryParams.page || "status";
    if (requestedPage !== "status") {
      this.$router.replace(requestedPage).catch(() => {});
    }
  },
  methods: {
    ...mapActions([
      "setInstanceNameInStore",
      "setInstanceLabelInStore",
      "setCoreInStore",
      "setAppNameInStore",
    ]),
    async getInstanceLabel() {
      const taskAction = "get-name";
      const eventId = this.getUuid();

      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getInstanceLabelAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getInstanceLabelCompleted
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
        this.createErrorNotificationForApp(
          err,
          this.$t("task.cannot_create_task", { action: taskAction })
        );
      }
    },
    getInstanceLabelAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
    },
    getInstanceLabelCompleted(_taskContext, taskResult) {
      if (taskResult && taskResult.output && taskResult.output.name) {
        this.setInstanceLabelInStore(taskResult.output.name);
      }
    },
    setAppName() {
      const metadata = require("../public/metadata.json");
      this.setAppNameInStore(metadata.name || "VR-Video");
    },
  },
};
</script>

<style lang="scss">
@import "styles/carbon-utils";
</style>
