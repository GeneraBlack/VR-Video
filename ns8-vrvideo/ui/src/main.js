import Vue from "vue";
import VueI18n from "vue-i18n";
import CarbonComponentsVue from "@carbon/vue";
import ns8Lib from "@nethserver/ns8-ui-lib";
import "carbon-components/css/carbon-components.min.css";
import enMessages from "../public/i18n/en/translation.json";
import deMessages from "../public/i18n/de/translation.json";
import App from "./App.vue";
import router from "./router";
import store from "./store";

Vue.use(VueI18n);
Vue.use(CarbonComponentsVue);
Vue.use(ns8Lib);

const coreLang =
  window.parent && window.parent.core && window.parent.core.$i18n
    ? window.parent.core.$i18n.locale
    : navigator.language || "en";
const activeLocale = String(coreLang).slice(0, 2).toLowerCase() === "de" ? "de" : "en";

// Always load English alongside the active locale so fallbackLocale works cleanly
const i18n = new VueI18n({
  locale: activeLocale,
  fallbackLocale: "en",
  messages: {
    en: enMessages,
    de: deMessages,
  },
});

new Vue({
  router,
  store,
  i18n,
  render: (h) => h(App),
}).$mount("#app");
