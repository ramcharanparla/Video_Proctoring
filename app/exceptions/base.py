# Base exception classes
from fastapi import HTTPException

class VideoProcessingError(HTTPException):
    def __init__(self, detail: str):
        super().__init__(status_code=500, detail=detail)

class FileUploadError(HTTPException):
    def __init__(self, detail: str):
        super().__init__(status_code=400, detail=detail)

class GazeDetectionError(HTTPException):
    def __init__(self, detail: str):
        super().__init__(status_code=500, detail=detail)