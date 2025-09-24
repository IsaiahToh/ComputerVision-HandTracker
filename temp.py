import cv2
import mediapipe as mp
import math
import pyautogui
import screen_brightness_control as sbc  
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import tkinter as tk
from PIL import Image, ImageTk, ImageDraw
import numpy as np  

# Optimize pyautogui performance
pyautogui.FAILSAFE = False  # Disable failsafe for better performance
pyautogui.PAUSE = 0  # Remove default pause between pyautogui commands  

devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

# Get screen dimensions
screen_width = pyautogui.size().width
screen_height = pyautogui.size().height

# Create transparent overlay window
class TransparentOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Hand Tracking Overlay")
        self.root.geometry(f"{screen_width}x{screen_height}+0+0")
        self.root.configure(bg='black')
        self.root.attributes('-alpha', 1.0)  # Fully opaque for transparency color to work
        self.root.attributes('-topmost', True)  # Always on top
        self.root.attributes('-fullscreen', True)
        self.root.overrideredirect(True)  # Remove window decorations
        
        # Make black background transparent
        self.root.wm_attributes("-transparentcolor", "black")
        
        # Create canvas for drawing
        self.canvas = tk.Canvas(self.root, width=screen_width, height=screen_height, 
                               bg='black', highlightthickness=0)
        self.canvas.pack()
        
        # Add a small control window for exit
        self.create_control_window()
        
    def create_control_window(self):
        """Create a small control window that can be used to exit"""
        self.control_window = tk.Toplevel(self.root)
        self.control_window.title("Hand Tracker Control")
        self.control_window.geometry("250x100+50+50")
        self.control_window.attributes('-topmost', True)
        self.control_window.configure(bg='darkgray')
        
        # Exit button
        exit_btn = tk.Button(self.control_window, text="Exit Hand Tracker", 
                            command=self.close_overlay, bg='red', fg='white', 
                            font=('Arial', 12, 'bold'))
        exit_btn.pack(pady=10)
        
        # Status label
        self.status_label = tk.Label(self.control_window, text="Hand Tracker Active", 
                                    bg='darkgray', fg='white', font=('Arial', 10))
        self.status_label.pack(pady=5)
        
        # Bind escape key to control window
        self.control_window.bind('<Escape>', self.close_overlay)
        self.control_window.focus_set()
        
    def close_overlay(self, event=None):
        try:
            self.control_window.destroy()
        except Exception:
            pass
        self.root.quit()
        self.root.destroy()
        
    def update_overlay(self, hand_landmarks_list, status_text=""):
        # Clear canvas completely - delete all elements
        self.canvas.delete("all")
        
        # Update control window status
        try:
            # Extract first line for control window
            first_line = status_text.split('\n')[0] if status_text else "Hand Tracker Active"
            self.status_label.config(text=first_line)
        except Exception:
            pass
        
        # Draw hand landmarks and connections (visible on transparent overlay)
        if hand_landmarks_list:
            for landmarks in hand_landmarks_list:
                self.draw_hand_landmarks(landmarks)
        
        # Draw status text on the overlay itself
        if status_text:
            lines = status_text.split('\n')
            y_offset = 50
            for line in lines:
                if line.strip():  # Only draw non-empty lines
                    self.canvas.create_text(50, y_offset, text=line, 
                                          fill="white", font=("Arial", 14, "bold"),
                                          anchor="w")
                    y_offset += 25
                
        # Force a complete refresh
        self.canvas.update_idletasks()
        self.root.update_idletasks()
        self.root.update()
    
    def draw_hand_landmarks(self, landmarks):
        # Draw connections with bright, visible colors
        connections = mp_hands.HAND_CONNECTIONS
        for connection in connections:
            start_idx, end_idx = connection
            start_point = landmarks[start_idx]
            end_point = landmarks[end_idx]
            
            self.canvas.create_line(start_point[0], start_point[1], 
                                   end_point[0], end_point[1], 
                                   fill="lime", width=4)
        
        # Draw landmarks - both fingertips and joints for complete visualization
        for i, (x, y) in enumerate(landmarks):
            if i in [4, 8, 12, 16, 20]:  # Fingertips in red
                self.canvas.create_oval(x-8, y-8, x+8, y+8, fill="red", outline="")
            else:  # Other joints in yellow but smaller
                self.canvas.create_oval(x-4, y-4, x+4, y+4, fill="yellow", outline="")

overlay = TransparentOverlay()

cap = cv2.VideoCapture(0)

# Check if camera opened successfully
if not cap.isOpened():
    print("Error: Could not open camera")
    print("Make sure your camera is connected and not being used by another application")
    exit()
else:
    print("Camera opened successfully")

prev_zoom_distance = None
current_mode = None  # "volume", "brightness", or None
app_active = False  # Toggle control - starts inactive
last_toggle_time = 0

# Variables for relative volume/brightness control
initial_pinch_distance = None
initial_volume_level = None
initial_brightness_level = None

# Click tracking variables
last_left_click_time = 0
last_right_click_time = 0
click_cooldown = 0.2  # Minimum time between clicks to prevent spam
last_zoom_time = 0
zoom_cooldown = 0.1  # Zoom sensitivity

# Double-click detection variables
last_left_click_pos = None
double_click_window = 0.5  # Time window for double-click detection (seconds)
double_click_distance = 30  # Max distance between clicks for double-click (pixels)

# Click and hold variables
is_holding_left = False
is_holding_right = False
hold_threshold = 0.3  # Hold for 0.3 seconds to start drag (faster response)
hold_start_time = 0
pinch_start_time = 0
drag_start_pos = None  # Track where drag started
click_deadzone = 5  # Pixels of movement allowed before considering it a new click

# Scroll gesture variables
is_scroll_active = False
last_scroll_y = None
scroll_sensitivity = 10  # Increased scroll sensitivity for faster scrolling

# Cursor positioning variables
last_cursor_move_time = 0
cursor_move_interval = 2.0  # Move cursor to index finger every 2 seconds

def fingers_up(landmarks):
    """Return which fingers are up based on landmarks"""
    fingers = []
    fingers.append(landmarks[8][1] < landmarks[6][1])   # Index
    fingers.append(landmarks[12][1] < landmarks[10][1]) # Middle
    fingers.append(landmarks[16][1] < landmarks[14][1]) # Ring
    fingers.append(landmarks[20][1] < landmarks[18][1]) # Pinky
    fingers.append(landmarks[4][0] > landmarks[3][0])   # Thumb (horizontal check)
    return fingers

def is_fist(landmarks):
    """Check if hand is in a fist position (all fingers down)"""
    fingers = fingers_up(landmarks)
    return not any(fingers)

def map_range(val, in_min, in_max, out_min, out_max):
    """Map value from one range to another"""
    return max(min(out_max, (val - in_min) * (out_max - out_min) / (in_max - in_min) + out_min), out_min)

with mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
) as hands:

    while cap.isOpened():
        success, image = cap.read()
        if not success:
            continue

        # Flip image horizontally for mirror effect
        image = cv2.flip(image, 1)
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_image)

        h, w, _ = image.shape
        hand_points = []
        overlay_landmarks = []
        left_hand_present = False
        left_hand_is_fist = False
        status_lines = []

        if results.multi_hand_landmarks and results.multi_handedness:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                handedness = results.multi_handedness[idx].classification[0].label
                landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
                
                # Convert camera coordinates to screen coordinates
                screen_landmarks = []
                for x, y in landmarks:
                    # Map from camera resolution to screen resolution
                    screen_x = int((x / w) * screen_width)
                    screen_y = int((y / h) * screen_height)
                    screen_landmarks.append((screen_x, screen_y))
                
                hand_points.append((handedness, landmarks))
                overlay_landmarks.append(screen_landmarks)

            for label, landmarks in hand_points:
                if label == "Left" and is_fist(landmarks):
                    left_hand_is_fist = True
                    break

            # If left hand is fist, make both hands neutral
            if left_hand_is_fist:
                status_lines.append("ALL CONTROLS DISABLED (Left hand fist)")

            if not left_hand_is_fist:  # Only process if left hand is not fist
                for label, landmarks in hand_points:
                    if label == "Left":
                        left_hand_present = True
                        
                        f = fingers_up(landmarks)
                        
                        # Check for toggle gesture 3 fingers: pinky + ring + middle
                        if not f[0] and f[1] and f[2] and f[3] and not f[4]:
                            import time
                            current_time = time.time()
                                
                            if current_time - last_toggle_time > 1.0:
                                app_active = not app_active
                                last_toggle_time = current_time
                                
                            status_lines.append(f"App: {'ACTIVE' if app_active else 'INACTIVE'}")
                            continue
                        
                        # Only process gestures if app is active
                        if app_active:
                            if f[0] and not f[1] and not f[2] and not f[3] and not f[4]:   # only index up
                                if current_mode != "volume":
                                    initial_pinch_distance = None
                                    initial_volume_level = None
                                current_mode = "volume"
                                status_lines.append("Mode: Volume")
                                    
                            elif f[0] and f[1] and not f[2] and not f[3] and not f[4]:   # only index + middle up
                                if current_mode != "brightness":
                                    initial_pinch_distance = None
                                    initial_brightness_level = None
                                current_mode = "brightness"
                                status_lines.append("Mode: Brightness")
                            else:
                                current_mode = None

        # Show app status
        if left_hand_is_fist:
            status_lines.append("App: ALL CONTROLS DISABLED (Left hand fist)")
        elif not app_active:
            status_lines.append("App: INACTIVE (Show pinky+ring+middle to activate)")
        else:
            status_lines.append("App: ACTIVE (Show pinky+ring+middle to deactivate)")

        # Only process gestures if app is active AND left hand is not fist
        if app_active and not left_hand_is_fist and results.multi_hand_landmarks and results.multi_handedness:

            # Cursor positioning - move cursor to right hand index finger every 2 seconds
            import time
            current_time = time.time()
            if current_time - last_cursor_move_time > cursor_move_interval:
                for label, landmarks in hand_points:
                    if label == "Right":
                        # Get index finger position
                        index_x, index_y = landmarks[8]  # index finger tip
                        # Convert to screen coordinates
                        screen_index_x = int((index_x / w) * screen_width)
                        screen_index_y = int((index_y / h) * screen_height)
                        
                        # Move cursor to index finger position
                        pyautogui.moveTo(screen_index_x, screen_index_y)
                        status_lines.append(f"Cursor moved to index finger ({screen_index_x}, {screen_index_y})")
                        last_cursor_move_time = current_time
                        break

            for label, landmarks in hand_points:
                if label == "Right" and current_mode is None:  # Only allow clicking when no mode is active
                    if is_fist(landmarks):
                        continue
                    
                    import time
                    current_time = time.time()
                    
                    # Left click: thumb and index pinch
                    thumb_x, thumb_y = landmarks[4]   # thumb
                    index_x, index_y = landmarks[8]   # index
                    thumb_index_dist = math.hypot(index_x - thumb_x, index_y - thumb_y)
                    
                    # Right click: thumb and middle pinch
                    middle_x, middle_y = landmarks[12]  # middle
                    thumb_middle_dist = math.hypot(middle_x - thumb_x, middle_y - thumb_y)
                    
                    # Scroll gesture: thumb and ring finger pinch
                    ring_x, ring_y = landmarks[16]  # ring finger
                    thumb_ring_dist = math.hypot(ring_x - thumb_x, ring_y - thumb_y)
                    
                    # Handle scroll gesture (thumb + ring finger pinch)
                    if thumb_ring_dist < 12:  # Made slightly less sensitive to avoid conflicts
                        if not is_scroll_active:
                            is_scroll_active = True
                            # Convert to screen coordinates for reference
                            screen_thumb_y = int((thumb_y / h) * screen_height)
                            last_scroll_y = screen_thumb_y
                            status_lines.append("Scroll Mode: Active")
                        else:
                            # Calculate scroll based on vertical movement
                            screen_thumb_y = int((thumb_y / h) * screen_height)
                            if last_scroll_y is not None:
                                y_movement = screen_thumb_y - last_scroll_y  # Regular scrolling (not inverted)
                                scroll_amount = int(y_movement * scroll_sensitivity)
                                
                                # Always update position and scroll if there's any movement
                                if abs(y_movement) >= 2:  # Reduced threshold for more responsive scrolling
                                    pyautogui.scroll(scroll_amount)
                                    status_lines.append(f"Scrolling: {scroll_amount} (moved {y_movement:.0f}px)")
                                    # Always update last position for continuous scrolling
                                    last_scroll_y = screen_thumb_y
                                else:
                                    # Still update position even for small movements to prevent stops
                                    last_scroll_y = screen_thumb_y
                                    status_lines.append(f"Scroll Mode: Active (y={screen_thumb_y})")
                    else:
                        # Reset scroll state when fingers separate
                        if is_scroll_active:
                            is_scroll_active = False
                            last_scroll_y = None
                            status_lines.append("Scroll Mode: Deactivated")
                    
                    # Left click and hold logic (only if not scrolling)
                    if thumb_index_dist < 11 and not is_scroll_active:
                        # Pre-calculate screen coordinates once to reduce lag
                        screen_thumb_x = int((thumb_x / w) * screen_width)
                        screen_thumb_y = int((thumb_y / h) * screen_height)
                        screen_index_x = int((index_x / w) * screen_width)
                        screen_index_y = int((index_y / h) * screen_height)
                        
                        current_click_x = (screen_thumb_x + screen_index_x) // 2
                        current_click_y = (screen_thumb_y + screen_index_y) // 2
                        
                        if not is_holding_left and pinch_start_time == 0:
                            pinch_start_time = current_time
                            
                        if not is_holding_left and current_time - pinch_start_time > hold_threshold:
                            # Start click and hold
                            pyautogui.mouseDown(current_click_x, current_click_y, button='left')
                            is_holding_left = True
                            drag_start_pos = (current_click_x, current_click_y)
                            status_lines.append(f"Click and Hold Started at ({current_click_x}, {current_click_y})!")
                            
                        elif is_holding_left:
                            # Only move if there's significant movement (deadzone)
                            if drag_start_pos is not None:
                                distance_moved = math.hypot(current_click_x - drag_start_pos[0], 
                                                          current_click_y - drag_start_pos[1])
                                if distance_moved > click_deadzone:
                                    pyautogui.moveTo(current_click_x, current_click_y)
                                    status_lines.append(f"Dragging to ({current_click_x}, {current_click_y})")
                                else:
                                    status_lines.append(f"Holding at ({drag_start_pos[0]}, {drag_start_pos[1]})")
                            
                        elif not is_holding_left and current_time - pinch_start_time < hold_threshold:
                            # Quick pinch - check for double-click or regular click
                            if current_time - last_left_click_time > click_cooldown:
                                # Check if this could be a double-click
                                is_double_click = False
                                if (last_left_click_pos is not None and 
                                    current_time - last_left_click_time <= double_click_window):
                                    # Check if click is within double-click distance
                                    distance_from_last = math.hypot(
                                        current_click_x - last_left_click_pos[0],
                                        current_click_y - last_left_click_pos[1]
                                    )
                                    if distance_from_last <= double_click_distance:
                                        is_double_click = True
                                
                                if is_double_click:
                                    # Perform double-click
                                    pyautogui.doubleClick(current_click_x, current_click_y)
                                    status_lines.append(f"Double Click at ({current_click_x}, {current_click_y})!")
                                    last_left_click_pos = None  # Reset for next double-click sequence
                                else:
                                    # Regular single click
                                    pyautogui.click(current_click_x, current_click_y)
                                    status_lines.append(f"Left Click at ({current_click_x}, {current_click_y})!")
                                    last_left_click_pos = (current_click_x, current_click_y)  # Store for potential double-click
                                
                                last_left_click_time = current_time
                            
                    else:
                        # Fingers separated - release hold if active
                        if is_holding_left:
                            pyautogui.mouseUp(button='left')
                            is_holding_left = False
                            drag_start_pos = None
                            status_lines.append("Click and Hold Released!")
                        pinch_start_time = 0
                        
                    # Right click (simple click only, no hold) - only if not scrolling
                    if thumb_middle_dist < 11 and not is_scroll_active:
                        # Add cooldown to prevent multiple right clicks
                        if current_time - last_right_click_time > click_cooldown:
                            # Pre-calculate screen coordinates to reduce lag
                            screen_thumb_x = int((thumb_x / w) * screen_width)
                            screen_thumb_y = int((thumb_y / h) * screen_height)
                            screen_middle_x = int((middle_x / w) * screen_width)
                            screen_middle_y = int((middle_y / h) * screen_height)
                            
                            click_x = (screen_thumb_x + screen_middle_x) // 2
                            click_y = (screen_thumb_y + screen_middle_y) // 2
                            
                            pyautogui.rightClick(click_x, click_y)
                            last_right_click_time = current_time
                            status_lines.append(f"Right Click at ({click_x}, {click_y})!")

            # ZOOM gesture (both hands, index tips) - disabled if left hand is fist
            if len(hand_points) == 2 and not left_hand_is_fist:
                (label1, lm1), (label2, lm2) = hand_points
                
                import time
                current_time = time.time()
                
                x1, y1 = lm1[8]
                x2, y2 = lm2[8]
                distance = math.hypot(x2 - x1, y2 - y1)

                if prev_zoom_distance is not None and current_time - last_zoom_time > zoom_cooldown:
                    if distance > prev_zoom_distance + 30:
                        pyautogui.scroll(3)  # Zoom in
                        last_zoom_time = current_time
                        status_lines.append("Zoom In Performed")
                    elif distance < prev_zoom_distance - 30:
                        pyautogui.scroll(-3)  # Zoom out
                        last_zoom_time = current_time
                        status_lines.append("Zoom Out Performed")

                prev_zoom_distance = distance

            # MODE ACTION (Right hand controls)
            right_hand_detected = False
            for label, landmarks in hand_points:
                if label == "Right":
                    right_hand_detected = True
                    if current_mode is not None:
                        if is_fist(landmarks):
                            continue
                            
                        x1, y1 = landmarks[4]   # thumb
                        x2, y2 = landmarks[8]   # index
                        current_dist = math.hypot(x2 - x1, y2 - y1)
                        
                        # Show current distance
                        status_lines.append(f"Distance: {current_dist:.1f}")

                        if current_mode == "volume":
                            # Initialize on first detection
                            if initial_pinch_distance is None:
                                initial_pinch_distance = current_dist
                                initial_volume_level = volume.GetMasterVolumeLevelScalar()
                                status_lines.append(f"Volume: Calibrated at {initial_pinch_distance:.1f}")
                            else:
                                # Calculate relative change (1 pixel = 0.5% change)
                                distance_change = current_dist - initial_pinch_distance
                                volume_change = distance_change * 0.005  # Adjust sensitivity here
                                new_volume = max(0.0, min(1.0, initial_volume_level + volume_change))
                                
                                volume.SetMasterVolumeLevelScalar(new_volume, None)
                                
                                status_lines.append(f"Change: {distance_change:.1f} -> {volume_change*100:.1f}%")
                            
                            # Always show current volume level
                            try:
                                current_vol = volume.GetMasterVolumeLevelScalar()
                                vol_percent = int(current_vol * 100)
                                status_lines.append(f"Volume: {vol_percent}%")
                            except Exception:
                                status_lines.append("Volume: Error reading")

                        elif current_mode == "brightness":
                            # Initialize on first detection
                            if initial_pinch_distance is None:
                                initial_pinch_distance = current_dist
                                try:
                                    initial_brightness_level = sbc.get_brightness()[0] / 100.0  # Convert to 0-1 range
                                except Exception:
                                    initial_brightness_level = 0.5
                                status_lines.append(f"Brightness: Calibrated at {initial_pinch_distance:.1f}")
                            else:
                                # Calculate relative change (1 pixel = 0.5% change)
                                distance_change = current_dist - initial_pinch_distance
                                brightness_change = distance_change * 0.005
                                new_brightness = max(0.0, min(1.0, initial_brightness_level + brightness_change))
                                
                                try:
                                    sbc.set_brightness(int(new_brightness * 100))
                                except Exception:
                                    pass
                                
                                status_lines.append(f"Change: {distance_change:.1f} -> {brightness_change*100:.1f}%")
                            
                            # Always show current brightness level
                            try:
                                current_brightness = sbc.get_brightness()[0]
                                status_lines.append(f"Brightness: {current_brightness}%")
                            except Exception:
                                status_lines.append("Brightness: Error reading")
            
            if not right_hand_detected and current_mode is not None:
                if current_mode == "volume":
                    try:
                        current_vol = volume.GetMasterVolumeLevelScalar()
                        vol_percent = int(current_vol * 100)
                        status_lines.append(f"Volume: {vol_percent}% (no right hand)")
                    except Exception:
                        status_lines.append("Volume: Error reading")
                elif current_mode == "brightness":
                    try:
                        current_brightness = sbc.get_brightness()[0]
                        status_lines.append(f"Brightness: {current_brightness}% (no right hand)")
                    except Exception:
                        status_lines.append("Brightness: Error reading")

        # Update overlay with hand landmarks and status
        status_text = "\n".join(status_lines)
        try:
            overlay.update_overlay(overlay_landmarks, status_text)
        except tk.TclError:
            # Overlay window was closed
            print("Overlay window closed - exiting...")
            break
        except Exception as e:
            print(f"Error updating overlay: {e}")
            break

        # Check if control window is still open
        try:
            if not overlay.control_window.winfo_exists():
                print("Control window closed - exiting...")
                break
        except Exception:
            print("Control window closed - exiting...")
            break

        # Multiple exit conditions
        key = cv2.waitKey(5) & 0xFF
        if key == 27:  # ESC key
            print("ESC key pressed - exiting...")
            break
        elif key == ord('q') or key == ord('Q'):  # Q key
            print("Q key pressed - exiting...")
            break

cap.release()
cv2.destroyAllWindows()
try:
    overlay.root.destroy()
except Exception as e:
    print(f"Error closing overlay: {e}")
print("Application closed successfully")
