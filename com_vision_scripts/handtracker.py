import cv2
import mediapipe as mp
import math
import pyautogui
import screen_brightness_control as sbc  
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  

devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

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

        image = cv2.flip(image, 1)
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_image)

        h, w, _ = image.shape
        hand_points = []
        left_hand_present = False
        left_hand_is_fist = False

        if results.multi_hand_landmarks and results.multi_handedness:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                mp_drawing.draw_landmarks(image, hand_landmarks, mp_hands.HAND_CONNECTIONS)

                handedness = results.multi_handedness[idx].classification[0].label
                landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
                hand_points.append((handedness, landmarks))

            for label, landmarks in hand_points:
                if label == "Left" and is_fist(landmarks):
                    left_hand_is_fist = True
                    break

            # If left hand is fist, make both hands neutral
            if left_hand_is_fist:
                cv2.putText(image, "ALL CONTROLS DISABLED (Left hand fist)", (50, 350),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (128, 128, 128), 2)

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
                                
                            cv2.putText(image, f"App: {'ACTIVE' if app_active else 'INACTIVE'}", (50, 50),
                                       cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0) if app_active else (0, 0, 255), 3)
                            continue
                        
                        # Only process gestures if app is active
                        if app_active:
                            if f[0] and not f[1] and not f[2] and not f[3] and not f[4]:   # only index up
                                if current_mode != "volume":
                                    initial_pinch_distance = None
                                    initial_volume_level = None
                                current_mode = "volume"
                                cv2.putText(image, "Mode: Volume", (50, 400),
                                           cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 0), 3)
                                    
                            elif f[0] and f[1] and not f[2] and not f[3] and not f[4]:   # only index + middle up
                                if current_mode != "brightness":
                                    initial_pinch_distance = None
                                    initial_brightness_level = None
                                current_mode = "brightness"
                                cv2.putText(image, "Mode: Brightness", (50, 400),
                                           cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 0), 3)
                            else:
                                current_mode = None

        # Show app status
        if left_hand_is_fist:
            cv2.putText(image, "App: ALL CONTROLS DISABLED (Left hand fist)", (50, 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128, 128, 128), 2)
        elif not app_active:
            cv2.putText(image, "App: INACTIVE (Show pinky+ring+middle to activate)", (50, 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        else:
            cv2.putText(image, "App: ACTIVE (Show pinky+ring+middle to deactivate)", (50, 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        # Only process gestures if app is active AND left hand is not fist
        if app_active and not left_hand_is_fist and results.multi_hand_landmarks and results.multi_handedness:

            for label, landmarks in hand_points:
                if label == "Right" and current_mode is None:  # Only allow clicking when no mode is active
                    if is_fist(landmarks):
                        continue
                    
                    # Left click: thumb and index pinch
                    thumb_x, thumb_y = landmarks[4]   # thumb
                    index_x, index_y = landmarks[8]   # index
                    thumb_index_dist = math.hypot(index_x - thumb_x, index_y - thumb_y)
                    
                    # Right click: thumb and middle pinch
                    middle_x, middle_y = landmarks[12]  # middle
                    thumb_middle_dist = math.hypot(middle_x - thumb_x, middle_y - thumb_y)
                    
                    if thumb_index_dist < 25:
                        cv2.putText(image, "Left Click!", (50, 100),
                                    cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 3)
                    elif thumb_middle_dist < 25:
                        cv2.putText(image, "Right Click!", (50, 100),
                                    cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 0, 0), 3)

            # ZOOM gesture (both hands, index tips)
            if len(hand_points) == 2:
                (label1, lm1), (label2, lm2) = hand_points
                
                # Skip zoom if either hand is in fist (neutral)
                if is_fist(lm1) or is_fist(lm2):
                    cv2.putText(image, "Zoom: Neutral (Fist detected)", (50, 160),
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (128, 128, 128), 2)
                else:
                    x1, y1 = lm1[8]
                    x2, y2 = lm2[8]
                    distance = math.hypot(x2 - x1, y2 - y1)

                    if prev_zoom_distance is not None:
                        if distance > prev_zoom_distance + 20:
                            cv2.putText(image, "Zoom In", (50, 160),
                                        cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 3)
                        elif distance < prev_zoom_distance - 20:
                            cv2.putText(image, "Zoom Out", (50, 160),
                                        cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 3)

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
                        cv2.putText(image, f"Distance: {current_dist:.1f}", (400, 150),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

                        if current_mode == "volume":
                            # Initialize on first detection
                            if initial_pinch_distance is None:
                                initial_pinch_distance = current_dist
                                initial_volume_level = volume.GetMasterVolumeLevelScalar()
                                cv2.putText(image, f"Volume: Calibrated at {initial_pinch_distance:.1f}", (400, 220),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
                            else:
                                # Calculate relative change (1 pixel = 0.5% change)
                                distance_change = current_dist - initial_pinch_distance
                                volume_change = distance_change * 0.005  # Adjust sensitivity here
                                new_volume = max(0.0, min(1.0, initial_volume_level + volume_change))
                                
                                volume.SetMasterVolumeLevelScalar(new_volume, None)
                                
                                cv2.putText(image, f"Change: {distance_change:.1f} -> {volume_change*100:.1f}%", (400, 190),
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                            
                            # Always show current volume level
                            try:
                                current_vol = volume.GetMasterVolumeLevelScalar()
                                vol_percent = int(current_vol * 100)
                                cv2.putText(image, f"Volume: {vol_percent}%", (50, 220),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
                            except Exception:
                                cv2.putText(image, "Volume: Error reading", (50, 220),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)

                        elif current_mode == "brightness":
                            # Initialize on first detection
                            if initial_pinch_distance is None:
                                initial_pinch_distance = current_dist
                                try:
                                    initial_brightness_level = sbc.get_brightness()[0] / 100.0  # Convert to 0-1 range
                                except Exception:
                                    initial_brightness_level = 0.5
                                cv2.putText(image, f"Brightness: Calibrated at {initial_pinch_distance:.1f}", (400, 280),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
                            else:
                                # Calculate relative change (1 pixel = 0.5% change)
                                distance_change = current_dist - initial_pinch_distance
                                brightness_change = distance_change * 0.005
                                new_brightness = max(0.0, min(1.0, initial_brightness_level + brightness_change))
                                
                                try:
                                    sbc.set_brightness(int(new_brightness * 100))
                                except Exception:
                                    pass
                                
                                cv2.putText(image, f"Change: {distance_change:.1f} -> {brightness_change*100:.1f}%", (400, 250),
                                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                            
                            # Always show current brightness level
                            try:
                                current_brightness = sbc.get_brightness()[0]
                                cv2.putText(image, f"Brightness: {current_brightness}%", (50, 280),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
                            except Exception:
                                cv2.putText(image, "Brightness: Error reading", (50, 280),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
            
            if not right_hand_detected and current_mode is not None:
                if current_mode == "volume":
                    try:
                        current_vol = volume.GetMasterVolumeLevelScalar()
                        vol_percent = int(current_vol * 100)
                        cv2.putText(image, f"Volume: {vol_percent}% (no right hand)", (50, 220),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (128, 128, 128), 3)
                    except Exception:
                        cv2.putText(image, "Volume: Error reading", (50, 220),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
                elif current_mode == "brightness":
                    try:
                        current_brightness = sbc.get_brightness()[0]
                        cv2.putText(image, f"Brightness: {current_brightness}% (no right hand)", (50, 280),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (128, 128, 128), 3)
                    except Exception:
                        cv2.putText(image, "Brightness: Error reading", (50, 280),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)

        cv2.imshow("Hand Gesture App", image)

        if cv2.waitKey(5) & 0xFF == 27:  # ESC to quit
            break

cap.release()
cv2.destroyAllWindows()
