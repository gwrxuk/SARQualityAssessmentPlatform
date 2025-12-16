"""
Geospatial Map Generation.

Creates interactive maps and geospatial visualizations
for SAR imagery and analysis results.
"""

from pathlib import Path
from typing import Any
import numpy as np
from loguru import logger

try:
    import folium
    from folium import plugins
    HAS_FOLIUM = True
except ImportError:
    HAS_FOLIUM = False


class MapGenerator:
    """
    Generates interactive maps for SAR data visualization.
    
    Creates Leaflet-based maps with:
    - SAR imagery overlays
    - Change detection results
    - Artifact locations
    - Analysis results
    """
    
    def __init__(self, output_dir: Path | str | None = None):
        """
        Initialize map generator.
        
        Args:
            output_dir: Directory for saving maps
        """
        if not HAS_FOLIUM:
            logger.warning("folium not available - interactive maps disabled")
        
        self.output_dir = Path(output_dir) if output_dir else None
        if self.output_dir:
            self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def create_base_map(
        self,
        center: tuple[float, float] | None = None,
        zoom: int = 10,
        tiles: str = "CartoDB dark_matter"
    ) -> 'folium.Map':
        """
        Create base map.
        
        Args:
            center: Map center (lat, lon)
            zoom: Initial zoom level
            tiles: Tile layer
        
        Returns:
            Folium map object
        """
        if not HAS_FOLIUM:
            raise ImportError("folium required for map generation")
        
        if center is None:
            center = [0, 0]
        
        m = folium.Map(
            location=center,
            zoom_start=zoom,
            tiles=tiles
        )
        
        return m
    
    def add_footprint(
        self,
        m: 'folium.Map',
        footprint: list[tuple[float, float]],
        name: str = "SAR Footprint",
        color: str = "#3b82f6",
        fill: bool = True
    ) -> 'folium.Map':
        """
        Add SAR footprint polygon to map.
        
        Args:
            m: Folium map
            footprint: List of (lon, lat) coordinates
            name: Layer name
            color: Polygon color
            fill: Whether to fill polygon
        
        Returns:
            Updated map
        """
        if not footprint:
            return m
        
        # Convert to (lat, lon) for folium
        coords = [(lat, lon) for lon, lat in footprint]
        
        # Close polygon
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        
        folium.Polygon(
            locations=coords,
            color=color,
            fill=fill,
            fill_opacity=0.2,
            popup=name
        ).add_to(m)
        
        return m
    
    def add_change_regions(
        self,
        m: 'folium.Map',
        regions: list[dict],
        transform: Any = None
    ) -> 'folium.Map':
        """
        Add change detection regions to map.
        
        Args:
            m: Folium map
            regions: List of change region dictionaries
            transform: Affine transform for coordinate conversion
        
        Returns:
            Updated map
        """
        if not regions:
            return m
        
        for region in regions:
            # Get region centroid
            centroid = region.get('centroid', (0, 0))
            
            # Convert to geographic coordinates if transform provided
            if transform and hasattr(transform, '__mul__'):
                lon, lat = transform * (centroid[1], centroid[0])
            else:
                lat, lon = centroid[0], centroid[1]
            
            # Determine color based on change type
            change_type = region.get('change_type', 'mixed')
            color = {
                'increase': '#22c55e',
                'decrease': '#ef4444',
                'mixed': '#eab308'
            }.get(change_type, '#ffffff')
            
            # Create marker
            popup_html = f"""
            <b>Region {region.get('region_id', 'N/A')}</b><br>
            Type: {change_type}<br>
            Area: {region.get('area_meters', 0):.0f} m²<br>
            Magnitude: {region.get('mean_change_magnitude', 0):.3f}<br>
            Confidence: {region.get('confidence', 0):.1%}
            """
            
            folium.CircleMarker(
                location=[lat, lon],
                radius=10,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.7,
                popup=folium.Popup(popup_html, max_width=200)
            ).add_to(m)
        
        return m
    
    def add_artifacts(
        self,
        m: 'folium.Map',
        artifacts: list[dict],
        transform: Any = None
    ) -> 'folium.Map':
        """
        Add artifact locations to map.
        
        Args:
            m: Folium map
            artifacts: List of artifact dictionaries
            transform: Affine transform for coordinate conversion
        
        Returns:
            Updated map
        """
        if not artifacts:
            return m
        
        # Create feature group for artifacts
        artifact_group = folium.FeatureGroup(name="Artifacts")
        
        for artifact in artifacts[:100]:  # Limit for performance
            loc = artifact.get('location', ())
            
            if len(loc) >= 2:
                # Get center point
                if len(loc) == 4:
                    center_row = (loc[0] + loc[2]) / 2
                    center_col = (loc[1] + loc[3]) / 2
                else:
                    center_row, center_col = loc[0], loc[1]
                
                # Convert coordinates
                if transform and hasattr(transform, '__mul__'):
                    lon, lat = transform * (center_col, center_row)
                else:
                    lat, lon = center_row, center_col
                
                # Color by artifact type
                atype = artifact.get('type', 'unknown')
                colors = {
                    'sidelobe': '#ef4444',
                    'range_ambiguity': '#f97316',
                    'azimuth_ambiguity': '#eab308',
                    'rfi': '#22c55e',
                    'stripe': '#3b82f6',
                    'banding': '#8b5cf6'
                }
                color = colors.get(atype, '#ffffff')
                
                popup_html = f"""
                <b>{atype.replace('_', ' ').title()}</b><br>
                Severity: {artifact.get('severity', 0):.1%}<br>
                Confidence: {artifact.get('confidence', 0):.1%}
                """
                
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=5,
                    color=color,
                    fill=True,
                    fill_color=color,
                    fill_opacity=0.8,
                    popup=folium.Popup(popup_html, max_width=150)
                ).add_to(artifact_group)
        
        artifact_group.add_to(m)
        return m
    
    def add_gcps(
        self,
        m: 'folium.Map',
        gcps: list[dict]
    ) -> 'folium.Map':
        """
        Add Ground Control Points to map.
        
        Args:
            m: Folium map
            gcps: List of GCP dictionaries
        
        Returns:
            Updated map
        """
        if not gcps:
            return m
        
        gcp_group = folium.FeatureGroup(name="Ground Control Points")
        
        for gcp in gcps:
            lat = gcp.get('ground_y', 0)
            lon = gcp.get('ground_x', 0)
            
            residual = gcp.get('residual', 0)
            
            # Color by residual magnitude
            if residual < 5:
                color = '#22c55e'
            elif residual < 10:
                color = '#eab308'
            else:
                color = '#ef4444'
            
            popup_html = f"""
            <b>GCP: {gcp.get('id', 'N/A')}</b><br>
            Residual: {residual:.2f} m<br>
            X: {gcp.get('residual_x', 0):.2f} m<br>
            Y: {gcp.get('residual_y', 0):.2f} m
            """
            
            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=150),
                icon=folium.Icon(color='blue', icon='map-pin', prefix='fa')
            ).add_to(gcp_group)
            
            # Add residual vector
            if hasattr(gcp, 'residual_x') and hasattr(gcp, 'residual_y'):
                # Scale residuals for visibility
                scale = 0.0001
                end_lat = lat + gcp.get('residual_y', 0) * scale
                end_lon = lon + gcp.get('residual_x', 0) * scale
                
                folium.PolyLine(
                    locations=[[lat, lon], [end_lat, end_lon]],
                    color=color,
                    weight=2
                ).add_to(gcp_group)
        
        gcp_group.add_to(m)
        return m
    
    def add_layer_control(self, m: 'folium.Map') -> 'folium.Map':
        """Add layer control to map."""
        folium.LayerControl().add_to(m)
        return m
    
    def add_minimap(self, m: 'folium.Map') -> 'folium.Map':
        """Add minimap to map."""
        if HAS_FOLIUM:
            plugins.MiniMap().add_to(m)
        return m
    
    def add_fullscreen(self, m: 'folium.Map') -> 'folium.Map':
        """Add fullscreen control."""
        if HAS_FOLIUM:
            plugins.Fullscreen().add_to(m)
        return m
    
    def create_analysis_map(
        self,
        footprint: list[tuple[float, float]],
        change_regions: list[dict] | None = None,
        artifacts: list[dict] | None = None,
        gcps: list[dict] | None = None,
        title: str = "SAR Analysis Results"
    ) -> 'folium.Map':
        """
        Create complete analysis results map.
        
        Args:
            footprint: SAR footprint coordinates
            change_regions: Change detection regions
            artifacts: Detected artifacts
            gcps: Ground control points
            title: Map title
        
        Returns:
            Complete Folium map
        """
        # Calculate center from footprint
        if footprint:
            lons = [p[0] for p in footprint]
            lats = [p[1] for p in footprint]
            center = [np.mean(lats), np.mean(lons)]
        else:
            center = [0, 0]
        
        # Create base map
        m = self.create_base_map(center=center)
        
        # Add footprint
        self.add_footprint(m, footprint)
        
        # Add analysis results
        if change_regions:
            self.add_change_regions(m, change_regions)
        
        if artifacts:
            self.add_artifacts(m, artifacts)
        
        if gcps:
            self.add_gcps(m, gcps)
        
        # Add controls
        self.add_layer_control(m)
        self.add_minimap(m)
        self.add_fullscreen(m)
        
        # Add title
        title_html = f'''
        <div style="position: fixed; top: 10px; left: 50px; z-index: 9999;
             background-color: rgba(15, 23, 42, 0.9); padding: 10px 20px;
             border-radius: 8px; border: 1px solid #334155;">
            <h3 style="margin: 0; color: #f1f5f9; font-family: monospace;">{title}</h3>
        </div>
        '''
        m.get_root().html.add_child(folium.Element(title_html))
        
        return m
    
    def save_map(
        self,
        m: 'folium.Map',
        filename: str
    ) -> Path:
        """
        Save map to file.
        
        Args:
            m: Folium map
            filename: Output filename
        
        Returns:
            Path to saved file
        """
        if self.output_dir:
            output_path = self.output_dir / filename
        else:
            output_path = Path(filename)
        
        m.save(str(output_path))
        logger.info(f"Saved map: {output_path}")
        
        return output_path

