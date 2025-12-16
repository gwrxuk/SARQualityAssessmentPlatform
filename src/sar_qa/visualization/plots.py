"""
SAR Visualization Plots.

Creates publication-quality visualizations for SAR imagery
and analysis results.
"""

from pathlib import Path
from typing import Any
import numpy as np
from loguru import logger

try:
    import matplotlib.pyplot as plt
    import matplotlib.colors as mcolors
    from matplotlib.patches import Rectangle
    from mpl_toolkits.axes_grid1 import make_axes_locatable
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


class SARPlotter:
    """
    Creates visualizations for SAR data and analysis results.
    """
    
    # Color schemes optimized for SAR data
    COLORMAPS = {
        "intensity": "gray",
        "phase": "twilight",
        "change": "RdBu_r",
        "quality": "RdYlGn",
        "artifact": "hot"
    }
    
    def __init__(
        self,
        output_dir: Path | str | None = None,
        style: str = "dark",
        dpi: int = 150
    ):
        """
        Initialize plotter.
        
        Args:
            output_dir: Directory for saving plots
            style: Plot style ('dark', 'light', 'publication')
            dpi: Resolution for saved figures
        """
        if not HAS_MATPLOTLIB:
            raise ImportError("matplotlib required for plotting")
        
        self.output_dir = Path(output_dir) if output_dir else None
        if self.output_dir:
            self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.dpi = dpi
        self._setup_style(style)
    
    def _setup_style(self, style: str) -> None:
        """Configure matplotlib style."""
        if style == "dark":
            plt.style.use('dark_background')
            self.bg_color = '#0f172a'
            self.text_color = '#f1f5f9'
            self.grid_color = '#334155'
        elif style == "light":
            plt.style.use('seaborn-v0_8-whitegrid')
            self.bg_color = '#ffffff'
            self.text_color = '#1e293b'
            self.grid_color = '#e2e8f0'
        else:  # publication
            plt.style.use('seaborn-v0_8-paper')
            self.bg_color = '#ffffff'
            self.text_color = '#000000'
            self.grid_color = '#cccccc'
    
    def plot_intensity(
        self,
        data: np.ndarray,
        title: str = "SAR Intensity",
        vmin: float | None = None,
        vmax: float | None = None,
        colorbar: bool = True,
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot SAR intensity image.
        
        Args:
            data: SAR intensity data
            title: Plot title
            vmin, vmax: Color scale limits
            colorbar: Whether to show colorbar
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        # Convert to dB for display
        epsilon = 1e-10
        data_db = 10 * np.log10(np.abs(data) + epsilon)
        
        # Auto-scale if not specified
        if vmin is None:
            vmin = np.percentile(data_db[np.isfinite(data_db)], 2)
        if vmax is None:
            vmax = np.percentile(data_db[np.isfinite(data_db)], 98)
        
        fig, ax = plt.subplots(figsize=(10, 8))
        
        im = ax.imshow(data_db, cmap='gray', vmin=vmin, vmax=vmax)
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('Range (pixels)')
        ax.set_ylabel('Azimuth (pixels)')
        
        if colorbar:
            divider = make_axes_locatable(ax)
            cax = divider.append_axes("right", size="3%", pad=0.1)
            cbar = plt.colorbar(im, cax=cax)
            cbar.set_label('Intensity (dB)')
        
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
            logger.info(f"Saved intensity plot: {save_path}")
        
        return fig
    
    def plot_histogram(
        self,
        data: np.ndarray,
        title: str = "Intensity Distribution",
        bins: int = 256,
        log_scale: bool = True,
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot intensity histogram.
        
        Args:
            data: SAR data
            title: Plot title
            bins: Number of histogram bins
            log_scale: Use logarithmic y-axis
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        # Convert to dB
        epsilon = 1e-10
        valid_data = data[np.isfinite(data) & (data > 0)]
        data_db = 10 * np.log10(valid_data + epsilon)
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        ax.hist(data_db, bins=bins, color='#3b82f6', alpha=0.7, edgecolor='none')
        
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('Intensity (dB)')
        ax.set_ylabel('Pixel Count')
        
        if log_scale:
            ax.set_yscale('log')
        
        # Add statistics
        mean_db = np.mean(data_db)
        std_db = np.std(data_db)
        
        stats_text = f'Mean: {mean_db:.2f} dB\nStd: {std_db:.2f} dB'
        ax.text(0.95, 0.95, stats_text, transform=ax.transAxes,
                fontsize=10, verticalalignment='top', horizontalalignment='right',
                bbox=dict(boxstyle='round', facecolor='#1e293b', alpha=0.8))
        
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig
    
    def plot_change_map(
        self,
        change_map: np.ndarray,
        title: str = "Change Detection Result",
        threshold: float | None = None,
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot change detection results.
        
        Args:
            change_map: Change magnitude map
            title: Plot title
            threshold: Threshold value to show
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        
        # Change magnitude
        vmax = np.percentile(np.abs(change_map[np.isfinite(change_map)]), 98)
        im1 = axes[0].imshow(change_map, cmap='RdBu_r', vmin=-vmax, vmax=vmax)
        axes[0].set_title('Change Magnitude', fontsize=12)
        plt.colorbar(im1, ax=axes[0], label='Log Ratio')
        
        # Binary change mask
        if threshold:
            change_mask = np.abs(change_map) > threshold
            im2 = axes[1].imshow(change_mask, cmap='Reds', vmin=0, vmax=1)
            axes[1].set_title(f'Change Mask (threshold={threshold:.2f})', fontsize=12)
        else:
            # Auto threshold
            threshold = np.percentile(np.abs(change_map[np.isfinite(change_map)]), 95)
            change_mask = np.abs(change_map) > threshold
            im2 = axes[1].imshow(change_mask, cmap='Reds', vmin=0, vmax=1)
            axes[1].set_title(f'Change Mask (auto threshold={threshold:.2f})', fontsize=12)
        
        for ax in axes:
            ax.set_xlabel('Range (pixels)')
            ax.set_ylabel('Azimuth (pixels)')
        
        fig.suptitle(title, fontsize=14, fontweight='bold')
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig
    
    def plot_quality_dashboard(
        self,
        metrics: dict,
        title: str = "Quality Assessment Dashboard",
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Create a quality metrics dashboard.
        
        Args:
            metrics: Quality metrics dictionary
            title: Dashboard title
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        fig = plt.figure(figsize=(14, 10))
        
        # Quality score gauge
        ax1 = fig.add_subplot(2, 3, 1)
        self._plot_gauge(ax1, metrics.get('overall', {}).get('quality_score', 0), 'Quality Score')
        
        # Data quality metrics
        ax2 = fig.add_subplot(2, 3, 2)
        data_quality = metrics.get('data_quality', {})
        labels = ['Valid', 'Missing', 'Saturated', 'NoData']
        values = [
            data_quality.get('valid_pixel_percent', 0),
            data_quality.get('missing_pixel_percent', 0),
            data_quality.get('saturated_pixel_percent', 0),
            data_quality.get('nodata_pixel_percent', 0)
        ]
        colors = ['#22c55e', '#ef4444', '#eab308', '#94a3b8']
        ax2.pie([v for v in values if v > 0], labels=[l for l, v in zip(labels, values) if v > 0],
                colors=[c for c, v in zip(colors, values) if v > 0], autopct='%1.1f%%')
        ax2.set_title('Data Quality', fontsize=12)
        
        # Radiometric metrics bar chart
        ax3 = fig.add_subplot(2, 3, 3)
        radiometric = metrics.get('radiometric', {})
        rad_metrics = {
            'SNR (dB)': radiometric.get('signal_to_noise_db', 0),
            'Dynamic Range (dB)': radiometric.get('dynamic_range_db', 0),
            'NESZ (dB)': radiometric.get('noise_equivalent_sigma0_db', 0)
        }
        bars = ax3.barh(list(rad_metrics.keys()), list(rad_metrics.values()), color='#3b82f6')
        ax3.set_title('Radiometric Metrics', fontsize=12)
        ax3.set_xlabel('Value')
        
        # Statistical distribution
        ax4 = fig.add_subplot(2, 3, 4)
        stats = metrics.get('statistical', {})
        stat_metrics = ['skewness', 'kurtosis', 'coefficient_of_variation', 'histogram_entropy']
        stat_values = [stats.get(m, 0) for m in stat_metrics]
        ax4.bar(range(len(stat_metrics)), stat_values, color='#8b5cf6')
        ax4.set_xticks(range(len(stat_metrics)))
        ax4.set_xticklabels([m.replace('_', '\n') for m in stat_metrics], fontsize=8)
        ax4.set_title('Statistical Metrics', fontsize=12)
        
        # Artifact summary
        ax5 = fig.add_subplot(2, 3, 5)
        artifacts = metrics.get('artifacts', {})
        artifact_metrics = ['speckle_index', 'stripe_intensity', 'banding_severity']
        artifact_values = [artifacts.get(m, 0) for m in artifact_metrics]
        ax5.bar(range(len(artifact_metrics)), artifact_values, color='#f97316')
        ax5.set_xticks(range(len(artifact_metrics)))
        ax5.set_xticklabels([m.replace('_', '\n') for m in artifact_metrics], fontsize=8)
        ax5.set_title('Artifact Metrics', fontsize=12)
        ax5.set_ylabel('Severity')
        
        # Issues summary
        ax6 = fig.add_subplot(2, 3, 6)
        issues = metrics.get('issues', [])
        severity_counts = {'critical': 0, 'error': 0, 'warning': 0, 'info': 0}
        for issue in issues:
            sev = issue.get('severity', 'info')
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        
        colors_issues = ['#ef4444', '#f97316', '#eab308', '#3b82f6']
        ax6.bar(severity_counts.keys(), severity_counts.values(), color=colors_issues)
        ax6.set_title('Issues by Severity', fontsize=12)
        ax6.set_ylabel('Count')
        
        fig.suptitle(title, fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig
    
    def _plot_gauge(self, ax: plt.Axes, value: float, label: str) -> None:
        """Plot a gauge-style indicator."""
        # Create semi-circle gauge
        theta = np.linspace(0, np.pi, 100)
        
        # Background arc
        ax.plot(np.cos(theta), np.sin(theta), 'gray', linewidth=20, alpha=0.3)
        
        # Value arc
        value_theta = np.linspace(0, np.pi * value / 100, 50)
        color = '#22c55e' if value >= 70 else '#eab308' if value >= 50 else '#ef4444'
        ax.plot(np.cos(value_theta), np.sin(value_theta), color, linewidth=20)
        
        # Value text
        ax.text(0, 0, f'{value:.0f}', fontsize=24, fontweight='bold',
                ha='center', va='center')
        ax.text(0, -0.3, label, fontsize=10, ha='center', va='center')
        
        ax.set_xlim(-1.5, 1.5)
        ax.set_ylim(-0.5, 1.2)
        ax.set_aspect('equal')
        ax.axis('off')
    
    def plot_comparison(
        self,
        image1: np.ndarray,
        image2: np.ndarray,
        title1: str = "Image 1",
        title2: str = "Image 2",
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot side-by-side image comparison.
        
        Args:
            image1: First image
            image2: Second image
            title1, title2: Image titles
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        epsilon = 1e-10
        db1 = 10 * np.log10(np.abs(image1) + epsilon)
        db2 = 10 * np.log10(np.abs(image2) + epsilon)
        
        # Common color scale
        all_data = np.concatenate([db1.flatten(), db2.flatten()])
        all_data = all_data[np.isfinite(all_data)]
        vmin = np.percentile(all_data, 2)
        vmax = np.percentile(all_data, 98)
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        
        im1 = axes[0].imshow(db1, cmap='gray', vmin=vmin, vmax=vmax)
        axes[0].set_title(title1, fontsize=12)
        
        im2 = axes[1].imshow(db2, cmap='gray', vmin=vmin, vmax=vmax)
        axes[1].set_title(title2, fontsize=12)
        
        for ax in axes:
            ax.set_xlabel('Range (pixels)')
            ax.set_ylabel('Azimuth (pixels)')
        
        # Shared colorbar
        fig.colorbar(im2, ax=axes, label='Intensity (dB)', shrink=0.8)
        
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig
    
    def plot_artifacts(
        self,
        image: np.ndarray,
        artifacts: list[dict],
        title: str = "Detected Artifacts",
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot image with artifact annotations.
        
        Args:
            image: SAR image
            artifacts: List of artifact dictionaries with location info
            title: Plot title
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        epsilon = 1e-10
        image_db = 10 * np.log10(np.abs(image) + epsilon)
        
        fig, ax = plt.subplots(figsize=(12, 10))
        
        vmin = np.percentile(image_db[np.isfinite(image_db)], 2)
        vmax = np.percentile(image_db[np.isfinite(image_db)], 98)
        
        ax.imshow(image_db, cmap='gray', vmin=vmin, vmax=vmax)
        
        # Color map for artifact types
        colors = {
            'sidelobe': '#ef4444',
            'range_ambiguity': '#f97316',
            'azimuth_ambiguity': '#eab308',
            'rfi': '#22c55e',
            'stripe': '#3b82f6',
            'banding': '#8b5cf6',
            'scalloping': '#ec4899'
        }
        
        for artifact in artifacts[:50]:  # Limit annotations
            loc = artifact.get('location', ())
            atype = artifact.get('type', 'unknown')
            color = colors.get(atype, '#ffffff')
            
            if len(loc) == 4:
                # Rectangle
                min_r, min_c, max_r, max_c = loc
                rect = Rectangle(
                    (min_c, min_r), max_c - min_c, max_r - min_r,
                    fill=False, edgecolor=color, linewidth=2
                )
                ax.add_patch(rect)
            elif len(loc) == 2:
                # Point
                ax.plot(loc[1], loc[0], 'o', color=color, markersize=10)
        
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('Range (pixels)')
        ax.set_ylabel('Azimuth (pixels)')
        
        # Legend
        legend_elements = [
            plt.Line2D([0], [0], color=c, linewidth=2, label=t.replace('_', ' ').title())
            for t, c in colors.items()
        ]
        ax.legend(handles=legend_elements, loc='upper right')
        
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig
    
    def plot_profile(
        self,
        data: np.ndarray,
        direction: str = "range",
        row_col: int | None = None,
        title: str = "Intensity Profile",
        save_path: Path | str | None = None
    ) -> plt.Figure:
        """
        Plot intensity profile along range or azimuth.
        
        Args:
            data: SAR image
            direction: 'range' or 'azimuth'
            row_col: Specific row/column to plot (None for average)
            title: Plot title
            save_path: Path to save figure
        
        Returns:
            Matplotlib figure
        """
        epsilon = 1e-10
        data_db = 10 * np.log10(np.abs(data) + epsilon)
        
        fig, ax = plt.subplots(figsize=(12, 4))
        
        if direction == "range":
            if row_col is not None:
                profile = data_db[row_col, :]
                label = f"Row {row_col}"
            else:
                profile = np.mean(data_db, axis=0)
                label = "Average"
            xlabel = "Range (pixels)"
        else:
            if row_col is not None:
                profile = data_db[:, row_col]
                label = f"Column {row_col}"
            else:
                profile = np.mean(data_db, axis=1)
                label = "Average"
            xlabel = "Azimuth (pixels)"
        
        ax.plot(profile, color='#3b82f6', linewidth=1, label=label)
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel(xlabel)
        ax.set_ylabel('Intensity (dB)')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            fig.savefig(save_path, dpi=self.dpi, bbox_inches='tight')
        
        return fig

