#!/usr/bin/env python3
"""
Basic SAR Quality Analysis Example

This script demonstrates the core functionality of the SAR QA Platform
for performing quality assessment on SAR imagery.
"""

from pathlib import Path
import sys

# Add src to path for development
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sar_qa.data import SARDataLoader, MetadataExtractor
from sar_qa.analysis import QualityAnalyzer, ArtifactDetector, RadiometryAnalyzer
from sar_qa.reporting import ReportGenerator
from sar_qa.utils import SampleDataGenerator


def main():
    """Run basic quality analysis example."""
    print("=" * 60)
    print("SAR Quality Assessment Platform - Basic Analysis Example")
    print("=" * 60)
    
    # Generate sample data for demonstration
    print("\n1. Generating sample SAR data...")
    generator = SampleDataGenerator(Path("./example_output/sample_data"))
    
    # Generate test image with some artifacts
    intensity = generator.generate_sar_intensity(
        width=512,
        height=512,
        num_looks=4,
        seed=42
    )
    
    # Add some artifacts for demonstration
    intensity_with_artifacts = generator.add_artifacts(
        intensity,
        artifact_types=['stripe', 'banding']
    )
    
    # Save as GeoTIFF
    sample_file = generator.save_geotiff(
        intensity_with_artifacts,
        "sample_sar.tif"
    )
    print(f"   Generated: {sample_file}")
    
    # Load the data
    print("\n2. Loading SAR data...")
    loader = SARDataLoader()
    dataset = loader.load(sample_file)
    print(f"   Shape: {dataset.shape}")
    print(f"   Data type: {dataset.dtype}")
    
    # Extract metadata
    print("\n3. Extracting metadata...")
    extractor = MetadataExtractor()
    metadata = extractor.extract(sample_file)
    print(f"   Product ID: {metadata.product_id}")
    
    # Perform quality analysis
    print("\n4. Running quality analysis...")
    quality_analyzer = QualityAnalyzer()
    quality_metrics = quality_analyzer.analyze(
        dataset.data,
        nodata_value=dataset.nodata
    )
    
    print(f"\n   Quality Results:")
    print(f"   ├── Quality Score: {quality_metrics.quality_score:.1f}/100")
    print(f"   ├── Quality Level: {quality_metrics.quality_level.value}")
    print(f"   ├── Valid Pixels: {quality_metrics.valid_pixel_percent:.1f}%")
    print(f"   ├── SNR: {quality_metrics.signal_to_noise_db:.1f} dB")
    print(f"   └── Dynamic Range: {quality_metrics.dynamic_range_db:.1f} dB")
    
    # Detect artifacts
    print("\n5. Detecting artifacts...")
    artifact_detector = ArtifactDetector()
    artifact_report = artifact_detector.detect_all(dataset.data)
    
    print(f"\n   Artifact Results:")
    print(f"   ├── Total Artifacts: {len(artifact_report.artifacts)}")
    print(f"   └── Affected Area: {artifact_report.total_affected_area:.2f}%")
    
    if artifact_report.artifact_counts:
        print(f"\n   Artifacts by Type:")
        for atype, count in artifact_report.artifact_counts.items():
            print(f"   ├── {atype}: {count}")
    
    # Analyze radiometry
    print("\n6. Analyzing radiometry...")
    radiometry_analyzer = RadiometryAnalyzer()
    radiometry_metrics = radiometry_analyzer.analyze(dataset.data)
    
    print(f"\n   Radiometry Results:")
    print(f"   ├── Mean (dB): {radiometry_metrics.mean_db:.2f}")
    print(f"   ├── Std (dB): {radiometry_metrics.std_db:.2f}")
    print(f"   ├── ENL: {radiometry_metrics.estimated_enl:.2f}")
    print(f"   └── NESZ (dB): {radiometry_metrics.noise_equivalent_sigma0_db:.2f}")
    
    # Generate report
    print("\n7. Generating QA report...")
    output_dir = Path("./example_output/reports")
    report_gen = ReportGenerator(output_dir)
    
    report = report_gen.create_report(
        product_id=sample_file.stem,
        quality_metrics=quality_metrics.to_dict(),
        artifact_report=artifact_report.to_dict(),
        radiometry_metrics=radiometry_metrics.to_dict(),
        metadata=metadata.to_dict()
    )
    
    # Generate all report formats
    outputs = report_gen.generate_all_formats(report)
    
    print(f"\n   Reports generated:")
    for fmt, path in outputs.items():
        print(f"   ├── {fmt}: {path}")
    
    print("\n" + "=" * 60)
    print("Analysis Complete!")
    print("=" * 60)
    print(f"\nOpen {outputs.get('html')} in a browser to view the full report.")


if __name__ == "__main__":
    main()

