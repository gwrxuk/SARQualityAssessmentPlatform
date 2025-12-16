"""
SAR Change Detection Module.

Implements various change detection algorithms for SAR imagery including:
- Log-ratio differencing
- Coherent change detection
- Statistical change detection
- Object-based change detection
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
import numpy as np
from scipy import ndimage
from scipy import stats as scipy_stats
from loguru import logger


class ChangeMethod(Enum):
    """Change detection methods."""
    LOG_RATIO = "log_ratio"
    DIFFERENCE = "difference"
    CORRELATION = "correlation"
    CUSUM = "cusum"
    OMNIBUS = "omnibus"


@dataclass
class ChangeRegion:
    """Represents a detected change region."""
    
    region_id: int
    bounds: tuple  # (min_row, min_col, max_row, max_col)
    centroid: tuple  # (row, col)
    area_pixels: int
    area_meters: float
    mean_change_magnitude: float
    max_change_magnitude: float
    change_type: str  # 'increase', 'decrease', 'mixed'
    confidence: float
    
    def to_dict(self) -> dict:
        return {
            "region_id": self.region_id,
            "bounds": self.bounds,
            "centroid": self.centroid,
            "area_pixels": self.area_pixels,
            "area_meters": self.area_meters,
            "mean_change_magnitude": self.mean_change_magnitude,
            "max_change_magnitude": self.max_change_magnitude,
            "change_type": self.change_type,
            "confidence": self.confidence
        }


@dataclass
class ChangeResult:
    """Results of change detection analysis."""
    
    method: ChangeMethod
    change_map: np.ndarray | None = None
    change_mask: np.ndarray | None = None
    
    # Statistics
    total_changed_pixels: int = 0
    total_changed_percent: float = 0.0
    mean_change: float = 0.0
    std_change: float = 0.0
    
    # Change regions
    regions: list[ChangeRegion] = field(default_factory=list)
    
    # Threshold used
    threshold: float = 0.0
    
    # Metadata
    date1: str = ""
    date2: str = ""
    
    def to_dict(self) -> dict:
        return {
            "method": self.method.value,
            "statistics": {
                "total_changed_pixels": self.total_changed_pixels,
                "total_changed_percent": self.total_changed_percent,
                "mean_change": self.mean_change,
                "std_change": self.std_change
            },
            "threshold": self.threshold,
            "num_regions": len(self.regions),
            "regions": [r.to_dict() for r in self.regions],
            "dates": {
                "before": self.date1,
                "after": self.date2
            }
        }


class ChangeDetector:
    """
    Detects changes between SAR image pairs.
    
    Implements multiple change detection algorithms optimized
    for SAR imagery characteristics.
    """
    
    def __init__(
        self,
        threshold: float = 0.3,
        min_region_size: int = 100,
        pixel_size: float = 10.0
    ):
        """
        Initialize change detector.
        
        Args:
            threshold: Change detection threshold (normalized)
            min_region_size: Minimum region size in pixels
            pixel_size: Pixel size in meters for area calculations
        """
        self.threshold = threshold
        self.min_region_size = min_region_size
        self.pixel_size = pixel_size
    
    def detect(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        method: ChangeMethod | str = ChangeMethod.LOG_RATIO,
        mask: np.ndarray | None = None
    ) -> ChangeResult:
        """
        Detect changes between two SAR images.
        
        Args:
            image1: First (before) image
            image2: Second (after) image
            method: Detection method to use
            mask: Optional valid data mask
        
        Returns:
            ChangeResult with detection results
        """
        if isinstance(method, str):
            method = ChangeMethod(method.lower())
        
        logger.info(f"Detecting changes using {method.value} method...")
        
        # Validate inputs
        if image1.shape != image2.shape:
            raise ValueError(f"Image shapes don't match: {image1.shape} vs {image2.shape}")
        
        # Create mask if not provided
        if mask is None:
            mask = (
                np.isfinite(image1) & (image1 > 0) &
                np.isfinite(image2) & (image2 > 0)
            )
        
        # Apply change detection method
        if method == ChangeMethod.LOG_RATIO:
            change_map = self._log_ratio(image1, image2, mask)
        elif method == ChangeMethod.DIFFERENCE:
            change_map = self._difference(image1, image2, mask)
        elif method == ChangeMethod.CORRELATION:
            change_map = self._correlation(image1, image2, mask)
        elif method == ChangeMethod.CUSUM:
            change_map = self._cusum(image1, image2, mask)
        else:
            change_map = self._log_ratio(image1, image2, mask)
        
        # Create result
        result = ChangeResult(method=method)
        result.change_map = change_map
        result.threshold = self.threshold
        
        # Compute statistics
        self._compute_statistics(change_map, mask, result)
        
        # Detect change regions
        self._detect_regions(change_map, mask, result)
        
        logger.info(
            f"Change detection complete: {result.total_changed_percent:.1f}% changed, "
            f"{len(result.regions)} regions"
        )
        
        return result
    
    def _log_ratio(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """
        Log-ratio change detection.
        
        This is the most common method for SAR change detection
        as it handles the multiplicative speckle noise model.
        """
        epsilon = 1e-10
        
        # Log ratio: log(I2 / I1)
        # Positive values = increase, Negative = decrease
        with np.errstate(divide='ignore', invalid='ignore'):
            log_ratio = np.log(image2 / (image1 + epsilon))
        
        # Set invalid areas to 0
        log_ratio[~mask] = 0
        log_ratio[~np.isfinite(log_ratio)] = 0
        
        return log_ratio
    
    def _difference(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """
        Simple difference change detection (in dB).
        """
        epsilon = 1e-10
        
        # Convert to dB
        db1 = 10 * np.log10(image1 + epsilon)
        db2 = 10 * np.log10(image2 + epsilon)
        
        # Difference
        diff = db2 - db1
        diff[~mask] = 0
        
        # Normalize by typical SAR dynamic range
        diff = diff / 30.0  # Normalize to roughly -1 to 1
        
        return diff
    
    def _correlation(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        mask: np.ndarray,
        window_size: int = 7
    ) -> np.ndarray:
        """
        Local correlation-based change detection.
        
        Low correlation indicates change.
        """
        from scipy.ndimage import uniform_filter
        
        # Compute local correlation coefficient
        i1 = image1.astype(float)
        i2 = image2.astype(float)
        
        # Local means
        mean1 = uniform_filter(i1, size=window_size)
        mean2 = uniform_filter(i2, size=window_size)
        
        # Local variances
        var1 = uniform_filter(i1**2, size=window_size) - mean1**2
        var2 = uniform_filter(i2**2, size=window_size) - mean2**2
        
        # Covariance
        cov = uniform_filter(i1 * i2, size=window_size) - mean1 * mean2
        
        # Correlation
        with np.errstate(divide='ignore', invalid='ignore'):
            corr = cov / (np.sqrt(var1 * var2) + 1e-10)
        
        # Convert to change magnitude (1 - correlation)
        # High change = low correlation
        change = 1 - np.clip(corr, -1, 1)
        change[~mask] = 0
        
        return change
    
    def _cusum(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        mask: np.ndarray
    ) -> np.ndarray:
        """
        CUSUM (Cumulative Sum) based change detection.
        
        Useful for detecting subtle changes.
        """
        epsilon = 1e-10
        
        # Normalized difference
        with np.errstate(divide='ignore', invalid='ignore'):
            norm_diff = (image2 - image1) / (0.5 * (image1 + image2) + epsilon)
        
        norm_diff[~mask] = 0
        norm_diff[~np.isfinite(norm_diff)] = 0
        
        # Cumulative sum along rows (azimuth direction)
        # This helps detect systematic changes
        cusum = np.cumsum(norm_diff, axis=0)
        
        # Normalize
        max_abs = np.max(np.abs(cusum))
        if max_abs > 0:
            cusum = cusum / max_abs
        
        return cusum
    
    def _compute_statistics(
        self,
        change_map: np.ndarray,
        mask: np.ndarray,
        result: ChangeResult
    ) -> None:
        """Compute change statistics."""
        valid_changes = change_map[mask]
        
        if len(valid_changes) == 0:
            return
        
        result.mean_change = float(np.mean(valid_changes))
        result.std_change = float(np.std(valid_changes))
        
        # Create binary change mask
        change_mask = np.abs(change_map) > self.threshold
        change_mask &= mask
        
        result.change_mask = change_mask
        result.total_changed_pixels = int(np.sum(change_mask))
        result.total_changed_percent = float(
            result.total_changed_pixels / np.sum(mask) * 100
        )
    
    def _detect_regions(
        self,
        change_map: np.ndarray,
        mask: np.ndarray,
        result: ChangeResult
    ) -> None:
        """Detect and characterize change regions."""
        if result.change_mask is None:
            return
        
        # Label connected components
        labeled, num_features = ndimage.label(result.change_mask)
        
        regions = []
        for i in range(1, num_features + 1):
            region_mask = labeled == i
            region_size = np.sum(region_mask)
            
            # Filter small regions
            if region_size < self.min_region_size:
                continue
            
            # Get region properties
            coords = np.where(region_mask)
            
            min_row, max_row = int(np.min(coords[0])), int(np.max(coords[0]))
            min_col, max_col = int(np.min(coords[1])), int(np.max(coords[1]))
            
            centroid_row = float(np.mean(coords[0]))
            centroid_col = float(np.mean(coords[1]))
            
            # Change statistics in region
            region_changes = change_map[region_mask]
            mean_change = float(np.mean(region_changes))
            max_change = float(np.max(np.abs(region_changes)))
            
            # Determine change type
            positive_ratio = np.sum(region_changes > 0) / len(region_changes)
            if positive_ratio > 0.7:
                change_type = "increase"
            elif positive_ratio < 0.3:
                change_type = "decrease"
            else:
                change_type = "mixed"
            
            # Confidence based on magnitude relative to threshold
            confidence = min(1.0, max_change / (2 * self.threshold))
            
            region = ChangeRegion(
                region_id=len(regions) + 1,
                bounds=(min_row, min_col, max_row, max_col),
                centroid=(centroid_row, centroid_col),
                area_pixels=int(region_size),
                area_meters=float(region_size * self.pixel_size ** 2),
                mean_change_magnitude=mean_change,
                max_change_magnitude=max_change,
                change_type=change_type,
                confidence=confidence
            )
            regions.append(region)
        
        # Sort by area (largest first)
        result.regions = sorted(regions, key=lambda r: r.area_pixels, reverse=True)
    
    def multi_temporal_analysis(
        self,
        images: list[np.ndarray],
        dates: list[str] | None = None
    ) -> list[ChangeResult]:
        """
        Analyze changes across multiple temporal acquisitions.
        
        Args:
            images: List of SAR images in chronological order
            dates: Optional list of acquisition dates
        
        Returns:
            List of ChangeResult for each consecutive pair
        """
        if len(images) < 2:
            raise ValueError("Need at least 2 images for change detection")
        
        results = []
        
        for i in range(len(images) - 1):
            result = self.detect(images[i], images[i + 1])
            
            if dates and len(dates) > i + 1:
                result.date1 = dates[i]
                result.date2 = dates[i + 1]
            
            results.append(result)
        
        return results
    
    def compute_change_statistics(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        roi: tuple | None = None
    ) -> dict:
        """
        Compute detailed change statistics between two images.
        
        Args:
            image1: First image
            image2: Second image
            roi: Optional region of interest (min_row, min_col, max_row, max_col)
        
        Returns:
            Dictionary with change statistics
        """
        # Extract ROI if specified
        if roi:
            min_r, min_c, max_r, max_c = roi
            i1 = image1[min_r:max_r, min_c:max_c]
            i2 = image2[min_r:max_r, min_c:max_c]
        else:
            i1, i2 = image1, image2
        
        # Valid mask
        mask = (
            np.isfinite(i1) & (i1 > 0) &
            np.isfinite(i2) & (i2 > 0)
        )
        
        v1 = i1[mask]
        v2 = i2[mask]
        
        if len(v1) == 0:
            return {"error": "No valid data"}
        
        epsilon = 1e-10
        
        # Log ratio
        log_ratio = np.log(v2 / (v1 + epsilon))
        
        # Difference in dB
        db_diff = 10 * np.log10(v2 + epsilon) - 10 * np.log10(v1 + epsilon)
        
        # Correlation
        corr = np.corrcoef(v1.flatten(), v2.flatten())[0, 1]
        
        return {
            "num_pixels": len(v1),
            "log_ratio": {
                "mean": float(np.mean(log_ratio)),
                "std": float(np.std(log_ratio)),
                "median": float(np.median(log_ratio)),
                "min": float(np.min(log_ratio)),
                "max": float(np.max(log_ratio))
            },
            "db_difference": {
                "mean": float(np.mean(db_diff)),
                "std": float(np.std(db_diff)),
                "median": float(np.median(db_diff)),
                "min": float(np.min(db_diff)),
                "max": float(np.max(db_diff))
            },
            "correlation": float(corr),
            "mean_ratio": float(np.mean(v2) / (np.mean(v1) + epsilon)),
            "intensity_change_percent": float(
                (np.mean(v2) - np.mean(v1)) / (np.mean(v1) + epsilon) * 100
            )
        }
    
    def adaptive_threshold(
        self,
        change_map: np.ndarray,
        mask: np.ndarray,
        method: str = "otsu"
    ) -> float:
        """
        Compute adaptive threshold for change detection.
        
        Args:
            change_map: Change magnitude map
            mask: Valid data mask
            method: Thresholding method ('otsu', 'percentile', 'kittler')
        
        Returns:
            Computed threshold value
        """
        valid_changes = np.abs(change_map[mask])
        
        if len(valid_changes) == 0:
            return self.threshold
        
        if method == "otsu":
            # Otsu's method
            from skimage.filters import threshold_otsu
            try:
                threshold = threshold_otsu(valid_changes)
            except ValueError:
                threshold = np.percentile(valid_changes, 95)
        
        elif method == "percentile":
            # Top 5% as change
            threshold = np.percentile(valid_changes, 95)
        
        elif method == "kittler":
            # Kittler-Illingworth method (minimum error thresholding)
            threshold = self._kittler_threshold(valid_changes)
        
        else:
            threshold = self.threshold
        
        return float(threshold)
    
    def _kittler_threshold(self, data: np.ndarray) -> float:
        """Kittler-Illingworth minimum error thresholding."""
        hist, bin_edges = np.histogram(data, bins=256)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
        
        # Cumulative sums
        weight1 = np.cumsum(hist)
        weight2 = np.cumsum(hist[::-1])[::-1]
        
        # Cumulative means
        mean1 = np.cumsum(hist * bin_centers) / (weight1 + 1e-10)
        mean2 = (np.cumsum((hist * bin_centers)[::-1]) / (weight2[::-1] + 1e-10))[::-1]
        
        # Variances
        var1 = np.cumsum(hist * (bin_centers - mean1) ** 2) / (weight1 + 1e-10)
        var2 = np.cumsum((hist * (bin_centers - mean2) ** 2)[::-1])[::-1] / (weight2 + 1e-10)
        
        # Minimum error criterion
        with np.errstate(divide='ignore', invalid='ignore'):
            criterion = (
                weight1 * np.log(var1 + 1e-10) +
                weight2 * np.log(var2 + 1e-10) -
                2 * (weight1 * np.log(weight1 + 1e-10) +
                     weight2 * np.log(weight2 + 1e-10))
            )
        
        criterion[~np.isfinite(criterion)] = np.inf
        
        optimal_idx = np.argmin(criterion)
        return float(bin_centers[optimal_idx])

