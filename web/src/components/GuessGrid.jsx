import { resolvePath } from '../utils/attributeGameLogic';

const STATUS_COLORS = {
  correct: '#2e7d32',   // Green
  partial: '#ed6c02',   // Orange
  incorrect: '#c62828', // Red
  higher: '#c62828',    // Red + ↑
  lower: '#c62828',     // Red + ↓
};

function formatValue(val, status) {
  let display;
  if (Array.isArray(val)) {
    display = val.length ? val.join(', ') : 'None';
  } else if (val === null || val === undefined || val === '') {
    display = 'None';
  } else {
    display = String(val);
  }

  if (status === 'higher') display += ' ↑';
  if (status === 'lower') display += ' ↓';
  return display;
}

export default function GuessGrid({ guesses, metadata }) {
  if (guesses.length === 0) return null;

  return (
    <div style={{ overflowX: 'auto', width: '100%', WebkitOverflowScrolling: 'touch' }}>
      <table style={{ borderCollapse: 'separate', borderSpacing: '4px', width: '100%', tableLayout: 'auto' }}>
        <thead>
          <tr>
            <th style={{ textAlign: 'left', padding: '6px 8px', fontSize: '13px', fontWeight: 600, minWidth: '110px' }}>
              Guess
            </th>
            {metadata.columns.map((col) => (
              <th
                key={col.column_title}
                style={{
                  padding: '6px 4px',
                  textAlign: 'center',
                  fontSize: '13px',
                  fontWeight: 600,
                  wordBreak: 'break-word',
                  hyphens: 'auto',
                }}
              >
                {col.column_title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {guesses.map((guess) => {
            const thumb = resolvePath(guess.item, metadata.thumbnail);

            return (
              <tr key={guess.label}>
                <td style={{ padding: '6px 8px', minWidth: '110px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    {thumb && (
                      <img
                        src={thumb}
                        alt={guess.label}
                        style={{ width: '36px', height: '36px', objectFit: 'cover', borderRadius: '4px', flexShrink: 0 }}
                      />
                    )}
                    <strong style={{ fontSize: '13px', wordBreak: 'break-word' }}>{guess.label}</strong>
                  </div>
                </td>

                {guess.results.map((cell) => (
                  <td
                    key={cell.columnTitle}
                    style={{
                      backgroundColor: STATUS_COLORS[cell.status],
                      color: '#fff',
                      padding: '8px 4px',
                      textAlign: 'center',
                      borderRadius: '6px',
                      fontSize: '13px',
                      lineHeight: '1.25',
                      wordBreak: 'break-word',
                    }}
                  >
                    {formatValue(cell.value, cell.status)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}