"""
Monitor Agent

Responsible for system monitoring, anomaly detection, and alert generation.
Continuously monitors system metrics and triggers the workflow when issues are detected.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import uuid

from langchain.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import HumanMessage, SystemMessage

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    Alert,
    MetricData,
    Severity,
    IncidentStatus,
)
from ..tools import SplunkTool, DatabaseTool
from ..config import Config

logger = logging.getLogger(__name__)


class MonitorAgent:
    """
    Monitor Agent for system monitoring and anomaly detection.
    
    Responsibilities:
    - Monitor system metrics (CPU, memory, disk, network)
    - Detect anomalies using statistical methods
    - Query logs for errors and warnings
    - Generate alerts when issues are detected
    - Determine severity of incidents
    """
    
    def __init__(self, config: Config, splunk_tool: SplunkTool, database_tool: DatabaseTool):
        """
        Initialize Monitor Agent.
        
        Args:
            config: System configuration
            splunk_tool: Splunk integration tool
            database_tool: Database health check tool
        """
        self.config = config
        self.splunk_tool = splunk_tool
        self.database_tool = database_tool
        self.llm = ChatOpenAI(
            model=config.openai.model,
            temperature=config.openai.temperature,
            openai_api_key=config.openai.api_key,
        )
        
        self.anomaly_threshold = config.monitoring.anomaly_threshold
        self.check_interval = config.monitoring.check_interval
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute monitoring agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Monitor Agent processing incident: {state.incident_id}")
        
        try:
            # Collect system metrics
            metrics = self._collect_metrics()
            state.metrics.extend(metrics)
            
            # Check for anomalies
            anomalies = self._detect_anomalies(metrics)
            
            # Query logs for errors
            error_info = self._check_logs()
            
            # Check database health
            db_health = self._check_database_health()
            
            # Analyze collected data and determine severity
            severity, alerts = self._analyze_and_create_alerts(
                metrics, anomalies, error_info, db_health
            )
            
            state.alerts.extend(alerts)
            state.severity = severity
            
            # Make decision on next steps
            decision = self._make_decision(state, alerts)
            state.add_decision(decision)
            
            # Update status
            if alerts:
                state.update_status(IncidentStatus.ANALYZING)
            
            logger.info(f"Monitor Agent completed. Found {len(alerts)} alerts. Severity: {severity}")
            
        except Exception as e:
            error_msg = f"Monitor Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.MONITOR,
                decision="error_occurred",
                reasoning=f"Error during monitoring: {str(e)}",
                confidence=0.0,
                next_agent=AgentType.COMMUNICATION,
            )
            state.add_decision(decision)
        
        return state
    
    def _collect_metrics(self) -> List[MetricData]:
        """
        Collect system metrics from Splunk.
        
        Returns:
            List of metric data points
        """
        logger.info("Collecting system metrics")
        metrics = []
        
        try:
            # Get metrics from Splunk
            result = self.splunk_tool._run(
                action="get_metrics",
                earliest_time="-5m",
                latest_time="now",
            )
            
            if result.get("success") and result.get("metrics"):
                for metric in result["metrics"]:
                    # Parse metric data
                    if "avg_cpu" in metric:
                        metrics.append(MetricData(
                            metric_name="cpu_percent",
                            value=float(metric["avg_cpu"]),
                            unit="percent",
                            threshold=self.config.monitoring.cpu_threshold,
                        ))
                    
                    if "avg_memory" in metric:
                        metrics.append(MetricData(
                            metric_name="memory_percent",
                            value=float(metric["avg_memory"]),
                            unit="percent",
                            threshold=self.config.monitoring.memory_threshold,
                        ))
                    
                    if "avg_disk" in metric:
                        metrics.append(MetricData(
                            metric_name="disk_percent",
                            value=float(metric["avg_disk"]),
                            unit="percent",
                            threshold=self.config.monitoring.disk_threshold,
                        ))
            
        except Exception as e:
            logger.error(f"Failed to collect metrics: {str(e)}")
        
        return metrics
    
    def _detect_anomalies(self, metrics: List[MetricData]) -> List[MetricData]:
        """
        Detect anomalies in metrics using threshold-based detection.
        
        Args:
            metrics: List of metrics to analyze
            
        Returns:
            List of anomalous metrics
        """
        anomalies = []
        
        for metric in metrics:
            if metric.threshold and metric.value > metric.threshold:
                metric.is_anomaly = True
                anomalies.append(metric)
                logger.warning(
                    f"Anomaly detected: {metric.metric_name}={metric.value}{metric.unit} "
                    f"(threshold: {metric.threshold})"
                )
        
        return anomalies
    
    def _check_logs(self) -> Dict[str, Any]:
        """
        Check logs for errors and warnings.
        
        Returns:
            Dict with error information
        """
        logger.info("Checking logs for errors")
        
        try:
            result = self.splunk_tool._run(
                action="check_errors",
                earliest_time="-15m",
                latest_time="now",
            )
            return result
        except Exception as e:
            logger.error(f"Failed to check logs: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _check_database_health(self) -> Dict[str, Any]:
        """
        Check database health.
        
        Returns:
            Dict with database health information
        """
        logger.info("Checking database health")
        
        try:
            health = self.database_tool._run(action="check_health")
            connections = self.database_tool._run(action="check_connections")
            
            return {
                "health": health,
                "connections": connections,
            }
        except Exception as e:
            logger.error(f"Failed to check database health: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _analyze_and_create_alerts(
        self,
        metrics: List[MetricData],
        anomalies: List[MetricData],
        error_info: Dict[str, Any],
        db_health: Dict[str, Any],
    ) -> tuple[Severity, List[Alert]]:
        """
        Analyze collected data and create alerts.
        
        Args:
            metrics: All collected metrics
            anomalies: Detected anomalies
            error_info: Error log information
            db_health: Database health information
            
        Returns:
            Tuple of (severity, list of alerts)
        """
        alerts = []
        severity = Severity.INFO
        
        # Check for metric anomalies
        if anomalies:
            for anomaly in anomalies:
                alert_severity = self._determine_metric_severity(anomaly)
                
                alert = Alert(
                    alert_id=str(uuid.uuid4()),
                    source="splunk_metrics",
                    severity=alert_severity,
                    title=f"High {anomaly.metric_name}",
                    description=f"{anomaly.metric_name} is at {anomaly.value}{anomaly.unit}, exceeding threshold of {anomaly.threshold}{anomaly.unit}",
                    affected_systems=["application_server"],
                    metrics=[anomaly],
                )
                alerts.append(alert)
                
                # Update overall severity
                if self._severity_level(alert_severity) > self._severity_level(severity):
                    severity = alert_severity
        
        # Check for log errors
        if error_info.get("success") and error_info.get("has_errors"):
            error_count = error_info.get("total_errors", 0)
            error_severity = Severity.HIGH if error_count > 100 else Severity.MEDIUM
            
            alert = Alert(
                alert_id=str(uuid.uuid4()),
                source="splunk_logs",
                severity=error_severity,
                title=f"High error rate detected",
                description=f"Found {error_count} errors in the last 15 minutes",
                affected_systems=["application"],
                raw_data=error_info,
            )
            alerts.append(alert)
            
            if self._severity_level(error_severity) > self._severity_level(severity):
                severity = error_severity
        
        # Check database health
        health = db_health.get("health", {})
        if not health.get("healthy"):
            alert = Alert(
                alert_id=str(uuid.uuid4()),
                source="database",
                severity=Severity.CRITICAL,
                title="Database health check failed",
                description=health.get("error", "Database is not healthy"),
                affected_systems=["database"],
                raw_data=db_health,
            )
            alerts.append(alert)
            severity = Severity.CRITICAL
        
        # Check database connections
        conn_info = db_health.get("connections", {})
        if conn_info.get("success") and not conn_info.get("healthy"):
            alert = Alert(
                alert_id=str(uuid.uuid4()),
                source="database",
                severity=Severity.HIGH,
                title="High database connection utilization",
                description=f"Database connections at {conn_info.get('utilization_percent')}%",
                affected_systems=["database"],
                raw_data=conn_info,
            )
            alerts.append(alert)
            
            if self._severity_level(Severity.HIGH) > self._severity_level(severity):
                severity = Severity.HIGH
        
        return severity, alerts
    
    def _determine_metric_severity(self, metric: MetricData) -> Severity:
        """
        Determine severity based on metric value.
        
        Args:
            metric: Metric data
            
        Returns:
            Severity level
        """
        if not metric.threshold:
            return Severity.MEDIUM
        
        excess_percent = ((metric.value - metric.threshold) / metric.threshold) * 100
        
        if excess_percent > 50:
            return Severity.CRITICAL
        elif excess_percent > 25:
            return Severity.HIGH
        elif excess_percent > 10:
            return Severity.MEDIUM
        else:
            return Severity.LOW
    
    def _severity_level(self, severity: Severity) -> int:
        """Get numeric severity level for comparison"""
        levels = {
            Severity.INFO: 0,
            Severity.LOW: 1,
            Severity.MEDIUM: 2,
            Severity.HIGH: 3,
            Severity.CRITICAL: 4,
        }
        return levels.get(severity, 0)
    
    def _make_decision(self, state: AgentState, alerts: List[Alert]) -> AgentDecision:
        """
        Make decision on next steps based on monitoring results.
        
        Args:
            state: Current state
            alerts: Generated alerts
            
        Returns:
            Agent decision
        """
        if not alerts:
            return AgentDecision(
                agent_type=AgentType.MONITOR,
                decision="no_issues_detected",
                reasoning="No anomalies or issues detected in monitoring",
                confidence=1.0,
                next_agent=None,
            )
        
        # Use LLM to analyze and decide
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content="""You are a monitoring agent analyzing system alerts.
            Based on the alerts, determine if further analysis is needed.
            Respond with a JSON object containing your decision."""),
            HumanMessage(content=f"""
            Alerts detected:
            {[{"severity": a.severity, "title": a.title, "description": a.description} for a in alerts]}
            
            Severity: {state.severity}
            
            Should we proceed to root cause analysis? Provide reasoning.
            """)
        ])
        
        try:
            response = self.llm.invoke(prompt.format_messages())
            reasoning = response.content
        except Exception as e:
            logger.error(f"LLM decision failed: {str(e)}")
            reasoning = "Proceeding to analysis based on alert severity"
        
        return AgentDecision(
            agent_type=AgentType.MONITOR,
            decision="proceed_to_analysis",
            reasoning=reasoning,
            confidence=0.9,
            next_agent=AgentType.ANALYSIS,
        )

# Made with Bob
