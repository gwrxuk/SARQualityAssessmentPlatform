"""
SAR Data Preprocessing Module.

Implements common preprocessing operations for SAR imagery including
calibration, filtering, and geometric corrections.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any
import numpy as np
from loguru import logger
from scipy import ndimage
from scipy.signal import convolve2d


class CalibrationType(Enum):
    """SAR calibration types."""
    SIGMA0 = "sigma0"  # Radar backscatter coefficient
    BETA0 = "beta0"    # Radar brightness
    GAMMA0 = "gamma0"  # Terrain-flattened gamma


class SpeckleFilter(Enum):
    """Speckle filtering methods."""
    LEE = "lee"
    FROST = "frost"
    GAMMA_MAP = "gamma_map"
    REFINED_LEE = "refined_lee"
    MEDIAN = "median"
    BOXCAR = "boxcar"


@dataclass
class CalibrationParams:
    """Parameters for radiometric calibration."""
    calibration_constant: float = 1.0
    noise_level: float = 0.0
    incidence_angle: np.ndarray | None = None
    elevation_angle: np.ndarray | None = None


class SARPreprocessor:
    """
    Preprocessing operations for SAR data.
    
    Includes:
    - Radiometric calibration
    - Speckle filtering
    - Multilooking
    - Geometric corrections
    """
    
    def __init__(self):
        """Initialize preprocessor."""
        self.processing_history = []
    
    def calibrate(
        self,
        data: np.ndarray,
        calibration_type: CalibrationType | str,
        params: CalibrationParams | None = None
    ) -> np.ndarray:
        """
        Apply radiometric calibration to SAR data.
        
        Args:
            data: Input SAR data (DN values)
            calibration_type: Type of calibration to apply
            params: Calibration parameters
        
        Returns:
            Calibrated data
        """
        if isinstance(calibration_type, str):
            calibration_type = CalibrationType(calibration_type.lower())
        
        if params is None:
            params = CalibrationParams()
        
        # Convert to intensity if complex
        if np.iscomplexobj(data):
            intensity = np.abs(data) ** 2
        else:
            intensity = data.astype(np.float64) ** 2
        
        # Apply calibration
        if calibration_type == CalibrationType.SIGMA0:
            calibrated = self._calibrate_sigma0(intensity, params)
        elif calibration_type == CalibrationType.BETA0:
            calibrated = self._calibrate_beta0(intensity, params)
        elif calibration_type == CalibrationType.GAMMA0:
            calibrated = self._calibrate_gamma0(intensity, params)
        else:
            calibrated = intensity / params.calibration_constant
        
        # Remove thermal noise
        if params.noise_level > 0:
            calibrated = np.maximum(calibrated - params.noise_level, 0)
        
        self.processing_history.append(f"calibrate:{calibration_type.value}")
        logger.debug(f"Applied {calibration_type.value} calibration")
        
        return calibrated
    
    def _calibrate_sigma0(
        self,
        intensity: np.ndarray,
        params: CalibrationParams
    ) -> np.ndarray:
        """Calculate sigma0 (backscatter coefficient)."""
        sigma0 = intensity / params.calibration_constant
        
        # Apply incidence angle correction if available
        if params.incidence_angle is not None:
            sin_theta = np.sin(np.radians(params.incidence_angle))
            sigma0 = sigma0 * sin_theta
        
        return sigma0
    
    def _calibrate_beta0(
        self,
        intensity: np.ndarray,
        params: CalibrationParams
    ) -> np.ndarray:
        """Calculate beta0 (radar brightness)."""
        return intensity / params.calibration_constant
    
    def _calibrate_gamma0(
        self,
        intensity: np.ndarray,
        params: CalibrationParams
    ) -> np.ndarray:
        """Calculate gamma0 (terrain-flattened)."""
        gamma0 = intensity / params.calibration_constant
        
        if params.incidence_angle is not None:
            tan_theta = np.tan(np.radians(params.incidence_angle))
            gamma0 = gamma0 * tan_theta
        
        return gamma0
    
    def filter_speckle(
        self,
        data: np.ndarray,
        method: SpeckleFilter | str = SpeckleFilter.LEE,
        window_size: int = 7,
        **kwargs
    ) -> np.ndarray:
        """
        Apply speckle filtering to SAR data.
        
        Args:
            data: Input SAR data
            method: Filtering method to use
            window_size: Filter window size (must be odd)
            **kwargs: Additional filter-specific parameters
        
        Returns:
            Filtered data
        """
        if isinstance(method, str):
            method = SpeckleFilter(method.lower())
        
        if window_size % 2 == 0:
            window_size += 1
            logger.warning(f"Window size must be odd, adjusted to {window_size}")
        
        # Apply filter
        if method == SpeckleFilter.LEE:
            filtered = self._lee_filter(data, window_size, **kwargs)
        elif method == SpeckleFilter.FROST:
            filtered = self._frost_filter(data, window_size, **kwargs)
        elif method == SpeckleFilter.GAMMA_MAP:
            filtered = self._gamma_map_filter(data, window_size, **kwargs)
        elif method == SpeckleFilter.REFINED_LEE:
            filtered = self._refined_lee_filter(data, window_size, **kwargs)
        elif method == SpeckleFilter.MEDIAN:
            filtered = ndimage.median_filter(data, size=window_size)
        elif method == SpeckleFilter.BOXCAR:
            kernel = np.ones((window_size, window_size)) / (window_size ** 2)
            filtered = convolve2d(data, kernel, mode='same', boundary='symm')
        else:
            filtered = data
        
        self.processing_history.append(f"speckle_filter:{method.value}")
        logger.debug(f"Applied {method.value} speckle filter (window={window_size})")
        
        return filtered
    
    def _lee_filter(
        self,
        data: np.ndarray,
        window_size: int,
        damping_factor: float = 1.0
    ) -> np.ndarray:
        """
        Lee speckle filter.
        
        Based on Jong-Sen Lee's adaptive filter that reduces speckle
        while preserving edges.
        """
        # Pad data
        pad = window_size // 2
        padded = np.pad(data, pad, mode='reflect')
        
        # Calculate local statistics
        kernel = np.ones((window_size, window_size)) / (window_size ** 2)
        local_mean = convolve2d(padded, kernel, mode='valid')
        local_sq_mean = convolve2d(padded ** 2, kernel, mode='valid')
        local_var = local_sq_mean - local_mean ** 2
        local_var = np.maximum(local_var, 0)  # Ensure non-negative
        
        # Estimate noise variance (using coefficient of variation)
        overall_var = np.var(data)
        overall_mean = np.mean(data)
        noise_var = overall_var / (overall_mean ** 2 + 1e-10) * local_mean ** 2
        
        # Calculate weighting factor
        weight = np.clip(local_var / (local_var + noise_var + 1e-10), 0, 1)
        weight = weight ** damping_factor
        
        # Apply filter
        filtered = local_mean + weight * (data - local_mean)
        
        return filtered
    
    def _frost_filter(
        self,
        data: np.ndarray,
        window_size: int,
        damping_factor: float = 2.0
    ) -> np.ndarray:
        """
        Frost speckle filter.
        
        Exponentially damped circularly symmetric filter.
        """
        pad = window_size // 2
        filtered = np.zeros_like(data, dtype=np.float64)
        
        # Create distance kernel
        y, x = np.ogrid[-pad:pad+1, -pad:pad+1]
        dist = np.sqrt(x**2 + y**2)
        
        # Pad data
        padded = np.pad(data, pad, mode='reflect')
        
        for i in range(pad, padded.shape[0] - pad):
            for j in range(pad, padded.shape[1] - pad):
                window = padded[i-pad:i+pad+1, j-pad:j+pad+1]
                
                local_mean = np.mean(window)
                local_var = np.var(window)
                
                if local_mean > 0:
                    ci = np.sqrt(local_var) / local_mean
                    k = damping_factor * ci ** 2
                    weights = np.exp(-k * dist)
                    weights /= np.sum(weights)
                    filtered[i-pad, j-pad] = np.sum(window * weights)
                else:
                    filtered[i-pad, j-pad] = local_mean
        
        return filtered
    
    def _gamma_map_filter(
        self,
        data: np.ndarray,
        window_size: int,
        num_looks: int = 1
    ) -> np.ndarray:
        """
        Gamma MAP (Maximum A Posteriori) filter.
        
        Assumes multiplicative speckle with Gamma distribution.
        """
        pad = window_size // 2
        padded = np.pad(data, pad, mode='reflect')
        
        # Calculate local statistics
        kernel = np.ones((window_size, window_size)) / (window_size ** 2)
        local_mean = convolve2d(padded, kernel, mode='valid')
        local_sq_mean = convolve2d(padded ** 2, kernel, mode='valid')
        local_var = local_sq_mean - local_mean ** 2
        local_var = np.maximum(local_var, 0)
        
        # Coefficient of variation for speckle
        cu = 1.0 / np.sqrt(num_looks)  # Theoretical CV for fully developed speckle
        cu_sq = cu ** 2
        
        # Local coefficient of variation
        ci_sq = local_var / (local_mean ** 2 + 1e-10)
        
        # Calculate alpha
        alpha = (1 + cu_sq) / (ci_sq - cu_sq + 1e-10)
        alpha = np.clip(alpha, 0, None)
        
        # Apply MAP estimator
        filtered = np.where(
            ci_sq <= cu_sq,
            local_mean,
            local_mean + (data - local_mean) * (alpha - num_looks - 1) / (alpha + 1e-10)
        )
        
        return filtered
    
    def _refined_lee_filter(
        self,
        data: np.ndarray,
        window_size: int,
        num_looks: int = 1
    ) -> np.ndarray:
        """
        Refined Lee filter with edge-preserving capability.
        
        Uses directional windows to preserve edges.
        """
        # Start with standard Lee filter
        filtered = self._lee_filter(data, window_size)
        
        # Define directional kernels
        directions = self._get_directional_kernels(window_size)
        
        pad = window_size // 2
        padded = np.pad(data, pad, mode='reflect')
        result = np.zeros_like(data, dtype=np.float64)
        
        for i in range(pad, padded.shape[0] - pad):
            for j in range(pad, padded.shape[1] - pad):
                window = padded[i-pad:i+pad+1, j-pad:j+pad+1]
                
                # Find direction with minimum variance
                min_var = np.inf
                best_mean = filtered[i-pad, j-pad]
                
                for direction in directions:
                    dir_values = window[direction > 0]
                    if len(dir_values) > 1:
                        var = np.var(dir_values)
                        if var < min_var:
                            min_var = var
                            best_mean = np.mean(dir_values)
                
                result[i-pad, j-pad] = best_mean
        
        return result
    
    def _get_directional_kernels(self, size: int) -> list:
        """Generate directional kernels for refined Lee filter."""
        kernels = []
        center = size // 2
        
        # 8 directions
        angles = [0, 45, 90, 135]
        
        for angle in angles:
            kernel = np.zeros((size, size))
            rad = np.radians(angle)
            
            for i in range(size):
                for j in range(size):
                    di = i - center
                    dj = j - center
                    
                    # Project onto direction
                    proj = abs(di * np.sin(rad) - dj * np.cos(rad))
                    if proj < 1.5:  # Width of directional stripe
                        kernel[i, j] = 1
            
            kernels.append(kernel)
            # Add perpendicular direction
            kernels.append(np.rot90(kernel))
        
        return kernels
    
    def multilook(
        self,
        data: np.ndarray,
        range_looks: int = 1,
        azimuth_looks: int = 1
    ) -> np.ndarray:
        """
        Apply multilooking to reduce speckle.
        
        Args:
            data: Input SAR data
            range_looks: Number of looks in range direction
            azimuth_looks: Number of looks in azimuth direction
        
        Returns:
            Multilooked data
        """
        if range_looks == 1 and azimuth_looks == 1:
            return data
        
        # Convert to intensity if complex
        if np.iscomplexobj(data):
            intensity = np.abs(data) ** 2
        else:
            intensity = data
        
        # Calculate output dimensions
        out_height = intensity.shape[0] // azimuth_looks
        out_width = intensity.shape[1] // range_looks
        
        # Crop to exact multiple
        intensity = intensity[:out_height * azimuth_looks, :out_width * range_looks]
        
        # Reshape and average
        reshaped = intensity.reshape(
            out_height, azimuth_looks,
            out_width, range_looks
        )
        multilooked = np.mean(reshaped, axis=(1, 3))
        
        self.processing_history.append(f"multilook:{azimuth_looks}x{range_looks}")
        logger.debug(f"Applied multilooking ({azimuth_looks}x{range_looks})")
        
        return multilooked
    
    def terrain_correction(
        self,
        data: np.ndarray,
        dem: np.ndarray,
        sensor_params: dict
    ) -> np.ndarray:
        """
        Apply terrain correction using DEM.
        
        Args:
            data: Input SAR data
            dem: Digital Elevation Model
            sensor_params: Sensor geometry parameters
        
        Returns:
            Terrain-corrected data
        """
        # This is a simplified implementation
        # Real terrain correction requires precise orbit and sensor geometry
        
        # Calculate local incidence angle from DEM
        gradient_y, gradient_x = np.gradient(dem)
        slope = np.arctan(np.sqrt(gradient_x**2 + gradient_y**2))
        aspect = np.arctan2(gradient_y, gradient_x)
        
        # Apply correction factor based on local incidence angle
        look_angle = sensor_params.get('look_angle', 35)  # degrees
        look_angle_rad = np.radians(look_angle)
        
        # Simplified correction
        correction = np.cos(slope) * np.cos(look_angle_rad - slope * np.cos(aspect))
        correction = np.clip(correction, 0.1, 10)  # Avoid extreme values
        
        corrected = data / correction
        
        self.processing_history.append("terrain_correction")
        logger.debug("Applied terrain correction")
        
        return corrected
    
    def normalize(
        self,
        data: np.ndarray,
        method: str = "minmax",
        output_range: tuple = (0, 1)
    ) -> np.ndarray:
        """
        Normalize data values.
        
        Args:
            data: Input data
            method: Normalization method ('minmax', 'zscore', 'percentile')
            output_range: Output value range for minmax/percentile
        
        Returns:
            Normalized data
        """
        if method == "minmax":
            min_val, max_val = np.nanmin(data), np.nanmax(data)
            normalized = (data - min_val) / (max_val - min_val + 1e-10)
            normalized = normalized * (output_range[1] - output_range[0]) + output_range[0]
        
        elif method == "zscore":
            mean_val = np.nanmean(data)
            std_val = np.nanstd(data)
            normalized = (data - mean_val) / (std_val + 1e-10)
        
        elif method == "percentile":
            p_low, p_high = np.nanpercentile(data, [2, 98])
            normalized = np.clip(data, p_low, p_high)
            normalized = (normalized - p_low) / (p_high - p_low + 1e-10)
            normalized = normalized * (output_range[1] - output_range[0]) + output_range[0]
        
        else:
            normalized = data
        
        self.processing_history.append(f"normalize:{method}")
        return normalized
    
    def to_db(self, data: np.ndarray, epsilon: float = 1e-10) -> np.ndarray:
        """
        Convert linear values to decibels.
        
        Args:
            data: Input data (linear scale)
            epsilon: Small value to avoid log(0)
        
        Returns:
            Data in dB scale
        """
        return 10 * np.log10(data + epsilon)
    
    def from_db(self, data: np.ndarray) -> np.ndarray:
        """
        Convert decibels to linear values.
        
        Args:
            data: Input data (dB scale)
        
        Returns:
            Data in linear scale
        """
        return 10 ** (data / 10)
    
    def get_processing_history(self) -> list:
        """Get list of processing steps applied."""
        return self.processing_history.copy()
    
    def clear_history(self) -> None:
        """Clear processing history."""
        self.processing_history.clear()

