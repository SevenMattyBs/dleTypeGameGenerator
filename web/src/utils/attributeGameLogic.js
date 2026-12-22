// 1. Resolve path from flat map, with fallback to nested traversal if needed
export function resolvePath(obj, path) {
  if (!obj || !path) return undefined;
  if (path in obj) return obj[path];
  return path.split('/').reduce((acc, key) => {
    if (acc === null || acc === undefined) return undefined;
    return acc[key];
  }, obj);
}

const normalize = (val) => String(val ?? '').trim().toLowerCase();
const toArray = (val) => (Array.isArray(val) ? val : val ? [val] : []);

// Extract unique filter options / ranges for a given column
export function getColumnFilterOptions(data, column) {
  if (!Array.isArray(data) || !column) return null;
  const path = column.data_path;
  const type = column.dataType || column.data_type;

  if (type === 'string' || type === 'array') {
    const counts = new Map();
    data.forEach((item) => {
      const raw = resolvePath(item, path);
      if (type === 'array') {
        const arr = toArray(raw);
        arr.forEach((v) => {
          const s = String(v ?? '').trim();
          if (s && s !== 'None') {
            counts.set(s, (counts.get(s) || 0) + 1);
          }
        });
      } else {
        const s = String(Array.isArray(raw) ? raw[0] ?? '' : raw ?? '').trim();
        if (s && s !== 'None') {
          counts.set(s, (counts.get(s) || 0) + 1);
        }
      }
    });

    const values = Array.from(counts.entries())
      .map(([value, count]) => ({ value, count }))
      .sort((a, b) => a.value.localeCompare(b.value, undefined, { numeric: true, sensitivity: 'base' }));

    return { type, values };
  }

  if (type === 'number') {
    let min = Infinity;
    let max = -Infinity;
    data.forEach((item) => {
      const raw = resolvePath(item, path);
      const num = parseFloat(raw);
      if (!isNaN(num)) {
        if (num < min) min = num;
        if (num > max) max = num;
      }
    });
    return {
      type: 'number',
      min: min === Infinity ? '' : min,
      max: max === -Infinity ? '' : max,
    };
  }

  if (type === 'date') {
    let minTime = Infinity;
    let maxTime = -Infinity;
    data.forEach((item) => {
      const raw = resolvePath(item, path);
      const time = Date.parse(raw);
      if (!isNaN(time)) {
        if (time < minTime) minTime = time;
        if (time > maxTime) maxTime = time;
      }
    });
    return {
      type: 'date',
      min: minTime === Infinity ? '' : new Date(minTime).toISOString().slice(0, 10),
      max: maxTime === -Infinity ? '' : new Date(maxTime).toISOString().slice(0, 10),
    };
  }

  return null;
}

// Filter dataset based on active criteria
export function applyFilters(data, columns, filters) {
  if (!Array.isArray(data)) return [];
  if (!filters || Object.keys(filters).length === 0) return data;

  const columnMap = new Map();
  (columns || []).forEach((col) => {
    if (col && col.data_path) {
      columnMap.set(col.data_path, col);
    }
  });

  return data.filter((item) => {
    for (const [path, filter] of Object.entries(filters)) {
      if (!filter) continue;
      const col = columnMap.get(path);
      const type = filter.type || (col ? col.dataType || col.data_type : undefined);

      if (type === 'string') {
        const { selectedValues } = filter;
        if (Array.isArray(selectedValues) && selectedValues.length > 0) {
          const raw = resolvePath(item, path);
          const rawStr = normalize(Array.isArray(raw) ? raw[0] : raw);
          const matches = selectedValues.some((sv) => normalize(sv) === rawStr);
          if (!matches) return false;
        }
      } else if (type === 'array') {
        const { selectedValues } = filter;
        if (Array.isArray(selectedValues) && selectedValues.length > 0) {
          const raw = resolvePath(item, path);
          const itemArr = toArray(raw).map(normalize);
          const matches = selectedValues.some((sv) => itemArr.includes(normalize(sv)));
          if (!matches) return false;
        }
      } else if (type === 'number') {
        const { min, max } = filter;
        const hasMin = min !== undefined && min !== '' && !isNaN(Number(min));
        const hasMax = max !== undefined && max !== '' && !isNaN(Number(max));

        if (hasMin || hasMax) {
          const raw = resolvePath(item, path);
          const num = parseFloat(raw);
          if (isNaN(num)) return false;
          if (hasMin && num < Number(min)) return false;
          if (hasMax && num > Number(max)) return false;
        }
      } else if (type === 'date') {
        const { min, max } = filter;
        const hasMin = Boolean(min);
        const hasMax = Boolean(max);

        if (hasMin || hasMax) {
          const raw = resolvePath(item, path);
          const time = Date.parse(raw);
          if (isNaN(time)) return false;
          if (hasMin && time < Date.parse(min)) return false;
          if (hasMax && time > Date.parse(max)) return false;
        }
      }
    }
    return true;
  });
}

// 2. Compare a guessed item against the target item across all columns
export function evaluateGuess(guess, target, columns) {
  return columns.map((col) => {
    const guessVal = resolvePath(guess, col.data_path);
    const targetVal = resolvePath(target, col.data_path);
    const type = col.dataType || col.data_type; // handles either casing

    let status = 'incorrect';

    if (type === 'string') {
      status = normalize(guessVal) === normalize(targetVal) ? 'correct' : 'incorrect';
    } 
    else if (type === 'ordered_string' || type === 'orderedString') {
      const gStr = normalize(Array.isArray(guessVal) ? guessVal[0] : guessVal);
      const tStr = normalize(Array.isArray(targetVal) ? targetVal[0] : targetVal);

      if (!gStr || !tStr) {
        status = gStr === tStr && gStr !== '' ? 'correct' : 'incorrect';
      } else if (gStr === tStr) {
        status = 'correct';
      } else {
        const cmp = tStr.localeCompare(gStr, undefined, { numeric: true, sensitivity: 'base' });
        status = cmp > 0 ? 'higher' : 'lower'; // target is higher (later) or lower (earlier) in order
      }
    }
    else if (type === 'array') {
      const gArr = toArray(guessVal).map(normalize);
      const tArr = toArray(targetVal).map(normalize);
      const intersection = gArr.filter((item) => tArr.includes(item));

      if (intersection.length === gArr.length && gArr.length === tArr.length) {
        status = 'correct';
      } else if (intersection.length > 0) {
        status = 'partial';
      }
    } 
    else if (type === 'number') {
      const gNum = parseFloat(guessVal);
      const tNum = parseFloat(targetVal);

      if (!isNaN(gNum) && !isNaN(tNum)) {
        if (gNum === tNum) status = 'correct';
        else status = tNum > gNum ? 'higher' : 'lower'; // target is higher or lower
      }
    } 
    else if (type === 'date') {
      const gTime = Date.parse(guessVal);
      const tTime = Date.parse(targetVal);

      if (!isNaN(gTime) && !isNaN(tTime)) {
        if (gTime === tTime) status = 'correct';
        else status = tTime > gTime ? 'higher' : 'lower'; // target is later or earlier
      }
    }

    return {
      columnTitle: col.column_title,
      value: guessVal ?? 'None',
      status, // 'correct' | 'partial' | 'incorrect' | 'higher' | 'lower'
    };
  });
}