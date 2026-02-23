import { fetchBackupNodes, updateBackupOrder } from '../api/nodes.js';

export function backupData() {
  return {
    backupNodes: [],
    dragIndex: null,
  };
}

export function backupMethods() {
  return {
    async loadBackupNodes() {
      this.message = '';
      try {
        const data = await fetchBackupNodes();
        this.backupNodes = data.items || [];
      } catch (err) {
        this.message = err.message || '加载备用节点失败';
      }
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
      let nextSlot = 1;
      this.backupNodes = this.backupNodes.map((node) => {
        if (node.slot === 0) {
          return node;
        }
        const mapped = { ...node, slot: nextSlot };
        nextSlot += 1;
        return mapped;
      });
      this.dragIndex = null;
      await this.persistBackupOrder();
    },
    async persistBackupOrder() {
      const order = this.backupNodes
        .filter((node) => node.slot !== 0)
        .map((node) => node.node_key);
      try {
        await updateBackupOrder(order);
        this.message = '备用节点顺序已更新';
        await this.loadBackupNodes();
      } catch (err) {
        this.message = err.message || '备用节点排序更新失败';
      }
    },
  };
}
