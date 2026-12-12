import Vue from "vue";
import Vuex from "vuex";

Vue.use(Vuex);

export default new Vuex.Store({
  state: {
    instanceName: "",
    core: null,
    isNotificationDrawerShown: false,
  },
  mutations: {
    setInstanceName(state, name) {
      state.instanceName = name;
    },
    setCore(state, core) {
      state.core = core;
    },
  },
});
