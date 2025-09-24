"""
Mac-compatible camera handling and MediaPipe processing.
"""
import cv2
import mediapipe as mp
from config import CAMERA_ID, MIN_DETECTION_CONFIDENCE, MIN_TRACKING_CONFIDENCE, MAX_NUM_HANDS


class CameraProcessor:
    """Handles camera capture and MediaPipe hand detection."""
    
    def __init__(self):
        self.cap = None
        self.mp_hands = mp.solutions.hands
        self.hands = None
        
    def initialize(self):
        """Initialize camera and MediaPipe hands."""
        # Initialize camera
        self.cap = cv2.VideoCapture(CAMERA_ID)
        
        if not self.cap.isOpened():
            print("Error: Could not open camera")
            print("Make sure your camera is connected and not being used by another application")
            return False
        
        print("Camera opened successfully")
        
        # Initialize MediaPipe Hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=MAX_NUM_HANDS,
            min_detection_confidence=MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=MIN_TRACKING_CONFIDENCE
        )
        
        return True
    
    def read_frame(self):
        """Read and flip frame from camera."""
        if not self.cap:
            return False, None
            
        success, image = self.cap.read()
        if not success:
            return False, None
        
        # Flip image horizontally for mirror effect
        image = cv2.flip(image, 1)
        return True, image
    
    def process_hands(self, image):
        """Process image with MediaPipe to detect hands."""
        if not self.hands:
            return None
            
        # Convert BGR to RGB for MediaPipe
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_image)
        
        return results
    
    def extract_hand_data(self, results, image_shape):
        """Extract hand landmarks and handedness from MediaPipe results."""
        if not (results.multi_hand_landmarks and results.multi_handedness):
            return [], []
        
        h, w, _ = image_shape
        hand_points = []
        overlay_landmarks = []
        
        for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
            # Get handedness (Left/Right)
            handedness = results.multi_handedness[idx].classification[0].label
            
            # Convert normalized coordinates to pixel coordinates
            landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
            
            # Convert to screen coordinates for overlay
            from mouse_controller import MouseController
            mouse = MouseController()
            screen_width, screen_height = mouse.get_screen_size()
            screen_landmarks = [self._to_screen(x, y, w, h, screen_width, screen_height) for x, y in landmarks]
            
            hand_points.append((handedness, landmarks))
            overlay_landmarks.append(screen_landmarks)
        
        return hand_points, overlay_landmarks
    
    def _to_screen(self, x, y, w, h, screen_width, screen_height):
        """Convert image coordinates to screen coordinates."""
        return int(x / w * screen_width), int(y / h * screen_height)
    
    def cleanup(self):
        """Release camera resources."""
        if self.cap:
            self.cap.release()
        if self.hands:
            self.hands.close()
        cv2.destroyAllWindows()