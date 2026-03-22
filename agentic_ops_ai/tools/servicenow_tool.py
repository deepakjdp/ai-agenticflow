"""
ServiceNow Integration Tool

LangChain tool for interacting with ServiceNow API to create, update,
and query incident tickets.
"""

import logging
from typing import Any, Dict, List, Optional
import requests
from requests.auth import HTTPBasicAuth
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config import ServiceNowConfig
from ..models.state_models import ServiceNowTicket, Severity

logger = logging.getLogger(__name__)


class ServiceNowToolInput(BaseModel):
    """Input schema for ServiceNow tool"""
    action: str = Field(..., description="Action to perform: create, update, query, add_note")
    ticket_number: Optional[str] = Field(None, description="Ticket number for update/query")
    short_description: Optional[str] = Field(None, description="Brief description")
    description: Optional[str] = Field(None, description="Detailed description")
    priority: Optional[int] = Field(None, description="Priority (1-5)")
    category: Optional[str] = Field(None, description="Ticket category")
    assignment_group: Optional[str] = Field(None, description="Assignment group")
    state: Optional[str] = Field(None, description="Ticket state")
    work_note: Optional[str] = Field(None, description="Work note to add")
    query_filter: Optional[Dict[str, Any]] = Field(None, description="Query filters")


class ServiceNowTool(BaseTool):
    """
    LangChain tool for ServiceNow operations.
    
    Supports creating tickets, updating tickets, querying tickets,
    and adding work notes.
    """
    
    name: str = "servicenow_operations"
    description: str = """
    Interact with ServiceNow to manage incident tickets.
    Actions: create, update, query, add_note
    Use this tool to create new tickets, update existing ones, or query ticket status.
    """
    args_schema: type[BaseModel] = ServiceNowToolInput
    
    config: ServiceNowConfig
    base_url: str
    auth: HTTPBasicAuth
    
    def __init__(self, config: ServiceNowConfig):
        """Initialize ServiceNow tool with configuration"""
        super().__init__()
        self.config = config
        self.base_url = f"{config.instance_url}/api/now/{config.api_version}"
        self.auth = HTTPBasicAuth(config.username, config.password)
    
    def _run(
        self,
        action: str,
        ticket_number: Optional[str] = None,
        short_description: Optional[str] = None,
        description: Optional[str] = None,
        priority: Optional[int] = None,
        category: Optional[str] = None,
        assignment_group: Optional[str] = None,
        state: Optional[str] = None,
        work_note: Optional[str] = None,
        query_filter: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute ServiceNow operation.
        
        Args:
            action: Operation to perform
            ticket_number: Ticket number for update/query operations
            short_description: Brief ticket description
            description: Detailed ticket description
            priority: Ticket priority (1-5)
            category: Ticket category
            assignment_group: Assignment group
            state: Ticket state
            work_note: Work note to add
            query_filter: Filters for query operation
            
        Returns:
            Dict containing operation result
        """
        try:
            if action == "create":
                return self._create_ticket(
                    short_description=short_description,
                    description=description,
                    priority=priority,
                    category=category,
                    assignment_group=assignment_group,
                )
            elif action == "update":
                return self._update_ticket(
                    ticket_number=ticket_number,
                    state=state,
                    priority=priority,
                    assignment_group=assignment_group,
                )
            elif action == "query":
                return self._query_tickets(
                    ticket_number=ticket_number,
                    filters=query_filter,
                )
            elif action == "add_note":
                return self._add_work_note(
                    ticket_number=ticket_number,
                    work_note=work_note,
                )
            else:
                return {"error": f"Unknown action: {action}"}
                
        except Exception as e:
            logger.error(f"ServiceNow operation failed: {str(e)}")
            return {"error": str(e), "success": False}
    
    async def _arun(self, *args, **kwargs) -> Dict[str, Any]:
        """Async version - not implemented, falls back to sync"""
        return self._run(*args, **kwargs)
    
    def _create_ticket(
        self,
        short_description: str,
        description: str,
        priority: int = 3,
        category: Optional[str] = None,
        assignment_group: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a new ServiceNow incident ticket.
        
        Args:
            short_description: Brief description
            description: Detailed description
            priority: Priority level (1-5)
            category: Ticket category
            assignment_group: Assignment group
            
        Returns:
            Dict with ticket details
        """
        url = f"{self.base_url}/table/incident"
        
        payload = {
            "short_description": short_description,
            "description": description,
            "priority": priority,
            "category": category or self.config.default_category,
            "assignment_group": assignment_group or self.config.default_assignment_group,
            "state": "1",  # New
            "impact": "2",  # Medium
            "urgency": "2",  # Medium
        }
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        try:
            response = requests.post(
                url,
                auth=self.auth,
                headers=headers,
                json=payload,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            result = response.json().get("result", {})
            logger.info(f"Created ServiceNow ticket: {result.get('number')}")
            
            return {
                "success": True,
                "ticket_number": result.get("number"),
                "sys_id": result.get("sys_id"),
                "state": result.get("state"),
                "priority": result.get("priority"),
                "assignment_group": result.get("assignment_group"),
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create ticket: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _update_ticket(
        self,
        ticket_number: str,
        state: Optional[str] = None,
        priority: Optional[int] = None,
        assignment_group: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing ServiceNow ticket.
        
        Args:
            ticket_number: Ticket number to update
            state: New state
            priority: New priority
            assignment_group: New assignment group
            
        Returns:
            Dict with update result
        """
        # First, get the sys_id for the ticket
        query_result = self._query_tickets(ticket_number=ticket_number)
        if not query_result.get("success") or not query_result.get("tickets"):
            return {"success": False, "error": "Ticket not found"}
        
        sys_id = query_result["tickets"][0]["sys_id"]
        url = f"{self.base_url}/table/incident/{sys_id}"
        
        payload = {}
        if state:
            payload["state"] = state
        if priority:
            payload["priority"] = priority
        if assignment_group:
            payload["assignment_group"] = assignment_group
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        try:
            response = requests.patch(
                url,
                auth=self.auth,
                headers=headers,
                json=payload,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            result = response.json().get("result", {})
            logger.info(f"Updated ServiceNow ticket: {ticket_number}")
            
            return {
                "success": True,
                "ticket_number": result.get("number"),
                "state": result.get("state"),
                "priority": result.get("priority"),
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to update ticket: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _query_tickets(
        self,
        ticket_number: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Query ServiceNow tickets.
        
        Args:
            ticket_number: Specific ticket to query
            filters: Additional query filters
            
        Returns:
            Dict with query results
        """
        url = f"{self.base_url}/table/incident"
        
        params = {}
        if ticket_number:
            params["sysparm_query"] = f"number={ticket_number}"
        elif filters:
            query_parts = [f"{k}={v}" for k, v in filters.items()]
            params["sysparm_query"] = "^".join(query_parts)
        
        params["sysparm_limit"] = 10
        
        headers = {"Accept": "application/json"}
        
        try:
            response = requests.get(
                url,
                auth=self.auth,
                headers=headers,
                params=params,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            results = response.json().get("result", [])
            tickets = [
                {
                    "ticket_number": r.get("number"),
                    "sys_id": r.get("sys_id"),
                    "short_description": r.get("short_description"),
                    "state": r.get("state"),
                    "priority": r.get("priority"),
                    "assignment_group": r.get("assignment_group"),
                    "assigned_to": r.get("assigned_to"),
                }
                for r in results
            ]
            
            logger.info(f"Queried {len(tickets)} tickets")
            return {"success": True, "tickets": tickets, "count": len(tickets)}
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to query tickets: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _add_work_note(
        self,
        ticket_number: str,
        work_note: str,
    ) -> Dict[str, Any]:
        """
        Add a work note to a ticket.
        
        Args:
            ticket_number: Ticket number
            work_note: Note to add
            
        Returns:
            Dict with result
        """
        # Get sys_id
        query_result = self._query_tickets(ticket_number=ticket_number)
        if not query_result.get("success") or not query_result.get("tickets"):
            return {"success": False, "error": "Ticket not found"}
        
        sys_id = query_result["tickets"][0]["sys_id"]
        url = f"{self.base_url}/table/incident/{sys_id}"
        
        payload = {"work_notes": work_note}
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        
        try:
            response = requests.patch(
                url,
                auth=self.auth,
                headers=headers,
                json=payload,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            logger.info(f"Added work note to ticket: {ticket_number}")
            return {"success": True, "ticket_number": ticket_number}
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to add work note: {str(e)}")
            return {"success": False, "error": str(e)}


def create_servicenow_tool(config: ServiceNowConfig) -> ServiceNowTool:
    """
    Factory function to create ServiceNow tool.
    
    Args:
        config: ServiceNow configuration
        
    Returns:
        Configured ServiceNowTool instance
    """
    return ServiceNowTool(config=config)

# Made with Bob
