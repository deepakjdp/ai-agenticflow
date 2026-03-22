"""
Resolution Agent

Responsible for automated remediation actions to resolve incidents.
"""

import logging
from typing import Any, Dict, List, Optional
import uuid
import subprocess
import time

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    RemediationAction,
    Severity,
    IncidentStatus,
)
from ..config import Config

logger = logging.getLogger(__name__)


class ResolutionAgent:
    """
    Resolution Agent for automated remediation.
    
    Responsibilities:
    - Execute automated remediation actions
    - Restart services
    - Clear caches
    - Scale resources
    - Rollback deployments
    - Verify remediation success
    """
    
    def __init__(self, config: Config):
        """
        Initialize Resolution Agent.
        
        Args:
            config: System configuration
        """
        self.config = config
        self.max_attempts = config.remediation.max_attempts
        self.retry_delay = config.remediation.retry_delay
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute resolution agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Resolution Agent processing incident: {state.incident_id}")
        
        try:
            # Generate remediation actions from recommendations
            if state.root_cause_analysis and state.root_cause_analysis.recommendations:
                actions = self._generate_remediation_actions(state)
                state.remediation_actions.extend(actions)
            
            # Execute remediation actions
            if state.remediation_actions:
                self._execute_remediation_actions(state)
            
            # Verify remediation success
            success = self._verify_remediation(state)
            
            # Make decision on next steps
            decision = self._make_decision(state, success)
            state.add_decision(decision)
            
            # Update status
            if success:
                state.update_status(IncidentStatus.RESOLVED)
            else:
                state.update_status(IncidentStatus.RESOLVING)
            
            logger.info(f"Resolution Agent completed. Success: {success}")
            
        except Exception as e:
            error_msg = f"Resolution Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.RESOLUTION,
                decision="remediation_failed",
                reasoning=f"Error during remediation: {str(e)}",
                confidence=0.0,
                next_agent=AgentType.COMMUNICATION,
            )
            state.add_decision(decision)
        
        return state
    
    def _generate_remediation_actions(self, state: AgentState) -> List[RemediationAction]:
        """
        Generate remediation actions from recommendations.
        
        Args:
            state: Current state
            
        Returns:
            List of remediation actions
        """
        logger.info("Generating remediation actions")
        actions = []
        
        if not state.root_cause_analysis:
            return actions
        
        for recommendation in state.root_cause_analysis.recommendations:
            action = self._parse_recommendation_to_action(recommendation, state)
            if action:
                actions.append(action)
        
        return actions
    
    def _parse_recommendation_to_action(
        self,
        recommendation: str,
        state: AgentState,
    ) -> Optional[RemediationAction]:
        """
        Parse a recommendation into a remediation action.
        
        Args:
            recommendation: Recommendation text
            state: Current state
            
        Returns:
            RemediationAction or None
        """
        rec_lower = recommendation.lower()
        
        # Restart service
        if "restart" in rec_lower and "service" in rec_lower:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="restart_service",
                description=recommendation,
                target_system="application_server",
                command="systemctl restart application.service",
                requires_approval=self._requires_approval(state.severity, "restart_service"),
            )
        
        # Clear cache
        elif "clear" in rec_lower and "cache" in rec_lower:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="clear_cache",
                description=recommendation,
                target_system="application_server",
                command="redis-cli FLUSHALL",
                requires_approval=self._requires_approval(state.severity, "clear_cache"),
            )
        
        # Scale resources
        elif "scale" in rec_lower or "increase" in rec_lower:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="scale_resources",
                description=recommendation,
                target_system="kubernetes",
                command="kubectl scale deployment app --replicas=5",
                requires_approval=self._requires_approval(state.severity, "scale_resources"),
            )
        
        # Rollback deployment
        elif "rollback" in rec_lower:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="rollback_deployment",
                description=recommendation,
                target_system="kubernetes",
                command="kubectl rollout undo deployment/app",
                requires_approval=self._requires_approval(state.severity, "rollback_deployment"),
            )
        
        # Kill process
        elif "kill" in rec_lower and "process" in rec_lower:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="kill_process",
                description=recommendation,
                target_system="application_server",
                command="pkill -f 'problematic_process'",
                requires_approval=self._requires_approval(state.severity, "kill_process"),
            )
        
        # Generic action
        else:
            return RemediationAction(
                action_id=str(uuid.uuid4()),
                action_type="manual_action",
                description=recommendation,
                target_system="unknown",
                requires_approval=True,
            )
    
    def _requires_approval(self, severity: Severity, action_type: str) -> bool:
        """
        Determine if action requires approval.
        
        Args:
            severity: Incident severity
            action_type: Type of action
            
        Returns:
            True if approval required
        """
        # Check if action is in restricted list
        if action_type in self.config.remediation.restricted_actions:
            return True
        
        # Check severity-based approval requirements
        if severity == Severity.CRITICAL and self.config.remediation.require_approval_critical:
            return True
        
        if severity == Severity.HIGH and self.config.remediation.require_approval_high:
            return True
        
        return False
    
    def _execute_remediation_actions(self, state: AgentState) -> None:
        """
        Execute remediation actions.
        
        Args:
            state: Current state
        """
        logger.info(f"Executing {len(state.remediation_actions)} remediation actions")
        
        for action in state.remediation_actions:
            if action.executed:
                continue  # Skip already executed actions
            
            # Check if approval is required
            if action.requires_approval and not action.approved:
                logger.info(f"Action {action.action_id} requires approval, skipping")
                continue
            
            # Check if action type is allowed
            if action.action_type not in self.config.remediation.allowed_actions:
                logger.warning(f"Action type {action.action_type} not in allowed list, skipping")
                action.executed = True
                action.success = False
                action.error = "Action type not allowed"
                continue
            
            # Execute action with retry logic
            self._execute_action_with_retry(action)
    
    def _execute_action_with_retry(self, action: RemediationAction) -> None:
        """
        Execute a single action with retry logic.
        
        Args:
            action: Remediation action to execute
        """
        logger.info(f"Executing action: {action.action_type} - {action.description}")
        
        for attempt in range(self.max_attempts):
            try:
                if action.command:
                    # Execute command
                    result = subprocess.run(
                        action.command,
                        shell=True,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                    
                    action.executed = True
                    action.output = result.stdout
                    
                    if result.returncode == 0:
                        action.success = True
                        logger.info(f"Action {action.action_id} executed successfully")
                        break
                    else:
                        action.success = False
                        action.error = result.stderr
                        logger.error(f"Action {action.action_id} failed: {result.stderr}")
                else:
                    # Manual action - mark as executed but not successful
                    action.executed = True
                    action.success = False
                    action.error = "Manual action required"
                    logger.info(f"Manual action required: {action.description}")
                    break
                
            except subprocess.TimeoutExpired:
                logger.error(f"Action {action.action_id} timed out")
                action.executed = True
                action.success = False
                action.error = "Command execution timed out"
                break
                
            except Exception as e:
                logger.error(f"Action {action.action_id} error: {str(e)}")
                action.error = str(e)
                
                if attempt < self.max_attempts - 1:
                    logger.info(f"Retrying in {self.retry_delay} seconds...")
                    time.sleep(self.retry_delay)
                else:
                    action.executed = True
                    action.success = False
    
    def _verify_remediation(self, state: AgentState) -> bool:
        """
        Verify if remediation was successful.
        
        Args:
            state: Current state
            
        Returns:
            True if remediation was successful
        """
        logger.info("Verifying remediation success")
        
        # Check if any actions were executed
        executed_actions = [a for a in state.remediation_actions if a.executed]
        if not executed_actions:
            logger.warning("No actions were executed")
            return False
        
        # Check if all executed actions were successful
        successful_actions = [a for a in executed_actions if a.success]
        success_rate = len(successful_actions) / len(executed_actions)
        
        logger.info(
            f"Remediation success rate: {success_rate * 100:.1f}% "
            f"({len(successful_actions)}/{len(executed_actions)})"
        )
        
        # Consider successful if at least 80% of actions succeeded
        return success_rate >= 0.8
    
    def _make_decision(self, state: AgentState, success: bool) -> AgentDecision:
        """
        Make decision on next steps.
        
        Args:
            state: Current state
            success: Whether remediation was successful
            
        Returns:
            Agent decision
        """
        if success:
            # Remediation successful
            next_agent = AgentType.COMMUNICATION
            decision = "remediation_successful"
            reasoning = "Automated remediation completed successfully. Notifying stakeholders."
            confidence = 0.9
        else:
            # Remediation failed or incomplete
            executed_count = sum(1 for a in state.remediation_actions if a.executed)
            successful_count = sum(1 for a in state.remediation_actions if a.success)
            
            if executed_count == 0:
                decision = "no_actions_executed"
                reasoning = "No remediation actions were executed. Manual intervention required."
            else:
                decision = "remediation_partial"
                reasoning = f"Remediation partially successful ({successful_count}/{executed_count}). Manual intervention may be required."
            
            next_agent = AgentType.COMMUNICATION
            confidence = 0.5
        
        return AgentDecision(
            agent_type=AgentType.RESOLUTION,
            decision=decision,
            reasoning=reasoning,
            confidence=confidence,
            next_agent=next_agent,
            metadata={
                "success": success,
                "actions_executed": sum(1 for a in state.remediation_actions if a.executed),
                "actions_successful": sum(1 for a in state.remediation_actions if a.success),
            },
        )

# Made with Bob
