import { useState } from 'react';
import { resolvePath, evaluateGuess } from '../utils/attributeGameLogic';
import GuessInput from './GuessInput';
import GuessGrid from './GuessGrid';
import HintsPanel from './HintsPanel';

const pickRandom = (data) => data[Math.floor(Math.random() * data.length)];

export default function AttributeGame({ metadata, data, onBack, title }) {
  const [target, setTarget] = useState(() => pickRandom(data));
  const [guesses, setGuesses] = useState([]);
  const [hasWon, setHasWon] = useState(false);
  const [revealedHints, setRevealedHints] = useState([]);
  const [lastAnswer, setLastAnswer] = useState(null);

  const handleGuess = (guessedItem) => {
    if (hasWon) return;

    setLastAnswer(null); // Clear previous-round message once a new guess is made
    const results = evaluateGuess(guessedItem, target, metadata.columns);
    const label = resolvePath(guessedItem, metadata.label);
    const targetLabel = resolvePath(target, metadata.label);

    setGuesses((prev) => [{ item: guessedItem, label, results }, ...prev]);

    if (label === targetLabel) {
      setHasWon(true);
    }
  };

  const handleReset = () => {
    if (!hasWon) {
      setLastAnswer(resolvePath(target, metadata.label));
    } else {
      setLastAnswer(null);
    }
    setTarget(pickRandom(data));
    setGuesses([]);
    setHasWon(false);
    setRevealedHints([]);
  };

  const handleRevealHint = (idx) => {
    setRevealedHints((prev) => [...prev, idx]);
  };

  const guessedLabels = guesses.map((g) => g.label);

  return (
    <div style={{ padding: '24px', fontFamily: 'var(--sans, sans-serif)', maxWidth: '100%', margin: '0 auto', width: '100%', boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '24px', flexWrap: 'wrap', gap: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          {onBack && (
            <button
              onClick={onBack}
              style={{
                padding: '8px 16px',
                cursor: 'pointer',
                borderRadius: '8px',
                border: '1px solid var(--border)',
                background: 'var(--code-bg)',
                color: 'var(--text-h)',
                fontWeight: 500,
                fontSize: '14px',
              }}
            >
              ← Back to Games
            </button>
          )}
          <h1 style={{ margin: 0, fontSize: '28px', color: 'var(--text-h)' }}>
            {title || 'Attribute Game'}
          </h1>
        </div>
        <button
          onClick={handleReset}
          style={{
            padding: '8px 16px',
            cursor: 'pointer',
            borderRadius: '8px',
            border: '1px solid var(--accent-border)',
            background: 'var(--accent-bg)',
            color: 'var(--accent)',
            fontWeight: 600,
            fontSize: '14px',
          }}
        >
          Reset Round
        </button>
      </div>

      {lastAnswer && (
        <p style={{ color: '#c62828', fontWeight: 'bold' }}>
          Previous answer was: {lastAnswer}
        </p>
      )}

      {hasWon && (
        <p style={{ color: '#2e7d32', fontWeight: 'bold' }}>
          You got it in {guesses.length} {guesses.length === 1 ? 'guess' : 'guesses'}!
        </p>
      )}

      <HintsPanel
        hints={metadata.hints}
        target={target}
        guessCount={guesses.length}
        revealedHints={revealedHints}
        onReveal={handleRevealHint}
      />

      <GuessInput
        data={data}
        metadata={metadata}
        guessedLabels={guessedLabels}
        onGuess={handleGuess}
        disabled={hasWon}
      />

      <GuessGrid guesses={guesses} metadata={metadata} />
    </div>
  );
}