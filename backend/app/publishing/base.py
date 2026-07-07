from abc import ABC, abstractmethod
from typing import Dict, Any


class BasePublisher(ABC):
    """Abstract base class for all publishers."""

    @abstractmethod
    def publish(self, video_path: str, caption: str) -> Dict[str, Any]:
        """
        Publish a video to the platform.

        Args:
            video_path: Path to the video file
            caption: Caption/text to accompany the video

        Returns:
            Dictionary with status and platform information
        """
        pass

    @abstractmethod
    def get_platform_name(self) -> str:
        """Return the name of the platform."""
        pass

    def validate(self) -> bool:
        """Validate that required credentials are set."""
        return True