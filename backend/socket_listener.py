"""
Background socket listener manager
Manages persistent connections to external sockets
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Set, Optional
import socket as socket_module
from websockets.server import WebSocketServerProtocol

logger = logging.getLogger(__name__)


class SocketListener:
    """Listens to a single external socket"""

    def __init__(self, socket_id: int, name: str, host: str, port: int, protocol: str = "tcp"):
        self.socket_id = socket_id
        self.name = name
        self.host = host
        self.port = port
        self.protocol = protocol
        self.is_running = False
        self.task: Optional[asyncio.Task] = None
        self.connected_clients: Set[WebSocketServerProtocol] = set()

    async def start(self):
        """Start listening to the socket"""
        if self.is_running:
            logger.warning(f"Listener {self.name} is already running")
            return

        self.is_running = True
        self.task = asyncio.create_task(self._listen())
        logger.info(f"Started listener for {self.name} ({self.host}:{self.port})")

    async def stop(self):
        """Stop listening to the socket"""
        if not self.is_running:
            return

        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info(f"Stopped listener for {self.name}")

    async def _listen(self):
        """Main listening loop"""
        retry_count = 0
        max_retries = 5

        while self.is_running and retry_count < max_retries:
            try:
                await self._broadcast_status("connecting", "Attempting to connect...")

                if self.protocol == "tcp":
                    await self._listen_tcp()
                elif self.protocol == "websocket":
                    await self._listen_websocket()

                retry_count = 0  # Reset on successful connection

            except asyncio.CancelledError:
                logger.info(f"Listener {self.name} cancelled")
                break
            except Exception as e:
                retry_count += 1
                logger.error(f"Error in listener {self.name}: {e}")
                await self._broadcast_status("error", f"Error: {str(e)}")

                if retry_count < max_retries:
                    wait_time = min(2 ** retry_count, 30)  # Exponential backoff, max 30s
                    logger.info(f"Retrying in {wait_time}s... (attempt {retry_count}/{max_retries})")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Max retries reached for {self.name}")
                    await self._broadcast_status("failed", "Max retries reached")
                    break

        self.is_running = False

    async def _listen_tcp(self):
        """Listen to TCP socket"""
        reader, writer = await asyncio.open_connection(self.host, self.port)

        try:
            await self._broadcast_status("connected", f"Connected to {self.host}:{self.port}")

            while self.is_running:
                # Read data from socket (adjust buffer size as needed)
                data = await asyncio.wait_for(reader.read(4096), timeout=30.0)

                if not data:
                    logger.info(f"Connection closed by {self.name}")
                    break

                # Decode and broadcast data
                try:
                    decoded_data = data.decode('utf-8', errors='replace')
                    await self._broadcast_data(decoded_data)
                except Exception as e:
                    logger.error(f"Error decoding data from {self.name}: {e}")

        except asyncio.TimeoutError:
            logger.warning(f"Timeout reading from {self.name}")
        finally:
            writer.close()
            await writer.wait_closed()
            await self._broadcast_status("disconnected", "Connection closed")

    async def _listen_websocket(self):
        """Listen to WebSocket"""
        import websockets

        uri = f"ws://{self.host}:{self.port}"

        async with websockets.connect(uri) as ws:
            await self._broadcast_status("connected", f"Connected to {uri}")

            while self.is_running:
                try:
                    message = await asyncio.wait_for(ws.recv(), timeout=30.0)
                    await self._broadcast_data(str(message))
                except asyncio.TimeoutError:
                    # Send ping to keep connection alive
                    await ws.ping()

    async def _broadcast_data(self, data: str):
        """Broadcast data to all connected UI clients"""
        from main import connection_manager

        message = {
            "type": "socket_data",
            "socket_id": self.socket_id,
            "socket_name": self.name,
            "data": data,
            "timestamp": datetime.now().isoformat()
        }

        await connection_manager.broadcast(message)

    async def _broadcast_status(self, status: str, message: str = ""):
        """Broadcast status update to all connected UI clients"""
        from main import connection_manager

        status_msg = {
            "type": "socket_status",
            "socket_id": self.socket_id,
            "socket_name": self.name,
            "status": status,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }

        await connection_manager.broadcast(status_msg)


class SocketListenerManager:
    """Manages all socket listeners"""

    def __init__(self):
        self.listeners: Dict[int, SocketListener] = {}

    async def start_listener(self, socket_id: int, name: str, host: str, port: int, protocol: str = "tcp"):
        """Start a listener for a socket"""
        if socket_id in self.listeners:
            logger.warning(f"Listener for socket {socket_id} already exists")
            return

        listener = SocketListener(socket_id, name, host, port, protocol)
        self.listeners[socket_id] = listener
        await listener.start()

    async def stop_listener(self, socket_id: int):
        """Stop a listener"""
        listener = self.listeners.get(socket_id)
        if listener:
            await listener.stop()
            del self.listeners[socket_id]

    async def stop_all(self):
        """Stop all listeners"""
        tasks = [listener.stop() for listener in self.listeners.values()]
        await asyncio.gather(*tasks, return_exceptions=True)
        self.listeners.clear()

    def get_listener(self, socket_id: int) -> Optional[SocketListener]:
        """Get a listener by socket ID"""
        return self.listeners.get(socket_id)

    def is_running(self, socket_id: int) -> bool:
        """Check if a listener is running"""
        listener = self.listeners.get(socket_id)
        return listener.is_running if listener else False


# Global listener manager
listener_manager = SocketListenerManager()
