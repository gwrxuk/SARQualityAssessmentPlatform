"""
Sample Data Generator.

Creates synthetic SAR data for testing and demonstration purposes.
"""

from pathlib import Path
from datetime import datetime, timedelta
import numpy as np
from loguru import logger

try:
    import rasterio
    from rasterio.transform import from_bounds
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False


class SampleDataGenerator:
    """
    Generates synthetic SAR data with configurable properties.
    
    Can create:
    - Single-look complex (SLC) data
    - Ground range detected (GRD) data
    - Data with various artifacts
    - Multi-temporal series
    """
    
    def __init__(self, output_dir: Path | str | None = None):
        """
        Initialize sample data generator.
        
        Args:
            output_dir: Directory for saving generated data
        """
        self.output_dir = Path(output_dir) if output_dir else Path.cwd() / "sample_data"
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_sar_intensity(
        self,
        width: int = 1024,
        height: int = 1024,
        num_looks: int = 4,
        mean_intensity: float = 0.1,
        add_features: bool = True,
        seed: int | None = None
    ) -> np.ndarray:
        """
        Generate synthetic SAR intensity data.
        
        Args:
            width: Image width
            height: Image height
            num_looks: Equivalent number of looks (affects speckle)
            mean_intensity: Mean backscatter intensity
            add_features: Add synthetic features
            seed: Random seed for reproducibility
        
        Returns:
            Synthetic SAR intensity array
        """
        if seed is not None:
            np.random.seed(seed)
        
        # Generate speckle following Gamma distribution
        # For multilook intensity: Gamma(L, mean/L)
        shape_param = num_looks
        scale_param = mean_intensity / num_looks
        
        intensity = np.random.gamma(shape_param, scale_param, (height, width))
        
        if add_features:
            intensity = self._add_features(intensity)
        
        return intensity.astype(np.float32)
    
    def _add_features(self, intensity: np.ndarray) -> np.ndarray:
        """Add synthetic features to intensity image."""
        height, width = intensity.shape
        
        # Add some bright point targets
        num_points = 20
        for _ in range(num_points):
            row = np.random.randint(50, height - 50)
            col = np.random.randint(50, width - 50)
            
            # Point spread function (simplified)
            y, x = np.ogrid[-10:11, -10:11]
            psf = np.exp(-(x**2 + y**2) / 5)
            psf = psf / psf.max() * np.random.uniform(0.5, 2.0)
            
            r_start = max(0, row - 10)
            r_end = min(height, row + 11)
            c_start = max(0, col - 10)
            c_end = min(width, col + 11)
            
            intensity[r_start:r_end, c_start:c_end] += psf[:r_end-r_start, :c_end-c_start]
        
        # Add linear features (roads, edges)
        for _ in range(5):
            angle = np.random.uniform(0, np.pi)
            center_row = np.random.randint(height)
            center_col = np.random.randint(width)
            length = np.random.randint(100, 300)
            
            for i in range(-length//2, length//2):
                r = int(center_row + i * np.sin(angle))
                c = int(center_col + i * np.cos(angle))
                
                if 0 <= r < height and 0 <= c < width:
                    intensity[r, max(0, c-2):min(width, c+3)] *= 2.0
        
        # Add some darker regions (water, shadows)
        for _ in range(3):
            center_row = np.random.randint(100, height - 100)
            center_col = np.random.randint(100, width - 100)
            radius = np.random.randint(30, 80)
            
            y, x = np.ogrid[:height, :width]
            mask = (y - center_row)**2 + (x - center_col)**2 < radius**2
            intensity[mask] *= 0.1
        
        return intensity
    
    def add_artifacts(
        self,
        intensity: np.ndarray,
        artifact_types: list[str] | None = None
    ) -> np.ndarray:
        """
        Add synthetic artifacts to SAR data.
        
        Args:
            intensity: Input intensity array
            artifact_types: List of artifact types to add
                Options: 'stripe', 'banding', 'sidelobe', 'rfi', 'noise'
        
        Returns:
            Array with added artifacts
        """
        if artifact_types is None:
            artifact_types = ['stripe', 'banding']
        
        result = intensity.copy()
        height, width = result.shape
        
        if 'stripe' in artifact_types:
            # Add horizontal stripes
            num_stripes = np.random.randint(2, 5)
            for _ in range(num_stripes):
                stripe_row = np.random.randint(height)
                stripe_width = np.random.randint(2, 10)
                intensity_factor = np.random.uniform(1.2, 1.5)
                
                r_start = max(0, stripe_row - stripe_width//2)
                r_end = min(height, stripe_row + stripe_width//2)
                result[r_start:r_end, :] *= intensity_factor
        
        if 'banding' in artifact_types:
            # Add periodic banding
            period = np.random.randint(50, 150)
            amplitude = np.random.uniform(0.05, 0.15)
            
            rows = np.arange(height)
            modulation = 1 + amplitude * np.sin(2 * np.pi * rows / period)
            result = result * modulation[:, np.newaxis]
        
        if 'sidelobe' in artifact_types:
            # Add sidelobe patterns around bright targets
            bright_mask = result > np.percentile(result, 99)
            labeled_regions = bright_mask.astype(int)
            
            coords = np.where(bright_mask)
            if len(coords[0]) > 0:
                for i in range(min(5, len(coords[0]))):
                    row, col = coords[0][i], coords[1][i]
                    
                    # Add sidelobe pattern
                    for offset in range(-30, 31, 10):
                        if offset != 0:
                            r = row + offset
                            c = col
                            if 0 <= r < height:
                                sidelobe_level = 0.1 * result[row, col] / (abs(offset) + 1)
                                result[r, max(0, c-2):min(width, c+3)] += sidelobe_level
        
        if 'rfi' in artifact_types:
            # Add radio frequency interference
            num_rfi = np.random.randint(1, 4)
            for _ in range(num_rfi):
                if np.random.random() > 0.5:
                    # Horizontal RFI
                    row = np.random.randint(height)
                    result[row, :] *= np.random.uniform(2, 5)
                else:
                    # Vertical RFI
                    col = np.random.randint(width)
                    result[:, col] *= np.random.uniform(2, 5)
        
        if 'noise' in artifact_types:
            # Add extra noise to random regions
            num_noisy = np.random.randint(1, 3)
            for _ in range(num_noisy):
                r1 = np.random.randint(0, height - 100)
                c1 = np.random.randint(0, width - 100)
                r2 = r1 + np.random.randint(50, 100)
                c2 = c1 + np.random.randint(50, 100)
                
                noise = np.random.exponential(0.05, (r2-r1, c2-c1))
                result[r1:r2, c1:c2] += noise
        
        return result
    
    def generate_change_pair(
        self,
        width: int = 512,
        height: int = 512,
        change_percent: float = 5.0,
        seed: int | None = None
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate a pair of images with known changes.
        
        Args:
            width: Image width
            height: Image height
            change_percent: Percentage of area with changes
            seed: Random seed
        
        Returns:
            Tuple of (before, after, change_mask)
        """
        if seed is not None:
            np.random.seed(seed)
        
        # Generate base image
        before = self.generate_sar_intensity(width, height, seed=seed)
        after = before.copy()
        change_mask = np.zeros((height, width), dtype=bool)
        
        # Add changes
        num_changes = int((width * height * change_percent / 100) / (50 * 50))
        num_changes = max(1, num_changes)
        
        for _ in range(num_changes):
            # Random change region
            center_row = np.random.randint(50, height - 50)
            center_col = np.random.randint(50, width - 50)
            size = np.random.randint(20, 60)
            
            # Create elliptical region
            y, x = np.ogrid[:height, :width]
            a = size
            b = size * np.random.uniform(0.5, 1.5)
            region = ((y - center_row)**2 / a**2 + (x - center_col)**2 / b**2) < 1
            
            # Apply change
            change_type = np.random.choice(['increase', 'decrease', 'new_feature'])
            
            if change_type == 'increase':
                after[region] *= np.random.uniform(2, 4)
            elif change_type == 'decrease':
                after[region] *= np.random.uniform(0.2, 0.5)
            else:
                after[region] = np.random.gamma(4, 0.2, np.sum(region))
            
            change_mask |= region
        
        return before, after, change_mask
    
    def save_geotiff(
        self,
        data: np.ndarray,
        filename: str,
        bounds: tuple = (-122.5, 37.5, -122.0, 38.0),
        crs: str = "EPSG:4326"
    ) -> Path:
        """
        Save data as GeoTIFF.
        
        Args:
            data: Array to save
            filename: Output filename
            bounds: Geographic bounds (west, south, east, north)
            crs: Coordinate reference system
        
        Returns:
            Path to saved file
        """
        if not HAS_RASTERIO:
            raise ImportError("rasterio required to save GeoTIFF")
        
        output_path = self.output_dir / filename
        
        height, width = data.shape
        transform = from_bounds(*bounds, width, height)
        
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype=data.dtype,
            crs=crs,
            transform=transform
        ) as dst:
            dst.write(data, 1)
            dst.update_tags(
                SENSOR="Synthetic",
                ACQUISITION_DATE=datetime.now().isoformat(),
                GENERATOR="SAR-QA Sample Data Generator"
            )
        
        logger.info(f"Saved GeoTIFF: {output_path}")
        return output_path
    
    def generate_test_dataset(self) -> dict[str, Path]:
        """
        Generate a complete test dataset.
        
        Returns:
            Dictionary mapping data type to file path
        """
        logger.info("Generating test dataset...")
        
        outputs = {}
        
        # Basic SAR intensity
        intensity = self.generate_sar_intensity(1024, 1024, seed=42)
        outputs['basic'] = self.save_geotiff(intensity, "sar_basic.tif")
        
        # With artifacts
        with_artifacts = self.add_artifacts(intensity, ['stripe', 'banding', 'rfi'])
        outputs['artifacts'] = self.save_geotiff(with_artifacts, "sar_artifacts.tif")
        
        # Change detection pair
        before, after, _ = self.generate_change_pair(512, 512, seed=123)
        outputs['before'] = self.save_geotiff(before, "change_before.tif")
        outputs['after'] = self.save_geotiff(after, "change_after.tif")
        
        # High quality
        hq = self.generate_sar_intensity(512, 512, num_looks=16, seed=456)
        outputs['high_quality'] = self.save_geotiff(hq, "sar_high_quality.tif")
        
        # Low quality (more speckle)
        lq = self.generate_sar_intensity(512, 512, num_looks=1, seed=789)
        outputs['low_quality'] = self.save_geotiff(lq, "sar_low_quality.tif")
        
        logger.info(f"Generated {len(outputs)} test files in {self.output_dir}")
        return outputs

