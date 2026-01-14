import { getJson, putJson } from './http.js';

export function fetchShadowsocks() {
  return getJson('/api/shadowsocks');
}

export function updateShadowsocks(payload) {
  return putJson('/api/shadowsocks', payload);
}
