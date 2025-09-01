# Exception handler logic
from fastapi import Request
from fastapi.responses import JSONResponse
from .base import VideoProcessingError, FileUploadError, GazeDetectionError
import traceback
from loguru import logger

async def video_processing_exception_handler(request: Request, exc: VideoProcessingError):
    logger.error(f"Video processing error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "type": "video_processing_error"}
    )

async def file_upload_exception_handler(request: Request, exc: FileUploadError):
    logger.error(f"File upload error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "type": "file_upload_error"}
    )

async def gaze_detection_exception_handler(request: Request, exc: GazeDetectionError):
    logger.error(f"Gaze detection error: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "type": "gaze_detection_error"}
    )

async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {str(exc)}\n{traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": "general_error"}
    )