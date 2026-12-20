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