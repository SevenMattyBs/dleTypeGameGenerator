import { resolvePath } from '../utils/attributeGameLogic';

const STATUS_COLORS = {
  correct: '#2e7d32',   // Green
  partial: '#ed6c02',   // Orange
  incorrect: '#c62828', // Red
  higher: '#c62828',    // Red + ↑
  lower: '#c62828',     // Red + ↓
};

function formatValue(val, status) {
  let display = Array.isArray(val) ? (val.length ? val.join(', ') : 'None') : String(val);
  if (status === 'higher') display += ' ↑';
  if (status === 'lower') display += ' ↓';
  return display;
}

export default function GuessGrid({ guesses, metadata }) {
  if (guesses.length === 0) return null;

  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ borderCollapse: 'separate', borderSpacing: '6px', width: '100%' }}>
        <thead>
          <tr>
            <th style={{ textAlign: 'left', padding: '8px' }}>Guess</th>
            {metadata.columns.map((col) => (
              <th key={col.column_title} style={{ padding: '8px', textAlign: 'center' }}>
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
                <td style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '8px' }}>
                  {thumb && (
                    <img
                      src={thumb}
                      alt={guess.label}
                      style={{ width: '40px', height: '40px', objectFit: 'cover', borderRadius: '4px' }}
                    />
                  )}
                  <strong>{guess.label}</strong>
                </td>

                {guess.results.map((cell) => (
                  <td
                    key={cell.columnTitle}
                    style={{
                      backgroundColor: STATUS_COLORS[cell.status],
                      color: '#fff',
                      padding: '10px',
                      textAlign: 'center',
                      borderRadius: '6px',
                      fontSize: '14px',
                      minWidth: '90px',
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