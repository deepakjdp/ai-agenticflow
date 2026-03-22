"""
Database Health Check Tool

LangChain tool for checking database health, connections, and performance metrics.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime
import psycopg2
from psycopg2 import pool
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config import DatabaseConfig

logger = logging.getLogger(__name__)


class DatabaseToolInput(BaseModel):
    """Input schema for Database tool"""
    action: str = Field(..., description="Action: check_health, check_connections, run_query, get_metrics")
    query: Optional[str] = Field(None, description="SQL query to execute")
    database: Optional[str] = Field(None, description="Specific database to check")


class DatabaseTool(BaseTool):
    """
    LangChain tool for database health checks and monitoring.
    
    Supports health checks, connection monitoring, and basic queries.
    """
    
    name: str = "database_operations"
    description: str = """
    Check database health, connections, and performance metrics.
    Actions: check_health, check_connections, run_query, get_metrics
    Use this tool to diagnose database-related issues.
    """
    args_schema: type[BaseModel] = DatabaseToolInput
    
    config: DatabaseConfig
    connection_pool: Optional[pool.SimpleConnectionPool] = None
    
    def __init__(self, config: DatabaseConfig):
        """Initialize Database tool with configuration"""
        super().__init__()
        self.config = config
        self._init_connection_pool()
    
    def _init_connection_pool(self) -> None:
        """Initialize database connection pool"""
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                1,
                self.config.pool_size,
                host=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.username,
                password=self.config.password,
            )
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {str(e)}")
            self.connection_pool = None
    
    def _run(
        self,
        action: str,
        query: Optional[str] = None,
        database: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute database operation.
        
        Args:
            action: Operation to perform
            query: SQL query to execute
            database: Specific database to check
            
        Returns:
            Dict containing operation result
        """
        try:
            if action == "check_health":
                return self._check_health()
            elif action == "check_connections":
                return self._check_connections()
            elif action == "run_query":
                if not query:
                    return {"error": "Query is required for run_query action"}
                return self._run_query(query)
            elif action == "get_metrics":
                return self._get_metrics()
            else:
                return {"error": f"Unknown action: {action}"}
                
        except Exception as e:
            logger.error(f"Database operation failed: {str(e)}")
            return {"error": str(e), "success": False}
    
    async def _arun(self, *args, **kwargs) -> Dict[str, Any]:
        """Async version - not implemented, falls back to sync"""
        return self._run(*args, **kwargs)
    
    def _get_connection(self):
        """Get a connection from the pool"""
        if not self.connection_pool:
            self._init_connection_pool()
        
        if self.connection_pool:
            return self.connection_pool.getconn()
        return None
    
    def _return_connection(self, conn) -> None:
        """Return connection to the pool"""
        if self.connection_pool and conn:
            self.connection_pool.putconn(conn)
    
    def _check_health(self) -> Dict[str, Any]:
        """
        Check database health and connectivity.
        
        Returns:
            Dict with health status
        """
        conn = None
        try:
            conn = self._get_connection()
            if not conn:
                return {
                    "success": False,
                    "healthy": False,
                    "error": "Failed to get database connection",
                }
            
            cursor = conn.cursor()
            
            # Check basic connectivity
            cursor.execute("SELECT 1")
            cursor.fetchone()
            
            # Get database version
            cursor.execute("SELECT version()")
            version = cursor.fetchone()[0]
            
            # Get database size
            cursor.execute(f"""
                SELECT pg_size_pretty(pg_database_size('{self.config.database}'))
            """)
            db_size = cursor.fetchone()[0]
            
            # Check if database is accepting connections
            cursor.execute("""
                SELECT datallowconn FROM pg_database 
                WHERE datname = %s
            """, (self.config.database,))
            allow_conn = cursor.fetchone()[0]
            
            cursor.close()
            
            logger.info("Database health check passed")
            return {
                "success": True,
                "healthy": True,
                "version": version,
                "database_size": db_size,
                "accepting_connections": allow_conn,
                "timestamp": datetime.utcnow().isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            return {
                "success": False,
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }
        finally:
            if conn:
                self._return_connection(conn)
    
    def _check_connections(self) -> Dict[str, Any]:
        """
        Check active database connections.
        
        Returns:
            Dict with connection information
        """
        conn = None
        try:
            conn = self._get_connection()
            if not conn:
                return {"success": False, "error": "Failed to get database connection"}
            
            cursor = conn.cursor()
            
            # Get connection statistics
            cursor.execute("""
                SELECT 
                    count(*) as total_connections,
                    count(*) FILTER (WHERE state = 'active') as active_connections,
                    count(*) FILTER (WHERE state = 'idle') as idle_connections,
                    count(*) FILTER (WHERE state = 'idle in transaction') as idle_in_transaction
                FROM pg_stat_activity
                WHERE datname = %s
            """, (self.config.database,))
            
            result = cursor.fetchone()
            
            # Get max connections setting
            cursor.execute("SHOW max_connections")
            max_connections = int(cursor.fetchone()[0])
            
            cursor.close()
            
            total, active, idle, idle_in_trans = result
            utilization = (total / max_connections) * 100 if max_connections > 0 else 0
            
            logger.info(f"Database connections: {total}/{max_connections} ({utilization:.1f}%)")
            return {
                "success": True,
                "total_connections": total,
                "active_connections": active,
                "idle_connections": idle,
                "idle_in_transaction": idle_in_trans,
                "max_connections": max_connections,
                "utilization_percent": round(utilization, 2),
                "healthy": utilization < 80,  # Consider unhealthy if >80% utilized
            }
            
        except Exception as e:
            logger.error(f"Failed to check connections: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            if conn:
                self._return_connection(conn)
    
    def _run_query(self, query: str) -> Dict[str, Any]:
        """
        Execute a SQL query (read-only).
        
        Args:
            query: SQL query to execute
            
        Returns:
            Dict with query results
        """
        conn = None
        try:
            # Safety check - only allow SELECT queries
            if not query.strip().upper().startswith("SELECT"):
                return {
                    "success": False,
                    "error": "Only SELECT queries are allowed for safety",
                }
            
            conn = self._get_connection()
            if not conn:
                return {"success": False, "error": "Failed to get database connection"}
            
            cursor = conn.cursor()
            cursor.execute(query)
            
            # Get column names
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            
            # Fetch results (limit to 100 rows for safety)
            results = cursor.fetchmany(100)
            
            cursor.close()
            
            # Convert to list of dicts
            result_dicts = [dict(zip(columns, row)) for row in results]
            
            logger.info(f"Query executed successfully, returned {len(result_dicts)} rows")
            return {
                "success": True,
                "columns": columns,
                "results": result_dicts,
                "row_count": len(result_dicts),
            }
            
        except Exception as e:
            logger.error(f"Query execution failed: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            if conn:
                self._return_connection(conn)
    
    def _get_metrics(self) -> Dict[str, Any]:
        """
        Get database performance metrics.
        
        Returns:
            Dict with performance metrics
        """
        conn = None
        try:
            conn = self._get_connection()
            if not conn:
                return {"success": False, "error": "Failed to get database connection"}
            
            cursor = conn.cursor()
            
            # Get cache hit ratio
            cursor.execute("""
                SELECT 
                    sum(heap_blks_hit) / nullif(sum(heap_blks_hit) + sum(heap_blks_read), 0) * 100 as cache_hit_ratio
                FROM pg_statio_user_tables
            """)
            cache_hit_ratio = cursor.fetchone()[0] or 0
            
            # Get transaction statistics
            cursor.execute("""
                SELECT 
                    xact_commit,
                    xact_rollback,
                    tup_returned,
                    tup_fetched,
                    tup_inserted,
                    tup_updated,
                    tup_deleted
                FROM pg_stat_database
                WHERE datname = %s
            """, (self.config.database,))
            
            stats = cursor.fetchone()
            
            # Get slow queries count (queries taking > 1 second)
            cursor.execute("""
                SELECT count(*)
                FROM pg_stat_activity
                WHERE state = 'active' 
                AND query_start < now() - interval '1 second'
                AND datname = %s
            """, (self.config.database,))
            slow_queries = cursor.fetchone()[0]
            
            cursor.close()
            
            logger.info("Database metrics retrieved successfully")
            return {
                "success": True,
                "cache_hit_ratio": round(float(cache_hit_ratio), 2),
                "transactions_committed": stats[0],
                "transactions_rolled_back": stats[1],
                "tuples_returned": stats[2],
                "tuples_fetched": stats[3],
                "tuples_inserted": stats[4],
                "tuples_updated": stats[5],
                "tuples_deleted": stats[6],
                "slow_queries_count": slow_queries,
                "timestamp": datetime.utcnow().isoformat(),
            }
            
        except Exception as e:
            logger.error(f"Failed to get metrics: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            if conn:
                self._return_connection(conn)
    
    def __del__(self):
        """Cleanup connection pool on deletion"""
        if self.connection_pool:
            self.connection_pool.closeall()


def create_database_tool(config: DatabaseConfig) -> DatabaseTool:
    """
    Factory function to create Database tool.
    
    Args:
        config: Database configuration
        
    Returns:
        Configured DatabaseTool instance
    """
    return DatabaseTool(config=config)

# Made with Bob
