const { createApp } = Vue;

const app = createApp({
  data() {
    return {
      page: '',
      nodes: [],
      nodesLimit: 500,
      nodesTotal: 0,
      backupNodes: [],
      dragIndex: null,
      standby: {
        region: '',
        session_order: 'asc',
      },
      sort: {
        key: 'status',
        dir: 'desc',
      },
      gluetun: {
        current_remote: '',
        rx_rate: 0,
        tx_rate: 0,
        logs: [],
      },
      message: '',
      ss: {
        cipher: '',
        password: '',
        port: 8388,
      },
    };
  },
  mounted() {
    this.page = document.getElementById('app')?.dataset?.page || '';
    if (this.page === 'nodes_all') {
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
  computed: {
    sortedNodes() {
      if (!this.sort.key) {
        return this.nodes;
      }
      const items = [...this.nodes];
      const dir = this.sort.dir === 'asc' ? 1 : -1;
      const key = this.sort.key;
      items.sort((a, b) => {
        if (key === 'status') {
          return dir * (this.statusScore(a) - this.statusScore(b));
        }
        if (key === 'score') {
          const av = Number(a.score ?? 0);
          const bv = Number(b.score ?? 0);
          return dir * (av - bv);
        }
        if (key === 'country') {
          const av = (a.country || '').toString();
          const bv = (b.country || '').toString();
          return dir * av.localeCompare(bv);
        }
        return 0;
      });
      return items;
    },
    regions() {
      const set = new Set();
      for (const node of this.nodes) {
        if (node.country) {
          set.add(node.country);
        }
      }
      return Array.from(set).sort((a, b) => a.localeCompare(b));
    },
  },
  methods: {
    async loadAllNodes() {
      this.message = '';
      const res = await fetch(`/api/all-nodes?limit=${this.nodesLimit}`);
      if (!res.ok) {
        this.message = '加载全部节点失败';
        return;
      }
      const data = await res.json();
      this.nodes = data.items || [];
      this.nodesTotal = data.total || 0;
    },
    async loadEnabledNodes() {
      this.message = '';
      const res = await fetch(`/api/enabled-nodes?limit=${this.nodesLimit}`);
      if (!res.ok) {
        this.message = '加载可用节点失败';
        return;
      }
      const data = await res.json();
      this.nodes = data.items || [];
      this.nodesTotal = data.total || 0;
    },
    async loadBackupNodes() {
      this.message = '';
      const res = await fetch('/api/backup-nodes');
      if (!res.ok) {
        this.message = '加载备用节点失败';
        return;
      }
      const data = await res.json();
      this.backupNodes = data.items || [];
    },
    async loadStandbyPolicy() {
      const res = await fetch('/api/standby-policy');
      if (!res.ok) {
        this.message = '加载备用节点策略失败';
        return;
      }
      const data = await res.json();
      this.standby.region = data.region || '';
      this.standby.session_order = data.session_order || 'asc';
    },
    async loadRegions() {
      const res = await fetch('/api/regions');
      if (!res.ok) {
        this.message = '加载地区列表失败';
        return;
      }
      const data = await res.json();
      this.nodes = (data.regions || []).map((country) => ({ country }));
    },
    async updateStandbyPolicy() {
      const res = await fetch('/api/standby-policy', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.standby),
      });
      if (!res.ok) {
        this.message = '更新备用节点策略失败';
        return;
      }
      this.message = '备用节点策略已更新';
    },
    async loadShadowsocks() {
      const res = await fetch('/api/shadowsocks');
      if (!res.ok) {
        this.message = '加载 Shadowsocks 配置失败';
        return;
      }
      const data = await res.json();
      this.ss.cipher = data.cipher || '';
      this.ss.password = data.password || '';
      this.ss.port = data.port || 8388;
    },
    async updateShadowsocks() {
      const res = await fetch('/api/shadowsocks', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.ss),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        this.message = data.error || '更新 Shadowsocks 失败';
        return;
      }
      this.message = 'Shadowsocks 配置已更新并重启容器';
    },
    async connect(nodeKey) {
      this.message = '';
      const res = await fetch('/api/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ node_key: nodeKey }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        this.message = data.error || '连接失败';
        return;
      }
      this.message = '已切换节点';
      if (this.page === 'backup') {
        await this.loadBackupNodes();
      }
    },
    statusText(node) {
      if (this.page === 'nodes_all') {
        return '未检测';
      }
      return '可用';
    },
    statusScore(node) {
      if (this.page === 'nodes_all') {
        return 0;
      }
      return 2;
    },
    toggleSort(key) {
      if (this.sort.key === key) {
        this.sort.dir = this.sort.dir === 'asc' ? 'desc' : 'asc';
      } else {
        this.sort.key = key;
        const defaults = { status: 'desc', score: 'desc', country: 'asc' };
        this.sort.dir = defaults[key] || 'asc';
      }
    },
    sortArrow(key) {
      if (this.sort.key !== key) {
        return '';
      }
      return this.sort.dir === 'asc' ? '▲' : '▼';
    },
    onDragStart(index) {
      if (this.backupNodes[index]?.slot === 0) {
        return;
      }
      this.dragIndex = index;
    },
    async onDrop(index) {
      if (this.dragIndex === null || this.dragIndex === index) {
        this.dragIndex = null;
        return;
      }
      if (this.backupNodes[index]?.slot === 0) {
        this.dragIndex = null;
        return;
      }
      const item = this.backupNodes.splice(this.dragIndex, 1)[0];
      this.backupNodes.splice(index, 0, item);
      this.backupNodes = this.backupNodes.map((node, idx) => {
        if (node.slot === 0) {
          return node;
        }
        return { ...node, slot: idx };
      });
      this.dragIndex = null;
      await this.persistBackupOrder();
    },
    async persistBackupOrder() {
      const order = this.backupNodes
        .filter((node) => node.slot !== 0)
        .map((node) => node.node_key);
      const res = await fetch('/api/backup-order', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order }),
      });
      if (!res.ok) {
        this.message = '备用节点排序更新失败';
      } else {
        this.message = '备用节点顺序已更新';
        await this.loadBackupNodes();
      }
    },
    async loadGluetunStatus() {
      const res = await fetch('/api/gluetun-status');
      if (!res.ok) {
        return;
      }
      const data = await res.json();
      this.gluetun.current_remote = data.current_remote || '';
      this.gluetun.rx_rate = data.rx_rate || 0;
      this.gluetun.tx_rate = data.tx_rate || 0;
      this.gluetun.logs = data.logs || [];
    },
    startGluetunPoll() {
      this.loadGluetunStatus();
      setInterval(() => this.loadGluetunStatus(), 5000);
    },
    formatRate(value) {
      const units = ['B/s', 'KB/s', 'MB/s', 'GB/s'];
      let rate = Number(value || 0);
      let idx = 0;
      while (rate >= 1024 && idx < units.length - 1) {
        rate /= 1024;
        idx += 1;
      }
      return `${rate.toFixed(1)} ${units[idx]}`;
    },
  },
});

app.config.compilerOptions.delimiters = ['[[', ']]'];
app.mount('#app');
