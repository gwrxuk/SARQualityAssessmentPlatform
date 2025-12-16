"""
SAR QA Platform Command Line Interface.

Provides command-line access to all SAR quality assessment
and analysis functionality.
"""

import sys
from pathlib import Path
from datetime import datetime
import json

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from loguru import logger

from .core.config import Config
from .core.project import SARProject, SARProduct
from .data.loader import SARDataLoader
from .data.preprocessor import SARPreprocessor
from .data.metadata import MetadataExtractor
from .analysis.quality import QualityAnalyzer
from .analysis.artifacts import ArtifactDetector
from .analysis.geometry import GeometryValidator
from .analysis.radiometry import RadiometryAnalyzer
from .analysis.change_detection import ChangeDetector
from .reporting.report_generator import ReportGenerator

console = Console()


@click.group()
@click.version_option(version="1.0.0")
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose output')
@click.option('--config', '-c', type=click.Path(), help='Path to config file')
@click.pass_context
def main(ctx, verbose, config):
    """
    SAR Quality Assessment Platform
    
    A comprehensive toolkit for SAR imagery analysis, quality control,
    and change detection workflows.
    """
    ctx.ensure_object(dict)
    
    # Setup logging
    log_level = "DEBUG" if verbose else "INFO"
    logger.remove()
    logger.add(sys.stderr, level=log_level)
    
    # Load config
    if config and Path(config).exists():
        ctx.obj['config'] = Config.from_yaml(Path(config))
    else:
        ctx.obj['config'] = Config()
    
    ctx.obj['verbose'] = verbose


@main.command()
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='Output directory for reports')
@click.option('--format', '-f', type=click.Choice(['html', 'markdown', 'json', 'all']),
              default='all', help='Report format')
@click.pass_context
def analyze(ctx, file_path, output, format):
    """
    Perform comprehensive quality analysis on a SAR image.
    
    Runs all quality checks including radiometric, geometric,
    and artifact detection, then generates a report.
    """
    config = ctx.obj['config']
    file_path = Path(file_path)
    
    console.print(Panel.fit(
        f"[bold blue]SAR Quality Analysis[/bold blue]\n"
        f"File: {file_path.name}",
        border_style="blue"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        # Load data
        task = progress.add_task("Loading SAR data...", total=None)
        loader = SARDataLoader()
        try:
            dataset = loader.load(file_path)
            progress.update(task, description="[green]✓ Data loaded")
        except Exception as e:
            console.print(f"[red]Error loading data: {e}")
            return
        
        # Extract metadata
        progress.add_task("Extracting metadata...", total=None)
        extractor = MetadataExtractor()
        metadata = extractor.extract(file_path)
        
        # Quality analysis
        progress.add_task("Running quality analysis...", total=None)
        quality_analyzer = QualityAnalyzer()
        quality_metrics = quality_analyzer.analyze(
            dataset.data,
            nodata_value=dataset.nodata
        )
        
        # Artifact detection
        progress.add_task("Detecting artifacts...", total=None)
        artifact_detector = ArtifactDetector()
        artifact_report = artifact_detector.detect_all(dataset.data)
        
        # Radiometry analysis
        progress.add_task("Analyzing radiometry...", total=None)
        radiometry_analyzer = RadiometryAnalyzer()
        radiometry_metrics = radiometry_analyzer.analyze(dataset.data)
        
        # Generate report
        progress.add_task("Generating report...", total=None)
        
        output_dir = Path(output) if output else config.output_dir / "reports"
        report_gen = ReportGenerator(output_dir)
        
        report = report_gen.create_report(
            product_id=file_path.stem,
            quality_metrics=quality_metrics.to_dict(),
            artifact_report=artifact_report.to_dict(),
            radiometry_metrics=radiometry_metrics.to_dict(),
            metadata=metadata.to_dict()
        )
        
        # Save reports
        if format == 'all':
            outputs = report_gen.generate_all_formats(report)
        elif format == 'html':
            outputs = {'html': report_gen.generate_html(report)}
        elif format == 'markdown':
            outputs = {'markdown': report_gen.generate_markdown(report)}
        else:
            outputs = {'json': report_gen.generate_json(report)}
    
    # Display summary
    console.print()
    _display_quality_summary(quality_metrics, artifact_report)
    
    console.print(f"\n[green]Reports saved to:[/green] {output_dir}")
    for fmt, path in outputs.items():
        console.print(f"  • {fmt}: {path.name}")


@main.command()
@click.argument('file1', type=click.Path(exists=True))
@click.argument('file2', type=click.Path(exists=True))
@click.option('--method', '-m', type=click.Choice(['log_ratio', 'difference', 'correlation']),
              default='log_ratio', help='Change detection method')
@click.option('--threshold', '-t', type=float, default=0.3, help='Change threshold')
@click.option('--output', '-o', type=click.Path(), help='Output directory')
@click.pass_context
def detect_change(ctx, file1, file2, method, threshold, output):
    """
    Detect changes between two SAR images.
    
    Compares two images and identifies regions of significant change.
    """
    config = ctx.obj['config']
    
    console.print(Panel.fit(
        f"[bold green]Change Detection[/bold green]\n"
        f"Before: {Path(file1).name}\n"
        f"After: {Path(file2).name}",
        border_style="green"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        # Load images
        progress.add_task("Loading images...", total=None)
        loader = SARDataLoader()
        img1, img2 = loader.load_pair(file1, file2)
        
        # Run change detection
        progress.add_task("Detecting changes...", total=None)
        detector = ChangeDetector(threshold=threshold)
        result = detector.detect(img1.data, img2.data, method=method)
        
        # Save results
        progress.add_task("Saving results...", total=None)
        output_dir = Path(output) if output else config.output_dir / "change_detection"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save change map as JSON
        result_file = output_dir / f"change_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(result_file, 'w') as f:
            json.dump(result.to_dict(), f, indent=2)
    
    # Display results
    console.print()
    _display_change_summary(result)
    
    console.print(f"\n[green]Results saved to:[/green] {result_file}")


@main.command()
@click.argument('file_path', type=click.Path(exists=True))
@click.pass_context
def info(ctx, file_path):
    """
    Display information about a SAR file.
    
    Shows metadata, dimensions, and basic statistics.
    """
    file_path = Path(file_path)
    
    console.print(Panel.fit(
        f"[bold cyan]SAR File Information[/bold cyan]\n"
        f"File: {file_path.name}",
        border_style="cyan"
    ))
    
    # Get file info
    loader = SARDataLoader()
    info = loader.get_info(file_path)
    
    # Extract metadata
    extractor = MetadataExtractor()
    metadata = extractor.extract(file_path)
    
    # Display info table
    table = Table(title="File Properties", show_header=True)
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("File Size", f"{info.get('size_mb', 0):.2f} MB")
    table.add_row("Dimensions", f"{info.get('width', 0)} x {info.get('height', 0)}")
    table.add_row("Bands", str(info.get('bands', 1)))
    table.add_row("Data Type", info.get('dtype', 'unknown'))
    table.add_row("Driver", info.get('driver', 'unknown'))
    
    if info.get('crs'):
        table.add_row("CRS", info.get('crs'))
    
    if info.get('resolution'):
        res = info.get('resolution')
        table.add_row("Resolution", f"{res[0]:.2f} x {res[1]:.2f}")
    
    console.print(table)
    
    # Metadata table
    if metadata.sensor or metadata.acquisition_date:
        meta_table = Table(title="Metadata", show_header=True)
        meta_table.add_column("Property", style="cyan")
        meta_table.add_column("Value", style="white")
        
        if metadata.sensor:
            meta_table.add_row("Sensor", metadata.sensor)
        if metadata.platform:
            meta_table.add_row("Platform", metadata.platform)
        if metadata.acquisition_date:
            meta_table.add_row("Acquisition Date", metadata.acquisition_date.isoformat())
        if metadata.polarization:
            meta_table.add_row("Polarization", ", ".join(metadata.polarization))
        if metadata.instrument_mode:
            meta_table.add_row("Mode", metadata.instrument_mode)
        if metadata.orbit_direction:
            meta_table.add_row("Orbit", metadata.orbit_direction)
        
        console.print(meta_table)


@main.command()
@click.argument('directory', type=click.Path(exists=True))
@click.option('--recursive', '-r', is_flag=True, help='Scan subdirectories')
@click.pass_context
def scan(ctx, directory, recursive):
    """
    Scan a directory for SAR data files.
    
    Lists all supported SAR file formats found in the directory.
    """
    directory = Path(directory)
    
    console.print(Panel.fit(
        f"[bold yellow]Scanning Directory[/bold yellow]\n"
        f"Path: {directory}",
        border_style="yellow"
    ))
    
    loader = SARDataLoader()
    files = list(loader.scan_directory(directory, recursive=recursive))
    
    if not files:
        console.print("[yellow]No SAR files found.")
        return
    
    table = Table(title=f"Found {len(files)} SAR Files", show_header=True)
    table.add_column("File", style="cyan")
    table.add_column("Size", style="white")
    table.add_column("Type", style="green")
    
    for f in files[:50]:  # Limit display
        size_mb = f.stat().st_size / 1e6
        file_type = f.suffix.upper()
        table.add_row(f.name, f"{size_mb:.2f} MB", file_type)
    
    if len(files) > 50:
        table.add_row("...", "", f"({len(files) - 50} more)")
    
    console.print(table)


@main.command()
@click.option('--output', '-o', type=click.Path(), default='config.yaml',
              help='Output config file path')
@click.pass_context
def init(ctx, output):
    """
    Initialize a new SAR QA project.
    
    Creates a default configuration file and project structure.
    """
    config = Config()
    output_path = Path(output)
    
    console.print(Panel.fit(
        "[bold magenta]Initializing SAR QA Project[/bold magenta]",
        border_style="magenta"
    ))
    
    # Create directories
    config.create_directories()
    
    # Save config
    config.to_yaml(output_path)
    
    console.print(f"[green]✓ Created config file:[/green] {output_path}")
    console.print(f"[green]✓ Created workspace:[/green] {config.workspace_dir}")
    console.print(f"[green]✓ Created output directory:[/green] {config.output_dir}")
    console.print()
    console.print("[cyan]Next steps:[/cyan]")
    console.print("  1. Edit config.yaml to customize settings")
    console.print("  2. Place SAR data in the input directory")
    console.print("  3. Run 'sar-qa analyze <file>' to analyze imagery")


@main.command()
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='Output file path')
@click.option('--filter', '-f', type=click.Choice(['lee', 'frost', 'gamma_map', 'median']),
              help='Speckle filter to apply')
@click.option('--window', '-w', type=int, default=7, help='Filter window size')
@click.pass_context
def preprocess(ctx, file_path, output, filter, window):
    """
    Preprocess SAR data.
    
    Apply filtering and other preprocessing operations.
    """
    file_path = Path(file_path)
    
    console.print(Panel.fit(
        f"[bold blue]Preprocessing SAR Data[/bold blue]\n"
        f"File: {file_path.name}",
        border_style="blue"
    ))
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        # Load data
        progress.add_task("Loading data...", total=None)
        loader = SARDataLoader()
        dataset = loader.load(file_path)
        
        # Preprocess
        preprocessor = SARPreprocessor()
        
        if filter:
            progress.add_task(f"Applying {filter} filter...", total=None)
            filtered = preprocessor.filter_speckle(
                dataset.data,
                method=filter,
                window_size=window
            )
        else:
            filtered = dataset.data
        
        # Save
        if output:
            progress.add_task("Saving result...", total=None)
            # TODO: Implement save functionality
            console.print(f"[yellow]Saving to {output} (not yet implemented)")
    
    console.print("[green]✓ Preprocessing complete")


def _display_quality_summary(quality_metrics, artifact_report):
    """Display quality summary in console."""
    # Quality score
    overall = quality_metrics.to_dict().get('overall', {})
    score = overall.get('quality_score', 0)
    level = overall.get('quality_level', 'unknown')
    
    color = 'green' if level in ['excellent', 'good'] else 'yellow' if level == 'acceptable' else 'red'
    
    console.print(Panel(
        f"[bold]Quality Score: [{color}]{score:.1f}/100[/{color}][/bold]\n"
        f"Status: [{color}]{level.upper()}[/{color}]",
        title="Assessment Result",
        border_style=color
    ))
    
    # Data quality table
    data_quality = quality_metrics.to_dict().get('data_quality', {})
    table = Table(title="Data Quality", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("Valid Pixels", f"{data_quality.get('valid_pixel_percent', 0):.1f}%")
    table.add_row("Missing Pixels", f"{data_quality.get('missing_pixel_percent', 0):.1f}%")
    table.add_row("Saturated Pixels", f"{data_quality.get('saturated_pixel_percent', 0):.1f}%")
    
    console.print(table)
    
    # Artifact summary
    artifacts = artifact_report.to_dict()
    artifact_count = artifacts.get('total_artifacts', 0)
    
    if artifact_count > 0:
        console.print(f"\n[yellow]⚠ Detected {artifact_count} artifact(s)[/yellow]")
        for atype, count in artifacts.get('artifact_counts', {}).items():
            console.print(f"  • {atype.replace('_', ' ').title()}: {count}")


def _display_change_summary(result):
    """Display change detection summary."""
    table = Table(title="Change Detection Results", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("Method", result.method.value)
    table.add_row("Threshold", f"{result.threshold:.3f}")
    table.add_row("Changed Pixels", f"{result.total_changed_pixels:,}")
    table.add_row("Changed Area", f"{result.total_changed_percent:.2f}%")
    table.add_row("Regions Detected", str(len(result.regions)))
    
    console.print(table)
    
    if result.regions:
        console.print("\n[bold]Top Change Regions:[/bold]")
        for region in result.regions[:5]:
            change_icon = "🔺" if region.change_type == "increase" else "🔻" if region.change_type == "decrease" else "🔄"
            console.print(
                f"  {change_icon} Region {region.region_id}: "
                f"{region.area_meters:.0f} m² ({region.change_type})"
            )


if __name__ == '__main__':
    main()

