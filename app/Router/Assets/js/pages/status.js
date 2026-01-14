import { fetchGluetunStatus } from '../api/status.js';
import { formatRate } from '../utils/format.js';

export function statusData() {
  return {
    gluetun: {
      current_remote: '',
      rx_rate: 0,
      tx_rate: 0,
      logs: [],
    },
  };
}

export function statusMethods() {
  return {
    async loadGluetunStatus() {
      try {
        const data = await fetchGluetunStatus();
        this.gluetun.current_remote = data.current_remote || '';
        this.gluetun.rx_rate = data.rx_rate || 0;
        this.gluetun.tx_rate = data.tx_rate || 0;
        this.gluetun.logs = data.logs || [];
      } catch (err) {
        this.message = err.message || '获取 Gluetun 状态失败';
      }
    },
    startGluetunPoll() {
      this.loadGluetunStatus();
      setInterval(() => this.loadGluetunStatus(), 5000);
    },
    formatRate(value) {
      return formatRate(value);
    },
  };
}
