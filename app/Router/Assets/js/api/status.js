import { getJson } from './http.js';

export function fetchGluetunStatus() {
  return getJson('/api/gluetun-status');
}
