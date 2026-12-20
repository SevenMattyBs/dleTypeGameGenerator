import { useState } from 'react';
import AttributeGame from './components/AttributeGame';
import GameGrid from './components/GameGrid';

// Auto-discover all *_full_data.json files in the data directory
const gameModules = import.meta.glob('./data/*_full_data.json', { eager: true });

function formatSourceName(rawKey) {
  return rawKey
    .split('_')
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

function formatGameType(rawType) {
  if (rawType === 'attribute') return 'Attribute Guessing';
  return rawType
    .split('_')
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

const availableGames = Object.entries(gameModules).map(([filePath, moduleContent]) => {
  const content = moduleContent.default || moduleContent;
  // Example path: "./data/naruto_characters_attribute_full_data.json"
  const fileName = filePath.split('/').pop().replace('_full_data.json', '');

  // Extract sourceKey and gameType from fileName (e.g., "naruto_characters_attribute")
  const rawType = content.type || 'attribute';
  let sourceKey = fileName;
  if (fileName.endsWith(`_${rawType}`)) {
    sourceKey = fileName.slice(0, -(rawType.length + 1));
  }

  return {
    id: fileName,
    sourceKey,
    sourceName: formatSourceName(sourceKey),
    gameType: formatGameType(rawType),
    rawType,
    entityCount: Array.isArray(content.data) ? content.data.length : 0,
    columnCount: Array.isArray(content.metadata?.columns) ? content.metadata.columns.length : 0,
    hintCount: Array.isArray(content.metadata?.hints) ? content.metadata.hints.length : 0,
    metadata: content.metadata || {},
    data: content.data || [],
  };
});

export default function App() {
  const [selectedGame, setSelectedGame] = useState(null);

  if (!selectedGame) {
    return <GameGrid games={availableGames} onSelectGame={setSelectedGame} />;
  }

  if (selectedGame.rawType === 'attribute') {
    return (
      <AttributeGame
        key={selectedGame.id}
        title={selectedGame.sourceName}
        metadata={selectedGame.metadata}
        data={selectedGame.data}
        onBack={() => setSelectedGame(null)}
      />
    );
  }

  return (
    <div style={{ padding: '32px', textAlign: 'center' }}>
      <button
        onClick={() => setSelectedGame(null)}
        style={{
          padding: '8px 16px',
          cursor: 'pointer',
          borderRadius: '8px',
          border: '1px solid var(--border)',
          background: 'var(--code-bg)',
          color: 'var(--text-h)',
          marginBottom: '20px',
        }}
      >
        ← Back to Games
      </button>
      <h2>Unsupported game type: {selectedGame.rawType}</h2>
    </div>
  );
}
