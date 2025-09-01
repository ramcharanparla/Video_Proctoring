import cv2
import mediapipe as mp
import numpy as np
import time
from typing import List, Dict, Tuple, Optional, Any
from loguru import logger
from ..config import settings
from ..exceptions import GazeDetectionError, VideoProcessingError

class GazeDetectionService:
    def __init__(self):
        """
        Intilize the gaze detection service

        - sets up mediapipe face mesh for facial landmark detection
        - configures to detect a single face with refined landmarks for eyes/iris
        - stores landmark indices for left eye, right eye, and iris tracking
        """
        self.mp_face_mesh = mp.solutions.face_mesh
        self.mp_drawing = mp.solutions.drawing_utils
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # Key landmark indices for eye tracking
        self.LEFT_EYE_LANDMARKS = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
        self.RIGHT_EYE_LANDMARKS = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
        
        # Iris landmarks
        self.LEFT_IRIS = [474, 475, 476, 477]
        self.RIGHT_IRIS = [469, 470, 471, 472]

    def detect_face_landmarks(self, frame: np.ndarray) -> Optional[Any]:
        """
        Detect face landmarks in the given video frame

        steps:
        - convert frame from BGR (opencv) to RGB (mediapipe format)
        - run mediapipe face mesh detection
        - return the first detected face landmarks, or none if no face found

        :param frame: single video frame (numpy array)
        :return: mediapipe landmarks for one face or none
        """
        try:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(rgb_frame) # Runs face landmark detection
            
            if results.multi_face_landmarks:
                return results.multi_face_landmarks[0]
            return None
        except Exception as e:
            logger.error(f"Error detecting face landmarks: {str(e)}")
            return None

    def get_eye_center_and_iris(self, landmarks, eye_landmarks: List[int], iris_landmarks: List[int], frame_shape: Tuple[int, int]) -> Tuple[np.ndarray, np.ndarray]:
        """
        Calculate eye center and iris position

        steps:
        - convert normalized landmark coordinates to pixel positions
        - find average position of eye landmarks - eye center
        - find average postition of iris landmarks - iris center
        - return both centers
        """
        h, w = frame_shape[:2]
        
        # Get eye corner points
        eye_points = []
        for idx in eye_landmarks:
            if idx < len(landmarks.landmark):
                point = landmarks.landmark[idx]
                x = int(point.x * w)
                y = int(point.y * h)
                eye_points.append([x, y])
        
        if not eye_points:
            return np.array([0, 0]), np.array([0, 0])
            
        eye_points = np.array(eye_points)
        eye_center = np.mean(eye_points, axis=0)
        
        # Get iris center
        iris_points = []
        for idx in iris_landmarks:
            if idx < len(landmarks.landmark):
                point = landmarks.landmark[idx]
                x = int(point.x * w)
                y = int(point.y * h)
                iris_points.append([x, y])
        
        if not iris_points:
            return eye_center, eye_center
            
        iris_center = np.mean(iris_points, axis=0)
        
        return eye_center, iris_center

    def calculate_gaze_ratio(self, eye_center: np.ndarray, iris_center: np.ndarray) -> Tuple[float, float]:
        """
        Calculate horizontal and vertical gaze ratios for an eye
        
        - ratio is calculated as the difference between iris and eye center
        - normalized by approximate eye dimensions for scale independence
        """
        # Calculate the difference between iris and eye center to find pixel(vector) offset from the eye center
        diff = iris_center - eye_center
        
        # Normalize by eye size (approximate)
        eye_width = 20  # Approximate eye width in pixels
        eye_height = 12  # Approximate eye height in pixels
        
        # Normalize the offsets - compare gaze direction across different videos
        horizontal_ratio = diff[0] / eye_width
        vertical_ratio = diff[1] / eye_height
        
        return horizontal_ratio, vertical_ratio

    def is_looking_center(self, left_ratio: Tuple[float, float], right_ratio: Tuple[float, float]) -> bool:
        """
        Determine if the person is looking at the center of the screen
        
        - average horizontal and vertical ratios of left and right eyes
        - compares them against a threshold from settings
        """
        # Average left and right eye movements
        avg_h_ratio = (left_ratio[0] + right_ratio[0]) / 2
        avg_v_ratio = (left_ratio[1] + right_ratio[1]) / 2
        
        # Check if within the allowed threshold
        return (abs(avg_h_ratio) < settings.GAZE_THRESHOLD and 
                abs(avg_v_ratio) < settings.GAZE_THRESHOLD)

    def get_gaze_direction(self, left_ratio: Tuple[float, float], right_ratio: Tuple[float, float]) -> str:
        """
        Get the direction of gaze

        - average ratios fo both eyes
        - compares against threshold to classify direction as:
            "center", "left", "right", "up", "down"
        """
        avg_h_ratio = (left_ratio[0] + right_ratio[0]) / 2
        avg_v_ratio = (left_ratio[1] + right_ratio[1]) / 2
        
        direction = "center"
        
        if abs(avg_h_ratio) > settings.GAZE_THRESHOLD:
            if avg_h_ratio > 0:
                direction = "right"
            else:
                direction = "left"
        
        if abs(avg_v_ratio) > settings.GAZE_THRESHOLD:
            if avg_v_ratio > 0:
                direction += "_down" if direction != "center" else "down"
            else:
                direction += "_up" if direction != "center" else "up"
        
        return direction

    def process_video(self, video_path: str, progress_callback=None) -> Dict:
        """
        Process a video and detect gaze violations

        workflow:

        - open the video and get FPS, frame count, duration
        - for each frame:
            - detect face landmarks
            - if no face detected - track face-missing time
            - record violation if thresholds are exceeded
        - log progress periodically
        - after processing, summarize results:
            - total violations, total violation time, violation percentage
            - breakdown of gaze vs face-missing violations
        """
        try:
            # opens video file and check for success
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise VideoProcessingError(f"Unable to open video file: {video_path}")
            
            # get video fps, total frames and duration
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = total_frames / fps if fps > 0 else 0
            
            violations = []
            current_violation = None
            face_missing_start = None
            
            logger.info(f"Processing video: {video_path}, Duration: {duration:.2f}s, FPS: {fps}")
            
            # Read each frame until video ends
            frame_count = 0
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # calculates how far into the video we are in seconds
                current_time = frame_count / fps if fps > 0 else frame_count
                landmarks = self.detect_face_landmarks(frame) # attempts to detect face landmarks for the current frame
                
                if landmarks is None:
                    # Face is missing
                    if face_missing_start is None:
                        face_missing_start = current_time
                    elif current_time - face_missing_start >= settings.WARNING_DURATION:
                        # Add face missing violation
                        violations.append({
                            "type": "face_missing",
                            "start_time": face_missing_start,
                            "end_time": current_time,
                            "duration": current_time - face_missing_start,
                            "description": "Face not detected in frame"
                        })
                        face_missing_start = None
                else:
                    face_missing_start = None
                    
                    # Get eye centers and iris center for left and right eyes
                    try:
                        left_eye_center, left_iris_center = self.get_eye_center_and_iris(
                            landmarks, self.LEFT_EYE_LANDMARKS, self.LEFT_IRIS, frame.shape
                        )
                        right_eye_center, right_iris_center = self.get_eye_center_and_iris(
                            landmarks, self.RIGHT_EYE_LANDMARKS, self.RIGHT_IRIS, frame.shape
                        )
                        
                        # calculates normalized gaze ratios
                        left_ratio = self.calculate_gaze_ratio(left_eye_center, left_iris_center)
                        right_ratio = self.calculate_gaze_ratio(right_eye_center, right_iris_center)
                        
                        is_center = self.is_looking_center(left_ratio, right_ratio) # checks if gaze is centered
                        gaze_direction = self.get_gaze_direction(left_ratio, right_ratio) # determine gaze direction
                        
                        # Track gaze deviation violations
                        if not is_center:
                            if current_violation is None:
                                current_violation = {
                                    "type": "gaze_deviation",
                                    "start_time": current_time,
                                    "direction": gaze_direction
                                }
                        else:
                            if current_violation is not None:
                                # End current violation if it lasted more than threshold
                                violation_duration = current_time - current_violation["start_time"]
                                if violation_duration >= settings.WARNING_DURATION:
                                    current_violation.update({
                                        "end_time": current_time,
                                        "duration": violation_duration,
                                        "description": f"Looking {current_violation['direction']} for {violation_duration:.2f} seconds"
                                    })
                                    violations.append(current_violation)
                                current_violation = None
                    
                    except Exception as e:
                        logger.warning(f"Error processing landmarks at frame {frame_count}: {str(e)}")
                
                # Logging process - every 30 frames and every 5 seconds
                frame_count += 1
                if frame_count % 30 == 0 or frame_count == 1:
                    logger.info(f"Processing frame {frame_count}/{total_frames} ({(frame_count/total_frames)*100: .1f}%)")
                
                # Progress reporting
                if frame_count % max(1, int(fps * 5)) == 0:  # Every 5 seconds
                    progress = (frame_count / total_frames) * 100 if total_frames > 0 else 0
                    logger.info(f"Processing progress: {progress:.1f}%")
                    if progress_callback:
                        progress_callback(progress)
            
            # Handle ongoing violation at end - unfinished gaze violation
            if current_violation is not None:
                violation_duration = duration - current_violation["start_time"]
                if violation_duration >= settings.WARNING_DURATION:
                    current_violation.update({
                        "end_time": duration,
                        "duration": violation_duration,
                        "description": f"Looking {current_violation['direction']} for {violation_duration:.2f} seconds"
                    })
                    violations.append(current_violation)
            
            # Handle ongoing face missing at end - unfinished face missing violation
            if face_missing_start is not None:
                violation_duration = duration - face_missing_start
                violations.append({
                    "type": "face_missing",
                    "start_time": face_missing_start,
                    "end_time": duration,
                    "duration": violation_duration,
                    "description": "Face not detected in frame"
                })
            
            cap.release()
            
            # Calculate summary statistics
            total_violation_time = sum(v["duration"] for v in violations)
            violation_percentage = (total_violation_time / duration) * 100 if duration > 0 else 0
            
            result = {
                "video_duration": duration,
                "total_violations": len(violations),
                "total_violation_time": total_violation_time,
                "violation_percentage": violation_percentage,
                "violations": violations,
                "summary": {
                    "gaze_violations": len([v for v in violations if v["type"] == "gaze_deviation"]),
                    "face_missing_violations": len([v for v in violations if v["type"] == "face_missing"]),
                    "avg_violation_duration": total_violation_time / len(violations) if violations else 0
                }
            }
            
            logger.info(f"Video processing completed. Found {len(violations)} violations ({violation_percentage:.2f}% of video)")
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing video: {str(e)}")
            raise GazeDetectionError(f"Failed to process video: {str(e)}")
        finally:
            if 'cap' in locals():
                cap.release()