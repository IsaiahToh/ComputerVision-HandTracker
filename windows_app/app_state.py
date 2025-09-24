"""
Application state manager for the hand tracking application.
"""
import time


class AppState:
    """Manages the overall application state and mode switching."""
    
    def __init__(self):
        self.reset_state()
    
    def reset_state(self):
        """Reset all application state variables."""
        self.app_active = False
        self.current_mode = None  # "volume", "brightness", or None
        self.last_toggle_time = 0
        self.left_hand_is_fist = False
    
    def toggle_app_active(self):
        """Toggle the application active state with cooldown."""
        current_time = time.time()
        if current_time - self.last_toggle_time > 1.0:
            self.app_active = not self.app_active
            self.last_toggle_time = current_time
            return True
        return False
    
    def set_mode(self, new_mode):
        """Set the current control mode (volume/brightness)."""
        if self.current_mode != new_mode:
            self.current_mode = new_mode
            return True
        return False
    
    def clear_mode(self):
        """Clear the current control mode."""
        self.current_mode = None
    
    def set_left_hand_fist(self, is_fist):
        """Set the left hand fist state."""
        self.left_hand_is_fist = is_fist
    
    def is_controls_disabled(self):
        """Check if all controls are disabled."""
        return self.left_hand_is_fist
    
    def is_gestures_active(self):
        """Check if gesture processing should be active."""
        return self.app_active and not self.left_hand_is_fist
    
    def get_status_message(self):
        """Get the current status message for display."""
        if self.left_hand_is_fist:
            return "App: ALL CONTROLS DISABLED (Left hand fist)"
        elif not self.app_active:
            return "App: INACTIVE (Show pinky+ring+middle to activate)"
        else:
            return "App: ACTIVE (Show pinky+ring+middle to deactivate)"