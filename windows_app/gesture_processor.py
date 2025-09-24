"""
Hand gesture recognition and processing utilities.
"""
import math
import time
from config import (
    CLICK_DISTANCE_THRESHOLD, SCROLL_DISTANCE_THRESHOLD, HOLD_THRESHOLD,
    CLICK_COOLDOWN, ZOOM_COOLDOWN, DOUBLE_CLICK_WINDOW, DOUBLE_CLICK_DISTANCE,
    DRAG_DEADZONE, SCROLL_SENSITIVITY
)


class GestureProcessor:
    """Processes hand gestures and maintains gesture state."""
    
    def __init__(self):
        self.reset_state()
    
    def reset_state(self):
        """Reset all gesture tracking state."""
        self.last_left_click_time = 0
        self.last_right_click_time = 0
        self.last_zoom_time = 0
        self.last_left_click_pos = None
        self.is_holding_left = False
        self.is_holding_right = False
        self.pinch_start_time = 0
        self.drag_start_pos = None
        self.is_scroll_active = False
        self.last_scroll_y = None
        self.prev_zoom_distance = None
    
    @staticmethod
    def fingers_up(landmarks):
        """Return which fingers are up based on landmarks."""
        return [landmarks[i][1] < landmarks[j][1] for i,j in [(8,6),(12,10),(16,14),(20,18)]] + [landmarks[4][0] > landmarks[3][0]]
    
    @staticmethod
    def is_fist(landmarks):
        """Check if hand is in a fist position (all fingers down)."""
        return not any(GestureProcessor.fingers_up(landmarks))
    
    @staticmethod
    def get_distance(p1, p2):
        """Calculate Euclidean distance between two points."""
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])
    
    @staticmethod
    def to_screen(x, y, w, h, screen_width, screen_height):
        """Convert camera coordinates to screen coordinates."""
        return int(x / w * screen_width), int(y / h * screen_height)
    
    def check_toggle_gesture(self, landmarks):
        """Check for app toggle gesture (pinky + ring + middle fingers up)."""
        f = self.fingers_up(landmarks)
        return not f[0] and f[1] and f[2] and f[3] and not f[4]
    
    def check_volume_gesture(self, landmarks):
        """Check for volume control gesture (only index finger up)."""
        f = self.fingers_up(landmarks)
        return f[0] and not any(f[1:4]) and not f[4]
    
    def check_brightness_gesture(self, landmarks):
        """Check for brightness control gesture (index + middle fingers up)."""
        f = self.fingers_up(landmarks)
        return f[0] and f[1] and not any(f[2:4]) and not f[4]
    
    def get_click_distances(self, landmarks):
        """Get distances between thumb and other fingers for click detection."""
        thumb_x, thumb_y = landmarks[4]
        index_x, index_y = landmarks[8]
        middle_x, middle_y = landmarks[12]
        ring_x, ring_y = landmarks[16]
        
        return {
            'thumb_index': self.get_distance((thumb_x, thumb_y), (index_x, index_y)),
            'thumb_middle': self.get_distance((thumb_x, thumb_y), (middle_x, middle_y)),
            'thumb_ring': self.get_distance((thumb_x, thumb_y), (ring_x, ring_y))
        }
    
    def process_scroll_gesture(self, distances, landmarks, to_screen_func):
        """Process scroll gesture (thumb + ring finger pinch)."""
        current_time = time.time()
        status_updates = []
        
        if distances['thumb_ring'] < SCROLL_DISTANCE_THRESHOLD:
            thumb_x, thumb_y = landmarks[4]
            if not self.is_scroll_active:
                self.is_scroll_active = True
                self.last_scroll_y = to_screen_func(thumb_x, thumb_y)[1]
                status_updates.append("Scroll Mode: Active")
            else:
                screen_thumb_y = to_screen_func(thumb_x, thumb_y)[1]
                if self.last_scroll_y is not None:
                    y_movement = screen_thumb_y - self.last_scroll_y
                    if abs(y_movement) >= 2:
                        scroll_amount = int(y_movement * SCROLL_SENSITIVITY)
                        status_updates.append(f"Scrolling: {scroll_amount} (moved {y_movement:.0f}px)")
                        self.last_scroll_y = screen_thumb_y
                        return scroll_amount, status_updates
        else:
            if self.is_scroll_active:
                self.is_scroll_active = False
                self.last_scroll_y = None
                status_updates.append("Scroll Mode: Deactivated")
        
        return None, status_updates
    
    def process_left_click_gesture(self, distances, landmarks, to_screen_func):
        """Process left click and drag gesture (thumb + index finger pinch)."""
        current_time = time.time()
        click_actions = []
        status_updates = []
        
        if distances['thumb_index'] < CLICK_DISTANCE_THRESHOLD and not self.is_scroll_active:
            thumb_x, thumb_y = landmarks[4]
            index_x, index_y = landmarks[8]
            screen_coords = [to_screen_func(x, y) for x, y in [(thumb_x, thumb_y), (index_x, index_y)]]
            click_x = (screen_coords[0][0] + screen_coords[1][0]) // 2
            click_y = (screen_coords[0][1] + screen_coords[1][1]) // 2
            
            if not self.is_holding_left and self.pinch_start_time == 0:
                self.pinch_start_time = current_time
            elif not self.is_holding_left and current_time - self.pinch_start_time > HOLD_THRESHOLD:
                self.is_holding_left = True
                self.drag_start_pos = (click_x, click_y)
                click_actions.append(('hold_start', click_x, click_y))
                status_updates.append(f"Click and Hold Started at ({click_x}, {click_y})!")
            elif self.is_holding_left:
                if self.drag_start_pos and self.get_distance((click_x, click_y), self.drag_start_pos) > DRAG_DEADZONE:
                    click_actions.append(('drag', click_x, click_y))
                    status_updates.append(f"Dragging to ({click_x}, {click_y})")
                else:
                    status_updates.append(f"Holding at ({self.drag_start_pos[0] if self.drag_start_pos else click_x}, {self.drag_start_pos[1] if self.drag_start_pos else click_y})")
            elif current_time - self.pinch_start_time < HOLD_THRESHOLD and current_time - self.last_left_click_time > CLICK_COOLDOWN:
                is_double_click = (self.last_left_click_pos and 
                                 current_time - self.last_left_click_time <= DOUBLE_CLICK_WINDOW and 
                                 self.get_distance((click_x, click_y), self.last_left_click_pos) <= DOUBLE_CLICK_DISTANCE)
                
                if is_double_click:
                    click_actions.append(('double_click', click_x, click_y))
                    status_updates.append(f"Double Click at ({click_x}, {click_y})!")
                    self.last_left_click_pos = None
                else:
                    click_actions.append(('single_click', click_x, click_y))
                    status_updates.append(f"Left Click at ({click_x}, {click_y})!")
                    self.last_left_click_pos = (click_x, click_y)
                
                self.last_left_click_time = current_time
        else:
            if self.is_holding_left:
                click_actions.append(('hold_end',))
                self.is_holding_left = False
                self.drag_start_pos = None
                status_updates.append("Click and Hold Released!")
            self.pinch_start_time = 0
        
        return click_actions, status_updates
    
    def process_right_click_gesture(self, distances, landmarks, to_screen_func):
        """Process right click gesture (thumb + middle finger pinch)."""
        current_time = time.time()
        
        if (distances['thumb_middle'] < CLICK_DISTANCE_THRESHOLD and 
            not self.is_scroll_active and 
            current_time - self.last_right_click_time > CLICK_COOLDOWN):
            
            thumb_x, thumb_y = landmarks[4]
            middle_x, middle_y = landmarks[12]
            screen_coords = [to_screen_func(x, y) for x, y in [(thumb_x, thumb_y), (middle_x, middle_y)]]
            click_x = (screen_coords[0][0] + screen_coords[1][0]) // 2
            click_y = (screen_coords[0][1] + screen_coords[1][1]) // 2
            
            self.last_right_click_time = current_time
            return (click_x, click_y), f"Right Click at ({click_x}, {click_y})!"
        
        return None, None
    
    def process_zoom_gesture(self, hand_points):
        """Process two-hand zoom gesture."""
        current_time = time.time()
        
        if len(hand_points) == 2:
            (_, lm1), (_, lm2) = hand_points
            distance = self.get_distance(lm1[8], lm2[8])
            
            if self.prev_zoom_distance and current_time - self.last_zoom_time > ZOOM_COOLDOWN:
                if distance > self.prev_zoom_distance + 30:
                    self.last_zoom_time = current_time
                    return 3, "Zoom In Performed"
                elif distance < self.prev_zoom_distance - 30:
                    self.last_zoom_time = current_time
                    return -3, "Zoom Out Performed"
            
            self.prev_zoom_distance = distance
        
        return None, None