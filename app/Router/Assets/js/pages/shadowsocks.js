import { fetchShadowsocks, updateShadowsocks } from '../api/settings.js';

export function shadowsocksData() {
  return {
    ss: {
      cipher: '',
      password: '',
      port: 8388,
    },
  };
}

export function shadowsocksMethods() {
  return {
    async loadShadowsocks() {
      try {
        const data = await fetchShadowsocks();
        this.ss.cipher = data.cipher || '';
        this.ss.password = data.password || '';
        this.ss.port = data.port || 8388;
      } catch (err) {
        this.message = err.message || '加载 Shadowsocks 配置失败';
      }
    },
    async updateShadowsocks() {
      try {
        await updateShadowsocks(this.ss);
        this.message = 'Shadowsocks 配置已更新并重启容器';
      } catch (err) {
        this.message = err.message || '更新 Shadowsocks 失败';
      }
    },
  };
}
