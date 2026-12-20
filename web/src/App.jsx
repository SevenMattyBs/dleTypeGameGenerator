import gameFile from './data/naruto_characters_attribute_full_data.json'; // <-- match your filename here
import AttributeGame from './components/AttributeGame';

function App() {
  if (gameFile.type === 'attribute') {
    return <AttributeGame metadata={gameFile.metadata} data={gameFile.data} />;
  }

  return <div>Unsupported game type: {gameFile.type}</div>;
}

export default App;