"""
Communication Agent

Responsible for sending notifications and updates to stakeholders.
"""

import logging
from typing import Any, Dict, List
import uuid

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    CommunicationRecord,
    IncidentStatus,
)
from ..tools import EmailTool
from ..config import Config

logger = logging.getLogger(__name__)


class CommunicationAgent:
    """
    Communication Agent for stakeholder notifications.
    
    Responsibilities:
    - Send incident notifications
    - Send resolution updates
    - Send escalation alerts
    - Track communication history
    """
    
    def __init__(self, config: Config, email_tool: EmailTool):
        """
        Initialize Communication Agent.
        
        Args:
            config: System configuration
            email_tool: Email integration tool
        """
        self.config = config
        self.email_tool = email_tool
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute communication agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Communication Agent processing incident: {state.incident_id}")
        
        try:
            # Determine what type of communication to send
            if state.status == IncidentStatus.RESOLVED:
                self._send_resolution_notification(state)
            elif state.status == IncidentStatus.FAILED:
                self._send_escalation_notification(state)
            else:
                self._send_incident_notification(state)
            
            # Make decision on next steps
            decision = self._make_decision(state)
            state.add_decision(decision)
            
            logger.info(f"Communication Agent completed. Sent {len(state.communications)} notifications")
            
        except Exception as e:
            error_msg = f"Communication Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.COMMUNICATION,
                decision="communication_failed",
                reasoning=f"Error sending notifications: {str(e)}",
                confidence=0.0,
                next_agent=AgentType.LEARNING,
            )
            state.add_decision(decision)
        
        return state
    
    def _send_incident_notification(self, state: AgentState) -> None:
        """
        Send incident notification to stakeholders.
        
        Args:
            state: Current state
        """
        logger.info("Sending incident notification")
        
        # Build notification content
        subject = f"[{state.severity.value.upper()}] Incident Alert: {state.incident_id}"
        body = self._build_incident_email_body(state)
        
        # Get recipients
        recipients = self.config.outlook.default_recipients
        if not recipients:
            logger.warning("No recipients configured for notifications")
            return
        
        # Send email
        result = self.email_tool._run(
            action="send_email",
            recipients=recipients,
            subject=subject,
            body=body,
            is_html=True,
            priority="high" if state.severity.value in ["critical", "high"] else "normal",
        )
        
        # Record communication
        comm = CommunicationRecord(
            communication_id=str(uuid.uuid4()),
            channel="email",
            recipients=recipients,
            subject=subject,
            body=body,
            sent=result.get("success", False),
            error=result.get("error"),
        )
        state.communications.append(comm)
        
        if result.get("success"):
            logger.info("Incident notification sent successfully")
        else:
            logger.error(f"Failed to send notification: {result.get('error')}")
    
    def _send_resolution_notification(self, state: AgentState) -> None:
        """
        Send resolution notification to stakeholders.
        
        Args:
            state: Current state
        """
        logger.info("Sending resolution notification")
        
        subject = f"[RESOLVED] Incident {state.incident_id}"
        body = self._build_resolution_email_body(state)
        
        recipients = self.config.outlook.default_recipients
        if not recipients:
            return
        
        result = self.email_tool._run(
            action="send_email",
            recipients=recipients,
            subject=subject,
            body=body,
            is_html=True,
            priority="normal",
        )
        
        comm = CommunicationRecord(
            communication_id=str(uuid.uuid4()),
            channel="email",
            recipients=recipients,
            subject=subject,
            body=body,
            sent=result.get("success", False),
            error=result.get("error"),
        )
        state.communications.append(comm)
        
        if result.get("success"):
            logger.info("Resolution notification sent successfully")
    
    def _send_escalation_notification(self, state: AgentState) -> None:
        """
        Send escalation notification for failed incidents.
        
        Args:
            state: Current state
        """
        logger.info("Sending escalation notification")
        
        subject = f"[ESCALATION] Incident {state.incident_id} Requires Attention"
        body = self._build_escalation_email_body(state)
        
        recipients = self.config.outlook.default_recipients
        if not recipients:
            return
        
        result = self.email_tool._run(
            action="send_email",
            recipients=recipients,
            subject=subject,
            body=body,
            is_html=True,
            priority="high",
        )
        
        comm = CommunicationRecord(
            communication_id=str(uuid.uuid4()),
            channel="email",
            recipients=recipients,
            subject=subject,
            body=body,
            sent=result.get("success", False),
            error=result.get("error"),
        )
        state.communications.append(comm)
    
    def _build_incident_email_body(self, state: AgentState) -> str:
        """
        Build HTML email body for incident notification.
        
        Args:
            state: Current state
            
        Returns:
            HTML email body
        """
        severity_color = {
            "critical": "#dc3545",
            "high": "#fd7e14",
            "medium": "#ffc107",
            "low": "#17a2b8",
            "info": "#6c757d",
        }.get(state.severity.value, "#6c757d")
        
        alerts_html = ""
        for alert in state.alerts[:5]:  # Limit to 5 alerts
            alerts_html += f"""
            <div style="margin: 10px 0; padding: 10px; background-color: #f8f9fa; border-left: 3px solid {severity_color};">
                <strong>{alert.title}</strong><br>
                <small>Source: {alert.source} | Severity: {alert.severity.value}</small><br>
                {alert.description}
            </div>
            """
        
        rca_html = ""
        if state.root_cause_analysis:
            rca = state.root_cause_analysis
            rca_html = f"""
            <h3>Root Cause Analysis</h3>
            <p><strong>Primary Cause:</strong> {rca.primary_cause}</p>
            <p><strong>Confidence:</strong> {rca.confidence_score * 100:.1f}%</p>
            """
        
        ticket_html = ""
        if state.ticket and state.ticket.ticket_number:
            ticket_html = f"""
            <p><strong>ServiceNow Ticket:</strong> <a href="{self.config.servicenow.instance_url}/incident.do?sysparm_query=number={state.ticket.ticket_number}">{state.ticket.ticket_number}</a></p>
            """
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: {severity_color};">Incident Alert</h2>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <p><strong>Incident ID:</strong> {state.incident_id}</p>
                    <p><strong>Severity:</strong> <span style="color: {severity_color}; font-weight: bold;">{state.severity.value.upper()}</span></p>
                    <p><strong>Status:</strong> {state.status.value}</p>
                    <p><strong>Detected:</strong> {state.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}</p>
                    {ticket_html}
                </div>
                
                <h3>Alerts</h3>
                {alerts_html}
                
                {rca_html}
                
                <hr style="margin: 30px 0;">
                <p style="color: #6c757d; font-size: 12px;">
                    <em>This is an automated notification from the Agentic AI Ops System.</em><br>
                    <em>For more details, check the ServiceNow ticket or contact the operations team.</em>
                </p>
            </div>
        </body>
        </html>
        """
    
    def _build_resolution_email_body(self, state: AgentState) -> str:
        """
        Build HTML email body for resolution notification.
        
        Args:
            state: Current state
            
        Returns:
            HTML email body
        """
        remediation_html = ""
        if state.remediation_actions:
            successful = [a for a in state.remediation_actions if a.success]
            remediation_html = f"""
            <h3>Remediation Actions</h3>
            <p><strong>Actions Executed:</strong> {len(state.remediation_actions)}</p>
            <p><strong>Successful:</strong> {len(successful)}</p>
            <ul>
            """
            for action in state.remediation_actions[:5]:
                status = "✓" if action.success else "✗"
                remediation_html += f"<li>{status} {action.description}</li>"
            remediation_html += "</ul>"
        
        duration = ""
        if state.resolved_at:
            delta = state.resolved_at - state.created_at
            minutes = int(delta.total_seconds() / 60)
            duration = f"<p><strong>Resolution Time:</strong> {minutes} minutes</p>"
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745;">Incident Resolved</h2>
                
                <div style="background-color: #d4edda; padding: 15px; border-radius: 5px; margin: 20px 0; border-left: 4px solid #28a745;">
                    <p><strong>Incident ID:</strong> {state.incident_id}</p>
                    <p><strong>Status:</strong> <span style="color: #28a745; font-weight: bold;">RESOLVED</span></p>
                    <p><strong>Resolved:</strong> {state.resolved_at.strftime('%Y-%m-%d %H:%M:%S UTC') if state.resolved_at else 'N/A'}</p>
                    {duration}
                </div>
                
                {remediation_html}
                
                <hr style="margin: 30px 0;">
                <p style="color: #6c757d; font-size: 12px;">
                    <em>This is an automated notification from the Agentic AI Ops System.</em>
                </p>
            </div>
        </body>
        </html>
        """
    
    def _build_escalation_email_body(self, state: AgentState) -> str:
        """
        Build HTML email body for escalation notification.
        
        Args:
            state: Current state
            
        Returns:
            HTML email body
        """
        errors_html = ""
        if state.errors:
            errors_html = "<h3>Errors</h3><ul>"
            for error in state.errors[-5:]:
                errors_html += f"<li>{error}</li>"
            errors_html += "</ul>"
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545;">Incident Escalation Required</h2>
                
                <div style="background-color: #f8d7da; padding: 15px; border-radius: 5px; margin: 20px 0; border-left: 4px solid #dc3545;">
                    <p><strong>Incident ID:</strong> {state.incident_id}</p>
                    <p><strong>Severity:</strong> {state.severity.value.upper()}</p>
                    <p><strong>Status:</strong> FAILED - Manual Intervention Required</p>
                    <p><strong>Retry Count:</strong> {state.retry_count}/{state.max_retries}</p>
                </div>
                
                <p>The automated incident response system was unable to resolve this incident. Manual intervention is required.</p>
                
                {errors_html}
                
                <p><strong>Next Steps:</strong></p>
                <ul>
                    <li>Review the ServiceNow ticket for details</li>
                    <li>Check system logs and metrics</li>
                    <li>Engage the on-call engineer if necessary</li>
                </ul>
                
                <hr style="margin: 30px 0;">
                <p style="color: #6c757d; font-size: 12px;">
                    <em>This is an automated escalation from the Agentic AI Ops System.</em>
                </p>
            </div>
        </body>
        </html>
        """
    
    def _make_decision(self, state: AgentState) -> AgentDecision:
        """
        Make decision on next steps.
        
        Args:
            state: Current state
            
        Returns:
            Agent decision
        """
        # Always proceed to learning agent to update knowledge base
        return AgentDecision(
            agent_type=AgentType.COMMUNICATION,
            decision="notifications_sent",
            reasoning="Stakeholder notifications sent. Proceeding to update knowledge base.",
            confidence=0.95,
            next_agent=AgentType.LEARNING,
            metadata={
                "notifications_sent": len(state.communications),
                "successful": sum(1 for c in state.communications if c.sent),
            },
        )

# Made with Bob
