"""
SAR Imagery Analysis & Quality Assurance Platform

A comprehensive toolkit for SAR (Synthetic Aperture Radar) imagery analysis,
quality control, change detection, and geospatial validation workflows.
"""

__version__ = "1.0.0"
__author__ = "SAR Analysis Team"

from .core.config import Config
from .core.project import SARProject

__all__ = ["Config", "SARProject", "__version__"]

