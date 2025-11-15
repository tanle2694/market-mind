"""
Pydantic models for API requests/responses
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class SocketConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    host: str = Field(..., min_length=1, max_length=255)
    port: int = Field(..., gt=0, lt=65536)
    protocol: str = Field(default="tcp", pattern="^(tcp|websocket)$")
    description: Optional[str] = None
    auto_start: bool = False


class SocketConfigUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    host: Optional[str] = Field(None, min_length=1, max_length=255)
    port: Optional[int] = Field(None, gt=0, lt=65536)
    protocol: Optional[str] = Field(None, pattern="^(tcp|websocket)$")
    description: Optional[str] = None
    auto_start: Optional[bool] = None


class SocketConfigResponse(BaseModel):
    id: int
    name: str
    host: str
    port: int
    protocol: str
    description: Optional[str]
    is_active: bool
    auto_start: bool
    status: str
    created_at: datetime
    updated_at: datetime
    last_connected: Optional[datetime]

    class Config:
        from_attributes = True


class SocketDataMessage(BaseModel):
    socket_id: int
    socket_name: str
    data: str
    timestamp: datetime
    message_type: str = "data"


class SocketStatusMessage(BaseModel):
    socket_id: int
    socket_name: str
    status: str
    timestamp: datetime
    message_type: str = "status"
    message: Optional[str] = None
