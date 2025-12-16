# SAR Quality Assessment Platform

A comprehensive Python toolkit for **Synthetic Aperture Radar (SAR)** imagery analysis, quality control, change detection, and geospatial validation workflows.

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python Version">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License">
  <img src="https://img.shields.io/badge/SAR-Analysis-orange.svg" alt="SAR Analysis">
</p>

## 🎯 Overview

This platform provides end-to-end tools for SAR imagery quality assessment, designed for remote sensing analysts, GIS professionals, and geospatial intelligence applications.

### Key Capabilities

- **📊 Quality Analysis** - Comprehensive radiometric, geometric, and data quality assessment
- **🔍 Artifact Detection** - Identify sidelobes, ambiguities, RFI, stripes, and banding
- **🗺️ Change Detection** - Multi-temporal analysis with various detection algorithms
- **📋 QA Reporting** - Generate detailed HTML, Markdown, and JSON reports
- **🎨 Visualization** - Publication-quality plots and interactive maps
- **⚙️ Preprocessing** - Speckle filtering, calibration, and terrain correction

## 📦 Installation

### Prerequisites

- Python 3.10 or higher
- GDAL libraries (for rasterio)

### Install from source

```bash
# Clone the repository
git clone https://github.com/your-org/sar-qa-platform.git
cd sar-qa-platform

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Install package in development mode
pip install -e .
```

### Quick Install (pip)

```bash
pip install sar-qa-platform
```

## 🚀 Quick Start

### Command Line Interface

```bash
# Initialize a new project
sar-qa init

# Analyze a SAR image
sar-qa analyze path/to/sar_image.tif

# Get file information
sar-qa info path/to/sar_image.tif

# Detect changes between two images
sar-qa detect-change before.tif after.tif

# Scan directory for SAR files
sar-qa scan ./data --recursive
```

### Python API

```python
from sar_qa import Config, SARProject
from sar_qa.data import SARDataLoader, SARPreprocessor, MetadataExtractor
from sar_qa.analysis import QualityAnalyzer, ArtifactDetector, ChangeDetector
from sar_qa.reporting import ReportGenerator

# Load SAR data
loader = SARDataLoader()
dataset = loader.load("sentinel1_image.tif")

# Extract metadata
extractor = MetadataExtractor()
metadata = extractor.extract("sentinel1_image.tif")

# Perform quality analysis
analyzer = QualityAnalyzer()
quality_metrics = analyzer.analyze(dataset.data)

print(f"Quality Score: {quality_metrics.quality_score:.1f}/100")
print(f"Status: {quality_metrics.quality_level.value}")

# Detect artifacts
detector = ArtifactDetector()
artifact_report = detector.detect_all(dataset.data)

print(f"Found {len(artifact_report.artifacts)} artifacts")

# Generate report
report_gen = ReportGenerator("./reports")
report = report_gen.create_report(
    product_id="S1A_IW_GRDH_20230101",
    quality_metrics=quality_metrics.to_dict(),
    artifact_report=artifact_report.to_dict()
)
report_gen.generate_html(report)
```

### Change Detection

```python
from sar_qa.analysis import ChangeDetector, ChangeMethod

# Load image pair
img1, img2 = loader.load_pair("before.tif", "after.tif")

# Detect changes
detector = ChangeDetector(threshold=0.3)
result = detector.detect(
    img1.data, 
    img2.data, 
    method=ChangeMethod.LOG_RATIO
)

print(f"Changed area: {result.total_changed_percent:.2f}%")
print(f"Detected {len(result.regions)} change regions")
```

### Preprocessing

```python
from sar_qa.data import SARPreprocessor, SpeckleFilter

preprocessor = SARPreprocessor()

# Apply Lee speckle filter
filtered = preprocessor.filter_speckle(
    data=dataset.data,
    method=SpeckleFilter.LEE,
    window_size=7
)

# Apply multilooking
multilooked = preprocessor.multilook(
    data=dataset.data,
    range_looks=2,
    azimuth_looks=2
)

# Convert to dB
data_db = preprocessor.to_db(filtered)
```

## 📁 Project Structure

```
sar_qa/
├── core/
│   ├── config.py        # Configuration management
│   ├── project.py       # Project and product management
│   └── logger.py        # Logging utilities
├── data/
│   ├── loader.py        # SAR data loading (GeoTIFF, SAFE, NetCDF)
│   ├── preprocessor.py  # Filtering, calibration, corrections
│   └── metadata.py      # Metadata extraction
├── analysis/
│   ├── quality.py       # Quality assessment
│   ├── artifacts.py     # Artifact detection
│   ├── geometry.py      # Geometric validation
│   ├── radiometry.py    # Radiometric analysis
│   └── change_detection.py  # Change detection algorithms
├── reporting/
│   ├── report_generator.py  # Report creation
│   └── templates.py     # HTML/Markdown templates
├── visualization/
│   ├── plots.py         # Matplotlib visualizations
│   └── maps.py          # Interactive Folium maps
├── utils/
│   ├── sample_data.py   # Test data generation
│   └── helpers.py       # Utility functions
└── cli.py               # Command-line interface
```

## 🔬 Quality Metrics

The platform evaluates SAR imagery across multiple dimensions:

### Radiometric Quality
- Signal-to-Noise Ratio (SNR)
- Noise Equivalent Sigma Zero (NESZ)
- Dynamic Range
- Radiometric Resolution

### Data Quality
- Valid pixel percentage
- Missing/saturated data detection
- NoData handling

### Artifact Detection
- **Sidelobes** - Point target response artifacts
- **Range/Azimuth Ambiguities** - Ghost images from PRF effects
- **RFI** - Radio Frequency Interference
- **Stripes** - Antenna pattern artifacts
- **Banding** - Periodic intensity variations
- **Scalloping** - ScanSAR-specific artifacts

### Geometric Accuracy
- Geolocation RMSE
- Pixel spacing validation
- CRS verification
- Transform consistency

## 📊 Supported Formats

### Input Formats
- GeoTIFF (`.tif`, `.tiff`)
- Sentinel-1 SAFE format (`.SAFE`)
- BEAM-DIMAP (`.dim`)
- NetCDF (`.nc`, `.nc4`)
- ENVI format (`.img`, `.hdr`)

### Supported Sensors
- Sentinel-1 (S1A, S1B)
- RADARSAT-2
- TerraSAR-X / TanDEM-X
- ALOS-2 PALSAR-2
- Cosmo-SkyMed
- ICEYE
- Capella

## 📝 Configuration

Create a `config.yaml` file to customize settings:

```yaml
project_name: "My SAR Analysis Project"
workspace_dir: "./workspace"
input_dir: "./input"
output_dir: "./output"
archive_dir: "./archive"

analyst_name: "Your Name"
organization: "Your Organization"

quality:
  min_signal_to_noise: 10.0  # dB
  max_noise_equivalent_sigma: -20.0  # dB
  min_dynamic_range: 30.0  # dB
  max_geolocation_error: 10.0  # meters
  max_missing_data_percent: 5.0

processing:
  speckle_filter: "lee"
  speckle_window_size: 7
  calibration_type: "sigma0"
  terrain_correction: true

output:
  report_format: "html"
  include_thumbnails: true
  export_formats: ["geotiff", "png"]
```

## 🧪 Testing

Generate sample data for testing:

```python
from sar_qa.utils import SampleDataGenerator

generator = SampleDataGenerator("./test_data")

# Generate complete test dataset
outputs = generator.generate_test_dataset()

# Generate custom data
intensity = generator.generate_sar_intensity(
    width=1024,
    height=1024,
    num_looks=4
)

# Add artifacts for testing
with_artifacts = generator.add_artifacts(
    intensity,
    artifact_types=['stripe', 'banding', 'rfi']
)
```

Run tests:

```bash
pytest tests/ -v
```

## 📚 Documentation

- [API Reference](docs/api.md)
- [User Guide](docs/user_guide.md)
- [SAR Fundamentals](docs/sar_basics.md)
- [Quality Standards](docs/quality_standards.md)

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guide](CONTRIBUTING.md) for details.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- ESA for Sentinel-1 mission and documentation
- GDAL/rasterio community
- SAR processing research community

## 📧 Contact

For questions or support, please open an issue on GitHub or contact the maintainers.

---

**Built for SAR imagery analysts who demand quality and precision.**

