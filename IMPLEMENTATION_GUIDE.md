# Implementation Guide - Agentic AI Operations Support System

This guide provides step-by-step implementation instructions with complete code examples for building the AI operations support system.

---

## Table of Contents

1. [Database Integration](#1-database-integration)
2. [LangGraph Agent Orchestration](#2-langgraph-agent-orchestration)
3. [Complete Agent Implementation](#3-complete-agent-implementation)
4. [API Server Setup](#4-api-server-setup)
5. [Deployment Configuration](#5-deployment-configuration)

---

## 1. Database Integration

### 1.1 Database Configuration

```python
# config/database_config.py
from pydantic_settings import BaseSettings

class DatabaseConfig(BaseSettings):
    # PostgreSQL (Primary)
    postgres_host: str
    postgres_port: int = 5432
    postgres_db: str
    postgres_user: str
    postgres_password: str
    
    # MySQL (Optional)
    mysql_host: str = None
    mysql_port: int = 3306
    mysql_db: str = None
    mysql_user: str = None
    mysql_password: str = None
    
    # Oracle (Optional)
    oracle_host: str = None
    oracle_port: int = 1521
    oracle_service: str = None
    oracle_user: str = None
    oracle_password: str = None
    
    class Config:
        env_prefix = "DB_"
        env_file = ".env"
```

### 1.2 Database Adapter Implementation

```python
# adapters/database_adapter.py
import psycopg2
import pymysql
import cx_Oracle
from typing import Dict, List, Optional
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)

class DatabaseAdapter:
    """Adapter for database health checks and diagnostics"""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
    
    @contextmanager
    def _get_postgres_connection(self):
        """Context manager for PostgreSQL connections"""
        conn = psycopg2.connect(
            host=self.config.postgres_host,
            port=self.config.postgres_port,
            database=self.config.postgres_db,
            user=self.config.postgres_user,
            password=self.config.postgres_password
        )
        try:
            yield conn
        finally:
            conn.close()
    
    async def check_postgres_health(self) -> Dict:
        """
        Execute comprehensive PostgreSQL health checks
        
        Returns:
            Dictionary with health check results and status
        """
        try:
            with self._get_postgres_connection() as conn:
                health_checks = {}
                cursor = conn.cursor()
                
                # Check 1: Active connections
                cursor.execute("""
                    SELECT count(*) as connection_count 
                    FROM pg_stat_activity 
                    WHERE state = 'active'
                """)
                health_checks['active_connections'] = cursor.fetchone()[0]
                
                # Check 2: Database size
                cursor.execute("""
                    SELECT pg_size_pretty(pg_database_size(current_database())) as size
                """)
                health_checks['database_size'] = cursor.fetchone()[0]
                
                # Check 3: Long running queries
                cursor.execute("""
                    SELECT count(*) 
                    FROM pg_stat_activity 
                    WHERE state = 'active' 
                    AND now() - query_start > interval '5 minutes'
                """)
                health_checks['long_running_queries'] = cursor.fetchone()[0]
                
                # Check 4: Replication lag (if applicable)
                cursor.execute("""
                    SELECT COALESCE(
                        EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())),
                        0
                    ) AS replication_lag_seconds
                """)
                result = cursor.fetchone()
                health_checks['replication_lag_seconds'] = float(result[0]) if result[0] else 0
                
                # Check 5: Cache hit ratio
                cursor.execute("""
                    SELECT 
                        sum(heap_blks_read) as heap_read,
                        sum(heap_blks_hit) as heap_hit,
                        CASE 
                            WHEN sum(heap_blks_hit) + sum(heap_blks_read) = 0 THEN 100
                            ELSE round(sum(heap_blks_hit) * 100.0 / 
                                 (sum(heap_blks_hit) + sum(heap_blks_read)), 2)
                        END as cache_hit_ratio
                    FROM pg_statio_user_tables
                """)
                cache_result = cursor.fetchone()
                health_checks['cache_hit_ratio'] = float(cache_result[2]) if cache_result[2] else 0
                
                # Check 6: Table bloat (top 5 largest tables)
                cursor.execute("""
                    SELECT schemaname, tablename, 
                           pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
                    FROM pg_tables 
                    WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                    ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC 
                    LIMIT 5
                """)
                health_checks['largest_tables'] = [
                    {'schema': row[0], 'table': row[1], 'size': row[2]}
                    for row in cursor.fetchall()
                ]
                
                # Check 7: Deadlocks
                cursor.execute("""
                    SELECT deadlocks 
                    FROM pg_stat_database 
                    WHERE datname = current_database()
                """)
                health_checks['deadlocks'] = cursor.fetchone()[0]
                
                cursor.close()
                
                # Evaluate overall health
                health_checks['status'] = self._evaluate_postgres_health(health_checks)
                health_checks['timestamp'] = datetime.now().isoformat()
                
                logger.info(f"PostgreSQL health check completed: {health_checks['status']}")
                return health_checks
                
        except Exception as e:
            logger.error(f"PostgreSQL health check failed: {str(e)}")
            return {
                'status': 'ERROR',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def _evaluate_postgres_health(self, checks: Dict) -> str:
        """Evaluate overall PostgreSQL health status"""
        if checks['active_connections'] > 80:
            return "CRITICAL"
        elif checks['long_running_queries'] > 10:
            return "CRITICAL"
        elif checks.get('replication_lag_seconds', 0) > 300:
            return "WARNING"
        elif checks.get('cache_hit_ratio', 100) < 90:
            return "WARNING"
        elif checks['long_running_queries'] > 5:
            return "WARNING"
        else:
            return "HEALTHY"
    
    async def run_diagnostic_queries(self) -> Dict:
        """Run comprehensive diagnostic queries"""
        try:
            with self._get_postgres_connection() as conn:
                diagnostics = {}
                cursor = conn.cursor()
                
                # Slow queries (requires pg_stat_statements extension)
                cursor.execute("""
                    SELECT query, calls, total_exec_time, mean_exec_time
                    FROM pg_stat_statements
                    ORDER BY mean_exec_time DESC
                    LIMIT 10
                """)
                diagnostics['slow_queries'] = [
                    {
                        'query': row[0][:100],
                        'calls': row[1],
                        'total_time_ms': float(row[2]),
                        'mean_time_ms': float(row[3])
                    }
                    for row in cursor.fetchall()
                ]
                
                # Unused indexes
                cursor.execute("""
                    SELECT schemaname, tablename, indexname, idx_scan
                    FROM pg_stat_user_indexes
                    WHERE idx_scan = 0
                    AND indexrelname NOT LIKE '%_pkey'
                    ORDER BY pg_relation_size(indexrelid) DESC
                    LIMIT 10
                """)
                diagnostics['unused_indexes'] = [
                    {
                        'schema': row[0],
                        'table': row[1],
                        'index': row[2],
                        'scans': row[3]
                    }
                    for row in cursor.fetchall()
                ]
                
                # Missing indexes (tables with sequential scans)
                cursor.execute("""
                    SELECT schemaname, tablename, seq_scan, seq_tup_read,
                           idx_scan, seq_tup_read / seq_scan as avg_seq_tup
                    FROM pg_stat_user_tables
                    WHERE seq_scan > 0
                    ORDER BY seq_tup_read DESC
                    LIMIT 10
                """)
                diagnostics['high_sequential_scans'] = [
                    {
                        'schema': row[0],
                        'table': row[1],
                        'seq_scans': row[2],
                        'seq_tuples_read': row[3],
                        'index_scans': row[4],
                        'avg_tuples_per_scan': float(row[5])
                    }
                    for row in cursor.fetchall()
                ]
                
                cursor.close()
                
                logger.info("Diagnostic queries completed")
                return diagnostics
                
        except Exception as e:
            logger.error(f"Diagnostic queries failed: {str(e)}")
            return {'error': str(e)}
    
    async def execute_remediation_script(
        self,
        script_type: str,
        parameters: Dict = None
    ) -> Dict:
        """
        Execute pre-approved remediation scripts
        
        Args:
            script_type: Type of remediation (kill_long_queries, vacuum_tables, etc.)
            parameters: Script parameters
        
        Returns:
            Execution results
        """
        parameters = parameters or {}
        
        # Define safe remediation scripts
        remediation_scripts = {
            "kill_long_queries": """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE state = 'active'
                AND now() - query_start > interval '{timeout} minutes'
                AND pid != pg_backend_pid()
                AND usename != 'postgres'
            """,
            "vacuum_table": """
                VACUUM ANALYZE {table_name}
            """,
            "reindex_table": """
                REINDEX TABLE {table_name}
            """,
            "clear_old_logs": """
                DELETE FROM {table_name}
                WHERE created_at < now() - interval '{days} days'
            """,
            "analyze_tables": """
                ANALYZE
            """
        }
        
        if script_type not in remediation_scripts:
            raise ValueError(f"Unknown remediation script: {script_type}")
        
        try:
            script = remediation_scripts[script_type].format(**parameters)
            
            with self._get_postgres_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(script)
                conn.commit()
                
                result = {
                    "script_type": script_type,
                    "status": "executed",
                    "rows_affected": cursor.rowcount,
                    "parameters": parameters,
                    "timestamp": datetime.now().isoformat()
                }
                
                cursor.close()
                
                logger.info(f"Remediation script executed: {script_type}")
                return result
                
        except Exception as e:
            logger.error(f"Remediation script failed: {str(e)}")
            raise
```

### 1.3 Database Tool Definitions

```python
# tools/database_tools.py
from langchain.tools import Tool

def create_database_tools(adapter: DatabaseAdapter) -> list:
    """Create LangChain tools for database operations"""
    
    return [
        Tool(
            name="check_database_health",
            func=adapter.check_postgres_health,
            description="""
            Check PostgreSQL database health metrics.
            No input required.
            Returns comprehensive health check results including:
            - Active connections
            - Database size
            - Long running queries
            - Replication lag
            - Cache hit ratio
            - Overall health status
            """
        ),
        Tool(
            name="run_database_diagnostics",
            func=adapter.run_diagnostic_queries,
            description="""
            Run diagnostic queries to identify database issues.
            No input required.
            Returns:
            - Slow queries
            - Unused indexes
            - Tables with high sequential scans
            """
        ),
        Tool(
            name="execute_db_remediation",
            func=lambda x: adapter.execute_remediation_script(**eval(x)),
            description="""
            Execute pre-approved database remediation scripts.
            Input should be a dictionary string with keys:
            - script_type (required): kill_long_queries, vacuum_table, reindex_table, clear_old_logs, analyze_tables
            - parameters (optional): Script-specific parameters
            
            Examples:
            "{'script_type': 'kill_long_queries', 'parameters': {'timeout': 10}}"
            "{'script_type': 'vacuum_table', 'parameters': {'table_name': 'incidents'}}"
            "{'script_type': 'clear_old_logs', 'parameters': {'table_name': 'application_logs', 'days': 30}}"
            """
        )
    ]
```

---

## 2. LangGraph Agent Orchestration

### 2.1 State Definition

```python
# agents/state.py
from typing import TypedDict, Annotated, Sequence, List, Dict, Optional
from langchain_core.messages import BaseMessage
import operator

class AgentState(TypedDict):
    """Shared state across all agents in the workflow"""
    
    # Messages for agent communication
    messages: Annotated[Sequence[BaseMessage], operator.add]
    
    # Incident information
    incident_id: Optional[str]
    incident_number: Optional[str]
    servicenow_ticket: Optional[str]
    
    # Classification
    severity: Optional[str]  # critical, high, medium, low
    status: Optional[str]  # new, analyzing, in_progress, resolved, closed
    category: Optional[str]
    system: Optional[str]
    
    # Description
    short_description: Optional[str]
    description: Optional[str]
    
    # Analysis data
    error_logs: List[Dict]
    splunk_results: Dict
    db_health: Dict
    root_cause: Optional[str]
    analysis_results: Dict
    
    # Resolution
    resolution_steps: List[str]
    resolution_notes: Optional[str]
    remediation_executed: List[Dict]
    
    # Communication
    emails_sent: List[Dict]
    notifications: List[str]
    
    # Learning
    similar_incidents: List[Dict]
    knowledge_base_entries: List[Dict]
    
    # Control flow
    next_action: Optional[str]
    requires_approval: bool
    error: Optional[str]
```

### 2.2 LangGraph Workflow Implementation

```python
# agents/workflow.py
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)

class AIOperationsWorkflow:
    """Main workflow orchestrator for AI operations system"""
    
    def __init__(
        self,
        servicenow_adapter,
        splunk_adapter,
        outlook_adapter,
        database_adapter,
        openai_api_key: str
    ):
        self.servicenow = servicenow_adapter
        self.splunk = splunk_adapter
        self.outlook = outlook_adapter
        self.database = database_adapter
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            model="gpt-4-turbo-preview",
            temperature=0,
            api_key=openai_api_key
        )
        
        # Create workflow graph
        self.workflow = self._create_workflow()
        self.app = self.workflow.compile()
    
    def _create_workflow(self) -> StateGraph:
        """Create the LangGraph workflow"""
        
        workflow = StateGraph(AgentState)
        
        # Add agent nodes
        workflow.add_node("monitor", self._monitor_agent)
        workflow.add_node("analyze", self._analyze_agent)
        workflow.add_node("create_ticket", self._ticket_agent)
        workflow.add_node("resolve", self._resolution_agent)
        workflow.add_node("communicate", self._communication_agent)
        workflow.add_node("learn", self._learning_agent)
        
        # Define edges
        workflow.add_edge("monitor", "analyze")
        
        workflow.add_conditional_edges(
            "analyze",
            self._should_create_ticket,
            {
                "create_ticket": "create_ticket",
                "auto_resolve": "resolve",
                "end": END
            }
        )
        
        workflow.add_edge("create_ticket", "resolve")
        workflow.add_edge("resolve", "communicate")
        workflow.add_edge("communicate", "learn")
        workflow.add_edge("learn", END)
        
        # Set entry point
        workflow.set_entry_point("monitor")
        
        return workflow
    
    async def _monitor_agent(self, state: AgentState) -> AgentState:
        """Monitor agent - detects issues and anomalies"""
        logger.info("Monitor agent executing...")
        
        try:
            # Check Splunk for errors
            splunk_errors = await self.splunk.search_errors(
                index="app_logs",
                time_range=5,
                error_level="ERROR"
            )
            
            # Check database health
            db_health = await self.database.check_postgres_health()
            
            # Check ServiceNow for critical incidents
            open_incidents = await self.servicenow.get_open_incidents(
                priority=1
            )
            
            # Update state
            state['error_logs'] = splunk_errors
            state['db_health'] = db_health
            state['status'] = 'analyzing'
            
            # Determine severity based on findings
            if db_health.get('status') == 'CRITICAL' or len(splunk_errors) > 50:
                state['severity'] = 'critical'
            elif db_health.get('status') == 'WARNING' or len(splunk_errors) > 20:
                state['severity'] = 'high'
            elif len(splunk_errors) > 5:
                state['severity'] = 'medium'
            else:
                state['severity'] = 'low'
            
            logger.info(f"Monitor agent completed. Severity: {state['severity']}")
            
        except Exception as e:
            logger.error(f"Monitor agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    async def _analyze_agent(self, state: AgentState) -> AgentState:
        """Analysis agent - performs root cause analysis"""
        logger.info("Analysis agent executing...")
        
        try:
            # Create analysis prompt
            analysis_prompt = f"""
            Analyze the following system issues and provide root cause analysis:
            
            Error Logs: {state['error_logs'][:5]}  # Top 5 errors
            Database Health: {state['db_health']}
            Severity: {state['severity']}
            
            Provide:
            1. Root cause analysis
            2. Affected system/component
            3. Recommended resolution steps
            4. Whether this is a known issue
            """
            
            # Use LLM for analysis
            response = await self.llm.ainvoke(analysis_prompt)
            analysis_text = response.content
            
            # Parse response (simplified - in production, use structured output)
            state['root_cause'] = analysis_text
            state['analysis_results'] = {
                'analysis': analysis_text,
                'timestamp': datetime.now().isoformat()
            }
            
            # Determine system and category
            if 'database' in analysis_text.lower():
                state['system'] = 'database'
                state['category'] = 'database'
            elif 'application' in analysis_text.lower():
                state['system'] = 'application'
                state['category'] = 'application'
            else:
                state['system'] = 'unknown'
                state['category'] = 'general'
            
            # Generate short description
            state['short_description'] = f"{state['severity'].upper()}: {state['system']} issue detected"
            state['description'] = analysis_text[:500]
            
            logger.info("Analysis agent completed")
            
        except Exception as e:
            logger.error(f"Analysis agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    def _should_create_ticket(self, state: AgentState) -> str:
        """Decide whether to create a ticket or auto-resolve"""
        
        severity = state.get('severity', 'low')
        error_count = len(state.get('error_logs', []))
        
        # Auto-resolve if low severity and few errors
        if severity == 'low' and error_count < 10:
            return "auto_resolve"
        
        # Create ticket for medium and above
        if severity in ['medium', 'high', 'critical']:
            return "create_ticket"
        
        return "end"
    
    async def _ticket_agent(self, state: AgentState) -> AgentState:
        """Ticket agent - creates and manages ServiceNow tickets"""
        logger.info("Ticket agent executing...")
        
        try:
            # Create ServiceNow incident
            incident = await self.servicenow.create_incident(
                short_description=state['short_description'],
                description=state['description'],
                severity=self._severity_to_int(state['severity']),
                category=state['category']
            )
            
            state['servicenow_ticket'] = incident['number']
            state['incident_number'] = incident['number']
            state['status'] = 'in_progress'
            
            logger.info(f"Created ServiceNow ticket: {incident['number']}")
            
        except Exception as e:
            logger.error(f"Ticket agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    async def _resolution_agent(self, state: AgentState) -> AgentState:
        """Resolution agent - executes remediation actions"""
        logger.info("Resolution agent executing...")
        
        try:
            remediation_results = []
            
            # Execute database remediation if needed
            if state.get('db_health', {}).get('status') in ['WARNING', 'CRITICAL']:
                if state['db_health'].get('long_running_queries', 0) > 5:
                    result = await self.database.execute_remediation_script(
                        script_type='kill_long_queries',
                        parameters={'timeout': 10}
                    )
                    remediation_results.append(result)
                
                # Run ANALYZE to update statistics
                result = await self.database.execute_remediation_script(
                    script_type='analyze_tables'
                )
                remediation_results.append(result)
            
            state['remediation_executed'] = remediation_results
            state['resolution_steps'] = [
                f"Executed {r['script_type']}" for r in remediation_results
            ]
            
            # Update ServiceNow ticket if exists
            if state.get('servicenow_ticket'):
                await self.servicenow.update_incident(
                    incident_number=state['servicenow_ticket'],
                    work_notes=f"Automated remediation executed: {state['resolution_steps']}",
                    state='Resolved'
                )
            
            state['status'] = 'resolved'
            
            logger.info("Resolution agent completed")
            
        except Exception as e:
            logger.error(f"Resolution agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    async def _communication_agent(self, state: AgentState) -> AgentState:
        """Communication agent - sends notifications"""
        logger.info("Communication agent executing...")
        
        try:
            # Format incident email
            email_body = self.outlook.format_incident_email(
                incident_number=state.get('incident_number', 'N/A'),
                severity=state['severity'],
                system=state['system'],
                description=state['description'],
                analysis=state['root_cause'],
                resolution_steps=state['resolution_steps'],
                servicenow_link=f"https://your-instance.service-now.com/incident.do?sysparm_query=number={state.get('servicenow_ticket')}"
            )
            
            # Send email
            email_result = await self.outlook.send_email(
                to_recipients=['ops-team@company.com'],
                subject=f"[{state['severity'].upper()}] {state['short_description']}",
                body=email_body,
                importance='high' if state['severity'] in ['critical', 'high'] else 'normal'
            )
            
            state['emails_sent'] = [email_result]
            
            logger.info("Communication agent completed")
            
        except Exception as e:
            logger.error(f"Communication agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    async def _learning_agent(self, state: AgentState) -> AgentState:
        """Learning agent - updates knowledge base"""
        logger.info("Learning agent executing...")
        
        try:
            # Store incident in knowledge base for future reference
            # This would integrate with a vector database like Pinecone
            
            knowledge_entry = {
                'incident_number': state.get('incident_number'),
                'severity': state['severity'],
                'system': state['system'],
                'root_cause': state['root_cause'],
                'resolution_steps': state['resolution_steps'],
                'effectiveness': 'pending',  # Will be updated based on feedback
                'timestamp': datetime.now().isoformat()
            }
            
            state['knowledge_base_entries'] = [knowledge_entry]
            state['status'] = 'closed'
            
            logger.info("Learning agent completed")
            
        except Exception as e:
            logger.error(f"Learning agent failed: {str(e)}")
            state['error'] = str(e)
        
        return state
    
    def _severity_to_int(self, severity: str) -> int:
        """Convert severity string to ServiceNow integer"""
        severity_map = {
            'critical': 1,
            'high': 2,
            'medium': 3,
            'low': 4
        }
        return severity_map.get(severity, 3)
    
    async def run(self, initial_state: Dict = None) -> Dict:
        """Run the workflow"""
        initial_state = initial_state or {
            'messages': [],
            'error_logs': [],
            'resolution_steps': [],
            'emails_sent': [],
            'remediation_executed': [],
            'similar_incidents': [],
            'knowledge_base_entries': [],
            'requires_approval': False
        }
        
        logger.info("Starting AI Operations workflow...")
        
        try:
            result = await self.app.ainvoke(initial_state)
            logger.info(f"Workflow completed. Status: {result.get('status')}")
            return result
        except Exception as e:
            logger.error(f"Workflow failed: {str(e)}")
            raise
```

---

*Document continues with API Server Setup and Deployment Configuration...*

See [`SECURITY_COMPLIANCE.md`](SECURITY_COMPLIANCE.md) for security details and [`DEPLOYMENT_GUIDE.md`](DEPLOYMENT_GUIDE.md) for deployment instructions.