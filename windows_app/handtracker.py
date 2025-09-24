"""
Main application entry point with modular architecture.
"""
import cv2
import time
from camera_processor import CameraProcessor
from mouse_controller import MouseController
from system_controls import VolumeController, BrightnessController
from gesture_processor import GestureProcessor
from overlay_ui import TransparentOverlay
from app_state import AppState


class HandTrackerApp:
    """Main application class that coordinates all components."""
    
    def __init__(self):
        self.camera = CameraProcessor()
        self.mouse = MouseController()
        self.volume_controller = VolumeController()
        self.brightness_controller = BrightnessController()
        self.gesture_processor = GestureProcessor()
        self.app_state = AppState()
        self.overlay = None
    
    def initialize(self):
        """Initialize all components."""
        # Initialize camera
        if not self.camera.initialize():
            return False
        
        # Get screen dimensions and create overlay
        screen_width, screen_height = self.mouse.get_screen_size()
        self.overlay = TransparentOverlay(screen_width, screen_height)
        
        print("Hand Tracker initialized successfully")
        return True
    
    def process_left_hand_gestures(self, landmarks):
        """Process left hand gestures for mode control."""
        status_updates = []
        
        # Check for fist (disable all controls)
        if self.gesture_processor.is_fist(landmarks):
            self.app_state.set_left_hand_fist(True)
            return status_updates
        
        self.app_state.set_left_hand_fist(False)
        
        # Check for toggle gesture
        if self.gesture_processor.check_toggle_gesture(landmarks):
            if self.app_state.toggle_app_active():
                status_updates.append(f"App: {'ACTIVE' if self.app_state.app_active else 'INACTIVE'}")
            return status_updates
        
        # Only process mode gestures if app is active
        if self.app_state.app_active:
            if self.gesture_processor.check_volume_gesture(landmarks):
                if self.app_state.set_mode("volume"):
                    self.volume_controller.reset_calibration()
                status_updates.append("Mode: Volume")
            elif self.gesture_processor.check_brightness_gesture(landmarks):
                if self.app_state.set_mode("brightness"):
                    self.brightness_controller.reset_calibration()
                status_updates.append("Mode: Brightness")
            else:
                self.app_state.clear_mode()
        
        return status_updates
    
    def process_right_hand_gestures(self, landmarks):
        """Process right hand gestures for mouse control and mode actions."""
        status_updates = []
        click_actions = []
        
        if self.gesture_processor.is_fist(landmarks):
            return status_updates, click_actions
        
        # Get screen dimensions for coordinate conversion
        screen_width, screen_height = self.mouse.get_screen_size()
        
        # Create conversion function
        def to_screen_func(x, y):
            # Get current frame dimensions (we need this from camera)
            # For now, assume standard camera resolution - this should be passed from camera
            return self.gesture_processor.to_screen(x, y, 640, 480, screen_width, screen_height)
        
        # Move cursor to index finger position
        index_x, index_y = landmarks[8]
        screen_x, screen_y = to_screen_func(index_x, index_y)
        if self.mouse.move_cursor(screen_x, screen_y):
            status_updates.append(f"Cursor moved to index finger ({screen_x}, {screen_y})")
        
        if self.app_state.current_mode is None:
            # Process click gestures only when no mode is active
            distances = self.gesture_processor.get_click_distances(landmarks)
            
            # Process scroll gesture
            scroll_amount, scroll_status = self.gesture_processor.process_scroll_gesture(
                distances, landmarks, to_screen_func
            )
            if scroll_amount is not None:
                self.mouse.scroll(scroll_amount)
            status_updates.extend(scroll_status)
            
            # Process left click/drag gesture
            left_actions, left_status = self.gesture_processor.process_left_click_gesture(
                distances, landmarks, to_screen_func
            )
            for action in left_actions:
                if action[0] == 'single_click':
                    self.mouse.single_click(action[1], action[2])
                elif action[0] == 'double_click':
                    self.mouse.double_click(action[1], action[2])
                elif action[0] == 'hold_start':
                    self.mouse.mouse_down(action[1], action[2])
                elif action[0] == 'drag':
                    self.mouse.drag_to(action[1], action[2])
                elif action[0] == 'hold_end':
                    self.mouse.mouse_up()
            status_updates.extend(left_status)
            
            # Process right click gesture
            right_coords, right_status = self.gesture_processor.process_right_click_gesture(
                distances, landmarks, to_screen_func
            )
            if right_coords:
                self.mouse.right_click(right_coords[0], right_coords[1])
                status_updates.append(right_status)
        
        elif self.app_state.current_mode in ["volume", "brightness"]:
            # Process volume/brightness control
            current_distance = self.gesture_processor.get_distance(landmarks[4], landmarks[8])
            
            if self.app_state.current_mode == "volume":
                update_msg = self.volume_controller.update_volume(current_distance)
                status_updates.append(update_msg)
                
                volume_level = self.volume_controller.get_current_volume()
                if volume_level is not None:
                    status_updates.append(f"Volume: {volume_level}%")
                else:
                    status_updates.append("Volume: Error reading")
            
            elif self.app_state.current_mode == "brightness":
                update_msg = self.brightness_controller.update_brightness(current_distance)
                status_updates.append(update_msg)
                
                brightness_level = self.brightness_controller.get_current_brightness()
                if brightness_level is not None:
                    status_updates.append(f"Brightness: {brightness_level}%")
                else:
                    status_updates.append("Brightness: Error reading")
        
        return status_updates, click_actions
    
    def process_zoom_gesture(self, hand_points):
        """Process two-hand zoom gesture."""
        scroll_amount, status_msg = self.gesture_processor.process_zoom_gesture(hand_points)
        if scroll_amount is not None:
            self.mouse.scroll(scroll_amount)
            return [status_msg]
        return []
    
    def show_mode_status_when_no_right_hand(self):
        """Show current volume/brightness levels when right hand is not detected."""
        status_updates = []
        
        if self.app_state.current_mode == "volume":
            volume_level = self.volume_controller.get_current_volume()
            if volume_level is not None:
                status_updates.append(f"Volume: {volume_level}% (no right hand)")
            else:
                status_updates.append("Volume: Error reading")
        
        elif self.app_state.current_mode == "brightness":
            brightness_level = self.brightness_controller.get_current_brightness()
            if brightness_level is not None:
                status_updates.append(f"Brightness: {brightness_level}% (no right hand)")
            else:
                status_updates.append("Brightness: Error reading")
        
        return status_updates
    
    def run(self):
        """Main application loop."""
        if not self.initialize():
            return
        
        try:
            while True:
                # Read frame from camera
                success, image = self.camera.read_frame()
                if not success:
                    continue
                
                # Process hands with MediaPipe
                results = self.camera.process_hands(image)
                hand_points, overlay_landmarks = self.camera.extract_hand_data(results, image.shape)
                
                status_lines = []
                
                # Process hand gestures
                left_hand_detected = False
                right_hand_detected = False
                
                for label, landmarks in hand_points:
                    if label == "Left":
                        left_hand_detected = True
                        left_status = self.process_left_hand_gestures(landmarks)
                        status_lines.extend(left_status)
                    elif label == "Right":
                        right_hand_detected = True
                        if self.app_state.is_gestures_active():
                            right_status, _ = self.process_right_hand_gestures(landmarks)
                            status_lines.extend(right_status)
                
                # Add main status message
                status_lines.append(self.app_state.get_status_message())
                
                # Process zoom gesture if both hands are present and gestures are active
                if (len(hand_points) == 2 and self.app_state.is_gestures_active()):
                    zoom_status = self.process_zoom_gesture(hand_points)
                    status_lines.extend(zoom_status)
                
                # Show mode status when right hand is not detected
                if (self.app_state.is_gestures_active() and 
                    self.app_state.current_mode and 
                    not right_hand_detected):
                    mode_status = self.show_mode_status_when_no_right_hand()
                    status_lines.extend(mode_status)
                
                # Update overlay
                try:
                    self.overlay.update_overlay(overlay_landmarks, "\n".join(status_lines))
                except Exception as e:
                    print(f"Error updating overlay: {e}")
                    break
                
                # Check if overlay window is still open
                if not self.overlay.is_window_open():
                    print("Overlay window closed - exiting...")
                    break
                
                # Check for exit key
                key = cv2.waitKey(5) & 0xFF
                if key in [27, ord('q'), ord('Q')]:  # ESC or Q key
                    print(f"{'ESC' if key == 27 else 'Q'} key pressed - exiting...")
                    break
        
        except KeyboardInterrupt:
            print("Interrupted by user - exiting...")
        
        except Exception as e:
            print(f"Unexpected error: {e}")
        
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up all resources."""
        self.camera.cleanup()
        
        try:
            if self.overlay:
                self.overlay.close_overlay()
        except Exception as e:
            print(f"Error closing overlay: {e}")
        
        print("Application closed successfully")


def main():
    """Main entry point."""
    app = HandTrackerApp()
    app.run()


if __name__ == "__main__":
    main()