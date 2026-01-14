import {
  fetchRegions,
  fetchStandbyPolicy,
  refreshBackupNodes,
  updateStandbyPolicy,
} from '../api/nodes.js';

export function standbyData() {
  return {
    standby: {
      region: '',
      session_order: 'asc',
      exclude_official: false,
    },
    regions: [],
  };
}

export function standbyMethods() {
  return {
    async loadStandbyPolicy() {
      try {
        const data = await fetchStandbyPolicy();
        this.standby.region = data.region || '';
        this.standby.session_order = data.session_order || 'asc';
        this.standby.exclude_official = Boolean(data.exclude_official);
      } catch (err) {
        this.message = err.message || '加载备用节点策略失败';
      }
    },
    async loadRegions() {
      try {
        const data = await fetchRegions();
        this.regions = data.regions || [];
      } catch (err) {
        this.message = err.message || '加载地区列表失败';
      }
    },
    async updateStandbyPolicy() {
      try {
        await updateStandbyPolicy(this.standby);
        this.message = '备用节点策略已更新';
      } catch (err) {
        this.message = err.message || '更新备用节点策略失败';
      }
    },
    async applyStandbyPolicy() {
      try {
        const data = await refreshBackupNodes(this.standby);
        this.message = `已应用并刷新备用节点（${data.count}）`;
      } catch (err) {
        this.message = err.message || '应用备用节点策略失败';
      }
    },
  };
}
