import { resolvePath } from '../utils/attributeGameLogic';

export default function HintsPanel({ hints, target, guessCount, revealedHints, onReveal }) {
  if (!hints || hints.length === 0) return null;

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '16px' }}>
      {hints.map((hintPath, idx) => {
        const unlockAt = (idx + 1) * 2; // Unlocks at 2, 4, 6, 8 guesses
        const isUnlocked = guessCount >= unlockAt;
        const isRevealed = revealedHints.includes(idx);
        const hintName = hintPath.split('/').pop();

        if (isRevealed) {
          const val = resolvePath(target, hintPath);
          const displayVal = Array.isArray(val) ? val.join(', ') : (val ?? 'None');
          return (
            <div
              key={hintPath}
              style={{ padding: '6px 12px', background: '#eee', color: '#000', borderRadius: '6px', fontSize: '14px' }}
            >
              <strong>{hintName}:</strong> {displayVal}
            </div>
          );
        }

        return (
          <button
            key={hintPath}
            disabled={!isUnlocked}
            onClick={() => onReveal(idx)}
            style={{ padding: '6px 12px', cursor: isUnlocked ? 'pointer' : 'not-allowed' }}
          >
            {isUnlocked ? `Reveal Hint ${idx + 1}` : `Hint ${idx + 1} (${unlockAt - guessCount} left)`}
          </button>
        );
      })}
    </div>
  );
}