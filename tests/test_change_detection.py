"""
Tests for change detection module.
"""

import numpy as np
import pytest

from sar_qa.analysis.change_detection import ChangeDetector, ChangeMethod, ChangeResult


class TestChangeDetector:
    """Tests for ChangeDetector class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.detector = ChangeDetector(threshold=0.3, min_region_size=10)
    
    def test_detect_no_change(self):
        """Test detection when images are identical."""
        np.random.seed(42)
        image = np.random.gamma(4, 0.1, (128, 128)).astype(np.float32)
        
        result = self.detector.detect(image, image)
        
        assert isinstance(result, ChangeResult)
        assert result.total_changed_percent < 5  # Small due to numerical precision
    
    def test_detect_with_change(self):
        """Test detection with known changes."""
        np.random.seed(42)
        image1 = np.random.gamma(4, 0.1, (128, 128)).astype(np.float32)
        image2 = image1.copy()
        
        # Add significant change
        image2[40:80, 40:80] *= 3.0
        
        result = self.detector.detect(image1, image2)
        
        assert result.total_changed_pixels > 0
        assert len(result.regions) > 0
    
    def test_log_ratio_method(self):
        """Test log-ratio change detection."""
        np.random.seed(42)
        image1 = np.random.gamma(4, 0.1, (128, 128)).astype(np.float32)
        image2 = image1 * 2  # Double intensity
        
        result = self.detector.detect(image1, image2, method=ChangeMethod.LOG_RATIO)
        
        assert result.method == ChangeMethod.LOG_RATIO
        assert result.mean_change > 0  # Increase should show positive log ratio
    
    def test_difference_method(self):
        """Test difference change detection."""
        np.random.seed(42)
        image1 = np.random.gamma(4, 0.1, (128, 128)).astype(np.float32)
        image2 = image1 * 0.5  # Halve intensity
        
        result = self.detector.detect(image1, image2, method=ChangeMethod.DIFFERENCE)
        
        assert result.method == ChangeMethod.DIFFERENCE
    
    def test_change_statistics(self):
        """Test change statistics computation."""
        np.random.seed(42)
        image1 = np.random.gamma(4, 0.1, (64, 64)).astype(np.float32)
        image2 = image1 * 1.5
        
        stats = self.detector.compute_change_statistics(image1, image2)
        
        assert "log_ratio" in stats
        assert "correlation" in stats
        assert stats["mean_ratio"] > 1.0
    
    def test_result_to_dict(self):
        """Test result serialization."""
        np.random.seed(42)
        image1 = np.random.gamma(4, 0.1, (64, 64)).astype(np.float32)
        image2 = image1.copy()
        image2[20:40, 20:40] *= 2.0
        
        result = self.detector.detect(image1, image2)
        result_dict = result.to_dict()
        
        assert isinstance(result_dict, dict)
        assert "statistics" in result_dict
        assert "regions" in result_dict


class TestChangeRegion:
    """Tests for change region detection."""
    
    def test_region_properties(self):
        """Test that detected regions have correct properties."""
        np.random.seed(42)
        detector = ChangeDetector(threshold=0.2, min_region_size=5)
        
        image1 = np.random.gamma(4, 0.1, (128, 128)).astype(np.float32)
        image2 = image1.copy()
        
        # Add distinct change regions
        image2[20:40, 20:40] *= 4.0  # Increase
        image2[80:100, 80:100] *= 0.2  # Decrease
        
        result = detector.detect(image1, image2)
        
        for region in result.regions:
            assert region.area_pixels > 0
            assert 0 <= region.confidence <= 1
            assert region.change_type in ['increase', 'decrease', 'mixed']

