"""
SAR Artifact Detection Module.

Identifies and characterizes common SAR artifacts including:
- Sidelobes
- Ambiguities (range and azimuth)
- Thermal noise
- Processing artifacts
- Interference patterns
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
import numpy as np
from scipy import ndimage
from scipy.signal import find_peaks, correlate2d
from loguru import logger


class ArtifactType(Enum):
    """Types of SAR artifacts."""
    SIDELOBE = "sidelobe"
    RANGE_AMBIGUITY = "range_ambiguity"
    AZIMUTH_AMBIGUITY = "azimuth_ambiguity"
    THERMAL_NOISE = "thermal_noise"
    PROCESSING_ARTIFACT = "processing_artifact"
    RADIO_FREQUENCY_INTERFERENCE = "rfi"
    STRIPE = "stripe"
    BANDING = "banding"
    SCALLOPING = "scalloping"
    NADIR_ECHO = "nadir_echo"
    POINT_TARGET_ARTIFACT = "point_target"


@dataclass
class Artifact:
    """Represents a detected artifact."""
    
    artifact_type: ArtifactType
    location: tuple  # (row, col) center or (min_row, min_col, max_row, max_col)
    severity: float  # 0-1 scale
    confidence: float  # 0-1 confidence in detection
    description: str = ""
    metrics: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "type": self.artifact_type.value,
            "location": self.location,
            "severity": self.severity,
            "confidence": self.confidence,
            "description": self.description,
            "metrics": self.metrics
        }


@dataclass
class ArtifactReport:
    """Report of all detected artifacts."""
    
    artifacts: list[Artifact] = field(default_factory=list)
    total_affected_area: float = 0.0  # percentage
    artifact_counts: dict = field(default_factory=dict)
    severity_summary: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "artifacts": [a.to_dict() for a in self.artifacts],
            "total_affected_area": self.total_affected_area,
            "artifact_counts": self.artifact_counts,
            "severity_summary": self.severity_summary,
            "total_artifacts": len(self.artifacts)
        }


class ArtifactDetector:
    """
    Detects and characterizes SAR image artifacts.
    
    Uses various signal processing and statistical techniques
    to identify common SAR artifacts.
    """
    
    def __init__(
        self,
        sidelobe_threshold_db: float = -13.0,
        ambiguity_threshold_db: float = -20.0,
        rfi_threshold: float = 3.0,
        stripe_threshold: float = 0.1
    ):
        """
        Initialize artifact detector.
        
        Args:
            sidelobe_threshold_db: Threshold for sidelobe detection
            ambiguity_threshold_db: Threshold for ambiguity detection
            rfi_threshold: Standard deviation threshold for RFI
            stripe_threshold: Threshold for stripe detection
        """
        self.sidelobe_threshold_db = sidelobe_threshold_db
        self.ambiguity_threshold_db = ambiguity_threshold_db
        self.rfi_threshold = rfi_threshold
        self.stripe_threshold = stripe_threshold
    
    def detect_all(
        self,
        data: np.ndarray,
        metadata: dict | None = None
    ) -> ArtifactReport:
        """
        Perform comprehensive artifact detection.
        
        Args:
            data: SAR image data
            metadata: Optional metadata for context
        
        Returns:
            ArtifactReport with all detected artifacts
        """
        logger.info("Starting artifact detection...")
        
        report = ArtifactReport()
        
        # Run all detection methods
        artifacts = []
        
        # Point target sidelobes
        sidelobes = self.detect_sidelobes(data)
        artifacts.extend(sidelobes)
        
        # Range ambiguities
        range_amb = self.detect_range_ambiguities(data, metadata)
        artifacts.extend(range_amb)
        
        # Azimuth ambiguities
        azimuth_amb = self.detect_azimuth_ambiguities(data, metadata)
        artifacts.extend(azimuth_amb)
        
        # RFI
        rfi = self.detect_rfi(data)
        artifacts.extend(rfi)
        
        # Stripes
        stripes = self.detect_stripes(data)
        artifacts.extend(stripes)
        
        # Banding
        banding = self.detect_banding(data)
        artifacts.extend(banding)
        
        # Scalloping (ScanSAR specific)
        if metadata and metadata.get("mode") in ["ScanSAR", "IW", "EW"]:
            scalloping = self.detect_scalloping(data)
            artifacts.extend(scalloping)
        
        report.artifacts = artifacts
        
        # Compute summary statistics
        self._compute_summary(report, data.shape)
        
        logger.info(f"Artifact detection complete: {len(artifacts)} artifacts found")
        return report
    
    def detect_sidelobes(self, data: np.ndarray) -> list[Artifact]:
        """
        Detect point target sidelobes.
        
        Args:
            data: SAR image data
        
        Returns:
            List of sidelobe artifacts
        """
        artifacts = []
        
        # Convert to dB
        epsilon = 1e-10
        data_db = 10 * np.log10(np.abs(data) + epsilon)
        
        # Find strong point targets
        threshold = np.percentile(data_db, 99.5)
        strong_points = data_db > threshold
        
        # Label connected components
        labeled, num_features = ndimage.label(strong_points)
        
        for i in range(1, num_features + 1):
            # Get point target location
            points = np.where(labeled == i)
            if len(points[0]) == 0:
                continue
            
            center_row = int(np.mean(points[0]))
            center_col = int(np.mean(points[1]))
            
            # Extract region around point target
            half_size = 32
            row_start = max(0, center_row - half_size)
            row_end = min(data.shape[0], center_row + half_size)
            col_start = max(0, center_col - half_size)
            col_end = min(data.shape[1], center_col + half_size)
            
            region = data_db[row_start:row_end, col_start:col_end]
            
            if region.size == 0:
                continue
            
            # Analyze sidelobe structure
            peak_value = np.max(region)
            
            # Check range direction (columns)
            range_cut = region[region.shape[0]//2, :]
            # Check azimuth direction (rows)
            azimuth_cut = region[:, region.shape[1]//2]
            
            # Find sidelobe peaks
            range_peaks, _ = find_peaks(-range_cut, prominence=3)
            azimuth_peaks, _ = find_peaks(-azimuth_cut, prominence=3)
            
            if len(range_peaks) > 0 or len(azimuth_peaks) > 0:
                # Compute sidelobe level
                if len(range_cut) > 0:
                    sidelobe_level = np.min(range_cut) - peak_value
                else:
                    sidelobe_level = -20
                
                # Check if sidelobes are above threshold
                if sidelobe_level > self.sidelobe_threshold_db:
                    severity = (sidelobe_level - self.sidelobe_threshold_db) / 10
                    severity = min(1.0, max(0.0, severity))
                    
                    artifacts.append(Artifact(
                        artifact_type=ArtifactType.SIDELOBE,
                        location=(center_row, center_col),
                        severity=severity,
                        confidence=0.8,
                        description=f"Point target sidelobe at ({center_row}, {center_col})",
                        metrics={
                            "sidelobe_level_db": float(sidelobe_level),
                            "peak_value_db": float(peak_value)
                        }
                    ))
        
        return artifacts
    
    def detect_range_ambiguities(
        self,
        data: np.ndarray,
        metadata: dict | None = None
    ) -> list[Artifact]:
        """
        Detect range ambiguities (ghost images in range direction).
        
        Args:
            data: SAR image data
            metadata: Optional metadata with PRF and geometry info
        
        Returns:
            List of range ambiguity artifacts
        """
        artifacts = []
        
        # Range ambiguities appear as repeated patterns in range (column) direction
        # with spacing related to PRF
        
        # Compute autocorrelation in range
        data_mean = data - np.mean(data)
        
        # Sample a few rows for efficiency
        sample_rows = np.linspace(0, data.shape[0]-1, min(10, data.shape[0]), dtype=int)
        
        for row in sample_rows:
            row_data = data_mean[row, :]
            
            # Autocorrelation
            autocorr = np.correlate(row_data, row_data, mode='full')
            autocorr = autocorr[len(autocorr)//2:]  # Keep positive lags
            autocorr = autocorr / (autocorr[0] + 1e-10)  # Normalize
            
            # Find peaks in autocorrelation (excluding zero lag)
            peaks, properties = find_peaks(autocorr[10:], height=0.1, prominence=0.05)
            peaks += 10  # Adjust for offset
            
            for peak_idx, peak in enumerate(peaks[:3]):  # Check first 3 peaks
                if peak < len(autocorr) and autocorr[peak] > 0.15:
                    # Potential ambiguity
                    amb_strength_db = 10 * np.log10(autocorr[peak] + 1e-10)
                    
                    if amb_strength_db > self.ambiguity_threshold_db:
                        severity = (amb_strength_db - self.ambiguity_threshold_db) / 20
                        severity = min(1.0, max(0.0, severity))
                        
                        artifacts.append(Artifact(
                            artifact_type=ArtifactType.RANGE_AMBIGUITY,
                            location=(row, peak),
                            severity=severity,
                            confidence=0.6,
                            description=f"Possible range ambiguity at lag {peak}",
                            metrics={
                                "correlation_strength": float(autocorr[peak]),
                                "strength_db": float(amb_strength_db),
                                "lag_samples": int(peak)
                            }
                        ))
        
        return artifacts
    
    def detect_azimuth_ambiguities(
        self,
        data: np.ndarray,
        metadata: dict | None = None
    ) -> list[Artifact]:
        """
        Detect azimuth ambiguities (ghost images in azimuth direction).
        
        Args:
            data: SAR image data
            metadata: Optional metadata
        
        Returns:
            List of azimuth ambiguity artifacts
        """
        artifacts = []
        
        # Similar to range ambiguities but in azimuth (row) direction
        data_mean = data - np.mean(data)
        
        # Sample columns
        sample_cols = np.linspace(0, data.shape[1]-1, min(10, data.shape[1]), dtype=int)
        
        for col in sample_cols:
            col_data = data_mean[:, col]
            
            autocorr = np.correlate(col_data, col_data, mode='full')
            autocorr = autocorr[len(autocorr)//2:]
            autocorr = autocorr / (autocorr[0] + 1e-10)
            
            peaks, _ = find_peaks(autocorr[10:], height=0.1, prominence=0.05)
            peaks += 10
            
            for peak in peaks[:3]:
                if peak < len(autocorr) and autocorr[peak] > 0.15:
                    amb_strength_db = 10 * np.log10(autocorr[peak] + 1e-10)
                    
                    if amb_strength_db > self.ambiguity_threshold_db:
                        severity = (amb_strength_db - self.ambiguity_threshold_db) / 20
                        severity = min(1.0, max(0.0, severity))
                        
                        artifacts.append(Artifact(
                            artifact_type=ArtifactType.AZIMUTH_AMBIGUITY,
                            location=(peak, col),
                            severity=severity,
                            confidence=0.6,
                            description=f"Possible azimuth ambiguity at lag {peak}",
                            metrics={
                                "correlation_strength": float(autocorr[peak]),
                                "strength_db": float(amb_strength_db),
                                "lag_samples": int(peak)
                            }
                        ))
        
        return artifacts
    
    def detect_rfi(self, data: np.ndarray) -> list[Artifact]:
        """
        Detect Radio Frequency Interference.
        
        RFI typically appears as bright lines or speckles.
        
        Args:
            data: SAR image data
        
        Returns:
            List of RFI artifacts
        """
        artifacts = []
        
        # RFI often appears as outliers in the spectral domain
        # or as unusually bright spots/lines
        
        # Statistical outlier detection
        median = np.median(data)
        mad = np.median(np.abs(data - median))
        
        if mad > 0:
            z_scores = np.abs(data - median) / (1.4826 * mad)  # MAD to std conversion
            
            # Find extreme outliers that could be RFI
            rfi_mask = z_scores > self.rfi_threshold * 3
            
            if np.any(rfi_mask):
                # Label connected RFI regions
                labeled, num_features = ndimage.label(rfi_mask)
                
                for i in range(1, num_features + 1):
                    region = labeled == i
                    region_size = np.sum(region)
                    
                    # RFI typically affects small, linear regions
                    if region_size > 10 and region_size < data.size * 0.01:
                        coords = np.where(region)
                        center_row = int(np.mean(coords[0]))
                        center_col = int(np.mean(coords[1]))
                        
                        # Check if it's linear (RFI characteristic)
                        row_span = np.max(coords[0]) - np.min(coords[0])
                        col_span = np.max(coords[1]) - np.min(coords[1])
                        
                        aspect_ratio = max(row_span, col_span) / (min(row_span, col_span) + 1)
                        
                        if aspect_ratio > 5:  # Linear feature
                            max_z = np.max(z_scores[region])
                            severity = min(1.0, max_z / 20)
                            
                            artifacts.append(Artifact(
                                artifact_type=ArtifactType.RADIO_FREQUENCY_INTERFERENCE,
                                location=(
                                    int(np.min(coords[0])),
                                    int(np.min(coords[1])),
                                    int(np.max(coords[0])),
                                    int(np.max(coords[1]))
                                ),
                                severity=severity,
                                confidence=0.7,
                                description=f"Possible RFI detected",
                                metrics={
                                    "max_z_score": float(max_z),
                                    "affected_pixels": int(region_size),
                                    "aspect_ratio": float(aspect_ratio)
                                }
                            ))
        
        return artifacts
    
    def detect_stripes(self, data: np.ndarray) -> list[Artifact]:
        """
        Detect stripe artifacts.
        
        Args:
            data: SAR image data
        
        Returns:
            List of stripe artifacts
        """
        artifacts = []
        
        # Analyze row and column statistics
        row_means = np.mean(data, axis=1)
        col_means = np.mean(data, axis=0)
        
        overall_mean = np.mean(data)
        
        # Detect stripes in rows (horizontal stripes)
        row_deviations = np.abs(row_means - overall_mean) / (overall_mean + 1e-10)
        row_stripes = row_deviations > self.stripe_threshold
        
        if np.any(row_stripes):
            # Find contiguous stripe regions
            labeled, num_features = ndimage.label(row_stripes)
            
            for i in range(1, num_features + 1):
                stripe_rows = np.where(labeled == i)[0]
                if len(stripe_rows) > 2:
                    max_deviation = np.max(row_deviations[stripe_rows])
                    severity = min(1.0, max_deviation / 0.5)
                    
                    artifacts.append(Artifact(
                        artifact_type=ArtifactType.STRIPE,
                        location=(
                            int(np.min(stripe_rows)),
                            0,
                            int(np.max(stripe_rows)),
                            data.shape[1] - 1
                        ),
                        severity=severity,
                        confidence=0.8,
                        description=f"Horizontal stripe from row {np.min(stripe_rows)} to {np.max(stripe_rows)}",
                        metrics={
                            "direction": "horizontal",
                            "max_deviation": float(max_deviation),
                            "stripe_width": len(stripe_rows)
                        }
                    ))
        
        # Detect stripes in columns (vertical stripes)
        col_deviations = np.abs(col_means - overall_mean) / (overall_mean + 1e-10)
        col_stripes = col_deviations > self.stripe_threshold
        
        if np.any(col_stripes):
            labeled, num_features = ndimage.label(col_stripes)
            
            for i in range(1, num_features + 1):
                stripe_cols = np.where(labeled == i)[0]
                if len(stripe_cols) > 2:
                    max_deviation = np.max(col_deviations[stripe_cols])
                    severity = min(1.0, max_deviation / 0.5)
                    
                    artifacts.append(Artifact(
                        artifact_type=ArtifactType.STRIPE,
                        location=(
                            0,
                            int(np.min(stripe_cols)),
                            data.shape[0] - 1,
                            int(np.max(stripe_cols))
                        ),
                        severity=severity,
                        confidence=0.8,
                        description=f"Vertical stripe from col {np.min(stripe_cols)} to {np.max(stripe_cols)}",
                        metrics={
                            "direction": "vertical",
                            "max_deviation": float(max_deviation),
                            "stripe_width": len(stripe_cols)
                        }
                    ))
        
        return artifacts
    
    def detect_banding(self, data: np.ndarray) -> list[Artifact]:
        """
        Detect periodic banding artifacts.
        
        Args:
            data: SAR image data
        
        Returns:
            List of banding artifacts
        """
        artifacts = []
        
        # Use FFT to detect periodic patterns
        row_means = np.mean(data, axis=1)
        col_means = np.mean(data, axis=0)
        
        for direction, profile in [("horizontal", row_means), ("vertical", col_means)]:
            # Remove DC component and linear trend
            detrended = profile - np.linspace(profile[0], profile[-1], len(profile))
            
            # FFT analysis
            fft = np.fft.rfft(detrended)
            magnitude = np.abs(fft)
            
            if len(magnitude) < 2:
                continue
            
            # Exclude DC and very low frequencies
            magnitude[0] = 0
            if len(magnitude) > 1:
                magnitude[1] = 0
            
            # Find dominant frequency
            peak_freq = np.argmax(magnitude)
            peak_magnitude = magnitude[peak_freq]
            mean_magnitude = np.mean(magnitude[2:])
            
            if mean_magnitude > 0:
                peak_ratio = peak_magnitude / mean_magnitude
                
                if peak_ratio > 5:  # Strong periodic component
                    period = len(profile) / peak_freq if peak_freq > 0 else 0
                    severity = min(1.0, peak_ratio / 20)
                    
                    artifacts.append(Artifact(
                        artifact_type=ArtifactType.BANDING,
                        location=(0, 0, data.shape[0]-1, data.shape[1]-1),
                        severity=severity,
                        confidence=0.7,
                        description=f"{direction.title()} banding with period ~{period:.1f} pixels",
                        metrics={
                            "direction": direction,
                            "period_pixels": float(period),
                            "peak_ratio": float(peak_ratio),
                            "dominant_frequency": int(peak_freq)
                        }
                    ))
        
        return artifacts
    
    def detect_scalloping(self, data: np.ndarray) -> list[Artifact]:
        """
        Detect scalloping artifacts (common in ScanSAR modes).
        
        Scalloping appears as periodic brightness variations in azimuth.
        
        Args:
            data: SAR image data
        
        Returns:
            List of scalloping artifacts
        """
        artifacts = []
        
        # Scalloping affects azimuth (rows) in strips
        # Analyze azimuth profile
        azimuth_profile = np.mean(data, axis=1)
        
        # Compute local variation
        window = min(50, len(azimuth_profile) // 10)
        if window < 3:
            return artifacts
        
        from scipy.ndimage import uniform_filter1d
        
        local_mean = uniform_filter1d(azimuth_profile, window)
        local_variation = np.abs(azimuth_profile - local_mean) / (local_mean + 1e-10)
        
        # FFT for periodic detection
        fft = np.fft.rfft(azimuth_profile - local_mean)
        magnitude = np.abs(fft)
        
        # Look for characteristic scalloping frequencies
        if len(magnitude) > 10:
            # Exclude very low frequencies
            search_range = magnitude[5:len(magnitude)//2]
            if len(search_range) > 0:
                peaks, properties = find_peaks(search_range, prominence=np.std(search_range))
                
                if len(peaks) > 0:
                    # Check if peaks indicate scalloping
                    dominant_peak = peaks[np.argmax(search_range[peaks])]
                    peak_value = search_range[dominant_peak]
                    
                    if peak_value > 2 * np.mean(search_range):
                        period = len(azimuth_profile) / (dominant_peak + 5)
                        severity = min(1.0, np.mean(local_variation) * 10)
                        
                        artifacts.append(Artifact(
                            artifact_type=ArtifactType.SCALLOPING,
                            location=(0, 0, data.shape[0]-1, data.shape[1]-1),
                            severity=severity,
                            confidence=0.6,
                            description=f"Scalloping with period ~{period:.0f} pixels",
                            metrics={
                                "period_pixels": float(period),
                                "mean_variation": float(np.mean(local_variation)),
                                "max_variation": float(np.max(local_variation))
                            }
                        ))
        
        return artifacts
    
    def _compute_summary(self, report: ArtifactReport, image_shape: tuple) -> None:
        """Compute artifact summary statistics."""
        total_pixels = image_shape[0] * image_shape[1]
        affected_pixels = 0
        
        # Count by type
        type_counts = {}
        severity_sum = {}
        
        for artifact in report.artifacts:
            # Count by type
            atype = artifact.artifact_type.value
            type_counts[atype] = type_counts.get(atype, 0) + 1
            
            # Sum severity
            severity_sum[atype] = severity_sum.get(atype, 0) + artifact.severity
            
            # Estimate affected area
            if len(artifact.location) == 4:
                min_r, min_c, max_r, max_c = artifact.location
                area = (max_r - min_r + 1) * (max_c - min_c + 1)
            else:
                area = 1  # Point artifact
            affected_pixels += area
        
        report.artifact_counts = type_counts
        report.total_affected_area = (affected_pixels / total_pixels) * 100
        
        # Compute severity summary
        for atype in type_counts:
            if type_counts[atype] > 0:
                report.severity_summary[atype] = severity_sum[atype] / type_counts[atype]

