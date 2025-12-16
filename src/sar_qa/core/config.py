"""
Configuration management for SAR QA Platform.

Handles loading, validation, and management of configuration settings
for imagery analysis workflows.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
import yaml
from loguru import logger


@dataclass
class QualityThresholds:
    """Quality thresholds for SAR imagery validation."""
    
    # Radiometric thresholds
    min_signal_to_noise: float = 10.0  # dB
    max_noise_equivalent_sigma: float = -20.0  # dB
    min_dynamic_range: float = 30.0  # dB
    
    # Geometric thresholds
    max_geolocation_error: float = 10.0  # meters
    max_orthorectification_rmse: float = 5.0  # meters
    
    # Data quality thresholds
    max_missing_data_percent: float = 5.0
    max_saturated_pixels_percent: float = 1.0
    min_valid_pixels_percent: float = 90.0
    
    # Artifact detection thresholds
    speckle_threshold: float = 2.5  # coefficient of variation
    sidelobe_threshold: float = -13.0  # dB
    ambiguity_threshold: float = -20.0  # dB


@dataclass
class ProcessingConfig:
    """Configuration for SAR processing parameters."""
    
    # Speckle filtering
    speckle_filter: str = "lee"  # Options: lee, frost, gamma_map, refined_lee
    speckle_window_size: int = 7
    
    # Radiometric calibration
    calibration_type: str = "sigma0"  # Options: sigma0, beta0, gamma0
    terrain_correction: bool = True
    
    # Geometric processing
    dem_source: str = "SRTM"  # Options: SRTM, ASTER, COPERNICUS
    interpolation_method: str = "bilinear"
    
    # Change detection
    change_threshold: float = 0.3  # normalized difference threshold
    min_change_area: float = 100.0  # square meters


@dataclass
class OutputConfig:
    """Configuration for output settings."""
    
    report_format: str = "html"  # Options: html, pdf, markdown
    include_thumbnails: bool = True
    thumbnail_size: tuple = (512, 512)
    
    # Export settings
    export_formats: list = field(default_factory=lambda: ["geotiff", "png"])
    compress_outputs: bool = True
    
    # Archive settings
    archive_structure: str = "date"  # Options: date, sensor, project


@dataclass
class Config:
    """Main configuration class for SAR QA Platform."""
    
    # Project paths
    project_name: str = "SAR_QA_Project"
    workspace_dir: Path = field(default_factory=lambda: Path.cwd() / "workspace")
    input_dir: Path = field(default_factory=lambda: Path.cwd() / "input")
    output_dir: Path = field(default_factory=lambda: Path.cwd() / "output")
    archive_dir: Path = field(default_factory=lambda: Path.cwd() / "archive")
    
    # Sub-configurations
    quality: QualityThresholds = field(default_factory=QualityThresholds)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    
    # Metadata
    analyst_name: str = ""
    organization: str = ""
    
    def __post_init__(self):
        """Convert string paths to Path objects."""
        if isinstance(self.workspace_dir, str):
            self.workspace_dir = Path(self.workspace_dir)
        if isinstance(self.input_dir, str):
            self.input_dir = Path(self.input_dir)
        if isinstance(self.output_dir, str):
            self.output_dir = Path(self.output_dir)
        if isinstance(self.archive_dir, str):
            self.archive_dir = Path(self.archive_dir)
    
    @classmethod
    def from_yaml(cls, config_path: Path) -> "Config":
        """Load configuration from YAML file."""
        with open(config_path, "r") as f:
            data = yaml.safe_load(f)
        
        # Parse nested configurations
        quality_data = data.pop("quality", {})
        processing_data = data.pop("processing", {})
        output_data = data.pop("output", {})
        
        config = cls(
            **data,
            quality=QualityThresholds(**quality_data),
            processing=ProcessingConfig(**processing_data),
            output=OutputConfig(**output_data) if output_data else OutputConfig()
        )
        
        logger.info(f"Loaded configuration from {config_path}")
        return config
    
    def to_yaml(self, config_path: Path) -> None:
        """Save configuration to YAML file."""
        data = {
            "project_name": self.project_name,
            "workspace_dir": str(self.workspace_dir),
            "input_dir": str(self.input_dir),
            "output_dir": str(self.output_dir),
            "archive_dir": str(self.archive_dir),
            "analyst_name": self.analyst_name,
            "organization": self.organization,
            "quality": {
                "min_signal_to_noise": self.quality.min_signal_to_noise,
                "max_noise_equivalent_sigma": self.quality.max_noise_equivalent_sigma,
                "min_dynamic_range": self.quality.min_dynamic_range,
                "max_geolocation_error": self.quality.max_geolocation_error,
                "max_orthorectification_rmse": self.quality.max_orthorectification_rmse,
                "max_missing_data_percent": self.quality.max_missing_data_percent,
                "max_saturated_pixels_percent": self.quality.max_saturated_pixels_percent,
                "min_valid_pixels_percent": self.quality.min_valid_pixels_percent,
                "speckle_threshold": self.quality.speckle_threshold,
                "sidelobe_threshold": self.quality.sidelobe_threshold,
                "ambiguity_threshold": self.quality.ambiguity_threshold,
            },
            "processing": {
                "speckle_filter": self.processing.speckle_filter,
                "speckle_window_size": self.processing.speckle_window_size,
                "calibration_type": self.processing.calibration_type,
                "terrain_correction": self.processing.terrain_correction,
                "dem_source": self.processing.dem_source,
                "interpolation_method": self.processing.interpolation_method,
                "change_threshold": self.processing.change_threshold,
                "min_change_area": self.processing.min_change_area,
            },
            "output": {
                "report_format": self.output.report_format,
                "include_thumbnails": self.output.include_thumbnails,
                "thumbnail_size": list(self.output.thumbnail_size),
                "export_formats": self.output.export_formats,
                "compress_outputs": self.output.compress_outputs,
                "archive_structure": self.output.archive_structure,
            }
        }
        
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)
        
        logger.info(f"Saved configuration to {config_path}")
    
    def create_directories(self) -> None:
        """Create all required project directories."""
        directories = [
            self.workspace_dir,
            self.input_dir,
            self.output_dir,
            self.archive_dir,
            self.output_dir / "reports",
            self.output_dir / "visualizations",
            self.output_dir / "exports",
            self.workspace_dir / "temp",
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Created directory: {directory}")
        
        logger.info("Project directories created successfully")

