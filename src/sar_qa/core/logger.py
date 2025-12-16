"""
Logging configuration for SAR QA Platform.

Provides consistent logging across all modules with file and console output.
"""

import sys
from pathlib import Path
from datetime import datetime
from loguru import logger


def get_logger(
    name: str = "sar_qa",
    log_dir: Path | None = None,
    level: str = "INFO",
    rotation: str = "10 MB",
    retention: str = "1 week"
):
    """
    Configure and return a logger instance.
    
    Args:
        name: Logger name/identifier
        log_dir: Directory for log files (optional)
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        rotation: Log file rotation policy
        retention: Log file retention policy
    
    Returns:
        Configured logger instance
    """
    # Remove default handler
    logger.remove()
    
    # Console handler with colored output
    logger.add(
        sys.stderr,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        level=level,
        colorize=True
    )
    
    # File handler if log directory specified
    if log_dir:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        
        log_file = log_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
        
        logger.add(
            log_file,
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
                "{level: <8} | "
                "{name}:{function}:{line} | "
                "{message}"
            ),
            level="DEBUG",  # Always capture debug in file
            rotation=rotation,
            retention=retention,
            compression="zip"
        )
        
        logger.info(f"Logging to file: {log_file}")
    
    return logger


def setup_analysis_log(output_dir: Path, analysis_name: str) -> Path:
    """
    Create a dedicated log file for a specific analysis run.
    
    Args:
        output_dir: Output directory for the analysis
        analysis_name: Name of the analysis for the log file
    
    Returns:
        Path to the created log file
    """
    log_dir = output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"{analysis_name}_{timestamp}.log"
    
    # Add file handler for this analysis
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {message}",
        level="DEBUG",
        filter=lambda record: analysis_name in record["extra"].get("analysis", "")
    )
    
    return log_file

