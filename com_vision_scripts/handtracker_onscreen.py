import cv2, mediapipe as mp, math, pyautogui, screen_brightness_control as sbc, tkinter as tk, time
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

# Setup
pyautogui.FAILSAFE = pyautogui.PAUSE = False
volume = cast(AudioUtilities.GetSpeakers().Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
mp_hands = mp.solutions.hands
screen_width, screen_height = pyautogui.size()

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

# Global variables
(prev_zoom_distance, current_mode, app_active, last_toggle_time, initial_pinch_distance, initial_volume_level, initial_brightness_level,
 last_left_click_time, last_right_click_time, click_cooldown, last_zoom_time, zoom_cooldown, last_left_click_pos, double_click_window, double_click_distance,
 is_holding_left, is_holding_right, hold_threshold, hold_start_time, pinch_start_time, drag_start_pos, click_deadzone,
 is_scroll_active, last_scroll_y, scroll_sensitivity, last_cursor_move_time, cursor_move_interval) = (
 None, None, False, 0, None, None, None, 0, 0, 0.2, 0, 0.1, None, 0.5, 30, False, False, 0.3, 0, 0, None, 5, False, None, 10, 0, 2.0)

def fingers_up(landmarks): 
    return [landmarks[i][1] < landmarks[j][1] for i,j in [(8,6),(12,10),(16,14),(20,18)]] + [landmarks[4][0] > landmarks[3][0]]

def is_fist(landmarks): 
    return not any(fingers_up(landmarks))

def to_screen(x, y, w, h): 
    return int(x/w*screen_width), int(y/h*screen_height)

def get_distance(p1, p2): 
    return math.hypot(p1[0]-p2[0], p1[1]-p2[1])

def update_control_value(mode, current_dist, status_lines):
    global initial_pinch_distance, initial_volume_level, initial_brightness_level
    status_lines.append(f"Distance: {current_dist:.1f}")
    
    if mode == "volume":
        if initial_pinch_distance is None:
            initial_pinch_distance, initial_volume_level = current_dist, volume.GetMasterVolumeLevelScalar()
            status_lines.append(f"Volume: Calibrated at {initial_pinch_distance:.1f}")
        else:
            volume_change = (current_dist - initial_pinch_distance) * 0.005
            volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, initial_volume_level + volume_change)), None)
            status_lines.append(f"Change: {current_dist - initial_pinch_distance:.1f} -> {volume_change*100:.1f}%")
        try: status_lines.append(f"Volume: {int(volume.GetMasterVolumeLevelScalar() * 100)}%")
        except: status_lines.append("Volume: Error reading")
        
    elif mode == "brightness":
        if initial_pinch_distance is None:
            initial_pinch_distance = current_dist
            try: initial_brightness_level = sbc.get_brightness()[0] / 100.0
            except: initial_brightness_level = 0.5
            status_lines.append(f"Brightness: Calibrated at {initial_pinch_distance:.1f}")
        else:
            brightness_change = (current_dist - initial_pinch_distance) * 0.005
            try: sbc.set_brightness(int(max(0.0, min(1.0, initial_brightness_level + brightness_change)) * 100))
            except: pass
            status_lines.append(f"Change: {current_dist - initial_pinch_distance:.1f} -> {brightness_change*100:.1f}%")
        try: status_lines.append(f"Brightness: {sbc.get_brightness()[0]}%")
        except: status_lines.append("Brightness: Error reading")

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
        results = hands.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        h, w, _ = image.shape
        hand_points, overlay_landmarks, status_lines = [], [], []
        left_hand_is_fist = False

        if results.multi_hand_landmarks and results.multi_handedness:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                handedness = results.multi_handedness[idx].classification[0].label
                landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
                screen_landmarks = [to_screen(x, y, w, h) for x, y in landmarks]
                hand_points.append((handedness, landmarks))
                overlay_landmarks.append(screen_landmarks)
                if handedness == "Left" and is_fist(landmarks):
                    left_hand_is_fist = True

            if left_hand_is_fist:
                status_lines.append("ALL CONTROLS DISABLED (Left hand fist)")
            else:
                for label, landmarks in hand_points:
                    if label == "Left":
                        f = fingers_up(landmarks)
                        if not f[0] and f[1] and f[2] and f[3] and not f[4]:  # Toggle gesture
                            current_time = time.time()
                            if current_time - last_toggle_time > 1.0:
                                app_active = not app_active
                                last_toggle_time = current_time
                            status_lines.append(f"App: {'ACTIVE' if app_active else 'INACTIVE'}")
                            continue
                        
                        if app_active:
                            if f[0] and not any(f[1:4]) and not f[4]:  # Volume mode
                                if current_mode != "volume": initial_pinch_distance = initial_volume_level = None
                                current_mode = "volume"
                                status_lines.append("Mode: Volume")
                            elif f[0] and f[1] and not any(f[2:4]) and not f[4]:  # Brightness mode
                                if current_mode != "brightness": initial_pinch_distance = initial_brightness_level = None
                                current_mode = "brightness"
                                status_lines.append("Mode: Brightness")
                            else:
                                current_mode = None

        # Status display
        status_msg = ("App: ALL CONTROLS DISABLED (Left hand fist)" if left_hand_is_fist else
                     ("App: INACTIVE (Show pinky+ring+middle to activate)" if not app_active else 
                      "App: ACTIVE (Show pinky+ring+middle to deactivate)"))
        status_lines.append(status_msg)

        # Main gesture processing
        if app_active and not left_hand_is_fist and results.multi_hand_landmarks:
            current_time = time.time()
            
            # Cursor positioning
            if current_time - last_cursor_move_time > cursor_move_interval:
                for label, landmarks in hand_points:
                    if label == "Right":
                        index_x, index_y = landmarks[8]
                        screen_x, screen_y = to_screen(index_x, index_y, w, h)
                        pyautogui.moveTo(screen_x, screen_y)
                        status_lines.append(f"Cursor moved to index finger ({screen_x}, {screen_y})")
                        last_cursor_move_time = current_time
                        break

            for label, landmarks in hand_points:
                if label == "Right":
                    if current_mode is None and not is_fist(landmarks):  # Click gestures
                        thumb_x, thumb_y = landmarks[4]
                        index_x, index_y = landmarks[8]
                        middle_x, middle_y = landmarks[12]
                        ring_x, ring_y = landmarks[16]
                        
                        distances = {
                            'thumb_index': get_distance((thumb_x, thumb_y), (index_x, index_y)),
                            'thumb_middle': get_distance((thumb_x, thumb_y), (middle_x, middle_y)),
                            'thumb_ring': get_distance((thumb_x, thumb_y), (ring_x, ring_y))
                        }
                        
                        # Scroll gesture
                        if distances['thumb_ring'] < 12:
                            if not is_scroll_active:
                                is_scroll_active = True
                                last_scroll_y = to_screen(thumb_x, thumb_y, w, h)[1]
                                status_lines.append("Scroll Mode: Active")
                            else:
                                screen_thumb_y = to_screen(thumb_x, thumb_y, w, h)[1]
                                if last_scroll_y is not None:
                                    y_movement = screen_thumb_y - last_scroll_y
                                    if abs(y_movement) >= 2:
                                        pyautogui.scroll(int(y_movement * scroll_sensitivity))
                                        status_lines.append(f"Scrolling: {int(y_movement * scroll_sensitivity)} (moved {y_movement:.0f}px)")
                                    last_scroll_y = screen_thumb_y
                        else:
                            if is_scroll_active:
                                is_scroll_active = False
                                last_scroll_y = None
                                status_lines.append("Scroll Mode: Deactivated")
                        
                        # Left click and hold
                        if distances['thumb_index'] < 11 and not is_scroll_active:
                            screen_coords = [to_screen(x, y, w, h) for x, y in [(thumb_x, thumb_y), (index_x, index_y)]]
                            click_x, click_y = (screen_coords[0][0] + screen_coords[1][0]) // 2, (screen_coords[0][1] + screen_coords[1][1]) // 2
                            
                            if not is_holding_left and pinch_start_time == 0:
                                pinch_start_time = current_time
                            elif not is_holding_left and current_time - pinch_start_time > hold_threshold:
                                pyautogui.mouseDown(click_x, click_y, button='left')
                                is_holding_left = True
                                drag_start_pos = (click_x, click_y)
                                status_lines.append(f"Click and Hold Started at ({click_x}, {click_y})!")
                            elif is_holding_left:
                                if drag_start_pos and get_distance((click_x, click_y), drag_start_pos) > click_deadzone:
                                    pyautogui.moveTo(click_x, click_y)
                                    status_lines.append(f"Dragging to ({click_x}, {click_y})")
                                else:
                                    status_lines.append(f"Holding at ({drag_start_pos[0] if drag_start_pos else click_x}, {drag_start_pos[1] if drag_start_pos else click_y})")
                            elif current_time - pinch_start_time < hold_threshold and current_time - last_left_click_time > click_cooldown:
                                is_double_click = (last_left_click_pos and current_time - last_left_click_time <= double_click_window and 
                                                 get_distance((click_x, click_y), last_left_click_pos) <= double_click_distance)
                                if is_double_click:
                                    pyautogui.doubleClick(click_x, click_y)
                                    status_lines.append(f"Double Click at ({click_x}, {click_y})!")
                                    last_left_click_pos = None
                                else:
                                    pyautogui.click(click_x, click_y)
                                    status_lines.append(f"Left Click at ({click_x}, {click_y})!")
                                    last_left_click_pos = (click_x, click_y)
                                last_left_click_time = current_time
                        else:
                            if is_holding_left:
                                pyautogui.mouseUp(button='left')
                                is_holding_left = False
                                drag_start_pos = None
                                status_lines.append("Click and Hold Released!")
                            pinch_start_time = 0
                        
                        # Right click
                        if distances['thumb_middle'] < 11 and not is_scroll_active and current_time - last_right_click_time > click_cooldown:
                            screen_coords = [to_screen(x, y, w, h) for x, y in [(thumb_x, thumb_y), (middle_x, middle_y)]]
                            click_x, click_y = (screen_coords[0][0] + screen_coords[1][0]) // 2, (screen_coords[0][1] + screen_coords[1][1]) // 2
                            pyautogui.rightClick(click_x, click_y)
                            last_right_click_time = current_time
                            status_lines.append(f"Right Click at ({click_x}, {click_y})!")
                    
                    elif current_mode and not is_fist(landmarks):  # Volume/Brightness control
                        update_control_value(current_mode, get_distance(landmarks[4], landmarks[8]), status_lines)

            # Zoom gesture
            if len(hand_points) == 2:
                (_, lm1), (_, lm2) = hand_points
                distance = get_distance(lm1[8], lm2[8])
                if prev_zoom_distance and current_time - last_zoom_time > zoom_cooldown:
                    if distance > prev_zoom_distance + 30:
                        pyautogui.scroll(3)
                        last_zoom_time = current_time
                        status_lines.append("Zoom In Performed")
                    elif distance < prev_zoom_distance - 30:
                        pyautogui.scroll(-3)
                        last_zoom_time = current_time
                        status_lines.append("Zoom Out Performed")
                prev_zoom_distance = distance
            
            # Show current levels when no right hand detected
            if current_mode and not any(label == "Right" for label, _ in hand_points):
                if current_mode == "volume":
                    try: status_lines.append(f"Volume: {int(volume.GetMasterVolumeLevelScalar() * 100)}% (no right hand)")
                    except: status_lines.append("Volume: Error reading")
                elif current_mode == "brightness":
                    try: status_lines.append(f"Brightness: {sbc.get_brightness()[0]}% (no right hand)")
                    except: status_lines.append("Brightness: Error reading")

        # Update overlay
        try:
            overlay.update_overlay(overlay_landmarks, "\n".join(status_lines))
        except tk.TclError:
            print("Overlay window closed - exiting...")
            break
        except Exception as e:
            print(f"Error updating overlay: {e}")
            break

        # Exit conditions
        try:
            if not overlay.control_window.winfo_exists():
                print("Control window closed - exiting...")
                break
        except Exception:
            print("Control window closed - exiting...")
            break

        key = cv2.waitKey(5) & 0xFF
        if key in [27, ord('q'), ord('Q')]:  # ESC or Q key
            print(f"{'ESC' if key == 27 else 'Q'} key pressed - exiting...")
            break

cap.release()
cv2.destroyAllWindows()
try: overlay.root.destroy()
except Exception as e: print(f"Error closing overlay: {e}")
print("Application closed successfully")
