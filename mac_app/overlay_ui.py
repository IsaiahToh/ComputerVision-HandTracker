"""
Mac-compatible transparent overlay UI for displaying hand tracking visualization.
"""
import tkinter as tk
import mediapipe as mp
from config import (
    OVERLAY_ALPHA, CONTROL_WINDOW_WIDTH, CONTROL_WINDOW_HEIGHT,
    STATUS_FONT_SIZE, HAND_CONNECTION_COLOR, FINGERTIP_COLOR, 
    JOINT_COLOR, TEXT_COLOR
)


class TransparentOverlay:
    """Creates a transparent overlay window for hand tracking visualization."""
    
    def __init__(self, screen_width, screen_height):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.mp_hands = mp.solutions.hands
        
        self._create_overlay_window()
        self._create_control_window()
    
    def _create_overlay_window(self):
        """Create the main transparent overlay window."""
        self.root = tk.Tk()
        self.root.title("Hand Tracking Overlay")
        self.root.geometry(f"{self.screen_width}x{self.screen_height}+0+0")
        self.root.configure(bg='black')
        self.root.attributes('-alpha', OVERLAY_ALPHA)
        self.root.attributes('-topmost', True)
        self.root.attributes('-fullscreen', True)
        self.root.overrideredirect(True)
        
        # Make black background transparent (Mac may handle this differently)
        try:
            self.root.wm_attributes("-transparentcolor", "black")
        except tk.TclError:
            # If transparentcolor doesn't work on Mac, try alternative
            try:
                self.root.attributes('-transparent', True)
            except tk.TclError:
                # Fallback: just make it semi-transparent
                self.root.attributes('-alpha', 0.3)
        
        # Create canvas for drawing
        self.canvas = tk.Canvas(
            self.root, 
            width=self.screen_width, 
            height=self.screen_height,
            bg='black', 
            highlightthickness=0
        )
        self.canvas.pack()
    
    def _create_control_window(self):
        """Create a small control window for exit functionality."""
        self.control_window = tk.Toplevel(self.root)
        self.control_window.title("Hand Tracker Control")
        self.control_window.geometry(f"{CONTROL_WINDOW_WIDTH}x{CONTROL_WINDOW_HEIGHT}+50+50")
        self.control_window.attributes('-topmost', True)
        self.control_window.configure(bg='darkgray')
        
        # Exit button
        exit_btn = tk.Button(
            self.control_window, 
            text="Exit Hand Tracker",
            command=self.close_overlay, 
            bg='red', 
            fg='white',
            font=('Arial', 12, 'bold')
        )
        exit_btn.pack(pady=10)
        
        # Status label
        self.status_label = tk.Label(
            self.control_window, 
            text="Hand Tracker Active",
            bg='darkgray', 
            fg='white', 
            font=('Arial', 10)
        )
        self.status_label.pack(pady=5)
        
        # Bind escape key to control window
        self.control_window.bind('<Escape>', self.close_overlay)
        self.control_window.focus_set()
    
    def close_overlay(self, event=None):
        """Close the overlay and control windows."""
        try:
            self.control_window.destroy()
        except Exception:
            pass
        self.root.quit()
        self.root.destroy()
    
    def update_overlay(self, hand_landmarks_list, status_text=""):
        """Update the overlay with new hand data and status."""
        # Clear canvas completely
        self.canvas.delete("all")
        
        # Update control window status
        try:
            first_line = status_text.split('\n')[0] if status_text else "Hand Tracker Active"
            self.status_label.config(text=first_line)
        except Exception:
            pass
        
        # Draw hand landmarks and connections
        if hand_landmarks_list:
            for landmarks in hand_landmarks_list:
                self._draw_hand_landmarks(landmarks)
        
        # Draw status text on overlay
        if status_text:
            self._draw_status_text(status_text)
        
        # Force refresh
        self.canvas.update_idletasks()
        self.root.update_idletasks()
        self.root.update()
    
    def _draw_hand_landmarks(self, landmarks):
        """Draw hand landmarks and connections on the canvas."""
        # Draw connections
        connections = self.mp_hands.HAND_CONNECTIONS
        for connection in connections:
            start_idx, end_idx = connection
            start_point = landmarks[start_idx]
            end_point = landmarks[end_idx]
            
            self.canvas.create_line(
                start_point[0], start_point[1],
                end_point[0], end_point[1],
                fill=HAND_CONNECTION_COLOR, 
                width=4
            )
        
        # Draw landmarks
        for i, (x, y) in enumerate(landmarks):
            if i in [4, 8, 12, 16, 20]:  # Fingertips
                self.canvas.create_oval(
                    x-8, y-8, x+8, y+8, 
                    fill=FINGERTIP_COLOR, 
                    outline=""
                )
            else:  # Other joints
                self.canvas.create_oval(
                    x-4, y-4, x+4, y+4, 
                    fill=JOINT_COLOR, 
                    outline=""
                )
    
    def _draw_status_text(self, status_text):
        """Draw status text on the overlay."""
        lines = status_text.split('\n')
        y_offset = 50
        
        for line in lines:
            if line.strip():  # Only draw non-empty lines
                self.canvas.create_text(
                    50, y_offset, 
                    text=line,
                    fill=TEXT_COLOR, 
                    font=("Arial", STATUS_FONT_SIZE, "bold"),
                    anchor="w"
                )
                y_offset += 25
    
    def is_window_open(self):
        """Check if the control window is still open."""
        try:
            return self.control_window.winfo_exists()
        except Exception:
            return False