"""
Report Templates.

HTML and Markdown templates for QA reports.
"""

from datetime import datetime
from typing import Any

from jinja2 import Environment, BaseLoader


class ReportTemplate:
    """
    Template renderer for QA reports.
    """
    
    HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ report.report_title }}</title>
    <style>
        :root {
            --bg-primary: #0f172a;
            --bg-secondary: #1e293b;
            --bg-card: #334155;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --accent-blue: #3b82f6;
            --accent-green: #22c55e;
            --accent-yellow: #eab308;
            --accent-red: #ef4444;
            --border-color: #475569;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'JetBrains Mono', 'Fira Code', monospace;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
            padding: 2rem;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        
        header {
            background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-card) 100%);
            border-radius: 12px;
            padding: 2rem;
            margin-bottom: 2rem;
            border: 1px solid var(--border-color);
        }
        
        h1 {
            font-size: 1.75rem;
            color: var(--text-primary);
            margin-bottom: 0.5rem;
        }
        
        .report-meta {
            display: flex;
            gap: 2rem;
            flex-wrap: wrap;
            margin-top: 1rem;
            font-size: 0.875rem;
            color: var(--text-secondary);
        }
        
        .status-badge {
            display: inline-flex;
            align-items: center;
            padding: 0.5rem 1rem;
            border-radius: 9999px;
            font-weight: 600;
            font-size: 0.875rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        
        .status-passed { background: rgba(34, 197, 94, 0.2); color: var(--accent-green); border: 1px solid var(--accent-green); }
        .status-warning { background: rgba(234, 179, 8, 0.2); color: var(--accent-yellow); border: 1px solid var(--accent-yellow); }
        .status-failed { background: rgba(239, 68, 68, 0.2); color: var(--accent-red); border: 1px solid var(--accent-red); }
        .status-pending { background: rgba(59, 130, 246, 0.2); color: var(--accent-blue); border: 1px solid var(--accent-blue); }
        
        .quality-score {
            font-size: 3rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-green));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }
        
        .section {
            background: var(--bg-secondary);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            border: 1px solid var(--border-color);
        }
        
        .section h2 {
            font-size: 1.25rem;
            margin-bottom: 1rem;
            color: var(--accent-blue);
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }
        
        .section h2::before {
            content: "▸";
            color: var(--accent-green);
        }
        
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
        }
        
        .metric-card {
            background: var(--bg-card);
            border-radius: 8px;
            padding: 1rem;
            border: 1px solid var(--border-color);
        }
        
        .metric-label {
            font-size: 0.75rem;
            text-transform: uppercase;
            color: var(--text-secondary);
            letter-spacing: 0.05em;
        }
        
        .metric-value {
            font-size: 1.5rem;
            font-weight: 600;
            color: var(--text-primary);
            margin-top: 0.25rem;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 1rem;
        }
        
        th, td {
            padding: 0.75rem 1rem;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }
        
        th {
            background: var(--bg-card);
            color: var(--text-secondary);
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        
        tr:hover {
            background: rgba(59, 130, 246, 0.1);
        }
        
        .issue-item {
            background: var(--bg-card);
            border-radius: 8px;
            padding: 1rem;
            margin-bottom: 0.75rem;
            border-left: 4px solid;
        }
        
        .issue-critical { border-color: var(--accent-red); }
        .issue-error { border-color: var(--accent-red); }
        .issue-warning { border-color: var(--accent-yellow); }
        .issue-info { border-color: var(--accent-blue); }
        
        .issue-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.5rem;
        }
        
        .issue-severity {
            font-size: 0.75rem;
            text-transform: uppercase;
            font-weight: 600;
        }
        
        .findings-list {
            list-style: none;
        }
        
        .findings-list li {
            padding: 0.5rem 0;
            padding-left: 1.5rem;
            position: relative;
        }
        
        .findings-list li::before {
            content: "●";
            position: absolute;
            left: 0;
            color: var(--accent-green);
        }
        
        .recommendations-list li::before {
            content: "→";
            color: var(--accent-blue);
        }
        
        .summary-box {
            background: linear-gradient(135deg, rgba(59, 130, 246, 0.1) 0%, rgba(34, 197, 94, 0.1) 100%);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 2rem;
            border: 1px solid var(--accent-blue);
        }
        
        .summary-box p {
            font-size: 1.1rem;
            line-height: 1.8;
        }
        
        footer {
            text-align: center;
            padding: 2rem;
            color: var(--text-secondary);
            font-size: 0.875rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 1rem;">
                <div>
                    <h1>{{ report.report_title }}</h1>
                    <div class="report-meta">
                        <span>Report ID: {{ report.report_id }}</span>
                        <span>Product: {{ report.product_id }}</span>
                        <span>Generated: {{ report.created_at.strftime('%Y-%m-%d %H:%M UTC') }}</span>
                    </div>
                </div>
                <div style="text-align: right;">
                    <div class="quality-score">{{ "%.0f"|format(report.quality_score) }}</div>
                    <div style="margin-top: 0.5rem;">
                        <span class="status-badge status-{{ report.overall_status }}">{{ report.overall_status }}</span>
                    </div>
                </div>
            </div>
        </header>
        
        <div class="summary-box">
            <p>{{ report.summary }}</p>
        </div>
        
        {% if report.key_findings %}
        <div class="section">
            <h2>Key Findings</h2>
            <ul class="findings-list">
            {% for finding in report.key_findings %}
                <li>{{ finding }}</li>
            {% endfor %}
            </ul>
        </div>
        {% endif %}
        
        {% if report.recommendations %}
        <div class="section">
            <h2>Recommendations</h2>
            <ul class="findings-list recommendations-list">
            {% for rec in report.recommendations %}
                <li>{{ rec }}</li>
            {% endfor %}
            </ul>
        </div>
        {% endif %}
        
        {% for section in report.sections %}
        <div class="section">
            <h2>{{ section.title }}</h2>
            
            {% if section.section_type == 'metrics' %}
                {% if section.content is mapping %}
                    {% for category, metrics in section.content.items() %}
                        {% if metrics is mapping %}
                        <h3 style="color: var(--text-secondary); font-size: 0.875rem; margin: 1rem 0 0.5rem; text-transform: uppercase;">{{ category }}</h3>
                        <div class="metrics-grid">
                            {% for key, value in metrics.items() %}
                            <div class="metric-card">
                                <div class="metric-label">{{ key.replace('_', ' ') }}</div>
                                <div class="metric-value">
                                    {% if value is number %}
                                        {{ "%.2f"|format(value) if value != value|int else value }}
                                    {% else %}
                                        {{ value }}
                                    {% endif %}
                                </div>
                            </div>
                            {% endfor %}
                        </div>
                        {% endif %}
                    {% endfor %}
                {% endif %}
            
            {% elif section.section_type == 'table' %}
                <table>
                    <thead>
                        <tr>
                            <th>Property</th>
                            <th>Value</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for key, value in section.content.items() %}
                        <tr>
                            <td>{{ key.replace('_', ' ').title() }}</td>
                            <td>{{ value }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            
            {% elif section.section_type == 'issues' %}
                {% if section.content.artifacts %}
                    {% for artifact in section.content.artifacts[:10] %}
                    <div class="issue-item issue-{{ 'warning' if artifact.severity < 0.5 else 'error' }}">
                        <div class="issue-header">
                            <strong>{{ artifact.type.replace('_', ' ').title() }}</strong>
                            <span class="issue-severity">Severity: {{ "%.0f"|format(artifact.severity * 100) }}%</span>
                        </div>
                        <p>{{ artifact.description }}</p>
                    </div>
                    {% endfor %}
                    {% if section.content.artifacts|length > 10 %}
                    <p style="color: var(--text-secondary); margin-top: 1rem;">
                        ... and {{ section.content.artifacts|length - 10 }} more artifacts
                    </p>
                    {% endif %}
                {% else %}
                    <p style="color: var(--accent-green);">✓ No significant artifacts detected</p>
                {% endif %}
            
            {% else %}
                <pre style="background: var(--bg-card); padding: 1rem; border-radius: 8px; overflow-x: auto;">{{ section.content | tojson(indent=2) if section.content is mapping else section.content }}</pre>
            {% endif %}
        </div>
        {% endfor %}
        
        <footer>
            <p>SAR Quality Assessment Report | Generated by SAR-QA Platform</p>
            <p>{{ report.analyst }} {% if report.organization %}| {{ report.organization }}{% endif %}</p>
        </footer>
    </div>
</body>
</html>'''

    MARKDOWN_TEMPLATE = '''# {{ report.report_title }}

**Report ID:** {{ report.report_id }}  
**Product ID:** {{ report.product_id }}  
**Generated:** {{ report.created_at.strftime('%Y-%m-%d %H:%M UTC') }}  
**Status:** {{ report.overall_status | upper }}  
**Quality Score:** {{ "%.1f"|format(report.quality_score) }}/100

---

## Executive Summary

{{ report.summary }}

{% if report.key_findings %}
## Key Findings

{% for finding in report.key_findings %}
- {{ finding }}
{% endfor %}
{% endif %}

{% if report.recommendations %}
## Recommendations

{% for rec in report.recommendations %}
- {{ rec }}
{% endfor %}
{% endif %}

---

{% for section in report.sections %}
## {{ section.title }}

{% if section.section_type == 'metrics' %}
{% if section.content is mapping %}
{% for category, metrics in section.content.items() %}
{% if metrics is mapping %}
### {{ category | title }}

| Metric | Value |
|--------|-------|
{% for key, value in metrics.items() %}
| {{ key.replace('_', ' ').title() }} | {{ "%.4f"|format(value) if value is number else value }} |
{% endfor %}

{% endif %}
{% endfor %}
{% endif %}

{% elif section.section_type == 'table' %}
| Property | Value |
|----------|-------|
{% for key, value in section.content.items() %}
| {{ key.replace('_', ' ').title() }} | {{ value }} |
{% endfor %}

{% elif section.section_type == 'issues' %}
{% if section.content.artifacts %}
{% for artifact in section.content.artifacts[:10] %}
### {{ artifact.type.replace('_', ' ').title() }}
- **Severity:** {{ "%.0f"|format(artifact.severity * 100) }}%
- **Confidence:** {{ "%.0f"|format(artifact.confidence * 100) }}%
- **Location:** {{ artifact.location }}
- {{ artifact.description }}

{% endfor %}
{% else %}
✓ No significant artifacts detected
{% endif %}

{% else %}
```json
{{ section.content | tojson(indent=2) if section.content is mapping else section.content }}
```
{% endif %}

{% endfor %}

---

*SAR Quality Assessment Report | Generated by SAR-QA Platform*  
*{{ report.analyst }}{% if report.organization %} | {{ report.organization }}{% endif %}*
'''

    def __init__(self):
        """Initialize template engine."""
        self.env = Environment(loader=BaseLoader())
        self.env.filters['tojson'] = lambda x, indent=2: __import__('json').dumps(x, indent=indent, default=str)
    
    def render_html(self, report) -> str:
        """Render report as HTML."""
        template = self.env.from_string(self.HTML_TEMPLATE)
        return template.render(report=report)
    
    def render_markdown(self, report) -> str:
        """Render report as Markdown."""
        template = self.env.from_string(self.MARKDOWN_TEMPLATE)
        return template.render(report=report)

