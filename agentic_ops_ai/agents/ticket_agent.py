"""
Ticket Agent

Responsible for creating and managing ServiceNow tickets for incident tracking.
"""

import logging
from typing import Any, Dict, Optional

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    ServiceNowTicket,
    Severity,
    IncidentStatus,
)
from ..tools import ServiceNowTool
from ..config import Config

logger = logging.getLogger(__name__)


class TicketAgent:
    """
    Ticket Agent for ServiceNow ticket management.
    
    Responsibilities:
    - Create ServiceNow incident tickets
    - Update ticket status and work notes
    - Assign tickets to appropriate teams
    - Track ticket lifecycle
    """
    
    def __init__(self, config: Config, servicenow_tool: ServiceNowTool):
        """
        Initialize Ticket Agent.
        
        Args:
            config: System configuration
            servicenow_tool: ServiceNow integration tool
        """
        self.config = config
        self.servicenow_tool = servicenow_tool
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute ticket agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Ticket Agent processing incident: {state.incident_id}")
        
        try:
            if state.ticket and state.ticket.ticket_number:
                # Update existing ticket
                self._update_ticket(state)
            else:
                # Create new ticket
                self._create_ticket(state)
            
            # Make decision on next steps
            decision = self._make_decision(state)
            state.add_decision(decision)
            
            # Update status
            state.update_status(IncidentStatus.TICKET_CREATED)
            
            logger.info(f"Ticket Agent completed. Ticket: {state.ticket.ticket_number}")
            
        except Exception as e:
            error_msg = f"Ticket Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.TICKET,
                decision="ticket_creation_failed",
                reasoning=f"Error creating/updating ticket: {str(e)}",
                confidence=0.0,
                next_agent=AgentType.COMMUNICATION,
            )
            state.add_decision(decision)
        
        return state
    
    def _create_ticket(self, state: AgentState) -> None:
        """
        Create a new ServiceNow ticket.
        
        Args:
            state: Current state
        """
        logger.info("Creating ServiceNow ticket")
        
        # Build ticket description
        short_description = self._build_short_description(state)
        description = self._build_description(state)
        priority = self._map_severity_to_priority(state.severity)
        
        # Create ticket via ServiceNow tool
        result = self.servicenow_tool._run(
            action="create",
            short_description=short_description,
            description=description,
            priority=priority,
            category=self.config.servicenow.default_category,
            assignment_group=self.config.servicenow.default_assignment_group,
        )
        
        if result.get("success"):
            # Create ticket object
            ticket = ServiceNowTicket(
                ticket_number=result.get("ticket_number"),
                short_description=short_description,
                description=description,
                priority=priority,
                category=self.config.servicenow.default_category,
                assignment_group=result.get("assignment_group"),
                state=result.get("state", "new"),
            )
            state.ticket = ticket
            
            logger.info(f"Created ticket: {ticket.ticket_number}")
        else:
            error_msg = f"Failed to create ticket: {result.get('error')}"
            logger.error(error_msg)
            state.add_error(error_msg)
    
    def _update_ticket(self, state: AgentState) -> None:
        """
        Update an existing ServiceNow ticket.
        
        Args:
            state: Current state
        """
        if not state.ticket or not state.ticket.ticket_number:
            logger.warning("No ticket to update")
            return
        
        logger.info(f"Updating ticket: {state.ticket.ticket_number}")
        
        # Add work note with latest information
        work_note = self._build_work_note(state)
        
        result = self.servicenow_tool._run(
            action="add_note",
            ticket_number=state.ticket.ticket_number,
            work_note=work_note,
        )
        
        if result.get("success"):
            state.ticket.work_notes.append(work_note)
            logger.info("Ticket updated successfully")
        else:
            error_msg = f"Failed to update ticket: {result.get('error')}"
            logger.error(error_msg)
            state.add_error(error_msg)
    
    def _build_short_description(self, state: AgentState) -> str:
        """
        Build short description for ticket.
        
        Args:
            state: Current state
            
        Returns:
            Short description string
        """
        if state.alerts:
            primary_alert = state.alerts[0]
            return f"[{state.severity.value.upper()}] {primary_alert.title}"
        else:
            return f"[{state.severity.value.upper()}] Incident {state.incident_id}"
    
    def _build_description(self, state: AgentState) -> str:
        """
        Build detailed description for ticket.
        
        Args:
            state: Current state
            
        Returns:
            Detailed description string
        """
        description_parts = [
            f"Incident ID: {state.incident_id}",
            f"Severity: {state.severity.value.upper()}",
            f"Detected at: {state.created_at.isoformat()}",
            "",
            "=== ALERTS ===",
        ]
        
        for i, alert in enumerate(state.alerts, 1):
            description_parts.extend([
                f"{i}. {alert.title}",
                f"   Source: {alert.source}",
                f"   Severity: {alert.severity.value}",
                f"   Description: {alert.description}",
                f"   Affected Systems: {', '.join(alert.affected_systems)}",
                "",
            ])
        
        if state.root_cause_analysis:
            rca = state.root_cause_analysis
            description_parts.extend([
                "=== ROOT CAUSE ANALYSIS ===",
                f"Primary Cause: {rca.primary_cause}",
                f"Confidence: {rca.confidence_score * 100:.1f}%",
                "",
                "Contributing Factors:",
            ])
            for factor in rca.contributing_factors:
                description_parts.append(f"  - {factor}")
            
            description_parts.append("")
            description_parts.append("Affected Components:")
            for component in rca.affected_components:
                description_parts.append(f"  - {component}")
            
            if rca.recommendations:
                description_parts.extend([
                    "",
                    "Recommendations:",
                ])
                for rec in rca.recommendations:
                    description_parts.append(f"  - {rec}")
        
        if state.metrics:
            description_parts.extend([
                "",
                "=== METRICS ===",
            ])
            for metric in state.metrics[:5]:  # Limit to first 5 metrics
                description_parts.append(
                    f"  - {metric.metric_name}: {metric.value}{metric.unit}"
                    + (f" (threshold: {metric.threshold})" if metric.threshold else "")
                )
        
        description_parts.extend([
            "",
            "---",
            "This ticket was automatically created by the Agentic AI Ops System.",
        ])
        
        return "\n".join(description_parts)
    
    def _build_work_note(self, state: AgentState) -> str:
        """
        Build work note for ticket update.
        
        Args:
            state: Current state
            
        Returns:
            Work note string
        """
        note_parts = [
            f"=== UPDATE: {state.updated_at.isoformat()} ===",
            f"Status: {state.status.value}",
        ]
        
        # Add latest decision
        latest_decision = state.get_latest_decision()
        if latest_decision:
            note_parts.extend([
                "",
                f"Latest Action: {latest_decision.decision}",
                f"Agent: {latest_decision.agent_type.value}",
                f"Reasoning: {latest_decision.reasoning}",
            ])
        
        # Add remediation actions if any
        if state.remediation_actions:
            note_parts.extend([
                "",
                "Remediation Actions:",
            ])
            for action in state.remediation_actions[-3:]:  # Last 3 actions
                status = "✓ Success" if action.success else "✗ Failed" if action.executed else "⧗ Pending"
                note_parts.append(f"  {status} - {action.description}")
        
        # Add errors if any
        if state.errors:
            note_parts.extend([
                "",
                "Errors:",
            ])
            for error in state.errors[-3:]:  # Last 3 errors
                note_parts.append(f"  - {error}")
        
        return "\n".join(note_parts)
    
    def _map_severity_to_priority(self, severity: Severity) -> int:
        """
        Map severity to ServiceNow priority.
        
        Args:
            severity: Incident severity
            
        Returns:
            Priority number (1-5)
        """
        mapping = {
            Severity.CRITICAL: 1,
            Severity.HIGH: 2,
            Severity.MEDIUM: 3,
            Severity.LOW: 4,
            Severity.INFO: 5,
        }
        return mapping.get(severity, 3)
    
    def _make_decision(self, state: AgentState) -> AgentDecision:
        """
        Make decision on next steps.
        
        Args:
            state: Current state
            
        Returns:
            Agent decision
        """
        # Determine next agent based on configuration and state
        if state.root_cause_analysis and state.root_cause_analysis.recommendations:
            if self.config.remediation.enabled:
                # Proceed to automated remediation
                next_agent = AgentType.RESOLUTION
                decision = "proceed_to_remediation"
                reasoning = "Ticket created. Proceeding to automated remediation."
            else:
                # Skip to communication
                next_agent = AgentType.COMMUNICATION
                decision = "notify_stakeholders"
                reasoning = "Ticket created. Auto-remediation disabled. Notifying stakeholders."
        else:
            # No remediation recommendations, notify stakeholders
            next_agent = AgentType.COMMUNICATION
            decision = "notify_stakeholders"
            reasoning = "Ticket created. No automated remediation available. Notifying stakeholders."
        
        return AgentDecision(
            agent_type=AgentType.TICKET,
            decision=decision,
            reasoning=reasoning,
            confidence=0.95,
            next_agent=next_agent,
            metadata={
                "ticket_number": state.ticket.ticket_number if state.ticket else None,
            },
        )

# Made with Bob
