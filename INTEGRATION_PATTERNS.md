# Integration Patterns - Agentic AI Operations Support System

This document provides detailed integration patterns and code examples for connecting with ServiceNow, Splunk, Outlook, and database systems.

---

## Table of Contents

1. [ServiceNow Integration](#1-servicenow-integration)
2. [Splunk Integration](#2-splunk-integration)
3. [Outlook/Microsoft Graph Integration](#3-outlookmicrosoft-graph-integration)
4. [Database Integration](#4-database-integration)
5. [LangGraph Agent Orchestration](#5-langgraph-agent-orchestration)

---

## 1. ServiceNow Integration

### 1.1 Configuration

```python
# config/servicenow_config.py
from pydantic_settings import BaseSettings

class ServiceNowConfig(BaseSettings):
    instance_url: str
    username: str
    password: str
    api_version: str = "v2"
    timeout: int = 30
    max_retries: int = 3
    
    class Config:
        env_prefix = "SERVICENOW_"
        env_file = ".env"

# Example .env
# SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
# SERVICENOW_USERNAME=api_user
# SERVICENOW_PASSWORD=secure_password
```

### 1.2 ServiceNow Adapter Implementation

```python
# adapters/servicenow_adapter.py
from pysnow import Client
from typing import Dict, Optional, List
from tenacity import retry, stop_after_attempt, wait_exponential
import logging

logger = logging.getLogger(__name__)

class ServiceNowAdapter:
    """Adapter for ServiceNow ITSM integration"""
    
    def __init__(self, config: ServiceNowConfig):
        self.config = config
        self.client = Client(
            instance=config.instance_url,
            user=config.username,
            password=config.password
        )
        self.incident_resource = self.client.resource(api_path='/table/incident')
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def create_incident(
        self,
        short_description: str,
        description: str,
        severity: int,
        category: str,
        assignment_group: Optional[str] = None,
        caller_id: str = "AI_OPS_SYSTEM"
    ) -> Dict:
        """
        Create a new incident in ServiceNow
        
        Args:
            short_description: Brief summary of the incident
            description: Detailed description
            severity: 1=Critical, 2=High, 3=Moderate, 4=Low
            category: Incident category (e.g., 'database', 'application')
            assignment_group: Group to assign the incident to
            caller_id: ID of the caller (default: AI system)
        
        Returns:
            Dict containing incident details including incident number
        """
        try:
            incident_data = {
                'short_description': short_description,
                'description': description,
                'urgency': severity,
                'impact': severity,
                'priority': self._calculate_priority(severity, severity),
                'category': category,
                'assignment_group': assignment_group,
                'caller_id': caller_id,
                'contact_type': 'automated',
                'state': 'New'
            }
            
            logger.info(f"Creating ServiceNow incident: {short_description}")
            result = self.incident_resource.create(payload=incident_data)
            incident = result.one()
            
            logger.info(f"Created incident: {incident['number']}")
            return incident
            
        except Exception as e:
            logger.error(f"Failed to create incident: {str(e)}")
            raise
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def update_incident(
        self,
        incident_number: str,
        work_notes: str,
        state: Optional[str] = None,
        resolution_code: Optional[str] = None,
        close_notes: Optional[str] = None
    ) -> Dict:
        """
        Update existing incident with work notes and state
        
        Args:
            incident_number: ServiceNow incident number (e.g., INC0010001)
            work_notes: Work notes to add
            state: New state (e.g., 'In Progress', 'Resolved', 'Closed')
            resolution_code: Resolution code when closing
            close_notes: Close notes when closing
        
        Returns:
            Updated incident details
        """
        try:
            # Get incident by number
            query = self.incident_resource.get(query={'number': incident_number})
            incident = query.one()
            
            update_data = {'work_notes': work_notes}
            
            if state:
                update_data['state'] = self._get_state_value(state)
            
            if resolution_code:
                update_data['close_code'] = resolution_code
            
            if close_notes:
                update_data['close_notes'] = close_notes
            
            logger.info(f"Updating incident {incident_number}")
            result = self.incident_resource.update(
                query={'sys_id': incident['sys_id']},
                payload=update_data
            )
            
            return result.one()
            
        except Exception as e:
            logger.error(f"Failed to update incident {incident_number}: {str(e)}")
            raise
    
    async def get_incident(self, incident_number: str) -> Dict:
        """Get incident details by number"""
        try:
            query = self.incident_resource.get(query={'number': incident_number})
            return query.one()
        except Exception as e:
            logger.error(f"Failed to get incident {incident_number}: {str(e)}")
            raise
    
    async def get_open_incidents(
        self,
        assignment_group: Optional[str] = None,
        priority: Optional[int] = None,
        limit: int = 100
    ) -> List[Dict]:
        """
        Retrieve open incidents with optional filters
        
        Args:
            assignment_group: Filter by assignment group
            priority: Filter by priority (1-5)
            limit: Maximum number of results
        
        Returns:
            List of incident dictionaries
        """
        try:
            query_params = {
                'state': 'IN1,2,3'  # New, In Progress, On Hold
            }
            
            if assignment_group:
                query_params['assignment_group'] = assignment_group
            if priority:
                query_params['priority'] = priority
            
            result = self.incident_resource.get(
                query=query_params,
                limit=limit
            )
            
            return result.all()
            
        except Exception as e:
            logger.error(f"Failed to get open incidents: {str(e)}")
            raise
    
    async def assign_incident(
        self,
        incident_number: str,
        assigned_to: str,
        assignment_group: str
    ) -> Dict:
        """Assign incident to a user and group"""
        return await self.update_incident(
            incident_number=incident_number,
            work_notes=f"Assigned to {assigned_to} in group {assignment_group}",
            state="In Progress"
        )
    
    def _calculate_priority(self, urgency: int, impact: int) -> int:
        """Calculate priority based on urgency and impact"""
        priority_matrix = {
            (1, 1): 1,  # Critical
            (1, 2): 2, (2, 1): 2,  # High
            (1, 3): 3, (2, 2): 3, (3, 1): 3,  # Moderate
            (2, 3): 4, (3, 2): 4,  # Low
            (3, 3): 5  # Planning
        }
        return priority_matrix.get((urgency, impact), 3)
    
    def _get_state_value(self, state: str) -> int:
        """Convert state name to ServiceNow state value"""
        state_map = {
            'New': 1,
            'In Progress': 2,
            'On Hold': 3,
            'Resolved': 6,
            'Closed': 7
        }
        return state_map.get(state, 1)
```

### 1.3 ServiceNow Tool Definitions for LangChain

```python
# tools/servicenow_tools.py
from langchain.tools import Tool
from typing import Dict

def create_servicenow_tools(adapter: ServiceNowAdapter) -> list:
    """Create LangChain tools for ServiceNow operations"""
    
    return [
        Tool(
            name="create_servicenow_incident",
            func=lambda x: adapter.create_incident(**eval(x)),
            description="""
            Create a new incident in ServiceNow.
            Input should be a dictionary string with keys:
            - short_description (required): Brief summary
            - description (required): Detailed description
            - severity (required): 1=Critical, 2=High, 3=Moderate, 4=Low
            - category (required): Incident category
            - assignment_group (optional): Group to assign to
            
            Example: "{'short_description': 'Database connection timeout', 'description': 'Multiple connection timeouts detected', 'severity': 2, 'category': 'database'}"
            """
        ),
        Tool(
            name="update_servicenow_incident",
            func=lambda x: adapter.update_incident(**eval(x)),
            description="""
            Update an existing ServiceNow incident.
            Input should be a dictionary string with keys:
            - incident_number (required): Incident number (e.g., INC0010001)
            - work_notes (required): Work notes to add
            - state (optional): New state (In Progress, Resolved, Closed)
            - resolution_code (optional): Resolution code
            - close_notes (optional): Close notes
            
            Example: "{'incident_number': 'INC0010001', 'work_notes': 'Root cause identified', 'state': 'In Progress'}"
            """
        ),
        Tool(
            name="get_servicenow_incident",
            func=adapter.get_incident,
            description="""
            Get details of a specific ServiceNow incident.
            Input: Incident number (e.g., INC0010001)
            Returns: Full incident details
            """
        ),
        Tool(
            name="get_open_incidents",
            func=lambda x: adapter.get_open_incidents(**eval(x) if x else {}),
            description="""
            Get list of open ServiceNow incidents.
            Input: Optional dictionary string with filters:
            - assignment_group (optional): Filter by group
            - priority (optional): Filter by priority (1-5)
            - limit (optional): Max results (default 100)
            
            Example: "{'priority': 1, 'limit': 50}" or "" for all open incidents
            """
        )
    ]
```

---

## 2. Splunk Integration

### 2.1 Configuration

```python
# config/splunk_config.py
from pydantic_settings import BaseSettings

class SplunkConfig(BaseSettings):
    host: str
    port: int = 8089
    username: str
    password: str
    scheme: str = "https"
    verify_ssl: bool = False
    default_index: str = "main"
    
    class Config:
        env_prefix = "SPLUNK_"
        env_file = ".env"
```

### 2.2 Splunk Adapter Implementation

```python
# adapters/splunk_adapter.py
import splunklib.client as client
import splunklib.results as results
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import asyncio
import logging

logger = logging.getLogger(__name__)

class SplunkAdapter:
    """Adapter for Splunk log analysis and monitoring"""
    
    def __init__(self, config: SplunkConfig):
        self.config = config
        self.service = client.connect(
            host=config.host,
            port=config.port,
            username=config.username,
            password=config.password,
            scheme=config.scheme
        )
    
    async def search_errors(
        self,
        index: str,
        time_range: int = 60,  # minutes
        error_level: str = "ERROR",
        source: Optional[str] = None
    ) -> List[Dict]:
        """
        Search for error logs in specified time range
        
        Args:
            index: Splunk index to search
            time_range: Time range in minutes (default: 60)
            error_level: Log level to search for (ERROR, WARN, CRITICAL)
            source: Optional source filter
        
        Returns:
            List of error log entries with counts
        """
        try:
            source_filter = f'source="{source}"' if source else ""
            
            search_query = f'''
            search index={index} level={error_level} {source_filter}
            earliest=-{time_range}m
            | stats count by source, message, host
            | where count > 5
            | sort -count
            '''
            
            logger.info(f"Searching Splunk for {error_level} logs in last {time_range} minutes")
            
            job = self.service.jobs.create(search_query)
            
            # Wait for job completion
            while not job.is_done():
                await asyncio.sleep(1)
            
            # Get results
            result_stream = job.results(output_mode='json')
            reader = results.JSONResultsReader(result_stream)
            
            error_logs = []
            for result in reader:
                if isinstance(result, dict):
                    error_logs.append(result)
            
            logger.info(f"Found {len(error_logs)} error patterns")
            return error_logs
            
        except Exception as e:
            logger.error(f"Failed to search Splunk: {str(e)}")
            raise
    
    async def analyze_patterns(
        self,
        index: str,
        field: str,
        time_range: int = 1440  # 24 hours
    ) -> Dict:
        """
        Analyze patterns in logs using Splunk's ML capabilities
        
        Args:
            index: Splunk index to analyze
            field: Field to analyze for patterns
            time_range: Time range in minutes
        
        Returns:
            Dictionary with anomaly detection results
        """
        try:
            search_query = f'''
            search index={index}
            earliest=-{time_range}m
            | timechart span=1h count by {field}
            | predict count as predicted_count algorithm=LLP
            | eval anomaly=if(count > predicted_count * 1.5, 1, 0)
            | where anomaly=1
            '''
            
            logger.info(f"Analyzing patterns for field: {field}")
            
            job = self.service.jobs.create(search_query)
            
            while not job.is_done():
                await asyncio.sleep(1)
            
            result_stream = job.results(output_mode='json')
            reader = results.JSONResultsReader(result_stream)
            
            anomalies = []
            for result in reader:
                if isinstance(result, dict):
                    anomalies.append(result)
            
            return {
                'anomalies_detected': len(anomalies),
                'details': anomalies,
                'field': field,
                'time_range': time_range
            }
            
        except Exception as e:
            logger.error(f"Failed to analyze patterns: {str(e)}")
            raise
    
    async def search_by_pattern(
        self,
        index: str,
        pattern: str,
        time_range: int = 60
    ) -> List[Dict]:
        """
        Search logs by regex pattern
        
        Args:
            index: Splunk index to search
            pattern: Regex pattern to match
            time_range: Time range in minutes
        
        Returns:
            List of matching log entries
        """
        try:
            search_query = f'''
            search index={index}
            earliest=-{time_range}m
            | regex _raw="{pattern}"
            | head 100
            '''
            
            job = self.service.jobs.create(search_query)
            
            while not job.is_done():
                await asyncio.sleep(1)
            
            result_stream = job.results(output_mode='json')
            reader = results.JSONResultsReader(result_stream)
            
            matches = []
            for result in reader:
                if isinstance(result, dict):
                    matches.append(result)
            
            return matches
            
        except Exception as e:
            logger.error(f"Failed to search by pattern: {str(e)}")
            raise
    
    async def get_metrics(
        self,
        index: str,
        metric_name: str,
        time_range: int = 60
    ) -> Dict:
        """
        Get aggregated metrics from Splunk
        
        Args:
            index: Splunk index
            metric_name: Name of the metric to retrieve
            time_range: Time range in minutes
        
        Returns:
            Dictionary with metric statistics
        """
        try:
            search_query = f'''
            search index={index} metric_name={metric_name}
            earliest=-{time_range}m
            | stats avg(value) as avg_value, 
                    max(value) as max_value, 
                    min(value) as min_value,
                    count as sample_count
            '''
            
            job = self.service.jobs.create(search_query)
            
            while not job.is_done():
                await asyncio.sleep(1)
            
            result_stream = job.results(output_mode='json')
            reader = results.JSONResultsReader(result_stream)
            
            for result in reader:
                if isinstance(result, dict):
                    return result
            
            return {}
            
        except Exception as e:
            logger.error(f"Failed to get metrics: {str(e)}")
            raise
    
    async def create_alert(
        self,
        alert_name: str,
        search_query: str,
        cron_schedule: str,
        webhook_url: str
    ) -> Dict:
        """
        Create a saved search alert in Splunk
        
        Args:
            alert_name: Name for the alert
            search_query: SPL search query
            cron_schedule: Cron schedule (e.g., '*/5 * * * *' for every 5 min)
            webhook_url: Webhook URL to call when alert triggers
        
        Returns:
            Alert configuration details
        """
        try:
            saved_search = self.service.saved_searches.create(
                name=alert_name,
                search=search_query,
                **{
                    'cron_schedule': cron_schedule,
                    'actions': 'webhook',
                    'action.webhook.param.url': webhook_url,
                    'alert_type': 'number of events',
                    'alert_comparator': 'greater than',
                    'alert_threshold': '0',
                    'is_scheduled': True
                }
            )
            
            logger.info(f"Created Splunk alert: {alert_name}")
            return {
                'name': alert_name,
                'status': 'created',
                'schedule': cron_schedule
            }
            
        except Exception as e:
            logger.error(f"Failed to create alert: {str(e)}")
            raise
```

### 2.3 Splunk Tool Definitions

```python
# tools/splunk_tools.py
from langchain.tools import Tool

def create_splunk_tools(adapter: SplunkAdapter) -> list:
    """Create LangChain tools for Splunk operations"""
    
    return [
        Tool(
            name="search_splunk_errors",
            func=lambda x: adapter.search_errors(**eval(x)),
            description="""
            Search Splunk for error logs.
            Input should be a dictionary string with keys:
            - index (required): Splunk index name
            - time_range (optional): Minutes to look back (default: 60)
            - error_level (optional): ERROR, WARN, or CRITICAL (default: ERROR)
            - source (optional): Source filter
            
            Example: "{'index': 'app_logs', 'time_range': 30, 'error_level': 'ERROR'}"
            """
        ),
        Tool(
            name="analyze_log_patterns",
            func=lambda x: adapter.analyze_patterns(**eval(x)),
            description="""
            Analyze log patterns for anomalies using ML.
            Input should be a dictionary string with keys:
            - index (required): Splunk index name
            - field (required): Field to analyze
            - time_range (optional): Minutes to analyze (default: 1440)
            
            Example: "{'index': 'app_logs', 'field': 'response_time', 'time_range': 720}"
            """
        ),
        Tool(
            name="search_splunk_pattern",
            func=lambda x: adapter.search_by_pattern(**eval(x)),
            description="""
            Search Splunk logs by regex pattern.
            Input should be a dictionary string with keys:
            - index (required): Splunk index name
            - pattern (required): Regex pattern to match
            - time_range (optional): Minutes to look back (default: 60)
            
            Example: "{'index': 'app_logs', 'pattern': 'connection.*timeout', 'time_range': 120}"
            """
        ),
        Tool(
            name="get_splunk_metrics",
            func=lambda x: adapter.get_metrics(**eval(x)),
            description="""
            Get aggregated metrics from Splunk.
            Input should be a dictionary string with keys:
            - index (required): Splunk index name
            - metric_name (required): Name of the metric
            - time_range (optional): Minutes to aggregate (default: 60)
            
            Example: "{'index': 'metrics', 'metric_name': 'cpu_usage', 'time_range': 30}"
            """
        )
    ]
```

---

## 3. Outlook/Microsoft Graph Integration

### 3.1 Configuration

```python
# config/outlook_config.py
from pydantic_settings import BaseSettings
from typing import List

class OutlookConfig(BaseSettings):
    tenant_id: str
    client_id: str
    client_secret: str
    sender_email: str
    authority: str = "https://login.microsoftonline.com"
    scope: List[str] = ["https://graph.microsoft.com/.default"]
    
    class Config:
        env_prefix = "OUTLOOK_"
        env_file = ".env"
```

### 3.2 Outlook Adapter Implementation

```python
# adapters/outlook_adapter.py
from msal import ConfidentialClientApplication
from msgraph import GraphServiceClient
from azure.identity import ClientSecretCredential
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class OutlookAdapter:
    """Adapter for Microsoft Outlook/Graph API integration"""
    
    def __init__(self, config: OutlookConfig):
        self.config = config
        self.credential = ClientSecretCredential(
            tenant_id=config.tenant_id,
            client_id=config.client_id,
            client_secret=config.client_secret
        )
        self.client = GraphServiceClient(
            credentials=self.credential,
            scopes=config.scope
        )
    
    async def send_email(
        self,
        to_recipients: List[str],
        subject: str,
        body: str,
        cc_recipients: Optional[List[str]] = None,
        importance: str = "normal",
        is_html: bool = True
    ) -> Dict:
        """
        Send email via Microsoft Graph API
        
        Args:
            to_recipients: List of recipient email addresses
            subject: Email subject
            body: Email body content
            cc_recipients: Optional CC recipients
            importance: Email importance (low, normal, high)
            is_html: Whether body is HTML (default: True)
        
        Returns:
            Dictionary with send status
        """
        try:
            message = {
                "subject": subject,
                "importance": importance,
                "body": {
                    "contentType": "HTML" if is_html else "Text",
                    "content": body
                },
                "toRecipients": [
                    {"emailAddress": {"address": email}} 
                    for email in to_recipients
                ]
            }
            
            if cc_recipients:
                message["ccRecipients"] = [
                    {"emailAddress": {"address": email}} 
                    for email in cc_recipients
                ]
            
            await self.client.users.by_user_id(
                self.config.sender_email
            ).send_mail.post(
                body={"message": message}
            )
            
            logger.info(f"Email sent successfully: {subject}")
            return {
                "status": "sent",
                "subject": subject,
                "recipients": len(to_recipients)
            }
            
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            raise
    
    def format_incident_email(
        self,
        incident_number: str,
        severity: str,
        system: str,
        description: str,
        analysis: str,
        resolution_steps: List[str],
        servicenow_link: Optional[str] = None
    ) -> str:
        """
        Format incident notification email with HTML template
        
        Args:
            incident_number: Incident identifier
            severity: Severity level
            system: Affected system
            description: Incident description
            analysis: Analysis results
            resolution_steps: List of resolution steps
            servicenow_link: Optional link to ServiceNow ticket
        
        Returns:
            HTML formatted email body
        """
        severity_colors = {
            'critical': '#d32f2f',
            'high': '#f57c00',
            'medium': '#fbc02d',
            'low': '#388e3c'
        }
        
        color = severity_colors.get(severity.lower(), '#757575')
        
        steps_html = ''.join([
            f'<li style="margin: 8px 0;">{step}</li>' 
            for step in resolution_steps
        ])
        
        servicenow_section = ''
        if servicenow_link:
            servicenow_section = f'''
            <p style="margin: 20px 0;">
                <a href="{servicenow_link}" 
                   style="background-color: #1976d2; color: white; padding: 10px 20px; 
                          text-decoration: none; border-radius: 4px; display: inline-block;">
                    View in ServiceNow
                </a>
            </p>
            '''
        
        html_template = f'''
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                     line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto;">
            
            <div style="background-color: {color}; color: white; padding: 20px; 
                        border-radius: 8px 8px 0 0;">
                <h1 style="margin: 0; font-size: 24px;">🚨 Incident Alert</h1>
                <p style="margin: 10px 0 0 0; font-size: 18px; font-weight: bold;">
                    {incident_number}
                </p>
            </div>
            
            <div style="background-color: #f5f5f5; padding: 20px; border-left: 4px solid {color};">
                <table style="width: 100%; border-collapse: collapse;">
                    <tr>
                        <td style="padding: 8px 0; font-weight: bold; width: 120px;">Severity:</td>
                        <td style="padding: 8px 0;">
                            <span style="background-color: {color}; color: white; 
                                         padding: 4px 12px; border-radius: 4px; 
                                         text-transform: uppercase; font-size: 12px;">
                                {severity}
                            </span>
                        </td>
                    </tr>
                    <tr>
                        <td style="padding: 8px 0; font-weight: bold;">System:</td>
                        <td style="padding: 8px 0;">{system}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px 0; font-weight: bold;">Description:</td>
                        <td style="padding: 8px 0;">{description}</td>
                    </tr>
                </table>
            </div>
            
            <div style="padding: 20px; background-color: white;">
                <h2 style="color: #1976d2; font-size: 18px; margin-top: 0;">
                    📊 Analysis
                </h2>
                <p style="margin: 10px 0; padding: 15px; background-color: #e3f2fd; 
                          border-left: 4px solid #1976d2; border-radius: 4px;">
                    {analysis}
                </p>
                
                <h2 style="color: #1976d2; font-size: 18px; margin-top: 30px;">
                    🔧 Recommended Actions
                </h2>
                <ol style="margin: 10px 0; padding-left: 20px;">
                    {steps_html}
                </ol>
                
                {servicenow_section}
            </div>
            
            <div style="background-color: #f5f5f5; padding: 15px; 
                        border-radius: 0 0 8px 8px; text-align: center;">
                <p style="margin: 0; font-size: 12px; color: #666;">
                    This is an automated message from the AI Operations Support System.<br>
                    Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
                </p>
            </div>
            
        </body>
        </html>
        '''
        
        return html_template
    
    def format_status_update(
        self,
        incident_number: str,
        status: str,
        update_message: str
    ) -> str:
        """Format status update email"""
        html = f'''
        <!DOCTYPE html>
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6;">
            <h2 style="color: #1976d2;">Incident Status Update</h2>
            <p><strong>Incident:</strong> {incident_number}</p>
            <p><strong>Status:</strong> {status}</p>
            <div style="background-color: #f5f5f5; padding: 15px; border-radius: 5px;">
                <p>{update_message}</p>
            </div>
        </body>
        </html>
        '''
        return html
```

### 3.3 Outlook Tool Definitions

```python
# tools/outlook_tools.py
from langchain.tools import Tool

def create_outlook_tools(adapter: OutlookAdapter) -> list:
    """Create LangChain tools for Outlook operations"""
    
    return [
        Tool(
            name="send_incident_email",
            func=lambda x: adapter.send_email(**eval(x)),
            description="""
            Send incident notification email via Outlook.
            Input should be a dictionary string with keys:
            - to_recipients (required): List of email addresses
            - subject (required): Email subject
            - body (required): Email body (HTML or text)
            - cc_recipients (optional): List of CC email addresses
            - importance (optional): low, normal, or high
            
            Example: "{'to_recipients': ['ops@company.com'], 'subject': 'Critical Incident', 'body': '<html>...</html>', 'importance': 'high'}"
            """
        ),
        Tool(
            name="format_incident_notification",
            func=lambda x: adapter.format_incident_email(**eval(x)),
            description="""
            Format an incident notification email with HTML template.
            Input should be a dictionary string with keys:
            - incident_number (required): Incident ID
            - severity (required): critical, high, medium, or low
            - system (required): Affected system name
            - description (required): Incident description
            - analysis (required): Analysis results
            - resolution_steps (required): List of resolution steps
            - servicenow_link (optional): Link to ServiceNow ticket
            
            Returns: HTML formatted email body
            """
        )
    ]
```

---

*Document continues with Database Integration and LangGraph Orchestration sections...*

See [`DATA_MODELS.md`](DATA_MODELS.md) for complete database schemas and [`IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md) for step-by-step implementation instructions.