export function toggleSort(state, key) {
  if (state.sort.key === key) {
    state.sort.dir = state.sort.dir === 'asc' ? 'desc' : 'asc';
  } else {
    state.sort.key = key;
    const defaults = { status: 'desc', score: 'desc', country: 'asc' };
    state.sort.dir = defaults[key] || 'asc';
  }
}

export function sortArrow(sort, key) {
  if (sort.key !== key) {
    return '';
  }
  return sort.dir === 'asc' ? '▲' : '▼';
}

export function sortNodes(nodes, sort, statusScore) {
  if (!sort.key) {
    return nodes;
  }
  const items = [...nodes];
  const dir = sort.dir === 'asc' ? 1 : -1;
  const key = sort.key;
  items.sort((a, b) => {
    if (key === 'status') {
      return dir * (statusScore(a) - statusScore(b));
    }
    if (key === 'score') {
      const av = Number(a.score ?? 0);
      const bv = Number(b.score ?? 0);
      return dir * (av - bv);
    }
    if (key === 'country') {
      const av = (a.country || '').toString();
      const bv = (b.country || '').toString();
      return dir * av.localeCompare(bv);
    }
    return 0;
  });
  return items;
}
