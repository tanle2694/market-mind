import { useState } from 'react';

function SocketForm({ onSubmit }) {
  const [formData, setFormData] = useState({
    name: '',
    host: '',
    port: '',
    protocol: 'tcp',
    description: '',
    auto_start: false,
  });

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const socketConfig = {
      ...formData,
      port: parseInt(formData.port),
    };

    const success = await onSubmit(socketConfig);

    if (success) {
      // Reset form
      setFormData({
        name: '',
        host: '',
        port: '',
        protocol: 'tcp',
        description: '',
        auto_start: false,
      });
    }
  };

  return (
    <div className="socket-form">
      <h2>Register New Socket</h2>
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label>Name *</label>
          <input
            type="text"
            name="name"
            value={formData.name}
            onChange={handleChange}
            placeholder="e.g., Production Server"
            required
          />
        </div>

        <div className="form-group">
          <label>Host *</label>
          <input
            type="text"
            name="host"
            value={formData.host}
            onChange={handleChange}
            placeholder="e.g., 192.168.1.100"
            required
          />
        </div>

        <div className="form-group">
          <label>Port *</label>
          <input
            type="number"
            name="port"
            value={formData.port}
            onChange={handleChange}
            placeholder="e.g., 9000"
            min="1"
            max="65535"
            required
          />
        </div>

        <div className="form-group">
          <label>Protocol</label>
          <select
            name="protocol"
            value={formData.protocol}
            onChange={handleChange}
          >
            <option value="tcp">TCP</option>
            <option value="websocket">WebSocket</option>
          </select>
        </div>

        <div className="form-group">
          <label>Description</label>
          <textarea
            name="description"
            value={formData.description}
            onChange={handleChange}
            placeholder="Optional description..."
            rows="3"
          />
        </div>

        <div className="form-group checkbox">
          <label>
            <input
              type="checkbox"
              name="auto_start"
              checked={formData.auto_start}
              onChange={handleChange}
            />
            <span>Auto-start on server restart</span>
          </label>
        </div>

        <button type="submit" className="btn btn-primary">
          Register Socket
        </button>
      </form>
    </div>
  );
}

export default SocketForm;
