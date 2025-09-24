"""
System control utilities for volume and brightness management.
"""
import screen_brightness_control as sbc
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from config import VOLUME_SENSITIVITY, BRIGHTNESS_SENSITIVITY


class VolumeController:
    """Handles system volume control using pycaw."""
    
    def __init__(self):
        self.volume = cast(
            AudioUtilities.GetSpeakers().Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), 
            POINTER(IAudioEndpointVolume)
        )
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
            self.initial_volume_level = self.volume.GetMasterVolumeLevelScalar()
            return f"Volume: Calibrated at {self.initial_pinch_distance:.1f}"
        else:
            volume_change = (current_distance - self.initial_pinch_distance) * VOLUME_SENSITIVITY
            new_volume = max(0.0, min(1.0, self.initial_volume_level + volume_change))
            self.volume.SetMasterVolumeLevelScalar(new_volume, None)
            return f"Change: {current_distance - self.initial_pinch_distance:.1f} -> {volume_change*100:.1f}%"
    
    def get_current_volume(self):
        """Get current volume percentage."""
        try:
            return int(self.volume.GetMasterVolumeLevelScalar() * 100)
        except Exception:
            return None


class BrightnessController:
    """Handles system brightness control."""
    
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
            try:
                self.initial_brightness_level = sbc.get_brightness()[0] / 100.0
            except Exception:
                self.initial_brightness_level = 0.5
            return f"Brightness: Calibrated at {self.initial_pinch_distance:.1f}"
        else:
            brightness_change = (current_distance - self.initial_pinch_distance) * BRIGHTNESS_SENSITIVITY
            new_brightness = max(0.0, min(1.0, self.initial_brightness_level + brightness_change))
            try:
                sbc.set_brightness(int(new_brightness * 100))
            except Exception:
                pass
            return f"Change: {current_distance - self.initial_pinch_distance:.1f} -> {brightness_change*100:.1f}%"
    
    def get_current_brightness(self):
        """Get current brightness percentage."""
        try:
            return sbc.get_brightness()[0]
        except Exception:
            return None