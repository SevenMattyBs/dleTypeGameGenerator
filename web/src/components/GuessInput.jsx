import { useState } from 'react';
import { resolvePath } from '../utils/attributeGameLogic';

export default function GuessInput({ data, metadata, guessedLabels, onGuess, disabled }) {
  const [query, setQuery] = useState('');

  // Filter items that match the search text and haven't been guessed yet
  const matches = query.trim() === ''
    ? []
    : data
        .filter((item) => {
          const label = String(resolvePath(item, metadata.label) ?? '');
          return (
            !guessedLabels.includes(label) &&
            label.toLowerCase().includes(query.toLowerCase())
          );
        })
        .slice(0, 8); // Cap dropdown at 8 results

  const handleSelect = (item) => {
    onGuess(item);
    setQuery(''); // Clear the search bar after guessing
  };

  return (
    <div style={{ position: 'relative', maxWidth: '350px', marginBottom: '20px' }}>
      <input
        type="text"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={disabled ? 'You won!' : 'Type to search...'}
        disabled={disabled}
        style={{ width: '100%', padding: '10px', fontSize: '16px' }}
      />

      {matches.length > 0 && (
        <ul style={{
          listStyle: 'none', margin: 0, padding: 0,
          border: '1px solid #ccc', background: '#fff',
          position: 'absolute', width: '100%', zIndex: 10
        }}>
          {matches.map((item) => {
            const label = resolvePath(item, metadata.label);
            const thumb = resolvePath(item, metadata.thumbnail);

            return (
              <li
                key={label}
                onClick={() => handleSelect(item)}
                style={{
                  display: 'flex', alignItems: 'center', gap: '10px',
                  padding: '8px', cursor: 'pointer', borderBottom: '1px solid #eee',
                  color: '#000'
                }}
              >
                {thumb && (
                  <img src={thumb} alt={label} style={{ width: '32px', height: '32px', objectFit: 'cover', borderRadius: '4px' }} />
                )}
                <span>{label}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}