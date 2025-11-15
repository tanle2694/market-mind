import './SocketList.css';

function SocketList({ sockets, onStart, onStop, onDelete, onSelect, selectedSocket }) {
  const getStatusBadge = (status, isActive) => {
    const colors = {
      running: '#10b981',
      stopped: '#6b7280',
      connecting: '#f59e0b',
      connected: '#10b981',
      error: '#ef4444',
      failed: '#ef4444',
      disconnected: '#6b7280',
    };

    const color = colors[status] || '#6b7280';

    return (
      <span className="status-badge" style={{ backgroundColor: color }}>
        {isActive ? '🟢' : '⚫'} {status}
      </span>
    );
  };

  if (sockets.length === 0) {
    return (
      <div className="empty-state">
        <p>No sockets registered yet.</p>
        <p>Use the form on the left to register your first socket.</p>
      </div>
    );
  }

  return (
    <div className="socket-list">
      {sockets.map(socket => (
        <div
          key={socket.id}
          className={`socket-card ${selectedSocket?.id === socket.id ? 'selected' : ''}`}
          onClick={() => onSelect(socket)}
        >
          <div className="socket-header">
            <h3>{socket.name}</h3>
            {getStatusBadge(socket.status, socket.is_active)}
          </div>

          <div className="socket-details">
            <p><strong>Endpoint:</strong> {socket.host}:{socket.port}</p>
            <p><strong>Protocol:</strong> {socket.protocol.toUpperCase()}</p>
            {socket.description && (
              <p><strong>Description:</strong> {socket.description}</p>
            )}
            {socket.last_connected && (
              <p><strong>Last Connected:</strong> {new Date(socket.last_connected).toLocaleString()}</p>
            )}
            {socket.auto_start && (
              <p className="auto-start-badge">⚡ Auto-start enabled</p>
            )}
          </div>

          <div className="socket-actions">
            {socket.is_active ? (
              <button
                className="btn btn-stop"
                onClick={(e) => {
                  e.stopPropagation();
                  onStop(socket.id);
                }}
              >
                ⏹ Stop
              </button>
            ) : (
              <button
                className="btn btn-start"
                onClick={(e) => {
                  e.stopPropagation();
                  onStart(socket.id);
                }}
              >
                ▶ Start
              </button>
            )}

            <button
              className="btn btn-delete"
              onClick={(e) => {
                e.stopPropagation();
                onDelete(socket.id);
              }}
              disabled={socket.is_active}
            >
              🗑 Delete
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

export default SocketList;
