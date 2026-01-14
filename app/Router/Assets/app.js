const { createApp } = Vue;

const app = createApp({
  data() {
    return {
      nodes: [],
      source: 'vpngate',
      vpngateLimit: 200,
      vpngateTotal: 0,
      policy: 'auto_first',
      message: '',
      form: {
        ip: '',
        port: 1194,
        sessions: 0,
        country: '',
        score: 0,
        ovpn_config: '',
      },
      ss: {
        cipher: '',
        password: '',
        port: 8388,
      },
    };
  },
  mounted() {
    this.loadPolicy();
    this.loadNodes();
    this.loadShadowsocks();
  },
  methods: {
    async loadNodes() {
      this.message = '';
      let res;
      if (this.source === 'vpngate') {
        res = await fetch(`/api/vpngate-nodes?limit=${this.vpngateLimit}`);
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
      } else {
        this.nodes = data;
        this.vpngateTotal = 0;
      }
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
    async addManual() {
      this.message = '';
      const res = await fetch('/api/manual-nodes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.form),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        this.message = data.error || '添加失败';
        return;
      }
      this.message = '已添加手动节点';
      this.form.ovpn_config = '';
      await this.loadNodes();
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
      if (typeof node.probe_ok === 'boolean') {
        return node.probe_ok ? '可用' : '不可用';
      }
      return node.status === 1 ? '可用' : '可疑';
    },
  },
});

app.config.compilerOptions.delimiters = ['[[', ']]'];
app.mount('#app');
