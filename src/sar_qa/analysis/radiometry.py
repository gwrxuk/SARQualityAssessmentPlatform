"""
Radiometric Analysis Module.

Performs radiometric quality assessment and validation including:
- Calibration verification
- Noise analysis
- Dynamic range assessment
- Cross-polarization analysis
"""

from dataclasses import dataclass, field
from typing import Any
import numpy as np
from scipy import stats
from loguru import logger


@dataclass
class RadiometryMetrics:
    """Container for radiometry analysis results."""
    
    # Basic statistics (linear)
    mean_linear: float = 0.0
    std_linear: float = 0.0
    min_linear: float = 0.0
    max_linear: float = 0.0
    
    # Statistics in dB
    mean_db: float = 0.0
    std_db: float = 0.0
    min_db: float = 0.0
    max_db: float = 0.0
    
    # Calibration metrics
    calibration_factor: float = 0.0
    calibration_uncertainty_db: float = 0.0
    
    # Noise metrics
    noise_floor_db: float = 0.0
    noise_equivalent_sigma0_db: float = 0.0
    estimated_enl: float = 0.0
    thermal_noise_power: float = 0.0
    
    # Dynamic range
    dynamic_range_db: float = 0.0
    contrast_ratio: float = 0.0
    
    # Polarimetric (if applicable)
    polarization: str = ""
    cross_pol_ratio_db: float | None = None
    
    # Histogram analysis
    histogram_mode_db: float = 0.0
    histogram_skewness: float = 0.0
    histogram_kurtosis: float = 0.0
    histogram_entropy: float = 0.0
    
    # Issues and findings
    issues: list = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "linear": {
                "mean": self.mean_linear,
                "std": self.std_linear,
                "min": self.min_linear,
                "max": self.max_linear
            },
            "db": {
                "mean": self.mean_db,
                "std": self.std_db,
                "min": self.min_db,
                "max": self.max_db
            },
            "calibration": {
                "factor": self.calibration_factor,
                "uncertainty_db": self.calibration_uncertainty_db
            },
            "noise": {
                "floor_db": self.noise_floor_db,
                "nesz_db": self.noise_equivalent_sigma0_db,
                "enl": self.estimated_enl,
                "thermal_power": self.thermal_noise_power
            },
            "dynamic_range": {
                "range_db": self.dynamic_range_db,
                "contrast_ratio": self.contrast_ratio
            },
            "polarimetric": {
                "polarization": self.polarization,
                "cross_pol_ratio_db": self.cross_pol_ratio_db
            },
            "histogram": {
                "mode_db": self.histogram_mode_db,
                "skewness": self.histogram_skewness,
                "kurtosis": self.histogram_kurtosis,
                "entropy": self.histogram_entropy
            },
            "issues": self.issues
        }


class RadiometryAnalyzer:
    """
    Analyzes radiometric properties of SAR data.
    
    Performs:
    - Basic radiometric statistics
    - Calibration verification
    - Noise characterization
    - ENL estimation
    - Dynamic range analysis
    """
    
    def __init__(
        self,
        expected_nesz_db: float = -22.0,
        expected_dynamic_range_db: float = 35.0
    ):
        """
        Initialize radiometry analyzer.
        
        Args:
            expected_nesz_db: Expected Noise Equivalent Sigma0 (dB)
            expected_dynamic_range_db: Expected dynamic range (dB)
        """
        self.expected_nesz_db = expected_nesz_db
        self.expected_dynamic_range_db = expected_dynamic_range_db
    
    def analyze(
        self,
        data: np.ndarray,
        calibration_factor: float | None = None,
        polarization: str = "",
        nodata_value: float | None = None
    ) -> RadiometryMetrics:
        """
        Perform comprehensive radiometric analysis.
        
        Args:
            data: SAR intensity data
            calibration_factor: Known calibration factor (optional)
            polarization: Polarization channel (VV, VH, HH, HV)
            nodata_value: No-data value to exclude
        
        Returns:
            RadiometryMetrics with analysis results
        """
        logger.info("Starting radiometric analysis...")
        
        metrics = RadiometryMetrics()
        metrics.polarization = polarization
        
        # Create valid data mask
        mask = np.isfinite(data) & (data > 0)
        if nodata_value is not None:
            mask &= (data != nodata_value)
        
        valid_data = data[mask]
        
        if len(valid_data) == 0:
            logger.error("No valid data for radiometric analysis")
            metrics.issues.append({
                "severity": "critical",
                "message": "No valid data found"
            })
            return metrics
        
        # Convert to intensity if needed
        if np.iscomplexobj(valid_data):
            valid_data = np.abs(valid_data) ** 2
        
        # Basic statistics
        self._compute_basic_stats(valid_data, metrics)
        
        # Noise analysis
        self._analyze_noise(valid_data, metrics)
        
        # ENL estimation
        self._estimate_enl(valid_data, mask, data.shape, metrics)
        
        # Dynamic range
        self._analyze_dynamic_range(valid_data, metrics)
        
        # Histogram analysis
        self._analyze_histogram(valid_data, metrics)
        
        # Calibration verification
        if calibration_factor:
            metrics.calibration_factor = calibration_factor
            self._verify_calibration(valid_data, calibration_factor, metrics)
        
        # Check thresholds
        self._check_thresholds(metrics)
        
        logger.info("Radiometric analysis complete")
        return metrics
    
    def _compute_basic_stats(
        self,
        data: np.ndarray,
        metrics: RadiometryMetrics
    ) -> None:
        """Compute basic radiometric statistics."""
        # Linear statistics
        metrics.mean_linear = float(np.mean(data))
        metrics.std_linear = float(np.std(data))
        metrics.min_linear = float(np.min(data))
        metrics.max_linear = float(np.max(data))
        
        # Convert to dB
        epsilon = 1e-10
        data_db = 10 * np.log10(data + epsilon)
        
        metrics.mean_db = float(np.mean(data_db))
        metrics.std_db = float(np.std(data_db))
        metrics.min_db = float(np.min(data_db))
        metrics.max_db = float(np.max(data_db))
    
    def _analyze_noise(
        self,
        data: np.ndarray,
        metrics: RadiometryMetrics
    ) -> None:
        """Analyze noise characteristics."""
        epsilon = 1e-10
        
        # Estimate noise floor from lowest percentile
        # Low intensity areas are most affected by noise
        p1 = np.percentile(data, 1)
        p5 = np.percentile(data, 5)
        
        metrics.noise_floor_db = float(10 * np.log10(p1 + epsilon))
        metrics.noise_equivalent_sigma0_db = float(10 * np.log10(p5 + epsilon))
        
        # Estimate thermal noise power
        # Using the method of moments in dark areas
        dark_threshold = np.percentile(data, 10)
        dark_pixels = data[data < dark_threshold]
        
        if len(dark_pixels) > 100:
            # For Rayleigh-distributed amplitude (thermal noise)
            # variance = (4 - pi) / pi * mean^2
            mean_dark = np.mean(dark_pixels)
            var_dark = np.var(dark_pixels)
            
            # Theoretical ratio for thermal noise
            rayleigh_ratio = (4 - np.pi) / np.pi
            
            # Estimate thermal noise power
            metrics.thermal_noise_power = float(var_dark / (rayleigh_ratio + epsilon))
    
    def _estimate_enl(
        self,
        data: np.ndarray,
        mask: np.ndarray,
        shape: tuple,
        metrics: RadiometryMetrics
    ) -> None:
        """
        Estimate Equivalent Number of Looks (ENL).
        
        Uses local statistics in homogeneous regions.
        """
        from scipy.ndimage import uniform_filter
        
        # Reconstruct 2D data for local analysis
        data_2d = np.zeros(shape)
        data_2d[mask] = data[:np.sum(mask)]  # May need adjustment
        
        window_size = 15
        
        # Find homogeneous regions based on local coefficient of variation
        local_mean = uniform_filter(data_2d.astype(float), size=window_size)
        local_sq_mean = uniform_filter((data_2d.astype(float) ** 2), size=window_size)
        local_var = np.maximum(local_sq_mean - local_mean ** 2, 0)
        
        with np.errstate(divide='ignore', invalid='ignore'):
            local_cv = np.sqrt(local_var) / (local_mean + 1e-10)
        
        # Select homogeneous pixels (low CV)
        valid_cv = local_cv[mask & (local_cv < 0.5) & (local_cv > 0)]
        
        if len(valid_cv) > 0:
            # ENL = 1 / CV^2 for fully developed speckle
            median_cv = np.median(valid_cv)
            if median_cv > 0:
                metrics.estimated_enl = float(1 / (median_cv ** 2))
            else:
                metrics.estimated_enl = 1.0
        else:
            # Fallback: use overall statistics
            cv_overall = metrics.std_linear / (metrics.mean_linear + 1e-10)
            metrics.estimated_enl = float(1 / (cv_overall ** 2)) if cv_overall > 0 else 1.0
    
    def _analyze_dynamic_range(
        self,
        data: np.ndarray,
        metrics: RadiometryMetrics
    ) -> None:
        """Analyze dynamic range."""
        epsilon = 1e-10
        
        # Use percentiles to avoid outliers
        p2 = np.percentile(data, 2)
        p98 = np.percentile(data, 98)
        
        p2_db = 10 * np.log10(p2 + epsilon)
        p98_db = 10 * np.log10(p98 + epsilon)
        
        metrics.dynamic_range_db = float(p98_db - p2_db)
        
        # Contrast ratio (linear)
        if p2 > 0:
            metrics.contrast_ratio = float(p98 / p2)
        else:
            metrics.contrast_ratio = float('inf')
    
    def _analyze_histogram(
        self,
        data: np.ndarray,
        metrics: RadiometryMetrics
    ) -> None:
        """Analyze intensity histogram."""
        epsilon = 1e-10
        data_db = 10 * np.log10(data + epsilon)
        
        # Compute histogram
        hist, bin_edges = np.histogram(data_db, bins=256)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
        
        # Find mode
        mode_idx = np.argmax(hist)
        metrics.histogram_mode_db = float(bin_centers[mode_idx])
        
        # Skewness and kurtosis
        metrics.histogram_skewness = float(stats.skew(data_db))
        metrics.histogram_kurtosis = float(stats.kurtosis(data_db))
        
        # Entropy
        hist_norm = hist / np.sum(hist)
        hist_norm = hist_norm[hist_norm > 0]
        metrics.histogram_entropy = float(-np.sum(hist_norm * np.log2(hist_norm)))
    
    def _verify_calibration(
        self,
        data: np.ndarray,
        calibration_factor: float,
        metrics: RadiometryMetrics
    ) -> None:
        """Verify calibration using known targets or statistics."""
        # This is a simplified verification
        # Real calibration verification would use corner reflectors or known targets
        
        # Estimate calibration uncertainty from data statistics
        cv = metrics.std_linear / (metrics.mean_linear + 1e-10)
        
        # Uncertainty in dB
        metrics.calibration_uncertainty_db = float(10 * np.log10(1 + cv))
        
        if metrics.calibration_uncertainty_db > 1.0:
            metrics.issues.append({
                "severity": "warning",
                "message": f"High calibration uncertainty: {metrics.calibration_uncertainty_db:.2f} dB"
            })
    
    def _check_thresholds(self, metrics: RadiometryMetrics) -> None:
        """Check metrics against thresholds."""
        # NESZ check
        if metrics.noise_equivalent_sigma0_db > self.expected_nesz_db:
            metrics.issues.append({
                "severity": "warning",
                "message": f"NESZ ({metrics.noise_equivalent_sigma0_db:.1f} dB) exceeds expected ({self.expected_nesz_db} dB)"
            })
        
        # Dynamic range check
        if metrics.dynamic_range_db < self.expected_dynamic_range_db:
            metrics.issues.append({
                "severity": "info",
                "message": f"Dynamic range ({metrics.dynamic_range_db:.1f} dB) below expected ({self.expected_dynamic_range_db} dB)"
            })
        
        # ENL check
        if metrics.estimated_enl < 1:
            metrics.issues.append({
                "severity": "warning",
                "message": f"Low ENL estimate ({metrics.estimated_enl:.2f}) - may indicate processing issues"
            })
    
    def analyze_cross_polarization(
        self,
        co_pol_data: np.ndarray,
        cross_pol_data: np.ndarray
    ) -> dict:
        """
        Analyze cross-polarization ratio.
        
        Args:
            co_pol_data: Co-polarization data (VV or HH)
            cross_pol_data: Cross-polarization data (VH or HV)
        
        Returns:
            Cross-polarization analysis results
        """
        epsilon = 1e-10
        
        # Create masks
        mask = (
            np.isfinite(co_pol_data) & (co_pol_data > 0) &
            np.isfinite(cross_pol_data) & (cross_pol_data > 0)
        )
        
        co_valid = co_pol_data[mask]
        cross_valid = cross_pol_data[mask]
        
        if len(co_valid) == 0:
            return {"error": "No valid data"}
        
        # Cross-pol ratio
        ratio = cross_valid / (co_valid + epsilon)
        ratio_db = 10 * np.log10(ratio + epsilon)
        
        return {
            "mean_ratio_db": float(np.mean(ratio_db)),
            "std_ratio_db": float(np.std(ratio_db)),
            "median_ratio_db": float(np.median(ratio_db)),
            "min_ratio_db": float(np.min(ratio_db)),
            "max_ratio_db": float(np.max(ratio_db))
        }
    
    def profile_analysis(
        self,
        data: np.ndarray,
        direction: str = "range"
    ) -> dict:
        """
        Analyze radiometric profiles in range or azimuth direction.
        
        Args:
            data: SAR intensity data
            direction: 'range' (columns) or 'azimuth' (rows)
        
        Returns:
            Profile analysis results
        """
        if direction == "range":
            profile = np.mean(data, axis=0)
            axis_name = "range"
        else:
            profile = np.mean(data, axis=1)
            axis_name = "azimuth"
        
        epsilon = 1e-10
        profile_db = 10 * np.log10(profile + epsilon)
        
        # Analyze profile variation
        mean_val = np.mean(profile_db)
        std_val = np.std(profile_db)
        
        # Detect trends
        x = np.arange(len(profile_db))
        slope, intercept, r_value, _, _ = stats.linregress(x, profile_db)
        
        # Detect periodic patterns
        fft = np.fft.rfft(profile_db - mean_val)
        magnitude = np.abs(fft)
        
        dominant_freq = np.argmax(magnitude[1:]) + 1 if len(magnitude) > 1 else 0
        
        return {
            "direction": axis_name,
            "length": len(profile),
            "mean_db": float(mean_val),
            "std_db": float(std_val),
            "min_db": float(np.min(profile_db)),
            "max_db": float(np.max(profile_db)),
            "range_db": float(np.max(profile_db) - np.min(profile_db)),
            "trend": {
                "slope_db_per_sample": float(slope),
                "total_change_db": float(slope * len(profile_db)),
                "r_squared": float(r_value ** 2)
            },
            "periodicity": {
                "dominant_frequency": int(dominant_freq),
                "period_samples": float(len(profile) / dominant_freq) if dominant_freq > 0 else 0
            }
        }

