import { useRef, useEffect } from 'react';
import './DataViewer.css';

function DataViewer({ data, selectedSocket, onClearFilter }) {
  const dataEndRef = useRef(null);

  const scrollToBottom = () => {
    dataEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [data]);

  const formatTimestamp = (timestamp) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString();
  };

  return (
    <div className="data-viewer">
      <div className="data-header">
        <h2>
          Real-time Data
          {selectedSocket && (
            <span className="filter-badge">
              Filtered by: {selectedSocket.name}
              <button className="clear-filter" onClick={onClearFilter}>×</button>
            </span>
          )}
        </h2>
        <div className="data-count">
          {data.length} message{data.length !== 1 ? 's' : ''}
        </div>
      </div>

      <div className="data-messages">
        {data.length === 0 ? (
          <div className="empty-state">
            <p>No data received yet.</p>
            <p>Start a socket to begin receiving data.</p>
          </div>
        ) : (
          <>
            {data.map(item => (
              <div key={item.id} className="data-message">
                <div className="message-meta">
                  <span className="socket-name">{item.socket_name}</span>
                  <span className="timestamp">{formatTimestamp(item.timestamp)}</span>
                </div>
                <div className="message-data">
                  <pre>{item.data}</pre>
                </div>
              </div>
            ))}
            <div ref={dataEndRef} />
          </>
        )}
      </div>
    </div>
  );
}

export default DataViewer;
