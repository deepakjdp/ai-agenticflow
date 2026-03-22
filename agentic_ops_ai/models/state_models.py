"""
State Models for Agentic AI Ops System

This module defines Pydantic models for managing state across the agent decision flow.
All models include validation, serialization, and type safety.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, validator


class Severity(str, Enum):
    """Incident severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class IncidentStatus(str, Enum):
    """Incident lifecycle status"""
    DETECTED = "detected"
    ANALYZING = "analyzing"
    TICKET_CREATED = "ticket_created"
    RESOLVING = "resolving"
    RESOLVED = "resolved"
    FAILED = "failed"
    ESCALATED = "escalated"


class AgentType(str, Enum):
    """Types of agents in the system"""
    MONITOR = "monitor"
    ANALYSIS = "analysis"
    TICKET = "ticket"
    RESOLUTION = "resolution"
    COMMUNICATION = "communication"
    LEARNING = "learning"


class MetricData(BaseModel):
    """System metric data point"""
    metric_name: str = Field(..., description="Name of the metric")
    value: float = Field(..., description="Metric value")
    unit: str = Field(..., description="Unit of measurement")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    threshold: Optional[float] = Field(None, description="Alert threshold")
    is_anomaly: bool = Field(False, description="Whether this is an anomaly")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class Alert(BaseModel):
    """System alert information"""
    alert_id: str = Field(..., description="Unique alert identifier")
    source: str = Field(..., description="Alert source (Splunk, Prometheus, etc.)")
    severity: Severity = Field(..., description="Alert severity")
    title: str = Field(..., description="Alert title")
    description: str = Field(..., description="Detailed description")
    affected_systems: List[str] = Field(default_factory=list)
    metrics: List[MetricData] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    raw_data: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RootCauseAnalysis(BaseModel):
    """Root cause analysis results"""
    primary_cause: str = Field(..., description="Primary root cause")
    contributing_factors: List[str] = Field(default_factory=list)
    affected_components: List[str] = Field(default_factory=list)
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Analysis confidence")
    analysis_method: str = Field(..., description="Method used for analysis")
    recommendations: List[str] = Field(default_factory=list)
    similar_incidents: List[str] = Field(default_factory=list, description="Similar past incidents")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ServiceNowTicket(BaseModel):
    """ServiceNow ticket information"""
    ticket_number: Optional[str] = Field(None, description="ServiceNow ticket number")
    short_description: str = Field(..., description="Brief description")
    description: str = Field(..., description="Detailed description")
    priority: int = Field(..., ge=1, le=5, description="Priority (1-5)")
    category: str = Field(..., description="Ticket category")
    assignment_group: Optional[str] = Field(None, description="Assigned group")
    assigned_to: Optional[str] = Field(None, description="Assigned individual")
    state: str = Field(default="new", description="Ticket state")
    work_notes: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RemediationAction(BaseModel):
    """Automated remediation action"""
    action_id: str = Field(..., description="Unique action identifier")
    action_type: str = Field(..., description="Type of remediation")
    description: str = Field(..., description="Action description")
    target_system: str = Field(..., description="Target system/service")
    command: Optional[str] = Field(None, description="Command to execute")
    parameters: Dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = Field(False, description="Whether approval is needed")
    approved: bool = Field(False, description="Approval status")
    executed: bool = Field(False, description="Execution status")
    success: Optional[bool] = Field(None, description="Execution result")
    output: Optional[str] = Field(None, description="Execution output")
    error: Optional[str] = Field(None, description="Error message if failed")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class CommunicationRecord(BaseModel):
    """Communication/notification record"""
    communication_id: str = Field(..., description="Unique communication ID")
    channel: str = Field(..., description="Communication channel (email, slack, etc.)")
    recipients: List[str] = Field(..., description="List of recipients")
    subject: str = Field(..., description="Message subject")
    body: str = Field(..., description="Message body")
    sent: bool = Field(False, description="Whether message was sent")
    sent_at: Optional[datetime] = None
    error: Optional[str] = Field(None, description="Error if sending failed")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class KnowledgeEntry(BaseModel):
    """Knowledge base entry"""
    entry_id: str = Field(..., description="Unique entry identifier")
    incident_pattern: str = Field(..., description="Incident pattern/signature")
    root_cause: str = Field(..., description="Root cause")
    resolution_steps: List[str] = Field(..., description="Resolution steps")
    success_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    usage_count: int = Field(default=0, ge=0)
    tags: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AgentDecision(BaseModel):
    """Decision made by an agent"""
    agent_type: AgentType = Field(..., description="Type of agent")
    decision: str = Field(..., description="Decision made")
    reasoning: str = Field(..., description="Reasoning behind decision")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Decision confidence")
    next_agent: Optional[AgentType] = Field(None, description="Next agent to invoke")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AgentState(BaseModel):
    """
    Main state object passed between agents in the LangGraph workflow.
    This represents the complete state of an incident as it flows through the system.
    """
    # Incident identification
    incident_id: str = Field(..., description="Unique incident identifier")
    status: IncidentStatus = Field(default=IncidentStatus.DETECTED)
    severity: Severity = Field(..., description="Incident severity")
    
    # Alert and monitoring data
    alerts: List[Alert] = Field(default_factory=list, description="Related alerts")
    metrics: List[MetricData] = Field(default_factory=list, description="System metrics")
    
    # Analysis results
    root_cause_analysis: Optional[RootCauseAnalysis] = Field(None)
    
    # Ticketing
    ticket: Optional[ServiceNowTicket] = Field(None)
    
    # Remediation
    remediation_actions: List[RemediationAction] = Field(default_factory=list)
    auto_remediation_enabled: bool = Field(True, description="Whether auto-remediation is allowed")
    
    # Communication
    communications: List[CommunicationRecord] = Field(default_factory=list)
    
    # Learning
    knowledge_entries: List[KnowledgeEntry] = Field(default_factory=list)
    
    # Agent decisions and workflow
    agent_decisions: List[AgentDecision] = Field(default_factory=list)
    current_agent: Optional[AgentType] = Field(None)
    next_agent: Optional[AgentType] = Field(None)
    
    # Error handling
    errors: List[str] = Field(default_factory=list)
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=3, ge=0)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    
    # Additional context
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context data")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
    
    def add_error(self, error: str) -> None:
        """Add an error to the state"""
        self.errors.append(f"[{datetime.utcnow().isoformat()}] {error}")
        self.updated_at = datetime.utcnow()
    
    def add_decision(self, decision: AgentDecision) -> None:
        """Add an agent decision to the state"""
        self.agent_decisions.append(decision)
        self.current_agent = decision.agent_type
        self.next_agent = decision.next_agent
        self.updated_at = datetime.utcnow()
    
    def update_status(self, status: IncidentStatus) -> None:
        """Update incident status"""
        self.status = status
        self.updated_at = datetime.utcnow()
        if status == IncidentStatus.RESOLVED:
            self.resolved_at = datetime.utcnow()
    
    def can_retry(self) -> bool:
        """Check if retry is allowed"""
        return self.retry_count < self.max_retries
    
    def increment_retry(self) -> None:
        """Increment retry counter"""
        self.retry_count += 1
        self.updated_at = datetime.utcnow()
    
    def get_latest_decision(self) -> Optional[AgentDecision]:
        """Get the most recent agent decision"""
        return self.agent_decisions[-1] if self.agent_decisions else None
    
    def to_summary(self) -> Dict[str, Any]:
        """Generate a summary of the current state"""
        return {
            "incident_id": self.incident_id,
            "status": self.status.value,
            "severity": self.severity.value,
            "alert_count": len(self.alerts),
            "has_root_cause": self.root_cause_analysis is not None,
            "ticket_number": self.ticket.ticket_number if self.ticket else None,
            "remediation_count": len(self.remediation_actions),
            "successful_remediations": sum(1 for a in self.remediation_actions if a.success),
            "communication_count": len(self.communications),
            "error_count": len(self.errors),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }


class WorkflowConfig(BaseModel):
    """Configuration for the agent workflow"""
    enable_auto_remediation: bool = Field(True, description="Enable automatic remediation")
    require_approval_for_critical: bool = Field(True, description="Require approval for critical actions")
    max_remediation_attempts: int = Field(default=3, ge=1)
    ticket_creation_threshold: Severity = Field(default=Severity.MEDIUM)
    notification_channels: List[str] = Field(default_factory=lambda: ["email", "slack"])
    learning_enabled: bool = Field(True, description="Enable learning from incidents")
    parallel_analysis: bool = Field(False, description="Run analysis in parallel")
    
    class Config:
        use_enum_values = True


# Type aliases for convenience
StateDict = Dict[str, Any]
AgentOutput = Dict[str, Any]

# Made with Bob
