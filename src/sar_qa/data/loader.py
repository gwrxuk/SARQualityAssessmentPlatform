"""
SAR Data Loading Module.

Handles loading and parsing of various SAR data formats including
GeoTIFF, NetCDF, SAFE, and other common SAR product formats.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Generator
import numpy as np
from loguru import logger

try:
    import rasterio
    from rasterio.crs import CRS
    from rasterio.transform import Affine
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False
    logger.warning("rasterio not available - some features will be limited")


@dataclass
class SARDataset:
    """Container for loaded SAR data."""
    
    data: np.ndarray  # Image data (can be complex for SLC)
    transform: Any  # Affine transform
    crs: Any  # Coordinate reference system
    bounds: tuple  # (minx, miny, maxx, maxy)
    nodata: float | None
    dtype: np.dtype
    
    # Dimensions
    height: int = 0
    width: int = 0
    bands: int = 1
    
    # Metadata
    metadata: dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.data is not None:
            if self.data.ndim == 2:
                self.height, self.width = self.data.shape
                self.bands = 1
            else:
                self.bands, self.height, self.width = self.data.shape
    
    @property
    def shape(self) -> tuple:
        """Get data shape."""
        return self.data.shape
    
    @property
    def resolution(self) -> tuple:
        """Get pixel resolution (x, y)."""
        if self.transform:
            return (abs(self.transform[0]), abs(self.transform[4]))
        return (0, 0)
    
    def get_band(self, band_idx: int = 0) -> np.ndarray:
        """Get a specific band."""
        if self.data.ndim == 2:
            return self.data
        return self.data[band_idx]
    
    def to_amplitude(self) -> np.ndarray:
        """Convert to amplitude if complex."""
        if np.iscomplexobj(self.data):
            return np.abs(self.data)
        return self.data
    
    def to_intensity(self) -> np.ndarray:
        """Convert to intensity (amplitude squared)."""
        amp = self.to_amplitude()
        return amp ** 2
    
    def to_db(self, epsilon: float = 1e-10) -> np.ndarray:
        """Convert to decibels."""
        intensity = self.to_intensity()
        return 10 * np.log10(intensity + epsilon)


class SARDataLoader:
    """
    Loads SAR data from various file formats.
    
    Supports:
    - GeoTIFF (standard and BigTIFF)
    - Sentinel-1 SAFE format
    - RADARSAT-2 format
    - Generic raster formats via GDAL
    """
    
    SUPPORTED_EXTENSIONS = {
        '.tif', '.tiff', '.geotiff',
        '.nc', '.nc4',
        '.safe',
        '.dim',
        '.img', '.hdr'
    }
    
    def __init__(self):
        """Initialize the data loader."""
        self.cache = {}
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check for required dependencies."""
        if not HAS_RASTERIO:
            logger.warning(
                "rasterio not installed. Install with: pip install rasterio"
            )
    
    def load(
        self,
        file_path: Path | str,
        band: int | None = None,
        window: tuple | None = None,
        use_cache: bool = True
    ) -> SARDataset:
        """
        Load SAR data from file.
        
        Args:
            file_path: Path to the SAR data file
            band: Specific band to load (None for all)
            window: Optional window for partial read ((row_off, col_off), (height, width))
            use_cache: Whether to use cached data
        
        Returns:
            SARDataset containing the loaded data
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Check cache
        cache_key = f"{file_path}:{band}:{window}"
        if use_cache and cache_key in self.cache:
            logger.debug(f"Using cached data for {file_path}")
            return self.cache[cache_key]
        
        # Determine file type and load accordingly
        ext = file_path.suffix.lower()
        
        if ext in {'.tif', '.tiff', '.geotiff', '.img'}:
            dataset = self._load_geotiff(file_path, band, window)
        elif ext in {'.nc', '.nc4'}:
            dataset = self._load_netcdf(file_path, band)
        elif ext == '.safe' or file_path.is_dir():
            dataset = self._load_safe(file_path, band)
        else:
            # Try generic GDAL load
            dataset = self._load_geotiff(file_path, band, window)
        
        # Cache the result
        if use_cache:
            self.cache[cache_key] = dataset
        
        logger.info(f"Loaded SAR data: {file_path} ({dataset.width}x{dataset.height})")
        return dataset
    
    def _load_geotiff(
        self,
        file_path: Path,
        band: int | None = None,
        window: tuple | None = None
    ) -> SARDataset:
        """Load GeoTIFF format."""
        if not HAS_RASTERIO:
            raise ImportError("rasterio required for GeoTIFF loading")
        
        with rasterio.open(file_path) as src:
            # Handle window
            if window:
                from rasterio.windows import Window
                (row_off, col_off), (height, width) = window
                rasterio_window = Window(col_off, row_off, width, height)
            else:
                rasterio_window = None
            
            # Read data
            if band is not None:
                data = src.read(band + 1, window=rasterio_window)  # rasterio is 1-indexed
            else:
                data = src.read(window=rasterio_window)
            
            # Handle complex data
            if 'complex' in src.dtypes[0].lower():
                # Reconstruct complex from interleaved real/imag
                if data.shape[0] == 2:
                    data = data[0] + 1j * data[1]
            
            # Get bounds
            if rasterio_window:
                bounds = rasterio.windows.bounds(rasterio_window, src.transform)
            else:
                bounds = src.bounds
            
            return SARDataset(
                data=data,
                transform=src.transform,
                crs=src.crs,
                bounds=(bounds.left, bounds.bottom, bounds.right, bounds.top),
                nodata=src.nodata,
                dtype=data.dtype,
                metadata={
                    "driver": src.driver,
                    "count": src.count,
                    "descriptions": src.descriptions,
                    "tags": src.tags()
                }
            )
    
    def _load_netcdf(self, file_path: Path, band: int | None = None) -> SARDataset:
        """Load NetCDF format (common for oceanographic SAR)."""
        try:
            import xarray as xr
        except ImportError:
            raise ImportError("xarray required for NetCDF loading")
        
        ds = xr.open_dataset(file_path)
        
        # Find the main data variable (usually the largest array)
        data_vars = list(ds.data_vars)
        main_var = max(data_vars, key=lambda v: ds[v].size)
        
        data = ds[main_var].values
        
        # Try to extract geospatial info
        lat = ds.get('latitude', ds.get('lat'))
        lon = ds.get('longitude', ds.get('lon'))
        
        bounds = (0, 0, 0, 0)
        if lat is not None and lon is not None:
            bounds = (
                float(lon.min()),
                float(lat.min()),
                float(lon.max()),
                float(lat.max())
            )
        
        return SARDataset(
            data=data,
            transform=None,
            crs=None,
            bounds=bounds,
            nodata=None,
            dtype=data.dtype,
            metadata=dict(ds.attrs)
        )
    
    def _load_safe(self, file_path: Path, band: int | None = None) -> SARDataset:
        """Load Sentinel-1 SAFE format."""
        # SAFE format is a directory structure
        safe_dir = file_path
        if not safe_dir.is_dir():
            safe_dir = file_path.parent
        
        # Find measurement files
        measurement_dir = safe_dir / "measurement"
        if not measurement_dir.exists():
            # Try to find .SAFE directory
            safe_dirs = list(safe_dir.glob("*.SAFE"))
            if safe_dirs:
                measurement_dir = safe_dirs[0] / "measurement"
        
        if not measurement_dir.exists():
            raise ValueError(f"Cannot find measurement directory in SAFE format: {safe_dir}")
        
        # Find TIFF files
        tiff_files = list(measurement_dir.glob("*.tiff")) + list(measurement_dir.glob("*.tif"))
        
        if not tiff_files:
            raise ValueError(f"No TIFF files found in {measurement_dir}")
        
        # Load the first (or specified) measurement
        tiff_path = tiff_files[band if band is not None else 0]
        return self._load_geotiff(tiff_path)
    
    def load_pair(
        self,
        file1: Path | str,
        file2: Path | str,
        band: int | None = None
    ) -> tuple[SARDataset, SARDataset]:
        """
        Load a pair of SAR images for comparison/change detection.
        
        Args:
            file1: Path to first image
            file2: Path to second image
            band: Specific band to load
        
        Returns:
            Tuple of SARDataset objects
        """
        dataset1 = self.load(file1, band=band)
        dataset2 = self.load(file2, band=band)
        
        logger.info(f"Loaded image pair: {Path(file1).name}, {Path(file2).name}")
        return dataset1, dataset2
    
    def scan_directory(
        self,
        directory: Path | str,
        recursive: bool = True
    ) -> Generator[Path, None, None]:
        """
        Scan directory for SAR data files.
        
        Args:
            directory: Directory to scan
            recursive: Whether to scan subdirectories
        
        Yields:
            Paths to SAR data files
        """
        directory = Path(directory)
        
        pattern = "**/*" if recursive else "*"
        
        for file_path in directory.glob(pattern):
            if file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS:
                yield file_path
            # Check for SAFE directories
            elif file_path.suffix.upper() == ".SAFE" and file_path.is_dir():
                yield file_path
    
    def clear_cache(self) -> None:
        """Clear the data cache."""
        self.cache.clear()
        logger.debug("Cleared data cache")
    
    def get_info(self, file_path: Path | str) -> dict:
        """
        Get file information without loading full data.
        
        Args:
            file_path: Path to the file
        
        Returns:
            Dictionary with file information
        """
        file_path = Path(file_path)
        
        if not HAS_RASTERIO:
            return {"file": str(file_path), "size_mb": file_path.stat().st_size / 1e6}
        
        with rasterio.open(file_path) as src:
            return {
                "file": str(file_path),
                "driver": src.driver,
                "width": src.width,
                "height": src.height,
                "bands": src.count,
                "dtype": str(src.dtypes[0]),
                "crs": str(src.crs) if src.crs else None,
                "bounds": src.bounds._asdict() if src.bounds else None,
                "resolution": src.res,
                "nodata": src.nodata,
                "size_mb": file_path.stat().st_size / 1e6
            }

