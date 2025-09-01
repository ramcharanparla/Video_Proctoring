from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import sys
import os

from app.config import settings
from app.apis import video_router
from app.exceptions import (
    VideoProcessingError,
    FileUploadError,
    GazeDetectionError,
    video_processing_exception_handler,
    file_upload_exception_handler,
    gaze_detection_exception_handler,
    general_exception_handler
)

# Configure logging
logger.remove()
logger.add(sys.stdout, level=settings.LOG_LEVEL)
logger.add(settings.LOG_FILE, rotation="10 MB", level=settings.LOG_LEVEL)

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Advanced Video Proctoring System with Eye Gaze Tracking",
    debug=settings.DEBUG
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add exception handlers
app.add_exception_handler(Exception, general_exception_handler)
app.add_exception_handler(VideoProcessingError, video_processing_exception_handler)
app.add_exception_handler(FileUploadError, file_upload_exception_handler)
app.add_exception_handler(GazeDetectionError, gaze_detection_exception_handler)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Create directories
try:
    os.makedirs("templates", exist_ok=True)
    os.makedirs("static", exist_ok=True)
except Exception as e:
    logger.error(f"Failed to create directories: {str(e)}")

# Initialize templates
templates = Jinja2Templates(directory="templates")

# Include routers
app.include_router(video_router)

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Serve the main UI"""
    try:
        return templates.TemplateResponse("index.html", {"request": request})
    except Exception as e:
        logger.error(f"Error rendering template: {str(e)}")
        raise

@app.on_event("startup")
async def startup_event():
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    
@app.on_event("shutdown") 
async def shutdown_event():
    logger.info("Shutting down application")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )