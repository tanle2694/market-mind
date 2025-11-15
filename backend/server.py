#!/usr/bin/env python3
"""
Scalable Concurrent WebSocket Server
Handles multiple concurrent connections using asyncio
"""

import asyncio
import json
import logging
import signal
import sys
from datetime import datetime
from typing import Set
import websockets
from websockets.server import WebSocketServerProtocol

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Store all connected clients
connected_clients: Set[WebSocketServerProtocol] = set()

# Statistics
stats = {
    'total_connections': 0,
    'total_messages': 0,
    'start_time': datetime.now()
}


class ConnectionManager:
    """Manages WebSocket connections and message broadcasting"""

    def __init__(self):
        self.active_connections: Set[WebSocketServerProtocol] = set()
        self.lock = asyncio.Lock()

    async def connect(self, websocket: WebSocketServerProtocol):
        """Register a new client connection"""
        async with self.lock:
            self.active_connections.add(websocket)
            stats['total_connections'] += 1
            logger.info(f"Client connected. Total active: {len(self.active_connections)}")

    async def disconnect(self, websocket: WebSocketServerProtocol):
        """Unregister a client connection"""
        async with self.lock:
            self.active_connections.discard(websocket)
            logger.info(f"Client disconnected. Total active: {len(self.active_connections)}")

    async def broadcast(self, message: str, exclude: WebSocketServerProtocol = None):
        """Broadcast message to all connected clients"""
        if not self.active_connections:
            return

        # Create list of send tasks
        tasks = []
        async with self.lock:
            for connection in self.active_connections:
                if connection != exclude:
                    tasks.append(self._send_message(connection, message))

        # Send messages concurrently
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _send_message(self, websocket: WebSocketServerProtocol, message: str):
        """Send message to a specific client with error handling"""
        try:
            await websocket.send(message)
        except websockets.exceptions.ConnectionClosed:
            logger.warning(f"Failed to send message: connection closed")
        except Exception as e:
            logger.error(f"Error sending message: {e}")

    async def send_to_client(self, websocket: WebSocketServerProtocol, message: str):
        """Send message to a specific client"""
        await self._send_message(websocket, message)

    def get_stats(self) -> dict:
        """Get server statistics"""
        uptime = datetime.now() - stats['start_time']
        return {
            'active_connections': len(self.active_connections),
            'total_connections': stats['total_connections'],
            'total_messages': stats['total_messages'],
            'uptime_seconds': uptime.total_seconds()
        }


# Global connection manager
manager = ConnectionManager()


async def handle_message(websocket: WebSocketServerProtocol, message: str):
    """Process incoming messages from clients"""
    try:
        data = json.loads(message)
        msg_type = data.get('type', 'message')

        stats['total_messages'] += 1

        if msg_type == 'message':
            # Broadcast message to all clients
            payload = json.dumps({
                'type': 'message',
                'content': data.get('content', ''),
                'timestamp': datetime.now().isoformat(),
                'sender': data.get('sender', 'Anonymous')
            })
            await manager.broadcast(payload)
            logger.info(f"Broadcasting message: {data.get('content', '')[:50]}...")

        elif msg_type == 'ping':
            # Respond to ping with pong
            pong = json.dumps({'type': 'pong', 'timestamp': datetime.now().isoformat()})
            await manager.send_to_client(websocket, pong)

        elif msg_type == 'stats':
            # Send server statistics
            stats_data = json.dumps({
                'type': 'stats',
                'data': manager.get_stats()
            })
            await manager.send_to_client(websocket, stats_data)

        else:
            logger.warning(f"Unknown message type: {msg_type}")

    except json.JSONDecodeError:
        logger.error(f"Invalid JSON received: {message[:100]}")
        error_msg = json.dumps({
            'type': 'error',
            'content': 'Invalid JSON format'
        })
        await manager.send_to_client(websocket, error_msg)

    except Exception as e:
        logger.error(f"Error handling message: {e}")


async def handle_client(websocket: WebSocketServerProtocol, path: str):
    """Handle individual client connection"""
    client_id = f"{websocket.remote_address[0]}:{websocket.remote_address[1]}"
    logger.info(f"New connection from {client_id}")

    # Register client
    await manager.connect(websocket)

    try:
        # Send welcome message
        welcome = json.dumps({
            'type': 'system',
            'content': 'Connected to WebSocket server',
            'timestamp': datetime.now().isoformat()
        })
        await websocket.send(welcome)

        # Notify other clients
        notification = json.dumps({
            'type': 'system',
            'content': f'Client {client_id} joined',
            'timestamp': datetime.now().isoformat()
        })
        await manager.broadcast(notification, exclude=websocket)

        # Listen for messages
        async for message in websocket:
            await handle_message(websocket, message)

    except websockets.exceptions.ConnectionClosedOK:
        logger.info(f"Connection closed normally: {client_id}")
    except websockets.exceptions.ConnectionClosedError as e:
        logger.warning(f"Connection closed with error: {client_id} - {e}")
    except Exception as e:
        logger.error(f"Error handling client {client_id}: {e}")
    finally:
        # Unregister client
        await manager.disconnect(websocket)

        # Notify other clients
        notification = json.dumps({
            'type': 'system',
            'content': f'Client {client_id} left',
            'timestamp': datetime.now().isoformat()
        })
        await manager.broadcast(notification)


async def main():
    """Main server function"""
    host = '0.0.0.0'
    port = 8765

    # Create server
    async with websockets.serve(
        handle_client,
        host,
        port,
        ping_interval=20,  # Send ping every 20 seconds
        ping_timeout=10,   # Wait 10 seconds for pong
        max_size=10 * 1024 * 1024,  # 10MB max message size
        compression=None   # Disable compression for lower latency
    ):
        logger.info(f"WebSocket server started on ws://{host}:{port}")
        logger.info("Press Ctrl+C to stop the server")

        # Run forever
        await asyncio.Future()  # Run until interrupted


def signal_handler(sig, frame):
    """Handle graceful shutdown"""
    logger.info("\nShutting down server gracefully...")
    sys.exit(0)


if __name__ == '__main__':
    # Setup signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
        sys.exit(1)
