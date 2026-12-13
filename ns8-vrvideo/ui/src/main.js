import Vue from "vue";
import App from "./App.vue";
import router from "./router";
import store from "./store";

import CarbonComponentsVue from "@carbon/vue";
Vue.use(CarbonComponentsVue);

import axios from "axios";
axios.defaults.timeout = 10000;
import VueAxios from "vue-axios";
Vue.use(VueAxios, axios);

import ns8Lib, { Filters } from "@nethserver/ns8-ui-lib";
Vue.use(ns8Lib);
for (const f in Filters) {
  Vue.filter(f, Filters[f]);
}

import VueDateFns from "vue-date-fns";
Vue.use(VueDateFns);

import LottieAnimation from "lottie-web-vue";
Vue.use(LottieAnimation);

import vueDebounce from "vue-debounce";
Vue.use(vueDebounce);

Vue.config.productionTip = false;

import VueI18n from "vue-i18n";
import enMessages from "../public/i18n/en/translation.json";
import deMessages from "../public/i18n/de/translation.json";

Vue.use(VueI18n);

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
}).$mount("#ns8-app");
