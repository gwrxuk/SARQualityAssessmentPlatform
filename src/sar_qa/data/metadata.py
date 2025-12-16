"""
SAR Metadata Extraction Module.

Extracts and validates metadata from various SAR product formats.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import json
import re
import xml.etree.ElementTree as ET
from loguru import logger


@dataclass
class SARMetadata:
    """Container for SAR product metadata."""
    
    # Product identification
    product_id: str = ""
    product_type: str = ""
    processing_level: str = ""
    
    # Sensor information
    sensor: str = ""
    platform: str = ""
    instrument_mode: str = ""
    polarization: list = field(default_factory=list)
    
    # Acquisition parameters
    acquisition_date: datetime | None = None
    acquisition_start: datetime | None = None
    acquisition_end: datetime | None = None
    orbit_number: int = 0
    orbit_direction: str = ""  # ASCENDING, DESCENDING
    relative_orbit: int = 0
    
    # Geometry
    look_direction: str = ""  # LEFT, RIGHT
    incidence_angle_near: float = 0.0
    incidence_angle_far: float = 0.0
    incidence_angle_mid: float = 0.0
    
    # Resolution and coverage
    range_resolution: float = 0.0  # meters
    azimuth_resolution: float = 0.0  # meters
    range_pixel_spacing: float = 0.0  # meters
    azimuth_pixel_spacing: float = 0.0  # meters
    
    # Geographic extent
    footprint: list = field(default_factory=list)  # List of (lon, lat) coordinates
    center_lat: float = 0.0
    center_lon: float = 0.0
    
    # Processing information
    processor_name: str = ""
    processor_version: str = ""
    processing_date: datetime | None = None
    
    # Calibration
    calibration_constant: float = 0.0
    noise_level: float = 0.0
    
    # Data format
    data_format: str = ""
    data_type: str = ""
    byte_order: str = ""
    
    # Quality indicators
    quality_flag: str = ""
    doppler_centroid: float = 0.0
    
    # Raw metadata
    raw_metadata: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Convert metadata to dictionary."""
        return {
            "product_id": self.product_id,
            "product_type": self.product_type,
            "processing_level": self.processing_level,
            "sensor": self.sensor,
            "platform": self.platform,
            "instrument_mode": self.instrument_mode,
            "polarization": self.polarization,
            "acquisition_date": self.acquisition_date.isoformat() if self.acquisition_date else None,
            "orbit_number": self.orbit_number,
            "orbit_direction": self.orbit_direction,
            "incidence_angle_mid": self.incidence_angle_mid,
            "range_resolution": self.range_resolution,
            "azimuth_resolution": self.azimuth_resolution,
            "footprint": self.footprint,
            "center_lat": self.center_lat,
            "center_lon": self.center_lon,
            "processor_name": self.processor_name,
            "processor_version": self.processor_version,
            "calibration_constant": self.calibration_constant
        }
    
    def validate(self) -> list[str]:
        """
        Validate metadata completeness and consistency.
        
        Returns:
            List of validation issues found
        """
        issues = []
        
        # Required fields
        if not self.product_id:
            issues.append("Missing product_id")
        if not self.sensor:
            issues.append("Missing sensor information")
        if not self.acquisition_date:
            issues.append("Missing acquisition date")
        
        # Consistency checks
        if self.incidence_angle_near > self.incidence_angle_far:
            issues.append("Near incidence angle greater than far angle")
        
        if self.range_resolution <= 0:
            issues.append("Invalid range resolution")
        if self.azimuth_resolution <= 0:
            issues.append("Invalid azimuth resolution")
        
        # Footprint validation
        if self.footprint and len(self.footprint) < 4:
            issues.append("Incomplete footprint (less than 4 points)")
        
        return issues


class MetadataExtractor:
    """
    Extracts metadata from SAR products.
    
    Supports:
    - Sentinel-1 SAFE format
    - RADARSAT-2 format
    - TerraSAR-X format
    - Generic GeoTIFF metadata
    - BEAM-DIMAP format
    """
    
    # Known SAR sensors and their identifiers
    SENSOR_PATTERNS = {
        "Sentinel-1": ["S1A", "S1B", "S1C"],
        "RADARSAT-2": ["RS2", "RADARSAT-2"],
        "TerraSAR-X": ["TSX", "TDX", "PAZ"],
        "ALOS-2": ["ALOS2"],
        "Cosmo-SkyMed": ["CSK", "COSMO"],
        "ICEYE": ["ICEYE"],
        "Capella": ["CAPELLA"],
    }
    
    def __init__(self):
        """Initialize metadata extractor."""
        pass
    
    def extract(self, file_path: Path | str) -> SARMetadata:
        """
        Extract metadata from SAR product.
        
        Args:
            file_path: Path to SAR product
        
        Returns:
            Extracted metadata
        """
        file_path = Path(file_path)
        
        # Determine format and extract
        if file_path.suffix.upper() == ".SAFE" or file_path.is_dir():
            metadata = self._extract_safe(file_path)
        elif file_path.suffix.lower() in {'.tif', '.tiff'}:
            metadata = self._extract_geotiff(file_path)
        elif file_path.suffix.lower() == '.dim':
            metadata = self._extract_beam_dimap(file_path)
        elif file_path.suffix.lower() == '.xml':
            metadata = self._extract_xml(file_path)
        else:
            # Try to infer from filename
            metadata = self._extract_from_filename(file_path)
        
        # Identify sensor from product ID
        if not metadata.sensor:
            metadata.sensor = self._identify_sensor(metadata.product_id or file_path.name)
        
        logger.info(f"Extracted metadata for: {file_path.name}")
        return metadata
    
    def _extract_safe(self, safe_path: Path) -> SARMetadata:
        """Extract metadata from Sentinel-1 SAFE format."""
        metadata = SARMetadata()
        
        # Find manifest file
        safe_dir = safe_path
        if not safe_dir.is_dir():
            safe_dir = safe_path.parent
        
        # Look for .SAFE directory
        if not (safe_dir / "manifest.safe").exists():
            safe_dirs = list(safe_dir.glob("*.SAFE"))
            if safe_dirs:
                safe_dir = safe_dirs[0]
        
        manifest_path = safe_dir / "manifest.safe"
        
        if not manifest_path.exists():
            logger.warning(f"manifest.safe not found in {safe_dir}")
            return self._extract_from_filename(safe_path)
        
        # Parse manifest XML
        tree = ET.parse(manifest_path)
        root = tree.getroot()
        
        # Define namespaces
        ns = {
            's1': 'http://www.esa.int/safe/sentinel-1.0',
            'safe': 'http://www.esa.int/safe/sentinel-1.0',
            'gml': 'http://www.opengis.net/gml'
        }
        
        # Extract product information
        metadata.product_id = safe_dir.name.replace(".SAFE", "")
        
        # Parse acquisition info from filename
        # Format: S1A_IW_GRDH_1SDV_20230101T120000_20230101T120030_...
        parts = metadata.product_id.split("_")
        if len(parts) >= 6:
            metadata.platform = parts[0]
            metadata.instrument_mode = parts[1]
            metadata.product_type = parts[2]
            metadata.processing_level = parts[3][0]
            
            # Parse date
            date_str = parts[4]
            try:
                metadata.acquisition_date = datetime.strptime(date_str, "%Y%m%dT%H%M%S")
            except ValueError:
                pass
        
        # Set sensor
        metadata.sensor = "Sentinel-1"
        
        # Try to extract polarization from annotation files
        annotation_dir = safe_dir / "annotation"
        if annotation_dir.exists():
            pol_files = list(annotation_dir.glob("*.xml"))
            pols = set()
            for pf in pol_files:
                for pol in ["vv", "vh", "hh", "hv"]:
                    if pol in pf.name.lower():
                        pols.add(pol.upper())
            metadata.polarization = sorted(list(pols))
        
        metadata.raw_metadata = {"source": str(manifest_path)}
        
        return metadata
    
    def _extract_geotiff(self, tiff_path: Path) -> SARMetadata:
        """Extract metadata from GeoTIFF."""
        metadata = SARMetadata()
        
        try:
            import rasterio
            
            with rasterio.open(tiff_path) as src:
                # Get basic info
                metadata.data_format = src.driver
                metadata.data_type = str(src.dtypes[0])
                
                # Get CRS and bounds
                if src.crs:
                    metadata.raw_metadata["crs"] = str(src.crs)
                
                if src.bounds:
                    # Calculate center
                    metadata.center_lon = (src.bounds.left + src.bounds.right) / 2
                    metadata.center_lat = (src.bounds.bottom + src.bounds.top) / 2
                    
                    # Create footprint
                    metadata.footprint = [
                        (src.bounds.left, src.bounds.bottom),
                        (src.bounds.right, src.bounds.bottom),
                        (src.bounds.right, src.bounds.top),
                        (src.bounds.left, src.bounds.top),
                    ]
                
                # Get resolution
                if src.res:
                    metadata.range_pixel_spacing = abs(src.res[0])
                    metadata.azimuth_pixel_spacing = abs(src.res[1])
                
                # Check for SAR-specific tags
                tags = src.tags()
                if tags:
                    metadata.raw_metadata["tags"] = tags
                    
                    # Look for common SAR tags
                    if "ACQUISITION_DATE" in tags:
                        try:
                            metadata.acquisition_date = datetime.fromisoformat(
                                tags["ACQUISITION_DATE"]
                            )
                        except ValueError:
                            pass
        
        except ImportError:
            logger.warning("rasterio not available for GeoTIFF metadata extraction")
        
        # Extract info from filename
        filename_meta = self._extract_from_filename(tiff_path)
        
        # Merge with filename-derived metadata
        if not metadata.product_id:
            metadata.product_id = filename_meta.product_id or tiff_path.stem
        if not metadata.sensor:
            metadata.sensor = filename_meta.sensor
        if not metadata.acquisition_date:
            metadata.acquisition_date = filename_meta.acquisition_date
        
        return metadata
    
    def _extract_beam_dimap(self, dim_path: Path) -> SARMetadata:
        """Extract metadata from BEAM-DIMAP format."""
        metadata = SARMetadata()
        
        tree = ET.parse(dim_path)
        root = tree.getroot()
        
        # Extract product info
        prod_info = root.find(".//Product_Information")
        if prod_info is not None:
            prod_name = prod_info.find("PRODUCT_NAME")
            if prod_name is not None:
                metadata.product_id = prod_name.text
        
        # Extract production info
        prod = root.find(".//Production")
        if prod is not None:
            proc_name = prod.find("PROCESSOR_NAME")
            proc_ver = prod.find("PROCESSOR_VERSION")
            if proc_name is not None:
                metadata.processor_name = proc_name.text
            if proc_ver is not None:
                metadata.processor_version = proc_ver.text
        
        # Extract abstracted metadata
        abs_meta = root.find(".//Abstracted_Metadata")
        if abs_meta is not None:
            self._parse_abstracted_metadata(abs_meta, metadata)
        
        return metadata
    
    def _parse_abstracted_metadata(self, abs_meta: ET.Element, metadata: SARMetadata):
        """Parse SNAP/BEAM abstracted metadata."""
        mapping = {
            "PRODUCT": "product_id",
            "MISSION": "platform",
            "ACQUISITION_MODE": "instrument_mode",
            "PRODUCT_TYPE": "product_type",
            "PASS": "orbit_direction",
            "ABS_ORBIT": "orbit_number",
            "REL_ORBIT": "relative_orbit",
        }
        
        for elem in abs_meta:
            tag = elem.tag
            value = elem.text
            
            if tag in mapping and value:
                attr_name = mapping[tag]
                if attr_name == "orbit_number" or attr_name == "relative_orbit":
                    try:
                        setattr(metadata, attr_name, int(value))
                    except ValueError:
                        pass
                else:
                    setattr(metadata, attr_name, value)
            
            # Parse dates
            if tag == "first_line_time" and value:
                try:
                    metadata.acquisition_date = datetime.strptime(
                        value[:19], "%d-%b-%Y %H:%M:%S"
                    )
                except ValueError:
                    pass
            
            # Parse angles
            if "incidence_angle" in tag.lower() and value:
                try:
                    angle = float(value)
                    if "near" in tag.lower():
                        metadata.incidence_angle_near = angle
                    elif "far" in tag.lower():
                        metadata.incidence_angle_far = angle
                    else:
                        metadata.incidence_angle_mid = angle
                except ValueError:
                    pass
    
    def _extract_xml(self, xml_path: Path) -> SARMetadata:
        """Extract metadata from generic XML file."""
        metadata = SARMetadata()
        
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        # Store raw XML structure
        metadata.raw_metadata = self._xml_to_dict(root)
        metadata.product_id = xml_path.stem
        
        return metadata
    
    def _xml_to_dict(self, element: ET.Element) -> dict:
        """Convert XML element to dictionary."""
        result = {}
        
        for child in element:
            if len(child) == 0:
                result[child.tag] = child.text
            else:
                result[child.tag] = self._xml_to_dict(child)
        
        return result
    
    def _extract_from_filename(self, file_path: Path) -> SARMetadata:
        """Extract metadata from filename patterns."""
        metadata = SARMetadata()
        filename = file_path.stem
        
        metadata.product_id = filename
        
        # Try to parse Sentinel-1 format
        # S1A_IW_GRDH_1SDV_20230101T120000_...
        s1_pattern = r"(S1[ABC])_(\w+)_(\w+)_(\w+)_(\d{8}T\d{6})"
        match = re.match(s1_pattern, filename)
        if match:
            metadata.platform = match.group(1)
            metadata.instrument_mode = match.group(2)
            metadata.product_type = match.group(3)
            metadata.sensor = "Sentinel-1"
            try:
                metadata.acquisition_date = datetime.strptime(
                    match.group(5), "%Y%m%dT%H%M%S"
                )
            except ValueError:
                pass
            return metadata
        
        # Try to parse generic date patterns
        date_patterns = [
            r"(\d{4})(\d{2})(\d{2})",  # YYYYMMDD
            r"(\d{4})-(\d{2})-(\d{2})",  # YYYY-MM-DD
            r"(\d{4})_(\d{2})_(\d{2})",  # YYYY_MM_DD
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, filename)
            if match:
                try:
                    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
                    if 1990 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                        metadata.acquisition_date = datetime(year, month, day)
                        break
                except ValueError:
                    pass
        
        return metadata
    
    def _identify_sensor(self, product_id: str) -> str:
        """Identify sensor from product ID."""
        product_id_upper = product_id.upper()
        
        for sensor, patterns in self.SENSOR_PATTERNS.items():
            for pattern in patterns:
                if pattern in product_id_upper:
                    return sensor
        
        return ""
    
    def validate_metadata(self, metadata: SARMetadata) -> dict:
        """
        Validate metadata against expected standards.
        
        Args:
            metadata: Metadata to validate
        
        Returns:
            Validation report
        """
        issues = metadata.validate()
        
        report = {
            "valid": len(issues) == 0,
            "issues": issues,
            "completeness": self._calculate_completeness(metadata),
            "recommendations": []
        }
        
        # Add recommendations
        if not metadata.calibration_constant:
            report["recommendations"].append(
                "Calibration constant not found - radiometric calibration may not be accurate"
            )
        
        if not metadata.incidence_angle_mid:
            report["recommendations"].append(
                "Incidence angle information missing - terrain correction may be affected"
            )
        
        return report
    
    def _calculate_completeness(self, metadata: SARMetadata) -> float:
        """Calculate metadata completeness percentage."""
        important_fields = [
            "product_id", "sensor", "acquisition_date", "polarization",
            "orbit_direction", "incidence_angle_mid", "range_resolution",
            "azimuth_resolution", "footprint"
        ]
        
        filled = sum(1 for f in important_fields if getattr(metadata, f, None))
        return filled / len(important_fields) * 100

