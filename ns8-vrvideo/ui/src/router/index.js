import Vue from "vue";
import VueRouter from "vue-router";
import Status from "../views/Status.vue";
import Settings from "../views/Settings.vue";
import ServerLists from "../views/ServerLists.vue";
import Community from "../views/Community.vue";
import About from "../views/About.vue";

Vue.use(VueRouter);

const routes = [
  {
    path: "/",
    name: "Status",
    component: Status,
    alias: "/status",
  },
  {
    path: "/settings",
    name: "Settings",
    component: Settings,
  },
  {
    path: "/server-lists",
    name: "ServerLists",
    component: ServerLists,
  },
  {
    path: "/community",
    name: "Community",
    component: Community,
  },
  {
    path: "/about",
    name: "About",
    component: About,
  },
];

const router = new VueRouter({
  base: process.env.BASE_URL,
  routes,
});

export default router;
