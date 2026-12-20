import './GameGrid.css';

export default function GameGrid({ games, onSelectGame }) {
  return (
    <div className="game-lobby">
      <header className="lobby-header">
        <div className="lobby-title-row">
          <h1 className="lobby-title">'Dle Game Suite</h1>
          <span className="lobby-count-badge">
            {games.length} {games.length === 1 ? 'Game Available' : 'Games Available'}
          </span>
        </div>
        <p className="lobby-subtitle">
          Select a game below to test your knowledge against AI-curated attributes and clues.
        </p>
      </header>

      {games.length === 0 ? (
        <div className="no-games">
          <h2>No games discovered yet</h2>
          <p>
            Generated game data files located in <code>web/src/data/</code> will automatically appear here.
          </p>
        </div>
      ) : (
        <div className="game-grid">
          {games.map((game) => (
            <div
              key={game.id}
              className="game-card"
              role="button"
              tabIndex={0}
              onClick={() => onSelectGame(game)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectGame(game);
                }
              }}
            >
              <div>
                <div className="card-top">
                  <h2 className="game-source-name">{game.sourceName}</h2>
                  <span className="game-type-badge">{game.gameType}</span>
                </div>

                <div className="card-stats">
                  <div className="stat-item">
                    <span className="stat-label">Data Source</span>
                    <span className="stat-value">{game.sourceKey}</span>
                  </div>
                  <div className="stat-item">
                    <span className="stat-label">Playable Entities</span>
                    <span className="stat-value">{game.entityCount}</span>
                  </div>
                  <div className="stat-item">
                    <span className="stat-label">Attributes / Clues</span>
                    <span className="stat-value">{game.columnCount} columns</span>
                  </div>
                  {game.hintCount > 0 && (
                    <div className="stat-item">
                      <span className="stat-label">Available Hints</span>
                      <span className="stat-value">{game.hintCount}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="card-footer">
                <button
                  type="button"
                  className="play-button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectGame(game);
                  }}
                >
                  Play Game →
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
