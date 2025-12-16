"""
Utility helper functions.
"""

from datetime import timedelta


def format_size(size_bytes: int) -> str:
    """
    Format byte size to human-readable string.
    
    Args:
        size_bytes: Size in bytes
    
    Returns:
        Formatted string (e.g., "1.5 GB")
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if abs(size_bytes) < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def format_duration(seconds: float) -> str:
    """
    Format duration to human-readable string.
    
    Args:
        seconds: Duration in seconds
    
    Returns:
        Formatted string (e.g., "1h 30m 45s")
    """
    td = timedelta(seconds=seconds)
    
    hours, remainder = divmod(td.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    parts = []
    if td.days:
        parts.append(f"{td.days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds or not parts:
        parts.append(f"{seconds}s")
    
    return " ".join(parts)


def normalize_path(path: str) -> str:
    """Normalize file path separators."""
    return path.replace("\\", "/")


def validate_bounds(bounds: tuple) -> bool:
    """
    Validate geographic bounds.
    
    Args:
        bounds: (west, south, east, north)
    
    Returns:
        True if valid
    """
    if len(bounds) != 4:
        return False
    
    west, south, east, north = bounds
    
    if west >= east:
        return False
    if south >= north:
        return False
    
    # Check for valid geographic coordinates
    if -180 <= west <= 180 and -180 <= east <= 180:
        if south < -90 or north > 90:
            return False
    
    return True


def db_to_linear(db_value: float) -> float:
    """Convert decibels to linear scale."""
    return 10 ** (db_value / 10)


def linear_to_db(linear_value: float, epsilon: float = 1e-10) -> float:
    """Convert linear scale to decibels."""
    import numpy as np
    return 10 * np.log10(linear_value + epsilon)

