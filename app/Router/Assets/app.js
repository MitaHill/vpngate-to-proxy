const { createApp } = Vue;

const app = createApp({
  data() {
    return {
      nodes: [],
      source: 'vpngate',
      vpngateLimit: 0,
      vpngateTotal: 0,
      page: '',
      probe: {
        total: 0,
        remaining: 0,
        running: false,
      },
      policy: 'auto_first',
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
    if (this.page === 'nodes') {
      this.loadNodes();
    }
    if (this.page === 'ha') {
      this.loadPolicy();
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
      if (this.page === 'standby' && this.nodes.length && !this.nodes[0].ip) {
        return this.nodes.map((node) => node.country).filter(Boolean);
      }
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
    async loadNodes(force = false) {
      this.message = '';
      this.stopProbe();
      let res;
      if (this.source === 'vpngate') {
        const refresh = force ? '&refresh=1' : '';
        res = await fetch(`/api/vpngate-nodes?limit=${this.vpngateLimit}${refresh}`);
      } else {
        res = await fetch(`/api/nodes?source=${this.source}`);
      }
      if (!res.ok) {
        this.message = '加载节点失败';
        return;
      }
      const data = await res.json();
      if (this.source === 'vpngate') {
        this.nodes = data.items || [];
        this.vpngateTotal = data.total || 0;
        this.probe.total = data.total || 0;
        this.probe.remaining = this.countRemaining();
        this.startProbe();
      } else {
        this.nodes = data;
        this.vpngateTotal = 0;
        this.probe.total = 0;
        this.probe.remaining = 0;
      }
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
    async loadPolicy() {
      const res = await fetch('/api/ha-policy');
      if (!res.ok) {
        this.message = '加载策略失败';
        return;
      }
      const data = await res.json();
      this.policy = data.strategy || 'auto_first';
    },
    async updatePolicy() {
      const res = await fetch('/api/ha-policy', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ strategy: this.policy }),
      });
      if (!res.ok) {
        this.message = '更新策略失败';
        return;
      }
      this.message = '策略已更新';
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
    async removeManual(ip) {
      const res = await fetch(`/api/manual-nodes/${ip}`, { method: 'DELETE' });
      if (!res.ok) {
        this.message = '删除失败';
        return;
      }
      this.message = '已删除';
      await this.loadNodes();
    },
    async connect(ip) {
      this.message = '';
      const source = this.source === 'vpngate' ? 'vpngate' : 'db';
      const res = await fetch('/api/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip, source }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        this.message = data.error || '连接失败';
        return;
      }
      this.message = `已切换到 ${ip}`;
    },
    statusText(node) {
      if (node.probe_ok === null) {
        return '检测中';
      }
      if (node.probe_ok === undefined) {
        return '待检测';
      }
      if (typeof node.probe_ok === 'boolean') {
        return node.probe_ok ? '可用' : '不可用';
      }
      return node.status === 1 ? '可用' : '可疑';
    },
    statusScore(node) {
      if (node.probe_ok === true) {
        return 2;
      }
      if (node.probe_ok === null) {
        return 1;
      }
      if (node.probe_ok === false) {
        return 0;
      }
      if (node.status !== undefined) {
        return node.status === 1 ? 2 : 0;
      }
      return 1;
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
    countRemaining() {
      return this.nodes.filter(
        (node) => node.probe_ok === undefined || node.probe_ok === null,
      ).length;
    },
    async probeNext() {
      if (!this.probe.running || this.source !== 'vpngate') {
        return;
      }
      const res = await fetch(`/api/vpngate-probe?limit=${this.vpngateLimit}`);
      if (!res.ok) {
        this.probe.running = false;
        return;
      }
      const data = await res.json();
      this.probe.total = data.total || this.probe.total;
      this.probe.remaining = data.remaining ?? this.probe.remaining;
      if (data.node) {
        const key = `${data.node.ip}:${data.node.port}`;
        const idx = this.nodes.findIndex(
          (node) => `${node.ip}:${node.port}` === key,
        );
        if (idx >= 0) {
          this.nodes[idx].probe_ok = data.node.probe_ok;
        }
      }
      if (data.done) {
        this.probe.running = false;
        return;
      }
      setTimeout(() => this.probeNext(), 800);
    },
    startProbe() {
      if (this.source !== 'vpngate') {
        return;
      }
      this.probe.running = true;
      this.probeNext();
    },
    stopProbe() {
      this.probe.running = false;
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
