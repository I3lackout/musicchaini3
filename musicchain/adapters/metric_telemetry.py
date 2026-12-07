"""Metric Telemetry - Hash latency, throughput, memory optimization.

This implements high-performance metric telemetry:
- Real-time performance monitoring
- Hash latency tracking
- Throughput measurement
- Memory usage monitoring
- Performance alerts and reporting

Performance impact: HUGE
- Monitoring: Real-time performance insights
- Optimization: Data-driven performance tuning
- Alerting: Proactive performance issue detection
- Analysis: Historical performance trends
"""

import logging
import time
import psutil
import threading
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import json

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetric:
    """Individual performance metric."""
    __slots__ = ('metric_name', 'value', 'unit', 'timestamp', 'tags')
    
    metric_name: str
    value: float
    unit: str
    timestamp: datetime
    tags: Dict[str, str]


@dataclass
class PerformanceAlert:
    """Performance alert definition."""
    __slots__ = ('alert_id', 'metric_name', 'threshold', 'condition', 'message', 'severity', 'triggered_at')
    
    alert_id: str
    metric_name: str
    threshold: float
    condition: str  # gt, lt, eq
    message: str
    severity: str  # info, warning, error, critical
    triggered_at: datetime


@dataclass
class TelemetryMetrics:
    """Telemetry system performance metrics."""
    __slots__ = ('total_metrics', 'total_alerts', 'avg_collection_time', 'memory_usage_mb', 'active_monitors')
    
    total_metrics: int = 0
    total_alerts: int = 0
    avg_collection_time: float = 0.0
    memory_usage_mb: float = 0.0
    active_monitors: int = 0


class MetricTelemetryEngine:
    """
    High-performance metric telemetry engine.
    
    Provides comprehensive performance monitoring
    with real-time metrics and alerting.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize metric telemetry engine.
        
        Args:
            config: Configuration for telemetry
        """
        self.config = config or {}
        
        # Telemetry configuration
        self.collection_interval = self.config.get("collection_interval", 1.0)  # seconds
        self.retention_period = self.config.get("retention_period", 86400)  # 24 hours
        self.max_metrics = self.config.get("max_metrics", 10000)
        self.alerting_enabled = self.config.get("alerting_enabled", True)
        self.memory_monitoring = self.config.get("memory_monitoring", True)
        
        # Metrics storage
        self.metrics: List[PerformanceMetric] = []
        self.alerts: List[PerformanceAlert] = []
        self.alert_rules: Dict[str, Dict[str, Any]] = {}
        
        # Performance tracking
        self.telemetry_metrics = TelemetryMetrics()
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Monitoring threads
        self.monitoring_active = False
        self.monitoring_thread = None
        
        # Initialize default alert rules
        self._initialize_default_alerts()
        
        logger.info(f"Initialized metric telemetry engine with interval={self.collection_interval}s")
    
    def start_monitoring(self) -> None:
        """Start performance monitoring."""
        try:
            with self.lock:
                if self.monitoring_active:
                    return
                
                self.monitoring_active = True
                self.telemetry_metrics.active_monitors += 1
                
                # Start monitoring thread
                self.monitoring_thread = threading.Thread(
                    target=self._monitoring_loop,
                    daemon=True
                )
                self.monitoring_thread.start()
            
            logger.info("Started performance monitoring")
            
        except Exception as e:
            logger.error(f"Failed to start monitoring: {e}")
            raise
    
    def stop_monitoring(self) -> None:
        """Stop performance monitoring."""
        try:
            with self.lock:
                if not self.monitoring_active:
                    return
                
                self.monitoring_active = False
                self.telemetry_metrics.active_monitors -= 1
                
                # Stop monitoring thread
                if self.monitoring_thread:
                    self.monitoring_thread.join(timeout=5)
            
            logger.info("Stopped performance monitoring")
            
        except Exception as e:
            logger.error(f"Failed to stop monitoring: {e}")
    
    def record_metric(
        self,
        metric_name: str,
        value: float,
        unit: str = "ms",
        tags: Optional[Dict[str, str]] = None
    ) -> None:
        """
        Record a performance metric.
        
        Args:
            metric_name: Name of the metric
            value: Metric value
            unit: Unit of measurement
            tags: Optional metric tags
        """
        try:
            start_time = time.time()
            
            metric = PerformanceMetric(
                metric_name=metric_name,
                value=value,
                unit=unit,
                timestamp=datetime.utcnow(),
                tags=tags or {}
            )
            
            with self.lock:
                self.metrics.append(metric)
                self.telemetry_metrics.total_metrics += 1
                
                # Cleanup old metrics
                self._cleanup_old_metrics()
                
                # Check for alerts
                if self.alerting_enabled:
                    self._check_alerts(metric)
            
            # Update performance metrics
            end_time = time.time()
            self.telemetry_metrics.avg_collection_time = (
                (self.telemetry_metrics.avg_collection_time * (self.telemetry_metrics.total_metrics - 1) + 
                 (end_time - start_time)) / self.telemetry_metrics.total_metrics
            )
            
            logger.debug(f"Recorded metric {metric_name}: {value} {unit}")
            
        except Exception as e:
            logger.error(f"Failed to record metric: {e}")
    
    def record_hash_latency(self, operation: str, latency_ms: float, hash_size: int) -> None:
        """
        Record hash operation latency.
        
        Args:
            operation: Hash operation performed
            latency_ms: Latency in milliseconds
            hash_size: Size of data hashed
        """
        self.record_metric(
            metric_name=f"hash_latency_{operation}",
            value=latency_ms,
            unit="ms",
            tags={
                "operation": operation,
                "hash_size": str(hash_size),
                "throughput_mbps": str((hash_size * 8) / (1024 * 1024) / max(latency_ms / 1000, 1))
            }
        )
    
    def record_throughput(
        self,
        operation: str,
        bytes_processed: int,
        duration_ms: float
    ) -> None:
        """
        Record operation throughput.
        
        Args:
            operation: Operation performed
            bytes_processed: Bytes processed
            duration_ms: Duration in milliseconds
        """
        throughput_mbps = (bytes_processed * 8) / (1024 * 1024) / max(duration_ms / 1000, 1)
        
        self.record_metric(
            metric_name=f"throughput_{operation}",
            value=throughput_mbps,
            unit="mbps",
            tags={
                "operation": operation,
                "bytes_processed": str(bytes_processed),
                "duration_ms": str(duration_ms)
            }
        )
    
    def record_memory_usage(self) -> None:
        """Record current memory usage."""
        try:
            if not self.memory_monitoring:
                return
            
            process = psutil.Process()
            memory_info = process.memory_info()
            
            # Memory in MB
            memory_mb = memory_info.rss / (1024 * 1024)
            
            self.record_metric(
                metric_name="memory_usage",
                value=memory_mb,
                unit="mb",
                tags={
                    "process_name": process.name(),
                    "memory_percent": str(process.memory_percent())
                }
            )
            
            with self.lock:
                self.telemetry_metrics.memory_usage_mb = memory_mb
            
        except Exception as e:
            logger.error(f"Failed to record memory usage: {e}")
    
    def get_metrics_summary(
        self,
        metric_name: Optional[str] = None,
        time_range_minutes: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get metrics summary.
        
        Args:
            metric_name: Optional metric name filter
            time_range_minutes: Optional time range in minutes
            
        Returns:
            Metrics summary
        """
        try:
            with self.lock:
                # Filter metrics
                filtered_metrics = self.metrics
                
                if metric_name:
                    filtered_metrics = [
                        m for m in filtered_metrics
                        if m.metric_name == metric_name
                    ]
                
                if time_range_minutes:
                    cutoff_time = datetime.utcnow() - timedelta(minutes=time_range_minutes)
                    filtered_metrics = [
                        m for m in filtered_metrics
                        if m.timestamp >= cutoff_time
                    ]
                
                if not filtered_metrics:
                    return {
                        'metric_count': 0,
                        'time_range_minutes': time_range_minutes,
                        'metric_name': metric_name
                    }
                
                # Calculate statistics
                values = [m.value for m in filtered_metrics]
                
                return {
                    'metric_count': len(filtered_metrics),
                    'time_range_minutes': time_range_minutes,
                    'metric_name': metric_name,
                    'min_value': min(values),
                    'max_value': max(values),
                    'avg_value': sum(values) / len(values),
                    'median_value': sorted(values)[len(values) // 2],
                    'std_deviation': self._calculate_std_deviation(values),
                    'latest_value': filtered_metrics[-1].value,
                    'latest_timestamp': filtered_metrics[-1].timestamp.isoformat(),
                    'unit': filtered_metrics[0].unit
                }
                
        except Exception as e:
            logger.error(f"Failed to get metrics summary: {e}")
            return {
                'error': str(e)
            }
    
    def get_alerts_summary(self, severity: Optional[str] = None) -> Dict[str, Any]:
        """
        Get alerts summary.
        
        Args:
            severity: Optional severity filter
            
        Returns:
            Alerts summary
        """
        try:
            with self.lock:
                filtered_alerts = self.alerts
                
                if severity:
                    filtered_alerts = [
                        a for a in filtered_alerts
                        if a.severity == severity
                    ]
                
                # Group alerts by severity
                severity_counts = {}
                for alert in filtered_alerts:
                    severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
                
                return {
                    'total_alerts': len(filtered_alerts),
                    'severity_counts': severity_counts,
                    'recent_alerts': [
                        asdict(a) for a in filtered_alerts[-10:]  # Last 10 alerts
                    ],
                    'alert_rules_count': len(self.alert_rules),
                    'severity_filter': severity
                }
                
        except Exception as e:
            logger.error(f"Failed to get alerts summary: {e}")
            return {
                'error': str(e)
            }
    
    def add_alert_rule(
        self,
        metric_name: str,
        threshold: float,
        condition: str = "gt",
        severity: str = "warning",
        message: Optional[str] = None
    ) -> str:
        """
        Add alert rule.
        
        Args:
            metric_name: Metric to monitor
            threshold: Alert threshold
            condition: Alert condition (gt, lt, eq)
            severity: Alert severity
            message: Optional alert message
            
        Returns:
            Alert rule ID
        """
        try:
            rule_id = f"rule_{metric_name}_{int(time.time())}"
            
            self.alert_rules[rule_id] = {
                'metric_name': metric_name,
                'threshold': threshold,
                'condition': condition,
                'severity': severity,
                'message': message or f"{metric_name} {condition} {threshold}"
            }
            
            logger.info(f"Added alert rule: {rule_id}")
            
            return rule_id
            
        except Exception as e:
            logger.error(f"Failed to add alert rule: {e}")
            raise
    
    def get_telemetry_statistics(self) -> Dict[str, Any]:
        """
        Get telemetry system statistics.
        
        Returns:
            Telemetry statistics
        """
        try:
            with self.lock:
                return {
                    'total_metrics': self.telemetry_metrics.total_metrics,
                    'total_alerts': self.telemetry_metrics.total_alerts,
                    'avg_collection_time_ms': self.telemetry_metrics.avg_collection_time * 1000,
                    'memory_usage_mb': self.telemetry_metrics.memory_usage_mb,
                    'active_monitors': self.telemetry_metrics.active_monitors,
                    'collection_interval_s': self.collection_interval,
                    'retention_period_hours': self.retention_period / 3600,
                    'max_metrics': self.max_metrics,
                    'alerting_enabled': self.alerting_enabled,
                    'alert_rules_count': len(self.alert_rules),
                    'monitoring_active': self.monitoring_active,
                    'statistics_timestamp': datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get telemetry statistics: {e}")
            return {
                'error': str(e),
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
    
    def export_metrics(
        self,
        format: str = "json",
        time_range_hours: Optional[int] = None
    ) -> str:
        """
        Export metrics data.
        
        Args:
            format: Export format (json, csv)
            time_range_hours: Optional time range in hours
            
        Returns:
            Exported data
        """
        try:
            with self.lock:
                # Filter metrics by time range
                export_metrics = self.metrics
                
                if time_range_hours:
                    cutoff_time = datetime.utcnow() - timedelta(hours=time_range_hours)
                    export_metrics = [
                        m for m in export_metrics
                        if m.timestamp >= cutoff_time
                    ]
                
                # Export in requested format
                if format == "json":
                    return json.dumps([asdict(m) for m in export_metrics], indent=2)
                elif format == "csv":
                    # Simple CSV export
                    lines = ["metric_name,value,unit,timestamp,tags"]
                    for metric in export_metrics:
                        tags_json = json.dumps(metric.tags)
                        lines.append(f"{metric.metric_name},{metric.value},{metric.unit},{metric.timestamp.isoformat()},{tags_json}")
                    return "\n".join(lines)
                else:
                    raise ValueError(f"Unsupported export format: {format}")
                
        except Exception as e:
            logger.error(f"Failed to export metrics: {e}")
            raise
    
    def reset_metrics(self) -> None:
        """Reset all metrics and alerts."""
        try:
            with self.lock:
                self.metrics.clear()
                self.alerts.clear()
                self.telemetry_metrics = TelemetryMetrics()
            
            logger.info("Reset all metrics and alerts")
            
        except Exception as e:
            logger.error(f"Failed to reset metrics: {e}")
    
    def _monitoring_loop(self) -> None:
        """Main monitoring loop."""
        try:
            while self.monitoring_active:
                # Record memory usage
                self.record_memory_usage()
                
                # Sleep for next collection
                time.sleep(self.collection_interval)
                
        except Exception as e:
            logger.error(f"Error in monitoring loop: {e}")
    
    def _cleanup_old_metrics(self) -> None:
        """Cleanup old metrics beyond retention period."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(seconds=self.retention_period)
            
            # Remove old metrics
            original_count = len(self.metrics)
            self.metrics = [
                m for m in self.metrics
                if m.timestamp >= cutoff_time
            ]
            
            # Remove old alerts
            original_alert_count = len(self.alerts)
            self.alerts = [
                a for a in self.alerts
                if a.triggered_at >= cutoff_time
            ]
            
            # Enforce max metrics limit
            if len(self.metrics) > self.max_metrics:
                # Keep newest metrics
                self.metrics = sorted(self.metrics, key=lambda m: m.timestamp)[-self.max_metrics:]
            
            removed_metrics = original_count - len(self.metrics)
            removed_alerts = original_alert_count - len(self.alerts)
            
            if removed_metrics > 0 or removed_alerts > 0:
                logger.debug(f"Cleaned up {removed_metrics} metrics and {removed_alerts} alerts")
            
        except Exception as e:
            logger.error(f"Failed to cleanup old metrics: {e}")
    
    def _check_alerts(self, metric: PerformanceMetric) -> None:
        """Check if metric triggers any alerts."""
        try:
            for rule_id, rule in self.alert_rules.items():
                if rule['metric_name'] != metric.metric_name:
                    continue
                
                # Check alert condition
                triggered = False
                if rule['condition'] == 'gt' and metric.value > rule['threshold']:
                    triggered = True
                elif rule['condition'] == 'lt' and metric.value < rule['threshold']:
                    triggered = True
                elif rule['condition'] == 'eq' and metric.value == rule['threshold']:
                    triggered = True
                
                if triggered:
                    alert = PerformanceAlert(
                        alert_id=f"alert_{int(time.time())}",
                        metric_name=metric.metric_name,
                        threshold=rule['threshold'],
                        condition=rule['condition'],
                        message=rule['message'],
                        severity=rule['severity'],
                        triggered_at=datetime.utcnow()
                    )
                    
                    self.alerts.append(alert)
                    self.telemetry_metrics.total_alerts += 1
                    
                    logger.warning(f"Alert triggered: {alert.message}")
            
        except Exception as e:
            logger.error(f"Failed to check alerts: {e}")
    
    def _calculate_std_deviation(self, values: List[float]) -> float:
        """Calculate standard deviation."""
        try:
            if len(values) < 2:
                return 0.0
            
            mean = sum(values) / len(values)
            variance = sum((x - mean) ** 2 for x in values) / len(values)
            return variance ** 0.5
            
        except Exception:
            return 0.0
    
    def _initialize_default_alerts(self) -> None:
        """Initialize default alert rules."""
        try:
            # Hash latency alerts
            self.add_alert_rule("hash_latency_sha256", 100.0, "gt", "warning", "SHA256 hash latency > 100ms")
            self.add_alert_rule("hash_latency_blake3", 50.0, "gt", "warning", "BLAKE3 hash latency > 50ms")
            
            # Memory usage alerts
            self.add_alert_rule("memory_usage", 1024.0, "gt", "error", "Memory usage > 1GB")
            self.add_alert_rule("memory_usage", 2048.0, "gt", "critical", "Memory usage > 2GB")
            
            # Throughput alerts
            self.add_alert_rule("throughput_sign", 10.0, "lt", "warning", "Signature throughput < 10 MB/s")
            
            logger.info(f"Initialized {len(self.alert_rules)} default alert rules")
            
        except Exception as e:
            logger.error(f"Failed to initialize default alerts: {e}")


def create_metric_telemetry_engine(config: Optional[Dict[str, Any]] = None) -> MetricTelemetryEngine:
    """
    Convenience function to create metric telemetry engine.
    
    Args:
        config: Configuration for telemetry
        
    Returns:
        Initialized telemetry engine
    """
    return MetricTelemetryEngine(config)


def record_hash_latency(
    engine: MetricTelemetryEngine,
    operation: str,
    latency_ms: float,
    hash_size: int,
    config: Optional[Dict[str, Any]] = None
) -> None:
    """
    Convenience function to record hash latency.
    
    Args:
        engine: Metric telemetry engine
        operation: Hash operation performed
        latency_ms: Latency in milliseconds
        hash_size: Size of data hashed
        config: Configuration for telemetry
    """
    if not config:
        config = {}
    temp_engine = create_metric_telemetry_engine(config)
    temp_engine.record_hash_latency(operation, latency_ms, hash_size)
