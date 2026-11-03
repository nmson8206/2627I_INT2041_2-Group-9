
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # Camera
    camera_index: int = 0
    target_fps: float = 30.0

    # AlertPolicy
    bad_duration: float = 5.0
    alert_cooldown: float = 30.0
    
    # Camera error handling1
    max_camera_failures: int = 10

    def __post_init__(self):
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")

        if self.target_fps <= 0:
            raise ValueError("target_fps must be positive")

        if self.bad_duration < 0:
            raise ValueError("bad_duration cannot be negative")

        if self.alert_cooldown < 0:
            raise ValueError("alert_cooldown cannot be negative")

        if self.max_camera_failures <= 0:
            raise ValueError("max_camera_failures must be positive")


DEFAULT_SETTINGS = Settings()
