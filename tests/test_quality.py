"""
Tests for quality analysis module.
"""

import numpy as np
import pytest

from sar_qa.analysis.quality import QualityAnalyzer, QualityMetrics, QualityLevel


class TestQualityAnalyzer:
    """Tests for QualityAnalyzer class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.analyzer = QualityAnalyzer()
    
    def test_analyze_valid_data(self):
        """Test analysis on valid synthetic data."""
        # Generate synthetic SAR-like data
        np.random.seed(42)
        data = np.random.gamma(4, 0.1, (256, 256)).astype(np.float32)
        
        metrics = self.analyzer.analyze(data)
        
        assert isinstance(metrics, QualityMetrics)
        assert 0 <= metrics.quality_score <= 100
        assert metrics.valid_pixel_percent > 0
        assert isinstance(metrics.quality_level, QualityLevel)
    
    def test_analyze_empty_data(self):
        """Test analysis handles empty/invalid data."""
        data = np.zeros((100, 100))
        
        metrics = self.analyzer.analyze(data)
        
        # Should detect low valid pixel count
        assert metrics.valid_pixel_percent == 0 or metrics.quality_level == QualityLevel.FAILED
    
    def test_analyze_with_nodata(self):
        """Test analysis with nodata values."""
        np.random.seed(42)
        data = np.random.gamma(4, 0.1, (256, 256)).astype(np.float32)
        
        # Add nodata values
        data[50:100, 50:100] = -999
        
        metrics = self.analyzer.analyze(data, nodata_value=-999)
        
        assert metrics.valid_pixel_percent < 100
        assert metrics.nodata_pixel_percent > 0
    
    def test_quick_check_pass(self):
        """Test quick check on valid data."""
        np.random.seed(42)
        data = np.random.gamma(4, 0.1, (256, 256)).astype(np.float32)
        
        passed, message = self.analyzer.quick_check(data)
        
        assert passed is True
    
    def test_quick_check_fail_zeros(self):
        """Test quick check fails on all-zero data."""
        data = np.zeros((100, 100))
        
        passed, message = self.analyzer.quick_check(data)
        
        assert passed is False
        assert "zero" in message.lower()
    
    def test_metrics_to_dict(self):
        """Test metrics serialization."""
        np.random.seed(42)
        data = np.random.gamma(4, 0.1, (256, 256)).astype(np.float32)
        
        metrics = self.analyzer.analyze(data)
        metrics_dict = metrics.to_dict()
        
        assert isinstance(metrics_dict, dict)
        assert "radiometric" in metrics_dict
        assert "data_quality" in metrics_dict
        assert "overall" in metrics_dict


class TestQualityMetrics:
    """Tests for QualityMetrics dataclass."""
    
    def test_default_values(self):
        """Test default metric values."""
        metrics = QualityMetrics()
        
        assert metrics.quality_score == 0.0
        assert metrics.quality_level == QualityLevel.GOOD
        assert len(metrics.issues) == 0
    
    def test_to_dict(self):
        """Test dictionary conversion."""
        metrics = QualityMetrics(
            mean_value=0.5,
            std_value=0.1,
            quality_score=85.0,
            valid_pixel_percent=98.5
        )
        
        result = metrics.to_dict()
        
        assert result["radiometric"]["mean_value"] == 0.5
        assert result["overall"]["quality_score"] == 85.0
        assert result["data_quality"]["valid_pixel_percent"] == 98.5

