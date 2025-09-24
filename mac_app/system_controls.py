"""
Mac-specific system control utilities for volume and brightness management.
"""
import subprocess
from config import VOLUME_SENSITIVITY, BRIGHTNESS_SENSITIVITY


class VolumeController:
    """Handles system volume control using AppleScript on Mac."""
    
    def __init__(self):
        self.initial_pinch_distance = None
        self.initial_volume_level = None
    
    def reset_calibration(self):
        """Reset the calibration for relative volume control."""
        self.initial_pinch_distance = None
        self.initial_volume_level = None
    
    def update_volume(self, current_distance):
        """Update volume based on pinch distance."""
        if self.initial_pinch_distance is None:
            self.initial_pinch_distance = current_distance
            self.initial_volume_level = self._get_current_volume_raw()
            return f"Volume: Calibrated at {self.initial_pinch_distance:.1f}"
        else:
            volume_change = (current_distance - self.initial_pinch_distance) * VOLUME_SENSITIVITY
            new_volume = max(0.0, min(1.0, self.initial_volume_level + volume_change))
            self._set_volume_raw(new_volume)
            return f"Change: {current_distance - self.initial_pinch_distance:.1f} -> {volume_change*100:.1f}%"
    
    def get_current_volume(self):
        """Get current volume percentage."""
        try:
            return int(self._get_current_volume_raw() * 100)
        except Exception:
            return None
    
    def _get_current_volume_raw(self):
        """Get current volume as a float between 0.0 and 1.0."""
        try:
            result = subprocess.run([
                "osascript", "-e", "output volume of (get volume settings)"
            ], capture_output=True, text=True, check=True)
            # AppleScript returns volume as 0-100, convert to 0.0-1.0
            return float(result.stdout.strip()) / 100.0
        except Exception:
            return 0.5  # Default fallback
    
    def _set_volume_raw(self, volume_level):
        """Set volume with a float between 0.0 and 1.0."""
        try:
            volume_percent = int(volume_level * 100)
            subprocess.run([
                "osascript", "-e", f"set volume output volume {volume_percent}"
            ], check=True)
        except Exception:
            pass  # Fail silently


class BrightnessController:
    """Handles system brightness control on Mac."""
    
    def __init__(self):
        self.initial_pinch_distance = None
        self.initial_brightness_level = None
    
    def reset_calibration(self):
        """Reset the calibration for relative brightness control."""
        self.initial_pinch_distance = None
        self.initial_brightness_level = None
    
    def update_brightness(self, current_distance):
        """Update brightness based on pinch distance."""
        if self.initial_pinch_distance is None:
            self.initial_pinch_distance = current_distance
            self.initial_brightness_level = self._get_current_brightness_raw()
            return f"Brightness: Calibrated at {self.initial_pinch_distance:.1f}"
        else:
            brightness_change = (current_distance - self.initial_pinch_distance) * BRIGHTNESS_SENSITIVITY
            new_brightness = max(0.0, min(1.0, self.initial_brightness_level + brightness_change))
            self._set_brightness_raw(new_brightness)
            return f"Change: {current_distance - self.initial_pinch_distance:.1f} -> {brightness_change*100:.1f}%"
    
    def get_current_brightness(self):
        """Get current brightness percentage."""
        try:
            return int(self._get_current_brightness_raw() * 100)
        except Exception:
            return None
    
    def _get_current_brightness_raw(self):
        """Get current brightness as a float between 0.0 and 1.0."""
        try:
            # Try to get brightness using brightness command (requires Homebrew install)
            result = subprocess.run(["brightness", "-l"], capture_output=True, text=True, check=True)
            # Parse output to get current brightness
            for line in result.stdout.split('\n'):
                if 'brightness' in line:
                    # Extract brightness value (usually between 0.0 and 1.0)
                    import re
                    match = re.search(r'(\d+\.?\d*)', line)
                    if match:
                        return float(match.group(1))
        except Exception:
            pass
        
        try:
            # Alternative: Use AppleScript (may not work on all Mac versions)
            result = subprocess.run([
                "osascript", "-e", 
                "tell application \"System Events\" to tell appearance preferences to return brightness"
            ], capture_output=True, text=True, check=True)
            return float(result.stdout.strip())
        except Exception:
            return 0.5  # Default fallback
    
    def _set_brightness_raw(self, brightness_level):
        """Set brightness with a float between 0.0 and 1.0."""
        try:
            # Try brightness command first (requires Homebrew: brew install brightness)
            subprocess.run(["brightness", str(brightness_level)], check=True)
        except Exception:
            try:
                # Alternative: Use AppleScript
                subprocess.run([
                    "osascript", "-e", 
                    f"tell application \"System Events\" to tell appearance preferences to set brightness to {brightness_level}"
                ], check=True)
            except Exception:
                pass  # Fail silently