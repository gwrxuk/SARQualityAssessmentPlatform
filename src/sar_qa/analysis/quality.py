"""
SAR Quality Analysis Module.

Performs comprehensive quality assessment of SAR imagery including
radiometric, geometric, and data quality checks.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
import numpy as np
from loguru import logger


class QualityLevel(Enum):
    """Quality assessment levels."""
    EXCELLENT = "excellent"
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    MARGINAL = "marginal"
    POOR = "poor"
    FAILED = "failed"


class IssueSeverity(Enum):
    """Issue severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class QualityIssue:
    """Represents a quality issue found during analysis."""
    
    issue_id: str
    category: str  # radiometric, geometric, data_quality, artifact
    severity: IssueSeverity
    description: str
    location: tuple | None = None  # (row, col) or (min_row, min_col, max_row, max_col)
    value: float | None = None
    threshold: float | None = None
    recommendation: str = ""
    
    def to_dict(self) -> dict:
        return {
            "issue_id": self.issue_id,
            "category": self.category,
            "severity": self.severity.value,
            "description": self.description,
            "location": self.location,
            "value": self.value,
            "threshold": self.threshold,
            "recommendation": self.recommendation
        }


@dataclass
class QualityMetrics:
    """Container for all quality metrics."""
    
    # Radiometric metrics
    mean_value: float = 0.0
    std_value: float = 0.0
    min_value: float = 0.0
    max_value: float = 0.0
    dynamic_range_db: float = 0.0
    signal_to_noise_db: float = 0.0
    noise_equivalent_sigma0_db: float = 0.0
    radiometric_resolution_db: float = 0.0
    
    # Statistical metrics
    histogram_entropy: float = 0.0
    coefficient_of_variation: float = 0.0
    skewness: float = 0.0
    kurtosis: float = 0.0
    
    # Data quality metrics
    valid_pixel_percent: float = 0.0
    missing_pixel_percent: float = 0.0
    saturated_pixel_percent: float = 0.0
    nodata_pixel_percent: float = 0.0
    
    # Geometric metrics
    geolocation_accuracy: float = 0.0
    pixel_spacing_consistency: float = 0.0
    
    # Artifact metrics
    speckle_index: float = 0.0
    sidelobe_level_db: float = 0.0
    stripe_intensity: float = 0.0
    banding_severity: float = 0.0
    
    # Overall assessment
    quality_score: float = 0.0
    quality_level: QualityLevel = QualityLevel.GOOD
    
    # Issues found
    issues: list = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert metrics to dictionary."""
        return {
            "radiometric": {
                "mean_value": self.mean_value,
                "std_value": self.std_value,
                "min_value": self.min_value,
                "max_value": self.max_value,
                "dynamic_range_db": self.dynamic_range_db,
                "signal_to_noise_db": self.signal_to_noise_db,
                "noise_equivalent_sigma0_db": self.noise_equivalent_sigma0_db,
                "radiometric_resolution_db": self.radiometric_resolution_db
            },
            "statistical": {
                "histogram_entropy": self.histogram_entropy,
                "coefficient_of_variation": self.coefficient_of_variation,
                "skewness": self.skewness,
                "kurtosis": self.kurtosis
            },
            "data_quality": {
                "valid_pixel_percent": self.valid_pixel_percent,
                "missing_pixel_percent": self.missing_pixel_percent,
                "saturated_pixel_percent": self.saturated_pixel_percent,
                "nodata_pixel_percent": self.nodata_pixel_percent
            },
            "geometric": {
                "geolocation_accuracy": self.geolocation_accuracy,
                "pixel_spacing_consistency": self.pixel_spacing_consistency
            },
            "artifacts": {
                "speckle_index": self.speckle_index,
                "sidelobe_level_db": self.sidelobe_level_db,
                "stripe_intensity": self.stripe_intensity,
                "banding_severity": self.banding_severity
            },
            "overall": {
                "quality_score": self.quality_score,
                "quality_level": self.quality_level.value,
                "issue_count": len(self.issues)
            },
            "issues": [i.to_dict() for i in self.issues]
        }


@dataclass
class QualityThresholds:
    """Configurable quality thresholds."""
    
    # Radiometric
    min_snr_db: float = 10.0
    max_nesz_db: float = -20.0
    min_dynamic_range_db: float = 30.0
    
    # Data quality
    min_valid_percent: float = 90.0
    max_missing_percent: float = 5.0
    max_saturated_percent: float = 1.0
    
    # Artifacts
    max_speckle_cv: float = 2.5
    max_sidelobe_db: float = -13.0
    max_stripe_intensity: float = 0.1


class QualityAnalyzer:
    """
    Comprehensive quality analyzer for SAR imagery.
    
    Performs:
    - Radiometric quality assessment
    - Data integrity checks
    - Statistical analysis
    - Artifact detection integration
    - Overall quality scoring
    """
    
    def __init__(self, thresholds: QualityThresholds | None = None):
        """
        Initialize quality analyzer.
        
        Args:
            thresholds: Quality thresholds (uses defaults if None)
        """
        self.thresholds = thresholds or QualityThresholds()
        self.issue_counter = 0
    
    def analyze(
        self,
        data: np.ndarray,
        nodata_value: float | None = None,
        metadata: dict | None = None
    ) -> QualityMetrics:
        """
        Perform comprehensive quality analysis.
        
        Args:
            data: SAR image data
            nodata_value: Value representing no data
            metadata: Optional metadata for context
        
        Returns:
            QualityMetrics with all computed metrics
        """
        logger.info("Starting quality analysis...")
        
        metrics = QualityMetrics()
        
        # Create valid data mask
        mask = self._create_valid_mask(data, nodata_value)
        valid_data = data[mask]
        
        if len(valid_data) == 0:
            logger.error("No valid data found")
            metrics.quality_level = QualityLevel.FAILED
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="data_quality",
                severity=IssueSeverity.CRITICAL,
                description="No valid data pixels found in image"
            ))
            return metrics
        
        # Compute all metrics
        self._compute_basic_statistics(data, valid_data, mask, metrics)
        self._compute_radiometric_metrics(valid_data, metrics)
        self._compute_data_quality_metrics(data, mask, nodata_value, metrics)
        self._compute_artifact_metrics(data, mask, metrics)
        
        # Check against thresholds and generate issues
        self._check_thresholds(metrics)
        
        # Compute overall quality score
        self._compute_quality_score(metrics)
        
        logger.info(f"Quality analysis complete: {metrics.quality_level.value}")
        return metrics
    
    def _next_issue_id(self) -> str:
        """Generate next issue ID."""
        self.issue_counter += 1
        return f"QA-{self.issue_counter:04d}"
    
    def _create_valid_mask(
        self,
        data: np.ndarray,
        nodata_value: float | None
    ) -> np.ndarray:
        """Create mask of valid pixels."""
        mask = np.isfinite(data)
        
        if nodata_value is not None:
            mask &= (data != nodata_value)
        
        # Exclude zero values (often invalid in SAR)
        mask &= (data != 0)
        
        return mask
    
    def _compute_basic_statistics(
        self,
        data: np.ndarray,
        valid_data: np.ndarray,
        mask: np.ndarray,
        metrics: QualityMetrics
    ) -> None:
        """Compute basic statistical metrics."""
        metrics.mean_value = float(np.mean(valid_data))
        metrics.std_value = float(np.std(valid_data))
        metrics.min_value = float(np.min(valid_data))
        metrics.max_value = float(np.max(valid_data))
        
        # Coefficient of variation
        if metrics.mean_value > 0:
            metrics.coefficient_of_variation = metrics.std_value / metrics.mean_value
        
        # Histogram entropy
        hist, _ = np.histogram(valid_data, bins=256, density=True)
        hist = hist[hist > 0]
        metrics.histogram_entropy = float(-np.sum(hist * np.log2(hist + 1e-10)))
        
        # Skewness and kurtosis
        from scipy import stats
        metrics.skewness = float(stats.skew(valid_data.flatten()))
        metrics.kurtosis = float(stats.kurtosis(valid_data.flatten()))
    
    def _compute_radiometric_metrics(
        self,
        valid_data: np.ndarray,
        metrics: QualityMetrics
    ) -> None:
        """Compute radiometric quality metrics."""
        # Convert to dB for some calculations
        epsilon = 1e-10
        data_db = 10 * np.log10(valid_data + epsilon)
        
        # Dynamic range
        p2, p98 = np.percentile(data_db, [2, 98])
        metrics.dynamic_range_db = float(p98 - p2)
        
        # Signal-to-noise ratio estimation
        # Using method based on homogeneous region identification
        metrics.signal_to_noise_db = self._estimate_snr(valid_data)
        
        # Radiometric resolution
        # ENL (Equivalent Number of Looks) based
        enl = (metrics.mean_value ** 2) / (metrics.std_value ** 2 + epsilon)
        metrics.radiometric_resolution_db = float(10 * np.log10(1 + 1/np.sqrt(enl + epsilon)))
        
        # Noise Equivalent Sigma Zero (NESZ) estimation
        # Using lowest percentile values as noise floor estimate
        noise_floor = np.percentile(valid_data, 1)
        metrics.noise_equivalent_sigma0_db = float(10 * np.log10(noise_floor + epsilon))
    
    def _estimate_snr(self, data: np.ndarray) -> float:
        """Estimate signal-to-noise ratio."""
        # Use ratio of mean to standard deviation in dB
        epsilon = 1e-10
        
        # For SAR, use intensity statistics
        mean_intensity = np.mean(data)
        std_intensity = np.std(data)
        
        # SNR in dB
        snr = 20 * np.log10(mean_intensity / (std_intensity + epsilon))
        
        return float(snr)
    
    def _compute_data_quality_metrics(
        self,
        data: np.ndarray,
        mask: np.ndarray,
        nodata_value: float | None,
        metrics: QualityMetrics
    ) -> None:
        """Compute data quality metrics."""
        total_pixels = data.size
        
        # Valid pixels
        valid_count = np.sum(mask)
        metrics.valid_pixel_percent = float(valid_count / total_pixels * 100)
        
        # Missing/NaN pixels
        nan_count = np.sum(~np.isfinite(data))
        metrics.missing_pixel_percent = float(nan_count / total_pixels * 100)
        
        # NoData pixels
        if nodata_value is not None:
            nodata_count = np.sum(data == nodata_value)
            metrics.nodata_pixel_percent = float(nodata_count / total_pixels * 100)
        
        # Saturated pixels (using 99.9th percentile as saturation threshold)
        saturation_threshold = np.percentile(data[mask], 99.9)
        saturated_count = np.sum(data >= saturation_threshold)
        metrics.saturated_pixel_percent = float(saturated_count / total_pixels * 100)
    
    def _compute_artifact_metrics(
        self,
        data: np.ndarray,
        mask: np.ndarray,
        metrics: QualityMetrics
    ) -> None:
        """Compute artifact-related metrics."""
        # Speckle index (coefficient of variation in homogeneous regions)
        metrics.speckle_index = self._compute_speckle_index(data, mask)
        
        # Stripe detection
        metrics.stripe_intensity = self._detect_stripes(data)
        
        # Banding severity
        metrics.banding_severity = self._detect_banding(data)
        
        # Sidelobe level estimation (simplified)
        metrics.sidelobe_level_db = self._estimate_sidelobe_level(data, mask)
    
    def _compute_speckle_index(
        self,
        data: np.ndarray,
        mask: np.ndarray
    ) -> float:
        """Compute speckle index based on local statistics."""
        from scipy.ndimage import uniform_filter
        
        # Use local coefficient of variation
        window_size = 7
        
        # Compute local mean and variance
        local_mean = uniform_filter(data.astype(float), size=window_size)
        local_sq_mean = uniform_filter((data.astype(float) ** 2), size=window_size)
        local_var = local_sq_mean - local_mean ** 2
        local_var = np.maximum(local_var, 0)
        
        # Local coefficient of variation
        with np.errstate(divide='ignore', invalid='ignore'):
            local_cv = np.sqrt(local_var) / (local_mean + 1e-10)
        
        # Use median CV in valid areas
        valid_cv = local_cv[mask]
        valid_cv = valid_cv[np.isfinite(valid_cv)]
        
        if len(valid_cv) > 0:
            return float(np.median(valid_cv))
        return 0.0
    
    def _detect_stripes(self, data: np.ndarray) -> float:
        """Detect stripe artifacts in image."""
        # Analyze row and column means
        row_means = np.mean(data, axis=1)
        col_means = np.mean(data, axis=0)
        
        # Compute variation in row/column means
        row_std = np.std(row_means)
        col_std = np.std(col_means)
        
        overall_mean = np.mean(data)
        
        # Stripe intensity is relative variation
        stripe_intensity = max(row_std, col_std) / (overall_mean + 1e-10)
        
        return float(stripe_intensity)
    
    def _detect_banding(self, data: np.ndarray) -> float:
        """Detect banding artifacts using FFT analysis."""
        # Perform FFT on row/column averages
        row_means = np.mean(data, axis=1)
        
        # FFT to detect periodic patterns
        fft = np.fft.fft(row_means)
        fft_magnitude = np.abs(fft[1:len(fft)//2])  # Exclude DC
        
        if len(fft_magnitude) == 0:
            return 0.0
        
        # Banding would show as peaks in FFT
        peak_to_mean = np.max(fft_magnitude) / (np.mean(fft_magnitude) + 1e-10)
        
        # Normalize to 0-1 range
        banding_severity = min(1.0, (peak_to_mean - 1) / 10)
        
        return float(max(0.0, banding_severity))
    
    def _estimate_sidelobe_level(
        self,
        data: np.ndarray,
        mask: np.ndarray
    ) -> float:
        """Estimate point target sidelobe level."""
        # Simplified estimation based on peak-to-background ratio
        valid_data = data[mask]
        
        if len(valid_data) == 0:
            return 0.0
        
        # Find bright targets
        p99 = np.percentile(valid_data, 99)
        p50 = np.percentile(valid_data, 50)
        
        # Estimate sidelobe level in dB
        with np.errstate(divide='ignore'):
            sidelobe_db = 10 * np.log10(p50 / (p99 + 1e-10))
        
        return float(sidelobe_db)
    
    def _check_thresholds(self, metrics: QualityMetrics) -> None:
        """Check metrics against thresholds and generate issues."""
        # SNR check
        if metrics.signal_to_noise_db < self.thresholds.min_snr_db:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="radiometric",
                severity=IssueSeverity.WARNING,
                description=f"Low signal-to-noise ratio",
                value=metrics.signal_to_noise_db,
                threshold=self.thresholds.min_snr_db,
                recommendation="Check for noise sources, consider additional filtering"
            ))
        
        # NESZ check
        if metrics.noise_equivalent_sigma0_db > self.thresholds.max_nesz_db:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="radiometric",
                severity=IssueSeverity.WARNING,
                description=f"High noise floor (NESZ)",
                value=metrics.noise_equivalent_sigma0_db,
                threshold=self.thresholds.max_nesz_db,
                recommendation="Verify calibration parameters, check for system noise"
            ))
        
        # Dynamic range check
        if metrics.dynamic_range_db < self.thresholds.min_dynamic_range_db:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="radiometric",
                severity=IssueSeverity.INFO,
                description=f"Limited dynamic range",
                value=metrics.dynamic_range_db,
                threshold=self.thresholds.min_dynamic_range_db,
                recommendation="May indicate uniform scene or compression issues"
            ))
        
        # Valid pixel check
        if metrics.valid_pixel_percent < self.thresholds.min_valid_percent:
            severity = IssueSeverity.ERROR if metrics.valid_pixel_percent < 50 else IssueSeverity.WARNING
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="data_quality",
                severity=severity,
                description=f"Low percentage of valid pixels",
                value=metrics.valid_pixel_percent,
                threshold=self.thresholds.min_valid_percent,
                recommendation="Check for data corruption or acquisition issues"
            ))
        
        # Missing data check
        if metrics.missing_pixel_percent > self.thresholds.max_missing_percent:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="data_quality",
                severity=IssueSeverity.WARNING,
                description=f"High percentage of missing data",
                value=metrics.missing_pixel_percent,
                threshold=self.thresholds.max_missing_percent,
                recommendation="Investigate data gaps, check transmission/storage integrity"
            ))
        
        # Saturation check
        if metrics.saturated_pixel_percent > self.thresholds.max_saturated_percent:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="radiometric",
                severity=IssueSeverity.WARNING,
                description=f"High percentage of saturated pixels",
                value=metrics.saturated_pixel_percent,
                threshold=self.thresholds.max_saturated_percent,
                recommendation="Check for gain settings, strong reflectors in scene"
            ))
        
        # Speckle check
        if metrics.speckle_index > self.thresholds.max_speckle_cv:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="artifact",
                severity=IssueSeverity.INFO,
                description=f"High speckle level",
                value=metrics.speckle_index,
                threshold=self.thresholds.max_speckle_cv,
                recommendation="Consider applying speckle filtering for analysis"
            ))
        
        # Stripe artifact check
        if metrics.stripe_intensity > self.thresholds.max_stripe_intensity:
            metrics.issues.append(QualityIssue(
                issue_id=self._next_issue_id(),
                category="artifact",
                severity=IssueSeverity.WARNING,
                description=f"Stripe artifacts detected",
                value=metrics.stripe_intensity,
                threshold=self.thresholds.max_stripe_intensity,
                recommendation="Check for antenna pattern or processing artifacts"
            ))
    
    def _compute_quality_score(self, metrics: QualityMetrics) -> None:
        """Compute overall quality score and level."""
        # Weight different factors
        scores = []
        
        # Data quality (40% weight)
        data_score = min(100, metrics.valid_pixel_percent)
        scores.append(('data', data_score, 0.4))
        
        # Radiometric quality (30% weight)
        snr_score = min(100, max(0, (metrics.signal_to_noise_db - 5) * 10))
        dr_score = min(100, metrics.dynamic_range_db / 0.5)
        radio_score = (snr_score + dr_score) / 2
        scores.append(('radiometric', radio_score, 0.3))
        
        # Artifact score (20% weight)
        speckle_score = max(0, 100 - metrics.speckle_index * 20)
        stripe_score = max(0, 100 - metrics.stripe_intensity * 200)
        artifact_score = (speckle_score + stripe_score) / 2
        scores.append(('artifact', artifact_score, 0.2))
        
        # Issue penalty (10% weight)
        critical_count = sum(1 for i in metrics.issues if i.severity == IssueSeverity.CRITICAL)
        error_count = sum(1 for i in metrics.issues if i.severity == IssueSeverity.ERROR)
        warning_count = sum(1 for i in metrics.issues if i.severity == IssueSeverity.WARNING)
        
        issue_score = 100 - (critical_count * 40 + error_count * 20 + warning_count * 5)
        issue_score = max(0, issue_score)
        scores.append(('issues', issue_score, 0.1))
        
        # Calculate weighted score
        metrics.quality_score = sum(score * weight for _, score, weight in scores)
        
        # Determine quality level
        if critical_count > 0:
            metrics.quality_level = QualityLevel.FAILED
        elif metrics.quality_score >= 90:
            metrics.quality_level = QualityLevel.EXCELLENT
        elif metrics.quality_score >= 75:
            metrics.quality_level = QualityLevel.GOOD
        elif metrics.quality_score >= 60:
            metrics.quality_level = QualityLevel.ACCEPTABLE
        elif metrics.quality_score >= 40:
            metrics.quality_level = QualityLevel.MARGINAL
        else:
            metrics.quality_level = QualityLevel.POOR
    
    def quick_check(self, data: np.ndarray) -> tuple[bool, str]:
        """
        Perform quick quality check.
        
        Args:
            data: SAR image data
        
        Returns:
            Tuple of (passed, message)
        """
        # Basic checks only
        if data.size == 0:
            return False, "Empty data array"
        
        if np.all(data == 0):
            return False, "All zero values"
        
        valid_ratio = np.sum(np.isfinite(data) & (data > 0)) / data.size
        if valid_ratio < 0.5:
            return False, f"Low valid pixel ratio: {valid_ratio:.1%}"
        
        return True, "Quick check passed"

