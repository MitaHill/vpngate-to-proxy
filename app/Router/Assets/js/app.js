import { nodesData, nodesComputed, nodesMethods } from './pages/nodes.js';
import { backupData, backupMethods } from './pages/backup.js';
import { standbyData, standbyMethods } from './pages/standby.js';
import { shadowsocksData, shadowsocksMethods } from './pages/shadowsocks.js';
import { statusData, statusMethods } from './pages/status.js';

const { createApp } = window.Vue;

const app = createApp({
  data() {
    return {
      page: '',
      message: '',
      ...nodesData(),
      ...backupData(),
      ...standbyData(),
      ...shadowsocksData(),
      ...statusData(),
    };
  },
  computed: {
    ...nodesComputed(),
  },
  mounted() {
    this.page = document.getElementById('app')?.dataset?.page || '';
    if (this.page === 'nodes_all') {
      this.nodesLimit = 0;
      this.loadAllNodes();
    }
    if (this.page === 'nodes_enabled') {
      this.loadEnabledNodes();
    }
    if (this.page === 'backup') {
      this.loadBackupNodes();
    }
    if (this.page === 'standby') {
      this.loadStandbyPolicy();
      this.loadRegions();
    }
    if (this.page === 'ss') {
      this.loadShadowsocks();
    }
    if (this.page === 'status') {
      this.startGluetunPoll();
    }
  },
  methods: {
    ...nodesMethods(),
    ...backupMethods(),
    ...standbyMethods(),
    ...shadowsocksMethods(),
    ...statusMethods(),
  },
});

app.config.compilerOptions.delimiters = ['[[', ']]'];
app.mount('#app');
