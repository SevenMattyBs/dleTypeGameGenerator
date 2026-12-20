import { useState } from 'react';
import { resolvePath, evaluateGuess } from '../utils/attributeGameLogic';
import GuessInput from './GuessInput';
import GuessGrid from './GuessGrid';
import HintsPanel from './HintsPanel';

const pickRandom = (data) => data[Math.floor(Math.random() * data.length)];

export default function AttributeGame({ metadata, data }) {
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
    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        <h1>Attribute Game</h1>
        <button onClick={handleReset} style={{ padding: '6px 14px', cursor: 'pointer' }}>
          Reset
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