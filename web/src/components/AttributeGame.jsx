import { useState, useMemo } from 'react';
import { resolvePath, evaluateGuess, applyFilters } from '../utils/attributeGameLogic';
import GuessInput from './GuessInput';
import GuessGrid from './GuessGrid';
import HintsPanel from './HintsPanel';
import DataFilters from './DataFilters';

const pickRandom = (data) => (data && data.length > 0 ? data[Math.floor(Math.random() * data.length)] : null);

export default function AttributeGame({ metadata, data, onBack, title }) {
  const [activeFilters, setActiveFilters] = useState({});
  const [showFilters, setShowFilters] = useState(false);

  // Compute filtered data pool based on active filters
  const filteredData = useMemo(
    () => applyFilters(data, metadata.columns, activeFilters),
    [data, metadata.columns, activeFilters]
  );

  const [target, setTarget] = useState(() => pickRandom(data));
  const [guesses, setGuesses] = useState([]);
  const [hasWon, setHasWon] = useState(false);
  const [revealedHints, setRevealedHints] = useState([]);
  const [lastAnswer, setLastAnswer] = useState(null);

  const handleGuess = (guessedItem) => {
    if (hasWon || !target) return;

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
    if (!hasWon && target) {
      setLastAnswer(resolvePath(target, metadata.label));
    } else {
      setLastAnswer(null);
    }
    setTarget(pickRandom(filteredData));
    setGuesses([]);
    setHasWon(false);
    setRevealedHints([]);
  };

  const handleApplyFilters = (newFilters) => {
    const newFiltered = applyFilters(data, metadata.columns, newFilters);
    setActiveFilters(newFilters);
    setShowFilters(false);

    if (!hasWon && target) {
      setLastAnswer(resolvePath(target, metadata.label));
    } else {
      setLastAnswer(null);
    }

    setTarget(pickRandom(newFiltered));
    setGuesses([]);
    setHasWon(false);
    setRevealedHints([]);
  };

  const handleRevealHint = (idx) => {
    setRevealedHints((prev) => [...prev, idx]);
  };

  const guessedLabels = guesses.map((g) => g.label);
  const activeFilterCount = Object.keys(activeFilters).length;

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
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <button
            onClick={() => setShowFilters((prev) => !prev)}
            style={{
              padding: '8px 16px',
              cursor: 'pointer',
              borderRadius: '8px',
              border: activeFilterCount > 0 ? '1px solid var(--accent-border)' : '1px solid var(--border)',
              background: activeFilterCount > 0 ? 'var(--accent-bg)' : 'var(--code-bg)',
              color: activeFilterCount > 0 ? 'var(--accent)' : 'var(--text-h)',
              fontWeight: 600,
              fontSize: '14px',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            ⚙️ Options{activeFilterCount > 0 ? ` (${activeFilterCount})` : ''}
          </button>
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
      </div>

      {showFilters && (
        <DataFilters
          columns={metadata.columns}
          data={data}
          activeFilters={activeFilters}
          onApply={handleApplyFilters}
          onClose={() => setShowFilters(false)}
        />
      )}

      {activeFilterCount > 0 && !showFilters && (
        <div
          style={{
            fontSize: '13px',
            color: 'var(--text)',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <span>
            Active Filters ({activeFilterCount}): Pool reduced to {filteredData.length} of {data.length} items.
          </span>
          <button
            onClick={() => handleApplyFilters({})}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--accent)',
              cursor: 'pointer',
              padding: 0,
              fontSize: '13px',
              textDecoration: 'underline',
            }}
          >
            Clear filters
          </button>
        </div>
      )}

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

      {target && (
        <HintsPanel
          hints={metadata.hints}
          target={target}
          guessCount={guesses.length}
          revealedHints={revealedHints}
          onReveal={handleRevealHint}
        />
      )}

      {filteredData.length === 0 ? (
        <div style={{ padding: '24px', border: '1px dashed var(--border)', borderRadius: '8px', color: 'var(--text)', margin: '16px 0' }}>
          No characters match the current filters. Click &quot;Options&quot; to adjust your filters.
        </div>
      ) : (
        <GuessInput
          data={filteredData}
          metadata={metadata}
          guessedLabels={guessedLabels}
          onGuess={handleGuess}
          disabled={hasWon}
        />
      )}

      <GuessGrid guesses={guesses} metadata={metadata} />
    </div>
  );
}