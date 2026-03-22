"""
Learning Agent

Responsible for updating the knowledge base with incident patterns and resolutions.
"""

import logging
from typing import Any, Dict, List, Optional
import uuid
import json
from datetime import datetime

from ..models.state_models import (
    AgentState,
    AgentType,
    AgentDecision,
    KnowledgeEntry,
    IncidentStatus,
)
from ..config import Config

logger = logging.getLogger(__name__)


class LearningAgent:
    """
    Learning Agent for knowledge base management.
    
    Responsibilities:
    - Extract patterns from incidents
    - Store successful resolutions
    - Update knowledge base
    - Track resolution success rates
    - Enable future incident matching
    """
    
    def __init__(self, config: Config):
        """
        Initialize Learning Agent.
        
        Args:
            config: System configuration
        """
        self.config = config
        self.knowledge_base_path = config.learning.vector_db_path
        self.min_confidence = config.learning.min_confidence
    
    def __call__(self, state: AgentState) -> AgentState:
        """
        Execute learning agent logic.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        logger.info(f"Learning Agent processing incident: {state.incident_id}")
        
        try:
            # Only learn from resolved or failed incidents
            if state.status in [IncidentStatus.RESOLVED, IncidentStatus.FAILED]:
                # Extract incident pattern
                pattern = self._extract_incident_pattern(state)
                
                # Create knowledge entry
                if pattern:
                    knowledge_entry = self._create_knowledge_entry(state, pattern)
                    state.knowledge_entries.append(knowledge_entry)
                    
                    # Store in knowledge base
                    self._store_knowledge(knowledge_entry)
                    
                    logger.info(f"Knowledge entry created: {knowledge_entry.entry_id}")
            
            # Make final decision
            decision = self._make_decision(state)
            state.add_decision(decision)
            
            logger.info("Learning Agent completed")
            
        except Exception as e:
            error_msg = f"Learning Agent error: {str(e)}"
            logger.error(error_msg)
            state.add_error(error_msg)
            
            # Create fallback decision
            decision = AgentDecision(
                agent_type=AgentType.LEARNING,
                decision="learning_failed",
                reasoning=f"Error updating knowledge base: {str(e)}",
                confidence=0.0,
                next_agent=None,
            )
            state.add_decision(decision)
        
        return state
    
    def _extract_incident_pattern(self, state: AgentState) -> Optional[str]:
        """
        Extract a pattern signature from the incident.
        
        Args:
            state: Current state
            
        Returns:
            Pattern string or None
        """
        logger.info("Extracting incident pattern")
        
        # Build pattern from alerts and metrics
        pattern_components = []
        
        # Add severity
        pattern_components.append(f"severity:{state.severity.value}")
        
        # Add alert types
        alert_types = set()
        for alert in state.alerts:
            alert_types.add(alert.source)
            # Extract key terms from title
            title_terms = alert.title.lower().split()
            for term in title_terms:
                if len(term) > 4:  # Only meaningful terms
                    alert_types.add(term)
        
        pattern_components.extend(sorted(alert_types))
        
        # Add metric anomalies
        for metric in state.metrics:
            if metric.is_anomaly:
                pattern_components.append(f"anomaly:{metric.metric_name}")
        
        # Add affected systems
        affected_systems = set()
        for alert in state.alerts:
            affected_systems.update(alert.affected_systems)
        pattern_components.extend(sorted(affected_systems))
        
        if not pattern_components:
            return None
        
        # Create pattern signature
        pattern = " | ".join(pattern_components)
        logger.info(f"Extracted pattern: {pattern}")
        
        return pattern
    
    def _create_knowledge_entry(
        self,
        state: AgentState,
        pattern: str,
    ) -> KnowledgeEntry:
        """
        Create a knowledge base entry from the incident.
        
        Args:
            state: Current state
            pattern: Incident pattern
            
        Returns:
            Knowledge entry
        """
        logger.info("Creating knowledge entry")
        
        # Extract root cause
        root_cause = "Unknown"
        if state.root_cause_analysis:
            root_cause = state.root_cause_analysis.primary_cause
        
        # Extract resolution steps
        resolution_steps = []
        if state.status == IncidentStatus.RESOLVED:
            # Add successful remediation actions
            for action in state.remediation_actions:
                if action.success:
                    resolution_steps.append(
                        f"{action.action_type}: {action.description}"
                    )
            
            # Add recommendations if no actions were taken
            if not resolution_steps and state.root_cause_analysis:
                resolution_steps = state.root_cause_analysis.recommendations
        else:
            # Failed incident - document what was tried
            resolution_steps.append("Automated resolution failed - manual intervention required")
            for action in state.remediation_actions:
                if action.executed:
                    status = "succeeded" if action.success else "failed"
                    resolution_steps.append(
                        f"Attempted {action.action_type}: {status}"
                    )
        
        # Generate tags
        tags = [
            state.severity.value,
            state.status.value,
        ]
        
        # Add alert sources as tags
        for alert in state.alerts:
            tags.append(alert.source)
        
        # Add affected systems as tags
        for alert in state.alerts:
            tags.extend(alert.affected_systems)
        
        # Remove duplicates
        tags = list(set(tags))
        
        # Calculate initial success rate
        success_rate = 1.0 if state.status == IncidentStatus.RESOLVED else 0.0
        
        entry = KnowledgeEntry(
            entry_id=str(uuid.uuid4()),
            incident_pattern=pattern,
            root_cause=root_cause,
            resolution_steps=resolution_steps,
            success_rate=success_rate,
            usage_count=1,
            tags=tags,
        )
        
        return entry
    
    def _store_knowledge(self, entry: KnowledgeEntry) -> None:
        """
        Store knowledge entry in the knowledge base.
        
        Args:
            entry: Knowledge entry to store
        """
        logger.info(f"Storing knowledge entry: {entry.entry_id}")
        
        try:
            # In a production system, this would:
            # 1. Store in a vector database for similarity search
            # 2. Update existing entries if similar patterns exist
            # 3. Maintain success rate statistics
            
            # For now, we'll write to a JSON file
            import os
            os.makedirs(self.knowledge_base_path, exist_ok=True)
            
            file_path = os.path.join(
                self.knowledge_base_path,
                f"{entry.entry_id}.json"
            )
            
            with open(file_path, 'w') as f:
                json.dump(entry.dict(), f, indent=2, default=str)
            
            logger.info(f"Knowledge entry stored: {file_path}")
            
        except Exception as e:
            logger.error(f"Failed to store knowledge entry: {str(e)}")
    
    def search_similar_incidents(
        self,
        pattern: str,
        limit: int = 5,
    ) -> List[KnowledgeEntry]:
        """
        Search for similar incidents in the knowledge base.
        
        Args:
            pattern: Incident pattern to search for
            limit: Maximum number of results
            
        Returns:
            List of similar knowledge entries
        """
        logger.info(f"Searching for similar incidents: {pattern}")
        
        try:
            # In production, this would use vector similarity search
            # For now, we'll do simple keyword matching
            
            import os
            import glob
            
            if not os.path.exists(self.knowledge_base_path):
                return []
            
            similar_entries = []
            pattern_terms = set(pattern.lower().split())
            
            # Load all knowledge entries
            for file_path in glob.glob(
                os.path.join(self.knowledge_base_path, "*.json")
            ):
                try:
                    with open(file_path, 'r') as f:
                        entry_data = json.load(f)
                        entry = KnowledgeEntry(**entry_data)
                        
                        # Calculate similarity score (simple term overlap)
                        entry_terms = set(entry.incident_pattern.lower().split())
                        overlap = len(pattern_terms & entry_terms)
                        similarity = overlap / max(len(pattern_terms), len(entry_terms))
                        
                        if similarity >= self.config.learning.similarity_threshold:
                            similar_entries.append((similarity, entry))
                            
                except Exception as e:
                    logger.error(f"Error loading entry {file_path}: {str(e)}")
                    continue
            
            # Sort by similarity and return top results
            similar_entries.sort(key=lambda x: x[0], reverse=True)
            results = [entry for _, entry in similar_entries[:limit]]
            
            logger.info(f"Found {len(results)} similar incidents")
            return results
            
        except Exception as e:
            logger.error(f"Failed to search knowledge base: {str(e)}")
            return []
    
    def update_entry_success_rate(
        self,
        entry_id: str,
        success: bool,
    ) -> None:
        """
        Update the success rate of a knowledge entry.
        
        Args:
            entry_id: Entry ID to update
            success: Whether the resolution was successful
        """
        logger.info(f"Updating success rate for entry: {entry_id}")
        
        try:
            import os
            file_path = os.path.join(
                self.knowledge_base_path,
                f"{entry_id}.json"
            )
            
            if not os.path.exists(file_path):
                logger.warning(f"Entry not found: {entry_id}")
                return
            
            # Load entry
            with open(file_path, 'r') as f:
                entry_data = json.load(f)
                entry = KnowledgeEntry(**entry_data)
            
            # Update statistics
            entry.usage_count += 1
            total_successes = entry.success_rate * (entry.usage_count - 1)
            if success:
                total_successes += 1
            entry.success_rate = total_successes / entry.usage_count
            entry.updated_at = datetime.utcnow()
            
            # Save updated entry
            with open(file_path, 'w') as f:
                json.dump(entry.dict(), f, indent=2, default=str)
            
            logger.info(
                f"Updated entry {entry_id}: "
                f"usage_count={entry.usage_count}, "
                f"success_rate={entry.success_rate:.2f}"
            )
            
        except Exception as e:
            logger.error(f"Failed to update entry: {str(e)}")
    
    def _make_decision(self, state: AgentState) -> AgentDecision:
        """
        Make final decision.
        
        Args:
            state: Current state
            
        Returns:
            Agent decision
        """
        # This is the final agent in the workflow
        decision_type = "workflow_complete"
        reasoning = "Incident workflow completed. Knowledge base updated."
        
        if state.status == IncidentStatus.RESOLVED:
            reasoning = "Incident resolved successfully. Knowledge base updated with successful resolution."
        elif state.status == IncidentStatus.FAILED:
            reasoning = "Incident resolution failed. Knowledge base updated for future reference."
        
        return AgentDecision(
            agent_type=AgentType.LEARNING,
            decision=decision_type,
            reasoning=reasoning,
            confidence=1.0,
            next_agent=None,  # End of workflow
            metadata={
                "knowledge_entries_created": len(state.knowledge_entries),
                "final_status": state.status.value,
            },
        )

# Made with Bob
