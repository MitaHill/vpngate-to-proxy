import { fetchAllNodes, fetchEnabledNodes, connectNode } from '../api/nodes.js';
import { toggleSort, sortArrow, sortNodes } from '../utils/sort.js';

export function nodesData() {
  return {
    nodes: [],
    nodesLimit: 500,
    nodesTotal: 0,
    sort: {
      key: 'status',
      dir: 'desc',
    },
  };
}

export function nodesComputed() {
  return {
    sortedNodes() {
      return sortNodes(this.nodes, this.sort, (node) => this.statusScore(node));
    },
  };
}

export function nodesMethods() {
  return {
    async loadAllNodes() {
      this.message = '';
      try {
        const data = await fetchAllNodes(this.nodesLimit);
        this.nodes = data.items || [];
        this.nodesTotal = data.total || 0;
      } catch (err) {
        this.message = err.message || '加载全部节点失败';
      }
    },
    async loadEnabledNodes() {
      this.message = '';
      try {
        const data = await fetchEnabledNodes(this.nodesLimit);
        this.nodes = data.items || [];
        this.nodesTotal = data.total || 0;
      } catch (err) {
        this.message = err.message || '加载可用节点失败';
      }
    },
    async connect(nodeKey) {
      this.message = '';
      try {
        await connectNode(nodeKey);
        this.message = '已切换节点';
        if (this.page === 'backup') {
          await this.loadBackupNodes();
        }
      } catch (err) {
        this.message = err.message || '连接失败';
      }
    },
    statusText(node) {
      if (this.page === 'nodes_all') {
        return node.enabled ? '可用' : '不可用';
      }
      return node.enabled ? '可用' : '不可用';
    },
    statusScore(node) {
      if (node.enabled) {
        return 2;
      }
      return 0;
    },
    toggleSort(key) {
      toggleSort(this, key);
    },
    sortArrow(key) {
      return sortArrow(this.sort, key);
    },
  };
}
