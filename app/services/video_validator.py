import cv2
import os
from typing import Dict, Tuple, Optional
from loguru import logger
from ..config import settings
from ..exceptions import FileUploadError

class VideoValidator:
    """Validates video files for quality requirements"""
    
    @staticmethod
    def validate_video_quality(file_path: str) -> Dict:
        """
        Validate video file against quality requirements
        
        Args:
            file_path: Path to the video file
            
        Returns:
            Dict with validation results
            
        Raises:
            FileUploadError: If video doesn't meet requirements
        """
        try:
            # Open video file
            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                raise FileUploadError("Unable to read video file. File may be corrupted.")
            
            # Gets video properties
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = frame_count / fps if fps > 0 else 0
            
            # Gets file size in bytes
            file_size = os.path.getsize(file_path)
            
            # Calculate bitrate (approximate)
            # Bitrate = (file_size * 8) / duration_in_seconds
            bitrate = (file_size * 8) / duration if duration > 0 else 0
            
            cap.release() # closes the video file to free memory
            
            # Validation results
            validation_result = {
                "valid": True,
                "errors": [],
                "warnings": [],
                "video_info": {
                    "width": width,
                    "height": height,
                    "fps": fps,
                    "duration": duration,
                    "bitrate": bitrate,
                    "file_size": file_size
                }
            }
            
            # Logs video properties
            logger.info(f"Video properties - Resolution: {width}x{height}, FPS: {fps:.2f}, Bitrate: {bitrate/1000000:.2f} Mbps")
            
            # Check resolution
            if width < settings.MIN_RESOLUTION_WIDTH or height < settings.MIN_RESOLUTION_HEIGHT:
                validation_result["valid"] = False
                validation_result["errors"].append(
                    f"Resolution too low: {width}x{height}. Minimum required: {settings.MIN_RESOLUTION_WIDTH}x{settings.MIN_RESOLUTION_HEIGHT}"
                )
            
            # Check frame rate
            if fps < settings.MIN_FRAME_RATE:
                validation_result["valid"] = False
                validation_result["errors"].append(
                    f"Frame rate too low: {fps:.2f} FPS. Minimum required: {settings.MIN_FRAME_RATE} FPS"
                )
            
            # Check bitrate
            if bitrate < settings.MIN_BITRATE:
                validation_result["valid"] = False
                validation_result["errors"].append(
                    f"Video quality too low: {bitrate/1000000:.2f} Mbps. Minimum required: {settings.MIN_BITRATE/1000000} Mbps"
                )
            
            # Add warnings for borderline quality
            if width == settings.MIN_RESOLUTION_WIDTH and height == settings.MIN_RESOLUTION_HEIGHT:
                validation_result["warnings"].append("Video resolution is at minimum. Higher resolution recommended for better accuracy.")
            
            if fps <= settings.MIN_FRAME_RATE + 5:
                validation_result["warnings"].append("Frame rate is low. Higher frame rate recommended for smoother tracking.")
            
            if bitrate <= settings.MIN_BITRATE * 1.5:
                validation_result["warnings"].append("Video quality is at minimum. Higher bitrate recommended for clearer facial features.")
            
            # Check for very long videos
            if duration > 3000:  # 50 minutes
                validation_result["warnings"].append("Video is very long. Processing may take several minutes.")
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Error validating video: {str(e)}")
            raise FileUploadError(f"Video validation failed: {str(e)}")
    
    # Takes technical details from validate_video_quality and returns them
    @staticmethod
    def get_video_info_string(video_info: Dict) -> str:
        """Generate human-readable video info string"""
        return (
            f"Resolution: {video_info['width']}x{video_info['height']}, "
            f"FPS: {video_info['fps']:.1f}, "
            f"Duration: {video_info['duration']:.1f}s, "
            f"Quality: {video_info['bitrate']/1000000:.1f} Mbps"
        )
    
    # Returns a short summary of the minimum requirements of videos
    @staticmethod
    def get_requirements_string() -> str:
        """Get string describing video requirements"""
        return (
            f"Minimum Requirements: "
            f"{settings.MIN_RESOLUTION_WIDTH}x{settings.MIN_RESOLUTION_HEIGHT} resolution, "
            f"{settings.MIN_FRAME_RATE} FPS, "
            f"{settings.MIN_BITRATE/1000000} Mbps quality"
        )