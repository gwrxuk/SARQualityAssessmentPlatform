#!/usr/bin/env python3
"""
Change Detection Example

This script demonstrates SAR change detection capabilities
for identifying changes between multi-temporal acquisitions.
"""

from pathlib import Path
import sys

# Add src to path for development
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sar_qa.analysis import ChangeDetector, ChangeMethod
from sar_qa.utils import SampleDataGenerator
from sar_qa.visualization import SARPlotter


def main():
    """Run change detection example."""
    print("=" * 60)
    print("SAR Change Detection Example")
    print("=" * 60)
    
    # Generate change pair
    print("\n1. Generating multi-temporal SAR pair with changes...")
    generator = SampleDataGenerator(Path("./example_output/change_data"))
    
    before, after, ground_truth = generator.generate_change_pair(
        width=256,
        height=256,
        change_percent=8.0,
        seed=123
    )
    
    # Save images
    before_file = generator.save_geotiff(before, "before.tif")
    after_file = generator.save_geotiff(after, "after.tif")
    
    print(f"   Before: {before_file}")
    print(f"   After: {after_file}")
    print(f"   Ground truth change: {(ground_truth.sum() / ground_truth.size * 100):.1f}%")
    
    # Run change detection with different methods
    print("\n2. Running change detection...")
    detector = ChangeDetector(threshold=0.3, min_region_size=50)
    
    methods = [
        ChangeMethod.LOG_RATIO,
        ChangeMethod.DIFFERENCE,
        ChangeMethod.CORRELATION
    ]
    
    results = {}
    
    for method in methods:
        print(f"\n   Testing {method.value} method...")
        result = detector.detect(before, after, method=method)
        results[method.value] = result
        
        print(f"   ├── Changed pixels: {result.total_changed_pixels:,}")
        print(f"   ├── Changed area: {result.total_changed_percent:.2f}%")
        print(f"   └── Regions detected: {len(result.regions)}")
    
    # Detailed analysis with best method (log-ratio)
    print("\n3. Detailed analysis (log-ratio method)...")
    result = results['log_ratio']
    
    if result.regions:
        print(f"\n   Top change regions:")
        for i, region in enumerate(result.regions[:5]):
            print(f"\n   Region {region.region_id}:")
            print(f"   ├── Type: {region.change_type}")
            print(f"   ├── Area: {region.area_pixels} pixels ({region.area_meters:.0f} m²)")
            print(f"   ├── Mean change: {region.mean_change_magnitude:.3f}")
            print(f"   └── Confidence: {region.confidence:.1%}")
    
    # Compute statistics
    print("\n4. Computing change statistics...")
    stats = detector.compute_change_statistics(before, after)
    
    print(f"\n   Change Statistics:")
    print(f"   ├── Correlation: {stats['correlation']:.3f}")
    print(f"   ├── Mean ratio: {stats['mean_ratio']:.3f}")
    print(f"   ├── Intensity change: {stats['intensity_change_percent']:.1f}%")
    print(f"   └── Log-ratio mean: {stats['log_ratio']['mean']:.3f}")
    
    # Generate visualizations
    print("\n5. Generating visualizations...")
    output_dir = Path("./example_output/change_plots")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        plotter = SARPlotter(output_dir)
        
        # Comparison plot
        plotter.plot_comparison(
            before, after,
            title1="Before", title2="After",
            save_path=output_dir / "comparison.png"
        )
        
        # Change map
        if result.change_map is not None:
            plotter.plot_change_map(
                result.change_map,
                title="Change Detection Result",
                threshold=detector.threshold,
                save_path=output_dir / "change_map.png"
            )
        
        print(f"\n   Plots saved to: {output_dir}")
        
    except ImportError:
        print("   [Skipped - matplotlib not available]")
    
    print("\n" + "=" * 60)
    print("Change Detection Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()

