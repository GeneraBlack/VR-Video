import Vue from "vue";
import VueI18n from "vue-i18n";
import ns8Lib from "@nethserver/ns8-ui-lib";
import enMessages from "../public/i18n/en/translation.json";
import deMessages from "../public/i18n/de/translation.json";
import App from "./App.vue";

Vue.use(VueI18n);
Vue.use(ns8Lib);

const browserLang = (navigator.language || "en").slice(0, 2).toLowerCase();
const activeLocale = browserLang === "de" ? "de" : "en";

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
  i18n,
  render: (h) => h(App),
}).$mount("#app");
