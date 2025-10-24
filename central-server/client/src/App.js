// client/src/App.js
import React, { useState } from 'react';
import './App.css';
import FacilityManager from './components/FacilityManager';
import Dashboard from './components/Dashboard';

// Main App component with simple navigation
function App() {
  const [view, setView] = useState('dashboard'); // 'dashboard' or 'manage'

  return (
    <div className="App">
      <header className="App-header">
        <h1>EasyParkPlus - Central Server</h1>
        <nav>
          <button onClick={() => setView('dashboard')}>Dashboard</button>
          <button onClick={() => setView('manage')}>Manage Facilities</button>
        </nav>
      </header>
      <main>
        {view === 'dashboard' && <Dashboard />}
        {view === 'manage' && <FacilityManager />}
      </main>
    </div>
  );
}

export default App;