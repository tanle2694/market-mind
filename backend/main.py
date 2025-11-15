"""
Main FastAPI application
Provides REST API for socket management and WebSocket for real-time updates
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Set
import logging
import json
from datetime import datetime
from contextlib import asynccontextmanager

from database import init_db, get_session, SocketConfig
from models import (
    SocketConfigCreate,
    SocketConfigUpdate,
    SocketConfigResponse,
)
from socket_listener import listener_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for UI clients"""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"UI client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"UI client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """Broadcast message to all connected UI clients"""
        if not self.active_connections:
            return

        disconnected = set()
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error sending to client: {e}")
                disconnected.add(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self.active_connections.discard(conn)


connection_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Market Mind server...")
    await init_db()

    # Start auto-start sockets
    async with async_session_maker() as session:
        result = await session.execute(
            select(SocketConfig).where(SocketConfig.auto_start == True)
        )
        auto_start_sockets = result.scalars().all()

        for socket_config in auto_start_sockets:
            logger.info(f"Auto-starting socket: {socket_config.name}")
            await listener_manager.start_listener(
                socket_config.id,
                socket_config.name,
                socket_config.host,
                socket_config.port,
                socket_config.protocol
            )
            socket_config.is_active = True
            socket_config.status = "running"

        await session.commit()

    logger.info("Server started successfully")

    yield

    # Shutdown
    logger.info("Shutting down server...")
    await listener_manager.stop_all()
    logger.info("Server stopped")


app = FastAPI(title="Market Mind API", version="1.0.0", lifespan=lifespan)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# REST API Endpoints

@app.get("/")
async def root():
    return {
        "message": "Market Mind API",
        "version": "1.0.0",
        "endpoints": {
            "sockets": "/api/sockets",
            "websocket": "/ws"
        }
    }


@app.get("/api/sockets", response_model=List[SocketConfigResponse])
async def get_sockets(session: AsyncSession = Depends(get_session)):
    """Get all socket configurations"""
    result = await session.execute(select(SocketConfig))
    sockets = result.scalars().all()
    return sockets


@app.get("/api/sockets/{socket_id}", response_model=SocketConfigResponse)
async def get_socket(socket_id: int, session: AsyncSession = Depends(get_session)):
    """Get a specific socket configuration"""
    result = await session.execute(
        select(SocketConfig).where(SocketConfig.id == socket_id)
    )
    socket_config = result.scalar_one_or_none()

    if not socket_config:
        raise HTTPException(status_code=404, detail="Socket not found")

    return socket_config


@app.post("/api/sockets", response_model=SocketConfigResponse, status_code=201)
async def create_socket(
    socket_data: SocketConfigCreate,
    session: AsyncSession = Depends(get_session)
):
    """Create a new socket configuration"""
    socket_config = SocketConfig(
        name=socket_data.name,
        host=socket_data.host,
        port=socket_data.port,
        protocol=socket_data.protocol,
        description=socket_data.description,
        auto_start=socket_data.auto_start,
    )

    session.add(socket_config)
    await session.commit()
    await session.refresh(socket_config)

    logger.info(f"Created socket configuration: {socket_config.name}")

    # Broadcast update to all UI clients
    await connection_manager.broadcast({
        "type": "socket_created",
        "socket": SocketConfigResponse.model_validate(socket_config).model_dump()
    })

    return socket_config


@app.patch("/api/sockets/{socket_id}", response_model=SocketConfigResponse)
async def update_socket(
    socket_id: int,
    socket_data: SocketConfigUpdate,
    session: AsyncSession = Depends(get_session)
):
    """Update a socket configuration"""
    result = await session.execute(
        select(SocketConfig).where(SocketConfig.id == socket_id)
    )
    socket_config = result.scalar_one_or_none()

    if not socket_config:
        raise HTTPException(status_code=404, detail="Socket not found")

    # Cannot update if socket is active
    if socket_config.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot update active socket. Stop it first."
        )

    # Update fields
    update_data = socket_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(socket_config, field, value)

    socket_config.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(socket_config)

    logger.info(f"Updated socket configuration: {socket_config.name}")

    # Broadcast update
    await connection_manager.broadcast({
        "type": "socket_updated",
        "socket": SocketConfigResponse.model_validate(socket_config).model_dump()
    })

    return socket_config


@app.delete("/api/sockets/{socket_id}")
async def delete_socket(socket_id: int, session: AsyncSession = Depends(get_session)):
    """Delete a socket configuration"""
    result = await session.execute(
        select(SocketConfig).where(SocketConfig.id == socket_id)
    )
    socket_config = result.scalar_one_or_none()

    if not socket_config:
        raise HTTPException(status_code=404, detail="Socket not found")

    # Stop listener if running
    if socket_config.is_active:
        await listener_manager.stop_listener(socket_id)

    await session.delete(socket_config)
    await session.commit()

    logger.info(f"Deleted socket configuration: {socket_config.name}")

    # Broadcast update
    await connection_manager.broadcast({
        "type": "socket_deleted",
        "socket_id": socket_id
    })

    return {"message": "Socket deleted successfully"}


@app.post("/api/sockets/{socket_id}/start")
async def start_socket(socket_id: int, session: AsyncSession = Depends(get_session)):
    """Start listening to a socket"""
    result = await session.execute(
        select(SocketConfig).where(SocketConfig.id == socket_id)
    )
    socket_config = result.scalar_one_or_none()

    if not socket_config:
        raise HTTPException(status_code=404, detail="Socket not found")

    if socket_config.is_active:
        raise HTTPException(status_code=400, detail="Socket is already active")

    # Start listener
    await listener_manager.start_listener(
        socket_config.id,
        socket_config.name,
        socket_config.host,
        socket_config.port,
        socket_config.protocol
    )

    # Update database
    socket_config.is_active = True
    socket_config.status = "running"
    socket_config.last_connected = datetime.utcnow()
    await session.commit()

    logger.info(f"Started socket: {socket_config.name}")

    return {"message": f"Socket {socket_config.name} started successfully"}


@app.post("/api/sockets/{socket_id}/stop")
async def stop_socket(socket_id: int, session: AsyncSession = Depends(get_session)):
    """Stop listening to a socket"""
    result = await session.execute(
        select(SocketConfig).where(SocketConfig.id == socket_id)
    )
    socket_config = result.scalar_one_or_none()

    if not socket_config:
        raise HTTPException(status_code=404, detail="Socket not found")

    if not socket_config.is_active:
        raise HTTPException(status_code=400, detail="Socket is not active")

    # Stop listener
    await listener_manager.stop_listener(socket_id)

    # Update database
    socket_config.is_active = False
    socket_config.status = "stopped"
    await session.commit()

    logger.info(f"Stopped socket: {socket_config.name}")

    return {"message": f"Socket {socket_config.name} stopped successfully"}


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates to UI"""
    await connection_manager.connect(websocket)

    try:
        # Send initial connection message
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to Market Mind server",
            "timestamp": datetime.now().isoformat()
        })

        # Keep connection alive and handle incoming messages
        while True:
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
                msg_type = message.get("type")

                if msg_type == "ping":
                    await websocket.send_json({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    })

            except json.JSONDecodeError:
                logger.error(f"Invalid JSON from client: {data}")

    except WebSocketDisconnect:
        logger.info("UI client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        connection_manager.disconnect(websocket)


# Import async_session_maker for lifespan
from database import async_session_maker

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
