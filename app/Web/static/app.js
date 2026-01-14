const { createApp } = Vue;

createApp({
  data() {
    return {
      nodes: [],
      source: 'all',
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
    };
  },
  mounted() {
    this.loadPolicy();
    this.loadNodes();
  },
  methods: {
    async loadNodes() {
      this.message = '';
      const res = await fetch(`/api/nodes?source=${this.source}`);
      if (!res.ok) {
        this.message = '加载节点失败';
        return;
      }
      this.nodes = await res.json();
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
      const res = await fetch('/api/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        this.message = data.error || '连接失败';
        return;
      }
      this.message = `已切换到 ${ip}`;
    },
  },
}).mount('#app');
