export function formatRate(value) {
  const units = ['B/s', 'KB/s', 'MB/s', 'GB/s'];
  let rate = Number(value || 0);
  let idx = 0;
  while (rate >= 1024 && idx < units.length - 1) {
    rate /= 1024;
    idx += 1;
  }
  return `${rate.toFixed(1)} ${units[idx]}`;
}
