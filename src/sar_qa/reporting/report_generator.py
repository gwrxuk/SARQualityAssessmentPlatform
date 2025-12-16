"""
QA Report Generator.

Generates comprehensive quality assurance reports in multiple formats
including HTML, PDF, and Markdown.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import json
from loguru import logger

from .templates import ReportTemplate


@dataclass
class ReportSection:
    """A section of the QA report."""
    
    title: str
    content: dict | str
    section_type: str = "text"  # text, table, metrics, visualization, issues
    importance: str = "normal"  # low, normal, high, critical
    
    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "content": self.content,
            "type": self.section_type,
            "importance": self.importance
        }


@dataclass
class QAReport:
    """Container for a complete QA report."""
    
    # Identification
    report_id: str = ""
    product_id: str = ""
    report_title: str = "SAR Quality Assessment Report"
    
    # Metadata
    analyst: str = ""
    organization: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    
    # Overall assessment
    overall_status: str = "pending"  # passed, failed, warning, pending
    quality_score: float = 0.0
    
    # Content sections
    sections: list[ReportSection] = field(default_factory=list)
    
    # Summary
    summary: str = ""
    key_findings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    
    # Attachments
    visualizations: list[Path] = field(default_factory=list)
    data_files: list[Path] = field(default_factory=list)
    
    def add_section(self, section: ReportSection) -> None:
        """Add a section to the report."""
        self.sections.append(section)
    
    def to_dict(self) -> dict:
        """Convert report to dictionary."""
        return {
            "report_id": self.report_id,
            "product_id": self.product_id,
            "title": self.report_title,
            "metadata": {
                "analyst": self.analyst,
                "organization": self.organization,
                "created_at": self.created_at.isoformat()
            },
            "assessment": {
                "status": self.overall_status,
                "quality_score": self.quality_score
            },
            "summary": self.summary,
            "key_findings": self.key_findings,
            "recommendations": self.recommendations,
            "sections": [s.to_dict() for s in self.sections],
            "visualizations": [str(v) for v in self.visualizations],
            "data_files": [str(d) for d in self.data_files]
        }


class ReportGenerator:
    """
    Generates QA reports in various formats.
    
    Supports:
    - HTML with interactive elements
    - PDF for formal documentation
    - Markdown for version control
    - JSON for machine processing
    """
    
    def __init__(self, output_dir: Path | str):
        """
        Initialize report generator.
        
        Args:
            output_dir: Directory for output files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.template = ReportTemplate()
    
    def create_report(
        self,
        product_id: str,
        quality_metrics: dict,
        artifact_report: dict | None = None,
        geometry_metrics: dict | None = None,
        radiometry_metrics: dict | None = None,
        change_results: dict | None = None,
        metadata: dict | None = None
    ) -> QAReport:
        """
        Create a comprehensive QA report.
        
        Args:
            product_id: Product identifier
            quality_metrics: Quality analysis results
            artifact_report: Artifact detection results
            geometry_metrics: Geometry validation results
            radiometry_metrics: Radiometry analysis results
            change_results: Change detection results
            metadata: Product metadata
        
        Returns:
            QAReport object
        """
        report = QAReport(
            report_id=f"QA-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            product_id=product_id,
            report_title=f"SAR Quality Assessment: {product_id}"
        )
        
        # Add metadata section
        if metadata:
            report.add_section(ReportSection(
                title="Product Information",
                content=metadata,
                section_type="table"
            ))
        
        # Add quality metrics section
        report.add_section(ReportSection(
            title="Quality Assessment Summary",
            content=quality_metrics,
            section_type="metrics",
            importance="high"
        ))
        
        # Determine overall status
        self._determine_status(report, quality_metrics)
        
        # Add artifact section
        if artifact_report:
            importance = "high" if artifact_report.get("total_artifacts", 0) > 0 else "normal"
            report.add_section(ReportSection(
                title="Artifact Detection",
                content=artifact_report,
                section_type="issues",
                importance=importance
            ))
        
        # Add geometry section
        if geometry_metrics:
            report.add_section(ReportSection(
                title="Geometric Validation",
                content=geometry_metrics,
                section_type="metrics"
            ))
        
        # Add radiometry section
        if radiometry_metrics:
            report.add_section(ReportSection(
                title="Radiometric Analysis",
                content=radiometry_metrics,
                section_type="metrics"
            ))
        
        # Add change detection section
        if change_results:
            report.add_section(ReportSection(
                title="Change Detection Results",
                content=change_results,
                section_type="metrics"
            ))
        
        # Generate summary and recommendations
        self._generate_summary(report, quality_metrics, artifact_report)
        
        logger.info(f"Created report: {report.report_id}")
        return report
    
    def _determine_status(self, report: QAReport, quality_metrics: dict) -> None:
        """Determine overall quality status."""
        # Get quality level from metrics
        overall = quality_metrics.get("overall", {})
        quality_level = overall.get("quality_level", "unknown")
        quality_score = overall.get("quality_score", 0)
        
        report.quality_score = quality_score
        
        if quality_level in ["excellent", "good"]:
            report.overall_status = "passed"
        elif quality_level in ["acceptable", "marginal"]:
            report.overall_status = "warning"
        elif quality_level in ["poor", "failed"]:
            report.overall_status = "failed"
        else:
            report.overall_status = "pending"
    
    def _generate_summary(
        self,
        report: QAReport,
        quality_metrics: dict,
        artifact_report: dict | None
    ) -> None:
        """Generate summary and recommendations."""
        findings = []
        recommendations = []
        
        # Quality findings
        overall = quality_metrics.get("overall", {})
        quality_score = overall.get("quality_score", 0)
        
        findings.append(f"Overall quality score: {quality_score:.1f}/100")
        
        # Data quality
        data_quality = quality_metrics.get("data_quality", {})
        valid_percent = data_quality.get("valid_pixel_percent", 0)
        findings.append(f"Valid pixel coverage: {valid_percent:.1f}%")
        
        if valid_percent < 90:
            recommendations.append(
                "Investigate data gaps - consider reprocessing or flagging affected areas"
            )
        
        # Radiometric findings
        radiometric = quality_metrics.get("radiometric", {})
        snr = radiometric.get("signal_to_noise_db", 0)
        findings.append(f"Signal-to-noise ratio: {snr:.1f} dB")
        
        if snr < 10:
            recommendations.append(
                "Low SNR detected - additional filtering may be required for analysis"
            )
        
        # Artifact findings
        if artifact_report:
            num_artifacts = artifact_report.get("total_artifacts", 0)
            if num_artifacts > 0:
                findings.append(f"Detected {num_artifacts} artifact(s)")
                
                affected_area = artifact_report.get("total_affected_area", 0)
                if affected_area > 5:
                    recommendations.append(
                        f"Significant artifacts detected ({affected_area:.1f}% area affected) - "
                        "review imagery carefully before analysis"
                    )
        
        # Issues
        issues = quality_metrics.get("issues", [])
        critical_issues = [i for i in issues if i.get("severity") == "critical"]
        if critical_issues:
            findings.append(f"Found {len(critical_issues)} critical issue(s)")
            recommendations.append(
                "Address critical issues before using this product for operational analysis"
            )
        
        # Generate summary text
        status_text = {
            "passed": "meets quality standards",
            "warning": "meets minimum requirements with noted concerns",
            "failed": "does not meet quality standards",
            "pending": "requires further review"
        }
        
        report.summary = (
            f"The SAR product {report.product_id} {status_text.get(report.overall_status, 'status unknown')}. "
            f"Quality score: {quality_score:.1f}/100. "
            f"Valid data coverage: {valid_percent:.1f}%."
        )
        
        report.key_findings = findings
        report.recommendations = recommendations if recommendations else ["No specific recommendations"]
    
    def generate_html(self, report: QAReport) -> Path:
        """
        Generate HTML report.
        
        Args:
            report: QA report to render
        
        Returns:
            Path to generated HTML file
        """
        html_content = self.template.render_html(report)
        
        output_file = self.output_dir / f"{report.report_id}.html"
        output_file.write_text(html_content)
        
        logger.info(f"Generated HTML report: {output_file}")
        return output_file
    
    def generate_markdown(self, report: QAReport) -> Path:
        """
        Generate Markdown report.
        
        Args:
            report: QA report to render
        
        Returns:
            Path to generated Markdown file
        """
        md_content = self.template.render_markdown(report)
        
        output_file = self.output_dir / f"{report.report_id}.md"
        output_file.write_text(md_content)
        
        logger.info(f"Generated Markdown report: {output_file}")
        return output_file
    
    def generate_json(self, report: QAReport) -> Path:
        """
        Generate JSON report for machine processing.
        
        Args:
            report: QA report to serialize
        
        Returns:
            Path to generated JSON file
        """
        output_file = self.output_dir / f"{report.report_id}.json"
        
        with open(output_file, 'w') as f:
            json.dump(report.to_dict(), f, indent=2, default=str)
        
        logger.info(f"Generated JSON report: {output_file}")
        return output_file
    
    def generate_all_formats(self, report: QAReport) -> dict[str, Path]:
        """
        Generate report in all supported formats.
        
        Args:
            report: QA report to render
        
        Returns:
            Dictionary mapping format to output path
        """
        return {
            "html": self.generate_html(report),
            "markdown": self.generate_markdown(report),
            "json": self.generate_json(report)
        }

