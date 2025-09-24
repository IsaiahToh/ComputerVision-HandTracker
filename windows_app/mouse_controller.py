"""
Mouse and keyboard control interface.
"""
import pyautogui
from config import CURSOR_MOVE_INTERVAL
import time


class MouseController:
    """Handles mouse movement and click actions."""
    
    def __init__(self):
        # Optimize pyautogui performance
        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0
        
        self.last_cursor_move_time = 0
    
    def move_cursor(self, x, y):
        """Move cursor to specified coordinates."""
        current_time = time.time()
        if current_time - self.last_cursor_move_time > CURSOR_MOVE_INTERVAL:
            pyautogui.moveTo(x, y)
            self.last_cursor_move_time = current_time
            return True
        return False
    
    def single_click(self, x, y):
        """Perform single left click."""
        pyautogui.click(x, y)
    
    def double_click(self, x, y):
        """Perform double left click."""
        pyautogui.doubleClick(x, y)
    
    def right_click(self, x, y):
        """Perform right click."""
        pyautogui.rightClick(x, y)
    
    def mouse_down(self, x, y, button='left'):
        """Press and hold mouse button."""
        pyautogui.mouseDown(x, y, button=button)
    
    def mouse_up(self, button='left'):
        """Release mouse button."""
        pyautogui.mouseUp(button=button)
    
    def drag_to(self, x, y):
        """Drag mouse to coordinates."""
        pyautogui.moveTo(x, y)
    
    def scroll(self, amount):
        """Scroll by specified amount."""
        pyautogui.scroll(amount)
    
    def get_screen_size(self):
        """Get screen dimensions."""
        return pyautogui.size()