#!/usr/bin/env python3
"""
Batch Processing Script for SAR QA Platform

This script processes all SAR files in the input directory
and generates quality reports.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed

from loguru import logger

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sar_qa.core.config import Config
from sar_qa.data.loader import SARDataLoader
from sar_qa.data.metadata import MetadataExtractor
from sar_qa.analysis.quality import QualityAnalyzer
from sar_qa.analysis.artifacts import ArtifactDetector
from sar_qa.reporting.report_generator import ReportGenerator


def process_file(file_path: Path, output_dir: Path) -> dict:
    """
    Process a single SAR file.
    
    Args:
        file_path: Path to SAR file
        output_dir: Output directory for reports
    
    Returns:
        Processing result dictionary
    """
    result = {
        "file": str(file_path),
        "status": "pending",
        "quality_score": None,
        "report": None,
        "error": None
    }
    
    try:
        logger.info(f"Processing: {file_path.name}")
        
        # Load data
        loader = SARDataLoader()
        dataset = loader.load(file_path)
        
        # Extract metadata
        extractor = MetadataExtractor()
        metadata = extractor.extract(file_path)
        
        # Quality analysis
        analyzer = QualityAnalyzer()
        quality_metrics = analyzer.analyze(dataset.data, nodata_value=dataset.nodata)
        
        # Artifact detection
        detector = ArtifactDetector()
        artifact_report = detector.detect_all(dataset.data)
        
        # Generate report
        report_gen = ReportGenerator(output_dir)
        report = report_gen.create_report(
            product_id=file_path.stem,
            quality_metrics=quality_metrics.to_dict(),
            artifact_report=artifact_report.to_dict(),
            metadata=metadata.to_dict()
        )
        
        # Save reports
        outputs = report_gen.generate_all_formats(report)
        
        result["status"] = "success"
        result["quality_score"] = quality_metrics.quality_score
        result["quality_level"] = quality_metrics.quality_level.value
        result["report"] = str(outputs.get("html", ""))
        
        logger.info(f"Completed: {file_path.name} (Score: {quality_metrics.quality_score:.1f})")
        
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        logger.error(f"Error processing {file_path.name}: {e}")
    
    return result


def main():
    """Run batch processing."""
    # Configuration from environment
    input_dir = Path(os.environ.get("SAR_QA_INPUT_DIR", "/data/input"))
    output_dir = Path(os.environ.get("SAR_QA_OUTPUT_DIR", "/data/output"))
    max_workers = int(os.environ.get("SAR_QA_MAX_WORKERS", "4"))
    
    logger.info("=" * 60)
    logger.info("SAR QA Platform - Batch Processing")
    logger.info("=" * 60)
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Max workers: {max_workers}")
    
    # Find SAR files
    loader = SARDataLoader()
    files = list(loader.scan_directory(input_dir, recursive=True))
    
    if not files:
        logger.warning("No SAR files found in input directory")
        return
    
    logger.info(f"Found {len(files)} SAR files to process")
    
    # Create output directories
    reports_dir = output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    # Process files
    results = []
    start_time = datetime.now()
    
    if max_workers > 1 and len(files) > 1:
        # Parallel processing
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(process_file, f, reports_dir): f 
                for f in files
            }
            
            for future in as_completed(futures):
                result = future.result()
                results.append(result)
    else:
        # Sequential processing
        for file_path in files:
            result = process_file(file_path, reports_dir)
            results.append(result)
    
    # Summary
    elapsed = (datetime.now() - start_time).total_seconds()
    success_count = sum(1 for r in results if r["status"] == "success")
    error_count = sum(1 for r in results if r["status"] == "error")
    
    logger.info("")
    logger.info("=" * 60)
    logger.info("Batch Processing Complete")
    logger.info("=" * 60)
    logger.info(f"Total files: {len(files)}")
    logger.info(f"Successful: {success_count}")
    logger.info(f"Errors: {error_count}")
    logger.info(f"Elapsed time: {elapsed:.1f} seconds")
    
    # Save summary
    summary_file = output_dir / "batch_summary.json"
    import json
    with open(summary_file, "w") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "total_files": len(files),
            "successful": success_count,
            "errors": error_count,
            "elapsed_seconds": elapsed,
            "results": results
        }, f, indent=2)
    
    logger.info(f"Summary saved to: {summary_file}")


if __name__ == "__main__":
    main()

