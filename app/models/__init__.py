from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class VideoUploadResponse(BaseModel):
    message: str
    filename: str
    file_size: int
    upload_time: datetime

class ViolationModel(BaseModel):
    type: str
    start_time: float
    end_time: float
    duration: float
    description: str
    direction: Optional[str] = None

class AnalysisResult(BaseModel):
    video_duration: float
    total_violations: int
    total_violation_time: float
    violation_percentage: float
    violations: List[ViolationModel]
    summary: Dict[str, Any]

class APIResponse(BaseModel):
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    timestamp: datetime = datetime.now()

__all__ = [
    "VideoUploadResponse",
    "ViolationModel", 
    "AnalysisResult",
    "APIResponse"
]