"""
Analysis Agent

Responsible for root cause analysis using GPT-4 to analyze alerts,
logs, and metrics to determine the underlying cause of incidents.
"""

import logging
from typing import Any, Dict, List, Optional
import json

from langchain.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema import HumanMessage, SystemMessage

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    RootCauseAnalysis,
    Severity,
    IncidentStatus,
)
from ..tools import SplunkTool
from ..config import Config

logger = logging.getLogger(__name__)


class AnalysisAgent:
    """
    Analysis Agent for root cause analysis.
    
    Responsibilities:
    - Analyze alerts and metrics
    - Query relevant logs and traces
    - Use GPT-4 for intelligent analysis
    - Identify root cause and contributing factors
    - Provide remediation recommendations
    - Find similar past incidents
    """
    
    def __init__(self, config: Config, splunk_tool: SplunkTool):
        """
        Initialize Analysis Agent.
        
        Args:
            config: System configuration
            splunk_tool: Splunk integration tool
        """
        self.config = config
        self.splunk_tool = splunk_tool
        self.llm = ChatOpenAI(
            model=config.openai.model,
            temperature=config.openai.temperature,
            openai_api_key=config.openai.api_key,
        )
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute analysis agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Analysis Agent processing incident: {state.incident_id}")
        
        try:
            # Gather additional context
            context = self._gather_context(state)
            
            # Perform root cause analysis
            rca = self._perform_root_cause_analysis(state, context)
            state.root_cause_analysis = rca
            
            # Make decision on next steps
            decision = self._make_decision(state, rca)
            state.add_decision(decision)
            
            # Update status
            state.update_status(IncidentStatus.ANALYZING)
            
            logger.info(
                f"Analysis Agent completed. Root cause: {rca.primary_cause}. "
                f"Confidence: {rca.confidence_score}"
            )
            
        except Exception as e:
            error_msg = f"Analysis Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.ANALYSIS,
                decision="analysis_failed",
                reasoning=f"Error during analysis: {str(e)}",
                confidence=0.0,
                next_agent=AgentType.TICKET,
            )
            state.add_decision(decision)
        
        return state
    
    def _gather_context(self, state: AgentState) -> Dict[str, Any]:
        """
        Gather additional context for analysis.
        
        Args:
            state: Current state
            
        Returns:
            Dict with additional context
        """
        logger.info("Gathering additional context for analysis")
        context = {}
        
        try:
            # Get recent logs related to affected systems
            affected_systems = set()
            for alert in state.alerts:
                affected_systems.update(alert.affected_systems)
            
            for system in affected_systems:
                logs = self._query_system_logs(system)
                context[f"{system}_logs"] = logs
            
            # Get historical data for comparison
            historical_metrics = self._get_historical_metrics()
            context["historical_metrics"] = historical_metrics
            
        except Exception as e:
            logger.error(f"Failed to gather context: {str(e)}")
            context["error"] = str(e)
        
        return context
    
    def _query_system_logs(self, system: str) -> List[Dict[str, Any]]:
        """
        Query logs for a specific system.
        
        Args:
            system: System name
            
        Returns:
            List of log entries
        """
        try:
            result = self.splunk_tool._run(
                action="search",
                query=f'source="{system}" (ERROR OR WARNING OR CRITICAL)',
                earliest_time="-30m",
                latest_time="now",
                max_results=50,
            )
            
            if result.get("success"):
                return result.get("results", [])
        except Exception as e:
            logger.error(f"Failed to query logs for {system}: {str(e)}")
        
        return []
    
    def _get_historical_metrics(self) -> Dict[str, Any]:
        """
        Get historical metrics for comparison.
        
        Returns:
            Dict with historical metrics
        """
        try:
            result = self.splunk_tool._run(
                action="get_metrics",
                earliest_time="-24h",
                latest_time="-1h",
            )
            
            if result.get("success"):
                return result.get("metrics", [])
        except Exception as e:
            logger.error(f"Failed to get historical metrics: {str(e)}")
        
        return {}
    
    def _perform_root_cause_analysis(
        self,
        state: AgentState,
        context: Dict[str, Any],
    ) -> RootCauseAnalysis:
        """
        Perform root cause analysis using GPT-4.
        
        Args:
            state: Current state
            context: Additional context
            
        Returns:
            Root cause analysis results
        """
        logger.info("Performing root cause analysis with GPT-4")
        
        # Prepare data for analysis
        alerts_summary = [
            {
                "severity": alert.severity.value,
                "title": alert.title,
                "description": alert.description,
                "affected_systems": alert.affected_systems,
                "source": alert.source,
            }
            for alert in state.alerts
        ]
        
        metrics_summary = [
            {
                "name": metric.metric_name,
                "value": metric.value,
                "unit": metric.unit,
                "threshold": metric.threshold,
                "is_anomaly": metric.is_anomaly,
            }
            for metric in state.metrics
        ]
        
        # Create analysis prompt
        prompt = ChatPromptTemplate.from_messages([
            SystemMessage(content="""You are an expert Site Reliability Engineer performing root cause analysis.
            Analyze the provided alerts, metrics, and logs to determine the root cause of the incident.
            
            Provide your analysis in the following JSON format:
            {
                "primary_cause": "The main root cause",
                "contributing_factors": ["Factor 1", "Factor 2"],
                "affected_components": ["Component 1", "Component 2"],
                "confidence_score": 0.85,
                "analysis_method": "Description of analysis approach",
                "recommendations": ["Recommendation 1", "Recommendation 2"]
            }
            """),
            HumanMessage(content=f"""
            Incident ID: {state.incident_id}
            Severity: {state.severity.value}
            
            Alerts:
            {json.dumps(alerts_summary, indent=2)}
            
            Metrics:
            {json.dumps(metrics_summary, indent=2)}
            
            Additional Context:
            {json.dumps({k: v for k, v in context.items() if k != "error"}, indent=2, default=str)}
            
            Perform a thorough root cause analysis and provide your findings.
            """)
        ])
        
        try:
            response = self.llm.invoke(prompt.format_messages())
            
            # Parse LLM response
            analysis_data = self._parse_llm_response(response.content)
            
            # Create RootCauseAnalysis object
            rca = RootCauseAnalysis(
                primary_cause=analysis_data.get("primary_cause", "Unknown cause"),
                contributing_factors=analysis_data.get("contributing_factors", []),
                affected_components=analysis_data.get("affected_components", []),
                confidence_score=analysis_data.get("confidence_score", 0.5),
                analysis_method=analysis_data.get("analysis_method", "GPT-4 analysis"),
                recommendations=analysis_data.get("recommendations", []),
                similar_incidents=self._find_similar_incidents(state),
            )
            
            return rca
            
        except Exception as e:
            logger.error(f"Root cause analysis failed: {str(e)}")
            
            # Return fallback analysis
            return RootCauseAnalysis(
                primary_cause="Analysis failed - manual investigation required",
                contributing_factors=[str(e)],
                affected_components=[alert.affected_systems[0] for alert in state.alerts if alert.affected_systems],
                confidence_score=0.0,
                analysis_method="Fallback analysis",
                recommendations=["Manual investigation required", "Review system logs"],
            )
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """
        Parse LLM response to extract structured data.
        
        Args:
            response: LLM response text
            
        Returns:
            Parsed data dictionary
        """
        try:
            # Try to extract JSON from response
            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            
            if start_idx != -1 and end_idx > start_idx:
                json_str = response[start_idx:end_idx]
                return json.loads(json_str)
            else:
                # Fallback: parse as plain text
                return {
                    "primary_cause": response[:200],
                    "contributing_factors": [],
                    "affected_components": [],
                    "confidence_score": 0.5,
                    "analysis_method": "Text-based analysis",
                    "recommendations": [],
                }
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {str(e)}")
            return {
                "primary_cause": "Failed to parse analysis",
                "contributing_factors": [],
                "affected_components": [],
                "confidence_score": 0.0,
                "analysis_method": "Parse error",
                "recommendations": [],
            }
    
    def _find_similar_incidents(self, state: AgentState) -> List[str]:
        """
        Find similar past incidents from knowledge base.
        
        Args:
            state: Current state
            
        Returns:
            List of similar incident IDs
        """
        # This would query a vector database or knowledge base
        # For now, return empty list
        # TODO: Implement vector similarity search
        return []
    
    def _make_decision(
        self,
        state: AgentState,
        rca: RootCauseAnalysis,
    ) -> AgentDecision:
        """
        Make decision on next steps based on analysis.
        
        Args:
            state: Current state
            rca: Root cause analysis results
            
        Returns:
            Agent decision
        """
        # Determine next agent based on severity and confidence
        if rca.confidence_score < self.config.learning.min_confidence:
            # Low confidence - create ticket for manual review
            next_agent = AgentType.TICKET
            decision = "low_confidence_create_ticket"
            reasoning = f"Analysis confidence ({rca.confidence_score}) below threshold. Manual review required."
        elif state.severity in [Severity.CRITICAL, Severity.HIGH]:
            # High severity - create ticket first, then attempt remediation
            next_agent = AgentType.TICKET
            decision = "high_severity_create_ticket"
            reasoning = f"High severity incident. Creating ticket before attempting remediation."
        elif rca.recommendations and self.config.remediation.enabled:
            # Has recommendations and auto-remediation enabled
            next_agent = AgentType.RESOLUTION
            decision = "proceed_to_remediation"
            reasoning = f"Root cause identified with {len(rca.recommendations)} recommendations. Proceeding to automated remediation."
        else:
            # Default to ticket creation
            next_agent = AgentType.TICKET
            decision = "create_ticket"
            reasoning = "Creating ticket for tracking and manual intervention."
        
        return AgentDecision(
            agent_type=AgentType.ANALYSIS,
            decision=decision,
            reasoning=reasoning,
            confidence=rca.confidence_score,
            next_agent=next_agent,
            metadata={
                "root_cause": rca.primary_cause,
                "recommendations_count": len(rca.recommendations),
            },
        )

# Made with Bob
