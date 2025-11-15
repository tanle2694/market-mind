import { useState, useEffect } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import SocketForm from './components/SocketForm';
import SocketList from './components/SocketList';
import DataViewer from './components/DataViewer';
import './App.css';

const API_URL = 'http://localhost:8000';
const WS_URL = 'ws://localhost:8000/ws';

function App() {
  const [sockets, setSockets] = useState([]);
  const [socketData, setSocketData] = useState([]);
  const [selectedSocket, setSelectedSocket] = useState(null);

  const { isConnected, connectionStatus, messages } = useWebSocket(WS_URL);

  // Fetch sockets on mount
  useEffect(() => {
    fetchSockets();
  }, []);

  // Handle WebSocket messages
  useEffect(() => {
    messages.forEach(msg => {
      handleWebSocketMessage(msg);
    });
  }, [messages]);

  const fetchSockets = async () => {
    try {
      const response = await fetch(`${API_URL}/api/sockets`);
      if (response.ok) {
        const data = await response.json();
        setSockets(data);
      }
    } catch (error) {
      console.error('Error fetching sockets:', error);
    }
  };

  const handleWebSocketMessage = (msg) => {
    switch (msg.type) {
      case 'socket_created':
      case 'socket_updated':
        fetchSockets();
        break;

      case 'socket_deleted':
        setSockets(prev => prev.filter(s => s.id !== msg.socket_id));
        break;

      case 'socket_data':
        setSocketData(prev => [
          ...prev,
          {
            id: Date.now(),
            socket_id: msg.socket_id,
            socket_name: msg.socket_name,
            data: msg.data,
            timestamp: msg.timestamp,
          }
        ].slice(-100)); // Keep last 100 messages
        break;

      case 'socket_status':
        setSockets(prev => prev.map(s =>
          s.id === msg.socket_id
            ? { ...s, status: msg.status }
            : s
        ));
        break;
    }
  };

  const handleCreateSocket = async (socketConfig) => {
    try {
      const response = await fetch(`${API_URL}/api/sockets`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(socketConfig),
      });

      if (response.ok) {
        await fetchSockets();
        return true;
      }
      return false;
    } catch (error) {
      console.error('Error creating socket:', error);
      return false;
    }
  };

  const handleStartSocket = async (socketId) => {
    try {
      const response = await fetch(`${API_URL}/api/sockets/${socketId}/start`, {
        method: 'POST',
      });

      if (response.ok) {
        await fetchSockets();
      }
    } catch (error) {
      console.error('Error starting socket:', error);
    }
  };

  const handleStopSocket = async (socketId) => {
    try {
      const response = await fetch(`${API_URL}/api/sockets/${socketId}/stop`, {
        method: 'POST',
      });

      if (response.ok) {
        await fetchSockets();
      }
    } catch (error) {
      console.error('Error stopping socket:', error);
    }
  };

  const handleDeleteSocket = async (socketId) => {
    if (!confirm('Are you sure you want to delete this socket?')) {
      return;
    }

    try {
      const response = await fetch(`${API_URL}/api/sockets/${socketId}`, {
        method: 'DELETE',
      });

      if (response.ok) {
        await fetchSockets();
      }
    } catch (error) {
      console.error('Error deleting socket:', error);
    }
  };

  const getStatusColor = () => {
    switch (connectionStatus) {
      case 'connected': return '#10b981';
      case 'connecting':
      case 'reconnecting': return '#f59e0b';
      case 'error':
      case 'failed': return '#ef4444';
      default: return '#6b7280';
    }
  };

  const filteredData = selectedSocket
    ? socketData.filter(d => d.socket_id === selectedSocket.id)
    : socketData;

  return (
    <div className="app">
      <header className="app-header">
        <h1>Market Mind - Socket Listener Manager</h1>
        <div className="connection-info">
          <span
            className="status-indicator"
            style={{ backgroundColor: getStatusColor() }}
          ></span>
          <span className="status-text">
            Server: {connectionStatus}
          </span>
        </div>
      </header>

      <div className="app-container">
        <aside className="sidebar">
          <SocketForm onSubmit={handleCreateSocket} />
        </aside>

        <main className="main-content">
          <div className="socket-section">
            <h2>Registered Sockets ({sockets.length})</h2>
            <SocketList
              sockets={sockets}
              onStart={handleStartSocket}
              onStop={handleStopSocket}
              onDelete={handleDeleteSocket}
              onSelect={setSelectedSocket}
              selectedSocket={selectedSocket}
            />
          </div>

          <div className="data-section">
            <DataViewer
              data={filteredData}
              selectedSocket={selectedSocket}
              onClearFilter={() => setSelectedSocket(null)}
            />
          </div>
        </main>
      </div>

      <footer className="app-footer">
        <p>
          Backend: Python FastAPI + asyncio | Frontend: React + Vite |
          Active Sockets: {sockets.filter(s => s.is_active).length} |
          Total Messages: {socketData.length}
        </p>
      </footer>
    </div>
  );
}

export default App;
