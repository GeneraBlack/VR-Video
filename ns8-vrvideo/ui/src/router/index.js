import Vue from "vue";
import VueRouter from "vue-router";
import Status from "../views/Status.vue";
import Settings from "../views/Settings.vue";

Vue.use(VueRouter);

export default new VueRouter({
  mode: "hash",
  routes: [
    { path: "/", redirect: "/status" },
    { path: "/status", name: "status", component: Status },
    { path: "/settings", name: "settings", component: Settings },
  ],
});
