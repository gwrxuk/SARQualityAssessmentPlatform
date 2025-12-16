"""
SAR Project management module.

Handles project lifecycle, data organization, and workflow orchestration.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import json
import shutil
from loguru import logger

from .config import Config


@dataclass
class SARProduct:
    """Represents a SAR imagery product."""
    
    product_id: str
    file_path: Path
    sensor: str = ""
    acquisition_date: datetime | None = None
    polarization: str = ""  # VV, VH, HH, HV, Quad
    mode: str = ""  # Stripmap, ScanSAR, Spotlight
    resolution: float = 0.0  # meters
    orbit_direction: str = ""  # Ascending, Descending
    
    # Bounds and CRS
    bounds: tuple = ()  # (minx, miny, maxx, maxy)
    crs: str = ""
    
    # Processing level
    processing_level: str = ""  # SLC, GRD, OCN
    
    # Quality metrics (populated after analysis)
    quality_metrics: dict = field(default_factory=dict)
    qa_status: str = "pending"  # pending, passed, failed, warning
    
    def to_dict(self) -> dict:
        """Convert product to dictionary."""
        return {
            "product_id": self.product_id,
            "file_path": str(self.file_path),
            "sensor": self.sensor,
            "acquisition_date": self.acquisition_date.isoformat() if self.acquisition_date else None,
            "polarization": self.polarization,
            "mode": self.mode,
            "resolution": self.resolution,
            "orbit_direction": self.orbit_direction,
            "bounds": self.bounds,
            "crs": self.crs,
            "processing_level": self.processing_level,
            "quality_metrics": self.quality_metrics,
            "qa_status": self.qa_status
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "SARProduct":
        """Create product from dictionary."""
        if data.get("acquisition_date"):
            data["acquisition_date"] = datetime.fromisoformat(data["acquisition_date"])
        if data.get("file_path"):
            data["file_path"] = Path(data["file_path"])
        if data.get("bounds"):
            data["bounds"] = tuple(data["bounds"])
        return cls(**data)


@dataclass
class AnalysisResult:
    """Container for analysis results."""
    
    analysis_type: str
    product_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    status: str = "completed"  # completed, failed, partial
    
    # Results
    metrics: dict = field(default_factory=dict)
    findings: list = field(default_factory=list)
    recommendations: list = field(default_factory=list)
    
    # Outputs
    output_files: list = field(default_factory=list)
    visualizations: list = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert result to dictionary."""
        return {
            "analysis_type": self.analysis_type,
            "product_id": self.product_id,
            "timestamp": self.timestamp.isoformat(),
            "status": self.status,
            "metrics": self.metrics,
            "findings": self.findings,
            "recommendations": self.recommendations,
            "output_files": [str(f) for f in self.output_files],
            "visualizations": [str(v) for v in self.visualizations]
        }


class SARProject:
    """
    Manages a SAR imagery analysis project.
    
    Handles data organization, workflow execution, and result tracking.
    """
    
    def __init__(self, config: Config):
        """
        Initialize SAR project.
        
        Args:
            config: Project configuration
        """
        self.config = config
        self.products: dict[str, SARProduct] = {}
        self.analysis_results: list[AnalysisResult] = []
        self.created_at = datetime.now()
        self.modified_at = datetime.now()
        
        # Initialize directories
        self.config.create_directories()
        
        # Project state file
        self.state_file = self.config.workspace_dir / "project_state.json"
        
        logger.info(f"Initialized SAR project: {config.project_name}")
    
    def add_product(self, product: SARProduct) -> None:
        """
        Add a SAR product to the project.
        
        Args:
            product: SAR product to add
        """
        self.products[product.product_id] = product
        self.modified_at = datetime.now()
        logger.info(f"Added product: {product.product_id}")
    
    def remove_product(self, product_id: str) -> None:
        """
        Remove a SAR product from the project.
        
        Args:
            product_id: ID of product to remove
        """
        if product_id in self.products:
            del self.products[product_id]
            self.modified_at = datetime.now()
            logger.info(f"Removed product: {product_id}")
        else:
            logger.warning(f"Product not found: {product_id}")
    
    def get_product(self, product_id: str) -> SARProduct | None:
        """Get a product by ID."""
        return self.products.get(product_id)
    
    def list_products(self, status: str | None = None) -> list[SARProduct]:
        """
        List all products, optionally filtered by QA status.
        
        Args:
            status: Optional QA status filter
        
        Returns:
            List of matching products
        """
        if status:
            return [p for p in self.products.values() if p.qa_status == status]
        return list(self.products.values())
    
    def add_result(self, result: AnalysisResult) -> None:
        """
        Add an analysis result.
        
        Args:
            result: Analysis result to add
        """
        self.analysis_results.append(result)
        self.modified_at = datetime.now()
        
        # Update product QA status if applicable
        if result.product_id in self.products:
            product = self.products[result.product_id]
            product.quality_metrics.update(result.metrics)
            
            # Determine overall status based on findings
            if any(f.get("severity") == "critical" for f in result.findings):
                product.qa_status = "failed"
            elif any(f.get("severity") == "warning" for f in result.findings):
                product.qa_status = "warning"
            else:
                product.qa_status = "passed"
        
        logger.info(f"Added analysis result: {result.analysis_type} for {result.product_id}")
    
    def get_results(
        self,
        product_id: str | None = None,
        analysis_type: str | None = None
    ) -> list[AnalysisResult]:
        """
        Get analysis results with optional filtering.
        
        Args:
            product_id: Filter by product ID
            analysis_type: Filter by analysis type
        
        Returns:
            List of matching results
        """
        results = self.analysis_results
        
        if product_id:
            results = [r for r in results if r.product_id == product_id]
        if analysis_type:
            results = [r for r in results if r.analysis_type == analysis_type]
        
        return results
    
    def archive_product(self, product_id: str) -> Path | None:
        """
        Archive a product and its results.
        
        Args:
            product_id: ID of product to archive
        
        Returns:
            Path to archive or None if product not found
        """
        product = self.get_product(product_id)
        if not product:
            logger.warning(f"Product not found for archiving: {product_id}")
            return None
        
        # Create archive structure
        if self.config.output.archive_structure == "date":
            archive_subdir = product.acquisition_date.strftime("%Y/%m") if product.acquisition_date else "unknown"
        elif self.config.output.archive_structure == "sensor":
            archive_subdir = product.sensor or "unknown"
        else:
            archive_subdir = self.config.project_name
        
        archive_path = self.config.archive_dir / archive_subdir / product_id
        archive_path.mkdir(parents=True, exist_ok=True)
        
        # Copy product data
        if product.file_path.exists():
            shutil.copy2(product.file_path, archive_path)
        
        # Save product metadata
        metadata_file = archive_path / "metadata.json"
        with open(metadata_file, "w") as f:
            json.dump(product.to_dict(), f, indent=2)
        
        # Save related results
        results = self.get_results(product_id=product_id)
        if results:
            results_file = archive_path / "analysis_results.json"
            with open(results_file, "w") as f:
                json.dump([r.to_dict() for r in results], f, indent=2)
        
        logger.info(f"Archived product {product_id} to {archive_path}")
        return archive_path
    
    def save_state(self) -> None:
        """Save project state to file."""
        state = {
            "project_name": self.config.project_name,
            "created_at": self.created_at.isoformat(),
            "modified_at": self.modified_at.isoformat(),
            "products": {pid: p.to_dict() for pid, p in self.products.items()},
            "analysis_results": [r.to_dict() for r in self.analysis_results]
        }
        
        with open(self.state_file, "w") as f:
            json.dump(state, f, indent=2)
        
        logger.info(f"Saved project state to {self.state_file}")
    
    def load_state(self) -> bool:
        """
        Load project state from file.
        
        Returns:
            True if state was loaded, False otherwise
        """
        if not self.state_file.exists():
            logger.warning("No project state file found")
            return False
        
        with open(self.state_file, "r") as f:
            state = json.load(f)
        
        self.created_at = datetime.fromisoformat(state["created_at"])
        self.modified_at = datetime.fromisoformat(state["modified_at"])
        
        self.products = {
            pid: SARProduct.from_dict(pdata)
            for pid, pdata in state.get("products", {}).items()
        }
        
        self.analysis_results = []
        for rdata in state.get("analysis_results", []):
            result = AnalysisResult(
                analysis_type=rdata["analysis_type"],
                product_id=rdata["product_id"],
                timestamp=datetime.fromisoformat(rdata["timestamp"]),
                status=rdata["status"],
                metrics=rdata["metrics"],
                findings=rdata["findings"],
                recommendations=rdata["recommendations"],
                output_files=[Path(f) for f in rdata["output_files"]],
                visualizations=[Path(v) for v in rdata["visualizations"]]
            )
            self.analysis_results.append(result)
        
        logger.info(f"Loaded project state: {len(self.products)} products, {len(self.analysis_results)} results")
        return True
    
    def get_summary(self) -> dict:
        """
        Get project summary statistics.
        
        Returns:
            Dictionary with project statistics
        """
        products = list(self.products.values())
        
        return {
            "project_name": self.config.project_name,
            "created_at": self.created_at.isoformat(),
            "modified_at": self.modified_at.isoformat(),
            "total_products": len(products),
            "products_by_status": {
                "passed": len([p for p in products if p.qa_status == "passed"]),
                "failed": len([p for p in products if p.qa_status == "failed"]),
                "warning": len([p for p in products if p.qa_status == "warning"]),
                "pending": len([p for p in products if p.qa_status == "pending"])
            },
            "total_analyses": len(self.analysis_results),
            "sensors": list(set(p.sensor for p in products if p.sensor)),
            "date_range": self._get_date_range()
        }
    
    def _get_date_range(self) -> dict:
        """Get the date range of products."""
        dates = [p.acquisition_date for p in self.products.values() if p.acquisition_date]
        if not dates:
            return {"start": None, "end": None}
        return {
            "start": min(dates).isoformat(),
            "end": max(dates).isoformat()
        }

