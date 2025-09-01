import os
import aiofiles
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict
from datetime import datetime
from loguru import logger

from ..config import settings
from ..services import GazeDetectionService, VideoValidator
from ..models import VideoUploadResponse, AnalysisResult, APIResponse
from ..exceptions import FileUploadError, VideoProcessingError

router = APIRouter(prefix="/api/video", tags=["video-analysis"])

# Global instances
gaze_service = GazeDetectionService()
video_validator = VideoValidator()
analysis_results: Dict[str, Dict] = {}  # In-memory storage for results
uploaded_files: Dict[str, str] = {}  # Track uploaded files

@router.post("/upload", response_model=APIResponse)
async def upload_video(file: UploadFile = File(...)):
    """ Upload a video file, validate its quality and store it temporarily for later analysis """
    try:
        # Validate file
        if not file.filename:
            raise FileUploadError("No file selected")
        
        # Check file extension
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            raise FileUploadError(f"File type {file_ext} not allowed. Supported: {settings.ALLOWED_EXTENSIONS}")
        
        # Generate unique filename
        unique_id = str(uuid.uuid4())
        safe_filename = f"{unique_id}_{file.filename.replace(' ', '_')}"
        file_path = os.path.join(settings.UPLOAD_DIR, safe_filename)
        
        # Check file size
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise FileUploadError(f"File size exceeds {settings.MAX_FILE_SIZE / (1024*1024):.0f}MB limit")
        
        # Save file temporarily for validation
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        logger.info(f"File uploaded: {safe_filename}, Size: {len(content)} bytes")
        
        # Validate video quality
        try:
            validation_result = video_validator.validate_video_quality(file_path)
            
            if not validation_result["valid"]:
                # Remove the invalid file
                os.remove(file_path)
                
                error_message = "Video quality does not meet requirements:\n"
                for error in validation_result["errors"]:
                    error_message += f"• {error}\n"
                error_message += f"\n{video_validator.get_requirements_string()}"
                
                raise FileUploadError(error_message)
            
            # Log video info
            video_info = validation_result["video_info"]
            logger.info(f"Video validation passed: {video_validator.get_video_info_string(video_info)}")
            
            # Store file mapping
            uploaded_files[safe_filename] = file_path
            
            # Prepare response data
            upload_response = VideoUploadResponse(
                message="Video uploaded and validated successfully",
                filename=safe_filename,
                file_size=len(content),
                upload_time=datetime.now()
            )
            
            response_data = upload_response.dict()
            response_data["video_info"] = video_info
            response_data["video_info_string"] = video_validator.get_video_info_string(video_info)
            
            # Add warnings if any
            if validation_result["warnings"]:
                response_data["warnings"] = validation_result["warnings"]
            
            return APIResponse(
                success=True,
                data=response_data
            )
            
        except FileUploadError:
            # Remove file if validation fails
            if os.path.exists(file_path):
                os.remove(file_path)
            raise
            
    except FileUploadError:
        raise
    except Exception as e:
        # Clean up file on any error
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)
        logger.error(f"Upload error: {str(e)}")
        raise FileUploadError(f"Upload failed: {str(e)}")

@router.post("/analyze/{filename}")
async def analyze_video(filename: str, background_tasks: BackgroundTasks):
    """Start video analysis"""
    try:
        # Check if file exists in our uploaded files
        if filename in uploaded_files:
            file_path = uploaded_files[filename]
        else:
            file_path = os.path.join(settings.UPLOAD_DIR, filename)
        
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        # Validate video one more time before analysis
        validation_result = video_validator.validate_video_quality(file_path)
        if not validation_result["valid"]:
            raise HTTPException(status_code=400, detail="Video does not meet quality requirements")
        
        # Start analysis in background
        analysis_id = str(uuid.uuid4())
        analysis_results[analysis_id] = {
            "status": "processing", 
            "filename": filename,
            "started_at": datetime.now().isoformat(),
            "progress": 0,
            "video_info": validation_result["video_info"]
        }
        
        background_tasks.add_task(process_video_analysis, analysis_id, file_path)
        
        # Returns APIResponse with the analysis_if adn the video_info
        return APIResponse(
            success=True,
            data={
                "analysis_id": analysis_id,
                "message": "Analysis started",
                "status": "processing",
                "video_info": video_validator.get_video_info_string(validation_result["video_info"])
            }
        )
        
    except Exception as e:
        logger.error(f"Analysis start error: {str(e)}")
        raise VideoProcessingError(f"Failed to start analysis: {str(e)}")

# Checks for anlaysis_results for the analysis_id, if not present returns 404
@router.get("/status/{analysis_id}")
async def get_analysis_status(analysis_id: str):
    """Get analysis status"""
    if analysis_id not in analysis_results:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    return APIResponse(
        success=True,
        data=analysis_results[analysis_id]
    )

# Returns the final video analysis_results for analysis_id and finished processing, otherwise it reports "Analysis not completed yet"
@router.get("/result/{analysis_id}")
async def get_analysis_result(analysis_id: str):
    """Get analysis result"""
    if analysis_id not in analysis_results:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    result = analysis_results[analysis_id]
    
    if result["status"] != "completed":
        return APIResponse(
            success=False,
            error="Analysis not completed yet"
        )
    
    return APIResponse(
        success=True,
        data=result["result"]
    )

# Deletes a specified uploaded file from starage and returns whether the deletion was success
@router.delete("/cleanup/{filename}")
async def cleanup_file(filename: str):
    """Delete uploaded file"""
    try:
        if filename in uploaded_files:
            file_path = uploaded_files[filename]
            del uploaded_files[filename]
        else:
            file_path = os.path.join(settings.UPLOAD_DIR, filename)
        
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"File deleted: {filename}")
            
        return APIResponse(
            success=True,
            data={"message": "File deleted successfully"}
        )
        
    except Exception as e:
        logger.error(f"Cleanup error: {str(e)}")
        return APIResponse(
            success=False,
            error=f"Failed to delete file: {str(e)}"
        )

# Returns a structured JSON with the minimum req settings, human readable string and also recommendation settings
@router.get("/requirements")
async def get_video_requirements():
    """Get video quality requirements"""
    return APIResponse(
        success=True,
        data={
            "requirements": {
                "min_resolution": f"{settings.MIN_RESOLUTION_WIDTH}x{settings.MIN_RESOLUTION_HEIGHT}",
                "min_frame_rate": f"{settings.MIN_FRAME_RATE} FPS",
                "min_bitrate": f"{settings.MIN_BITRATE/1000000} Mbps",
                "max_file_size": f"{settings.MAX_FILE_SIZE/(1024*1024):.0f} MB",
                "supported_formats": settings.ALLOWED_EXTENSIONS
            },
            "requirements_string": video_validator.get_requirements_string(),
            "recommended": {
                "resolution": "720p (1280x720) or higher",
                "frame_rate": "30 FPS",
                "bitrate": "2-5 Mbps",
                "format": "MP4 with H.264 codec"
            }
        }
    )

async def process_video_analysis(analysis_id: str, file_path: str):
    """Background task to process video analysis"""
    try:
        logger.info(f"Starting analysis for {analysis_id}")
        
        # Update status
        analysis_results[analysis_id]["status"] = "processing"
        analysis_results[analysis_id]["progress"] = 10
        
        # Process video
        result = gaze_service.process_video(file_path)
        
        # Add video info to result
        if "video_info" in analysis_results[analysis_id]:
            result["video_info"] = analysis_results[analysis_id]["video_info"]
        
        # Update with results
        analysis_results[analysis_id].update({
            "status": "completed",
            "progress": 100,
            "completed_at": datetime.now().isoformat(),
            "result": result
        })
        
        logger.info(f"Analysis completed for {analysis_id}")
        
    except Exception as e:
        logger.error(f"Analysis failed for {analysis_id}: {str(e)}")
        analysis_results[analysis_id].update({
            "status": "failed",
            "error": str(e),
            "failed_at": datetime.now().isoformat()
        })

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return APIResponse(
        success=True,
        data={
            "status": "healthy",
            "service": "Video Analysis API",
            "requirements": video_validator.get_requirements_string(),
            "timestamp": datetime.now().isoformat()
        }
    )