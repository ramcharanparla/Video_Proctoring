
import os
from typing import Optional, List
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Application Settings
    APP_NAME: str = "Video Proctoring System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # File Upload Settings
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 500 * 1024 * 1024  # 100MB
    ALLOWED_EXTENSIONS: List[str] = [".mp4", ".avi", ".mov", ".mkv"]
    
    # Video Quality Requirements
    MIN_RESOLUTION_WIDTH: int = 640
    MIN_RESOLUTION_HEIGHT: int = 480
    MIN_FRAME_RATE: float = 15.0
    MIN_BITRATE: int = 1000000  # 1 Mbps in bits per second
    
    # Eye Gaze Detection Settings - More Sensitive
    GAZE_THRESHOLD: float = 0.12  # More sensitive threshold for gaze deviation - how much eye movement is allowed before considering the violation
    
    # How quickly a warning is triggered after detecting suspicious gaze
    WARNING_DURATION: float = 1.0  # Reduced to 1 second for quicker violation detection
    FACE_CONFIDENCE_THRESHOLD: float = 0.5 # minimum confidence level for face detection to count as valid

    # Advanced Gaze Settings
    HORIZONTAL_GAZE_SENSITIVITY: float = 0.08  # Very sensitive to horizontal movement
    VERTICAL_GAZE_SENSITIVITY: float = 0.08    # Very sensitive to vertical movement
    
    # Minimum time the suspicious behavior must persist before it counts as a full violation in the system’s logs or reports
    MIN_VIOLATION_DURATION: float = 1.0        # Minimum 1 second for violation
    FACE_MISSING_THRESHOLD: float = 1.5        # Face missing for 1.5 seconds is violation
    
    # Logging Settings
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "app/logs/app.log"
    
    class Config:
        env_file = ".env"

settings = Settings() # craetes instance

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs("app/logs", exist_ok=True)