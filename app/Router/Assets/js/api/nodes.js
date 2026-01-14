import { getJson, putJson, postJson } from './http.js';

export function fetchAllNodes(limit) {
  return getJson(`/api/all-nodes?limit=${limit}`);
}

export function fetchEnabledNodes(limit) {
  return getJson(`/api/enabled-nodes?limit=${limit}`);
}

export function fetchBackupNodes() {
  return getJson('/api/backup-nodes');
}

export function updateBackupOrder(order) {
  return putJson('/api/backup-order', { order });
}

export function fetchStandbyPolicy() {
  return getJson('/api/standby-policy');
}

export function updateStandbyPolicy(payload) {
  return putJson('/api/standby-policy', payload);
}

export function fetchRegions() {
  return getJson('/api/regions');
}

export function connectNode(nodeKey) {
  return postJson('/api/connect', { node_key: nodeKey });
}

export function refreshBackupNodes(payload) {
  return postJson('/api/backup-refresh', payload || {});
}
