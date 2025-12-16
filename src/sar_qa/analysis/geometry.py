"""
Geometric Validation Module.

Validates geometric accuracy of SAR products including:
- Geolocation accuracy
- Coordinate reference system checks
- Pixel spacing validation
- Orthorectification quality
"""

from dataclasses import dataclass, field
from typing import Any
import numpy as np
from loguru import logger


@dataclass
class GeometryMetrics:
    """Container for geometry validation metrics."""
    
    # CRS validation
    crs_valid: bool = True
    crs_type: str = ""
    epsg_code: int | None = None
    
    # Bounds and extent
    bounds_valid: bool = True
    west: float = 0.0
    south: float = 0.0
    east: float = 0.0
    north: float = 0.0
    
    # Pixel spacing
    pixel_spacing_x: float = 0.0
    pixel_spacing_y: float = 0.0
    pixel_spacing_consistent: bool = True
    pixel_spacing_deviation: float = 0.0
    
    # Geolocation
    geolocation_rmse: float = 0.0
    geolocation_bias_x: float = 0.0
    geolocation_bias_y: float = 0.0
    
    # Transform
    transform_valid: bool = True
    transform_skew: float = 0.0
    
    # Orthorectification
    ortho_quality: str = ""
    dem_used: str = ""
    
    # Issues
    issues: list = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "crs": {
                "valid": self.crs_valid,
                "type": self.crs_type,
                "epsg": self.epsg_code
            },
            "bounds": {
                "valid": self.bounds_valid,
                "west": self.west,
                "south": self.south,
                "east": self.east,
                "north": self.north
            },
            "pixel_spacing": {
                "x_meters": self.pixel_spacing_x,
                "y_meters": self.pixel_spacing_y,
                "consistent": self.pixel_spacing_consistent,
                "deviation_percent": self.pixel_spacing_deviation
            },
            "geolocation": {
                "rmse_meters": self.geolocation_rmse,
                "bias_x_meters": self.geolocation_bias_x,
                "bias_y_meters": self.geolocation_bias_y
            },
            "transform": {
                "valid": self.transform_valid,
                "skew": self.transform_skew
            },
            "ortho": {
                "quality": self.ortho_quality,
                "dem": self.dem_used
            },
            "issues": self.issues
        }


@dataclass
class GCP:
    """Ground Control Point."""
    
    id: str
    image_x: float  # pixel column
    image_y: float  # pixel row
    ground_x: float  # longitude or easting
    ground_y: float  # latitude or northing
    ground_z: float = 0.0  # elevation
    residual_x: float = 0.0
    residual_y: float = 0.0
    
    @property
    def residual(self) -> float:
        """Total residual distance."""
        return np.sqrt(self.residual_x**2 + self.residual_y**2)


class GeometryValidator:
    """
    Validates geometric accuracy of SAR products.
    
    Performs:
    - CRS validation
    - Bounds checking
    - Pixel spacing analysis
    - Geolocation accuracy assessment
    - Transform validation
    """
    
    def __init__(
        self,
        max_geolocation_error: float = 10.0,
        max_pixel_spacing_deviation: float = 5.0
    ):
        """
        Initialize geometry validator.
        
        Args:
            max_geolocation_error: Maximum acceptable geolocation error (meters)
            max_pixel_spacing_deviation: Maximum pixel spacing deviation (percent)
        """
        self.max_geolocation_error = max_geolocation_error
        self.max_pixel_spacing_deviation = max_pixel_spacing_deviation
    
    def validate(
        self,
        transform: Any,
        crs: Any,
        bounds: tuple,
        shape: tuple,
        expected_spacing: float | None = None,
        gcps: list[GCP] | None = None
    ) -> GeometryMetrics:
        """
        Perform comprehensive geometry validation.
        
        Args:
            transform: Affine transform
            crs: Coordinate reference system
            bounds: (west, south, east, north)
            shape: (height, width) of image
            expected_spacing: Expected pixel spacing (meters)
            gcps: Ground control points for accuracy assessment
        
        Returns:
            GeometryMetrics with validation results
        """
        logger.info("Starting geometry validation...")
        
        metrics = GeometryMetrics()
        
        # Validate CRS
        self._validate_crs(crs, metrics)
        
        # Validate bounds
        self._validate_bounds(bounds, metrics)
        
        # Validate transform and pixel spacing
        self._validate_transform(transform, expected_spacing, metrics)
        
        # Validate geolocation with GCPs
        if gcps:
            self._validate_geolocation(gcps, transform, metrics)
        
        # Check consistency between bounds, transform, and shape
        self._validate_consistency(transform, bounds, shape, metrics)
        
        logger.info(f"Geometry validation complete: {len(metrics.issues)} issues found")
        return metrics
    
    def _validate_crs(self, crs: Any, metrics: GeometryMetrics) -> None:
        """Validate coordinate reference system."""
        if crs is None:
            metrics.crs_valid = False
            metrics.issues.append({
                "type": "crs",
                "severity": "error",
                "message": "No CRS defined"
            })
            return
        
        try:
            # Try to get CRS info
            crs_str = str(crs)
            metrics.crs_type = crs_str
            
            # Check for EPSG code
            if hasattr(crs, 'to_epsg'):
                metrics.epsg_code = crs.to_epsg()
            elif 'EPSG' in crs_str:
                # Try to extract from string
                import re
                match = re.search(r'EPSG[:\s]*(\d+)', crs_str)
                if match:
                    metrics.epsg_code = int(match.group(1))
            
            # Validate common SAR CRS
            valid_epsg = {
                4326,  # WGS84 Geographic
                32601, 32602, 32603,  # UTM zones (examples)
                # Add more as needed
            }
            
            # Check for geographic vs projected
            if hasattr(crs, 'is_geographic'):
                if crs.is_geographic:
                    metrics.issues.append({
                        "type": "crs",
                        "severity": "info",
                        "message": "Geographic CRS - consider projected CRS for accurate area/distance calculations"
                    })
            
            metrics.crs_valid = True
            
        except Exception as e:
            metrics.crs_valid = False
            metrics.issues.append({
                "type": "crs",
                "severity": "error",
                "message": f"CRS validation error: {str(e)}"
            })
    
    def _validate_bounds(self, bounds: tuple, metrics: GeometryMetrics) -> None:
        """Validate geographic bounds."""
        if not bounds or len(bounds) != 4:
            metrics.bounds_valid = False
            metrics.issues.append({
                "type": "bounds",
                "severity": "error",
                "message": "Invalid bounds format"
            })
            return
        
        west, south, east, north = bounds
        metrics.west = west
        metrics.south = south
        metrics.east = east
        metrics.north = north
        
        # Basic sanity checks
        issues = []
        
        if west >= east:
            issues.append("West bound >= East bound")
        if south >= north:
            issues.append("South bound >= North bound")
        
        # Check for geographic coordinates
        if -180 <= west <= 180 and -180 <= east <= 180:
            # Appears to be geographic
            if south < -90 or north > 90:
                issues.append("Latitude out of range")
        
        # Check for zero or extremely small extent
        extent_x = east - west
        extent_y = north - south
        
        if extent_x < 1e-6 or extent_y < 1e-6:
            issues.append("Zero or near-zero extent")
        
        if issues:
            metrics.bounds_valid = False
            for issue in issues:
                metrics.issues.append({
                    "type": "bounds",
                    "severity": "error",
                    "message": issue
                })
        else:
            metrics.bounds_valid = True
    
    def _validate_transform(
        self,
        transform: Any,
        expected_spacing: float | None,
        metrics: GeometryMetrics
    ) -> None:
        """Validate affine transform and pixel spacing."""
        if transform is None:
            metrics.transform_valid = False
            metrics.issues.append({
                "type": "transform",
                "severity": "error",
                "message": "No transform defined"
            })
            return
        
        try:
            # Extract transform parameters
            # Assuming Affine or similar: [a, b, c, d, e, f]
            # a = pixel width, e = pixel height (negative for north-up)
            # b, d = rotation/skew terms
            
            if hasattr(transform, 'a'):
                a = transform.a  # pixel width
                b = transform.b  # rotation
                d = transform.d  # rotation
                e = transform.e  # pixel height
            else:
                # Try array-like access
                a = transform[0]
                b = transform[1]
                d = transform[3]
                e = transform[4]
            
            metrics.pixel_spacing_x = abs(a)
            metrics.pixel_spacing_y = abs(e)
            
            # Check for skew/rotation
            metrics.transform_skew = max(abs(b), abs(d))
            
            if metrics.transform_skew > 1e-6:
                metrics.issues.append({
                    "type": "transform",
                    "severity": "info",
                    "message": f"Non-zero rotation/skew in transform: {metrics.transform_skew:.2e}"
                })
            
            # Check pixel spacing consistency
            if metrics.pixel_spacing_x > 0 and metrics.pixel_spacing_y > 0:
                spacing_ratio = max(
                    metrics.pixel_spacing_x / metrics.pixel_spacing_y,
                    metrics.pixel_spacing_y / metrics.pixel_spacing_x
                )
                
                if spacing_ratio > 2:
                    metrics.pixel_spacing_consistent = False
                    metrics.issues.append({
                        "type": "pixel_spacing",
                        "severity": "warning",
                        "message": f"Large difference between X and Y pixel spacing (ratio: {spacing_ratio:.2f})"
                    })
            
            # Compare to expected spacing
            if expected_spacing is not None and expected_spacing > 0:
                deviation_x = abs(metrics.pixel_spacing_x - expected_spacing) / expected_spacing * 100
                deviation_y = abs(metrics.pixel_spacing_y - expected_spacing) / expected_spacing * 100
                metrics.pixel_spacing_deviation = max(deviation_x, deviation_y)
                
                if metrics.pixel_spacing_deviation > self.max_pixel_spacing_deviation:
                    metrics.issues.append({
                        "type": "pixel_spacing",
                        "severity": "warning",
                        "message": f"Pixel spacing deviation from expected: {metrics.pixel_spacing_deviation:.1f}%"
                    })
            
            metrics.transform_valid = True
            
        except Exception as e:
            metrics.transform_valid = False
            metrics.issues.append({
                "type": "transform",
                "severity": "error",
                "message": f"Transform validation error: {str(e)}"
            })
    
    def _validate_geolocation(
        self,
        gcps: list[GCP],
        transform: Any,
        metrics: GeometryMetrics
    ) -> None:
        """Validate geolocation accuracy using GCPs."""
        if not gcps:
            return
        
        residuals_x = []
        residuals_y = []
        
        for gcp in gcps:
            # Transform image coordinates to ground coordinates
            try:
                if transform:
                    # Apply transform
                    if hasattr(transform, '__mul__'):
                        # Affine transform
                        pred_x, pred_y = transform * (gcp.image_x, gcp.image_y)
                    else:
                        # Manual calculation
                        pred_x = transform[0] * gcp.image_x + transform[1] * gcp.image_y + transform[2]
                        pred_y = transform[3] * gcp.image_x + transform[4] * gcp.image_y + transform[5]
                    
                    # Calculate residuals
                    res_x = pred_x - gcp.ground_x
                    res_y = pred_y - gcp.ground_y
                    
                    gcp.residual_x = res_x
                    gcp.residual_y = res_y
                    
                    residuals_x.append(res_x)
                    residuals_y.append(res_y)
                    
            except Exception as e:
                logger.warning(f"Error computing residual for GCP {gcp.id}: {e}")
        
        if residuals_x and residuals_y:
            # Calculate statistics
            residuals_x = np.array(residuals_x)
            residuals_y = np.array(residuals_y)
            
            metrics.geolocation_bias_x = float(np.mean(residuals_x))
            metrics.geolocation_bias_y = float(np.mean(residuals_y))
            
            # RMSE
            rmse_x = np.sqrt(np.mean(residuals_x**2))
            rmse_y = np.sqrt(np.mean(residuals_y**2))
            metrics.geolocation_rmse = float(np.sqrt(rmse_x**2 + rmse_y**2))
            
            # Check against threshold
            if metrics.geolocation_rmse > self.max_geolocation_error:
                metrics.issues.append({
                    "type": "geolocation",
                    "severity": "warning",
                    "message": f"Geolocation RMSE ({metrics.geolocation_rmse:.2f}m) exceeds threshold ({self.max_geolocation_error}m)"
                })
            
            # Check for systematic bias
            total_bias = np.sqrt(metrics.geolocation_bias_x**2 + metrics.geolocation_bias_y**2)
            if total_bias > self.max_geolocation_error / 2:
                metrics.issues.append({
                    "type": "geolocation",
                    "severity": "info",
                    "message": f"Systematic geolocation bias detected: X={metrics.geolocation_bias_x:.2f}m, Y={metrics.geolocation_bias_y:.2f}m"
                })
    
    def _validate_consistency(
        self,
        transform: Any,
        bounds: tuple,
        shape: tuple,
        metrics: GeometryMetrics
    ) -> None:
        """Check consistency between transform, bounds, and image shape."""
        if not transform or not bounds or not shape:
            return
        
        try:
            height, width = shape[:2]
            west, south, east, north = bounds
            
            # Calculate expected extent from transform
            if hasattr(transform, 'a'):
                expected_width = abs(transform.a) * width
                expected_height = abs(transform.e) * height
            else:
                expected_width = abs(transform[0]) * width
                expected_height = abs(transform[4]) * height
            
            actual_width = east - west
            actual_height = north - south
            
            # Check for significant mismatch
            width_diff = abs(expected_width - actual_width) / (actual_width + 1e-10)
            height_diff = abs(expected_height - actual_height) / (actual_height + 1e-10)
            
            if width_diff > 0.01:  # More than 1% difference
                metrics.issues.append({
                    "type": "consistency",
                    "severity": "warning",
                    "message": f"Transform/bounds width mismatch: {width_diff*100:.1f}%"
                })
            
            if height_diff > 0.01:
                metrics.issues.append({
                    "type": "consistency",
                    "severity": "warning",
                    "message": f"Transform/bounds height mismatch: {height_diff*100:.1f}%"
                })
                
        except Exception as e:
            logger.warning(f"Consistency check error: {e}")
    
    def compute_geolocation_stats(self, gcps: list[GCP]) -> dict:
        """
        Compute detailed geolocation statistics from GCPs.
        
        Args:
            gcps: List of ground control points with residuals
        
        Returns:
            Dictionary with statistics
        """
        if not gcps:
            return {}
        
        residuals = [gcp.residual for gcp in gcps]
        residuals_x = [gcp.residual_x for gcp in gcps]
        residuals_y = [gcp.residual_y for gcp in gcps]
        
        return {
            "count": len(gcps),
            "mean_residual": float(np.mean(residuals)),
            "std_residual": float(np.std(residuals)),
            "max_residual": float(np.max(residuals)),
            "min_residual": float(np.min(residuals)),
            "rmse_total": float(np.sqrt(np.mean(np.array(residuals)**2))),
            "rmse_x": float(np.sqrt(np.mean(np.array(residuals_x)**2))),
            "rmse_y": float(np.sqrt(np.mean(np.array(residuals_y)**2))),
            "bias_x": float(np.mean(residuals_x)),
            "bias_y": float(np.mean(residuals_y)),
            "ce90": float(np.percentile(residuals, 90)),
            "ce95": float(np.percentile(residuals, 95))
        }

