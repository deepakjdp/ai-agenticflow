"""
Agent Decision Flow - LangGraph Orchestration

Main orchestration file that coordinates all agents using LangGraph's StateGraph.
Implements the complete incident response workflow with decision routing.
"""

import logging
from typing import Any, Dict, Literal, Optional
import uuid
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .models.state_models import (
    AgentState,
    AgentType,
    Severity,
    IncidentStatus,
    Alert,
)
from .agents import (
    MonitorAgent,
    AnalysisAgent,
    TicketAgent,
    ResolutionAgent,
    CommunicationAgent,
    LearningAgent,
)
from .tools import (
    create_servicenow_tool,
    create_splunk_tool,
    create_email_tool,
    create_database_tool,
)
from .config import Config, get_config

logger = logging.getLogger(__name__)


class AgentDecisionFlow:
    """
    Main orchestration class for the agentic AI ops system.
    
    Uses LangGraph to coordinate multiple agents in a decision flow,
    with dynamic routing based on agent decisions.
    """
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize the agent decision flow.
        
        Args:
            config: System configuration (loads from env if not provided)
        """
        self.config = config or get_config()
        
        # Initialize tools
        self.servicenow_tool = create_servicenow_tool(self.config.servicenow)
        self.splunk_tool = create_splunk_tool(self.config.splunk)
        self.email_tool = create_email_tool(self.config.outlook)
        self.database_tool = create_database_tool(self.config.database)
        
        # Initialize agents
        self.monitor_agent = MonitorAgent(
            self.config,
            self.splunk_tool,
            self.database_tool,
        )
        self.analysis_agent = AnalysisAgent(
            self.config,
            self.splunk_tool,
        )
        self.ticket_agent = TicketAgent(
            self.config,
            self.servicenow_tool,
        )
        self.resolution_agent = ResolutionAgent(self.config)
        self.communication_agent = CommunicationAgent(
            self.config,
            self.email_tool,
        )
        self.learning_agent = LearningAgent(self.config)
        
        # Build the workflow graph
        self.workflow = self._build_workflow()
        
        logger.info("Agent Decision Flow initialized")
    
    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow with all agents and routing logic.
        
        Returns:
            Compiled StateGraph workflow
        """
        logger.info("Building workflow graph")
        
        # Create the state graph
        workflow = StateGraph(AgentState)
        
        # Add agent nodes
        workflow.add_node("monitor", self._monitor_node)
        workflow.add_node("analysis", self._analysis_node)
        workflow.add_node("ticket", self._ticket_node)
        workflow.add_node("resolution", self._resolution_node)
        workflow.add_node("communication", self._communication_node)
        workflow.add_node("learning", self._learning_node)
        workflow.add_node("error_handler", self._error_handler_node)
        
        # Set entry point
        workflow.set_entry_point("monitor")
        
        # Add conditional edges with routing logic
        workflow.add_conditional_edges(
            "monitor",
            self._route_from_monitor,
            {
                "analysis": "analysis",
                "end": END,
                "error": "error_handler",
            }
        )
        
        workflow.add_conditional_edges(
            "analysis",
            self._route_from_analysis,
            {
                "ticket": "ticket",
                "resolution": "resolution",
                "error": "error_handler",
            }
        )
        
        workflow.add_conditional_edges(
            "ticket",
            self._route_from_ticket,
            {
                "resolution": "resolution",
                "communication": "communication",
                "error": "error_handler",
            }
        )
        
        workflow.add_conditional_edges(
            "resolution",
            self._route_from_resolution,
            {
                "communication": "communication",
                "error": "error_handler",
            }
        )
        
        workflow.add_conditional_edges(
            "communication",
            self._route_from_communication,
            {
                "learning": "learning",
                "error": "error_handler",
            }
        )
        
        workflow.add_conditional_edges(
            "learning",
            self._route_from_learning,
            {
                "end": END,
            }
        )
        
        workflow.add_edge("error_handler", "communication")
        
        # Compile the workflow with checkpointing
        memory = MemorySaver()
        compiled_workflow = workflow.compile(checkpointer=memory)
        
        logger.info("Workflow graph built successfully")
        return compiled_workflow
    
    # Agent node wrappers
    
    def _monitor_node(self, state: AgentState) -> AgentState:
        """Monitor agent node"""
        logger.info(f"Executing monitor node for incident: {state.incident_id}")
        try:
            return self.monitor_agent(state)
        except Exception as e:
            logger.error(f"Monitor node error: {str(e)}")
            state.add_error(f"Monitor agent failed: {str(e)}")
            return state
    
    def _analysis_node(self, state: AgentState) -> AgentState:
        """Analysis agent node"""
        logger.info(f"Executing analysis node for incident: {state.incident_id}")
        try:
            return self.analysis_agent(state)
        except Exception as e:
            logger.error(f"Analysis node error: {str(e)}")
            state.add_error(f"Analysis agent failed: {str(e)}")
            return state
    
    def _ticket_node(self, state: AgentState) -> AgentState:
        """Ticket agent node"""
        logger.info(f"Executing ticket node for incident: {state.incident_id}")
        try:
            return self.ticket_agent(state)
        except Exception as e:
            logger.error(f"Ticket node error: {str(e)}")
            state.add_error(f"Ticket agent failed: {str(e)}")
            return state
    
    def _resolution_node(self, state: AgentState) -> AgentState:
        """Resolution agent node"""
        logger.info(f"Executing resolution node for incident: {state.incident_id}")
        try:
            return self.resolution_agent(state)
        except Exception as e:
            logger.error(f"Resolution node error: {str(e)}")
            state.add_error(f"Resolution agent failed: {str(e)}")
            return state
    
    def _communication_node(self, state: AgentState) -> AgentState:
        """Communication agent node"""
        logger.info(f"Executing communication node for incident: {state.incident_id}")
        try:
            return self.communication_agent(state)
        except Exception as e:
            logger.error(f"Communication node error: {str(e)}")
            state.add_error(f"Communication agent failed: {str(e)}")
            return state
    
    def _learning_node(self, state: AgentState) -> AgentState:
        """Learning agent node"""
        logger.info(f"Executing learning node for incident: {state.incident_id}")
        try:
            return self.learning_agent(state)
        except Exception as e:
            logger.error(f"Learning node error: {str(e)}")
            state.add_error(f"Learning agent failed: {str(e)}")
            return state
    
    def _error_handler_node(self, state: AgentState) -> AgentState:
        """Error handler node"""
        logger.error(f"Error handler activated for incident: {state.incident_id}")
        
        # Check if we can retry
        if state.can_retry():
            state.increment_retry()
            logger.info(f"Retrying incident (attempt {state.retry_count}/{state.max_retries})")
        else:
            logger.error(f"Max retries exceeded for incident: {state.incident_id}")
            state.update_status(IncidentStatus.FAILED)
        
        return state
    
    # Routing functions
    
    def _route_from_monitor(
        self,
        state: AgentState,
    ) -> Literal["analysis", "end", "error"]:
        """Route from monitor agent"""
        decision = state.get_latest_decision()
        
        if not decision:
            return "error"
        
        if decision.next_agent == AgentType.ANALYSIS:
            return "analysis"
        elif decision.decision == "no_issues_detected":
            return "end"
        else:
            return "error"
    
    def _route_from_analysis(
        self,
        state: AgentState,
    ) -> Literal["ticket", "resolution", "error"]:
        """Route from analysis agent"""
        decision = state.get_latest_decision()
        
        if not decision:
            return "error"
        
        if decision.next_agent == AgentType.TICKET:
            return "ticket"
        elif decision.next_agent == AgentType.RESOLUTION:
            return "resolution"
        else:
            return "error"
    
    def _route_from_ticket(
        self,
        state: AgentState,
    ) -> Literal["resolution", "communication", "error"]:
        """Route from ticket agent"""
        decision = state.get_latest_decision()
        
        if not decision:
            return "error"
        
        if decision.next_agent == AgentType.RESOLUTION:
            return "resolution"
        elif decision.next_agent == AgentType.COMMUNICATION:
            return "communication"
        else:
            return "error"
    
    def _route_from_resolution(
        self,
        state: AgentState,
    ) -> Literal["communication", "error"]:
        """Route from resolution agent"""
        decision = state.get_latest_decision()
        
        if not decision or decision.next_agent == AgentType.COMMUNICATION:
            return "communication"
        else:
            return "error"
    
    def _route_from_communication(
        self,
        state: AgentState,
    ) -> Literal["learning", "error"]:
        """Route from communication agent"""
        decision = state.get_latest_decision()
        
        if not decision or decision.next_agent == AgentType.LEARNING:
            return "learning"
        else:
            return "error"
    
    def _route_from_learning(
        self,
        state: AgentState,
    ) -> Literal["end"]:
        """Route from learning agent - always end"""
        return "end"
    
    # Public methods
    
    def create_incident(
        self,
        alerts: list[Alert],
        severity: Severity,
        context: Optional[Dict[str, Any]] = None,
    ) -> AgentState:
        """
        Create a new incident and initialize state.
        
        Args:
            alerts: List of alerts that triggered the incident
            severity: Incident severity
            context: Additional context
            
        Returns:
            Initial agent state
        """
        incident_id = f"INC-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}"
        
        state = AgentState(
            incident_id=incident_id,
            severity=severity,
            alerts=alerts,
            context=context or {},
        )
        
        logger.info(f"Created incident: {incident_id} with severity: {severity.value}")
        return state
    
    def process_incident(
        self,
        state: AgentState,
        thread_id: Optional[str] = None,
    ) -> AgentState:
        """
        Process an incident through the complete workflow.
        
        Args:
            state: Initial incident state
            thread_id: Optional thread ID for checkpointing
            
        Returns:
            Final state after workflow completion
        """
        logger.info(f"Processing incident: {state.incident_id}")
        
        # Configure thread for checkpointing
        config = {"configurable": {"thread_id": thread_id or state.incident_id}}
        
        try:
            # Run the workflow
            final_state = None
            for output in self.workflow.stream(state, config):
                # Get the latest state from output
                for node_name, node_state in output.items():
                    logger.info(f"Completed node: {node_name}")
                    final_state = node_state
            
            if final_state:
                logger.info(
                    f"Incident {state.incident_id} processing completed. "
                    f"Final status: {final_state.status.value}"
                )
                return final_state
            else:
                logger.error(f"Workflow produced no output for incident: {state.incident_id}")
                state.update_status(IncidentStatus.FAILED)
                return state
                
        except Exception as e:
            logger.error(f"Workflow execution failed: {str(e)}")
            state.add_error(f"Workflow execution failed: {str(e)}")
            state.update_status(IncidentStatus.FAILED)
            return state
    
    def get_incident_status(
        self,
        incident_id: str,
        thread_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Get the current status of an incident.
        
        Args:
            incident_id: Incident ID
            thread_id: Thread ID for checkpointing
            
        Returns:
            Incident status summary or None
        """
        # This would retrieve state from checkpoint
        # For now, return None as we need to implement state persistence
        logger.info(f"Getting status for incident: {incident_id}")
        return None


def create_workflow(config: Optional[Config] = None) -> AgentDecisionFlow:
    """
    Factory function to create the agent decision flow.
    
    Args:
        config: Optional configuration
        
    Returns:
        Configured AgentDecisionFlow instance
    """
    return AgentDecisionFlow(config)


# Example usage
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Create workflow
    workflow = create_workflow()
    
    # Create a sample incident
    sample_alert = Alert(
        alert_id="alert-001",
        source="splunk",
        severity=Severity.HIGH,
        title="High CPU Usage Detected",
        description="CPU usage exceeded 90% for 5 minutes",
        affected_systems=["web-server-01"],
    )
    
    initial_state = workflow.create_incident(
        alerts=[sample_alert],
        severity=Severity.HIGH,
    )
    
    # Process the incident
    final_state = workflow.process_incident(initial_state)
    
    # Print summary
    print("\n" + "="*50)
    print("INCIDENT PROCESSING COMPLETE")
    print("="*50)
    print(f"Incident ID: {final_state.incident_id}")
    print(f"Status: {final_state.status.value}")
    print(f"Severity: {final_state.severity.value}")
    print(f"Alerts: {len(final_state.alerts)}")
    print(f"Decisions: {len(final_state.agent_decisions)}")
    print(f"Errors: {len(final_state.errors)}")
    
    if final_state.ticket:
        print(f"Ticket: {final_state.ticket.ticket_number}")
    
    if final_state.root_cause_analysis:
        print(f"Root Cause: {final_state.root_cause_analysis.primary_cause}")
    
    print("="*50)

# Made with Bob
