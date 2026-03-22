"""
Splunk Integration Tool

LangChain tool for querying Splunk logs and metrics for system monitoring
and anomaly detection.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import requests
from requests.auth import HTTPBasicAuth
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config import SplunkConfig

logger = logging.getLogger(__name__)


class SplunkToolInput(BaseModel):
    """Input schema for Splunk tool"""
    action: str = Field(..., description="Action: search, get_metrics, check_errors")
    query: Optional[str] = Field(None, description="Splunk search query")
    index: Optional[str] = Field(None, description="Splunk index to search")
    earliest_time: Optional[str] = Field("-1h", description="Earliest time for search")
    latest_time: Optional[str] = Field("now", description="Latest time for search")
    max_results: Optional[int] = Field(100, description="Maximum results to return")
    metric_name: Optional[str] = Field(None, description="Specific metric to retrieve")


class SplunkTool(BaseTool):
    """
    LangChain tool for Splunk operations.
    
    Supports searching logs, retrieving metrics, and checking for errors.
    """
    
    name: str = "splunk_operations"
    description: str = """
    Query Splunk for logs, metrics, and system health data.
    Actions: search, get_metrics, check_errors
    Use this tool to investigate system issues and gather monitoring data.
    """
    args_schema: type[BaseModel] = SplunkToolInput
    
    config: SplunkConfig
    base_url: str
    auth: HTTPBasicAuth
    
    def __init__(self, config: SplunkConfig):
        """Initialize Splunk tool with configuration"""
        super().__init__()
        self.config = config
        self.base_url = f"{config.scheme}://{config.host}:{config.port}"
        self.auth = HTTPBasicAuth(config.username, config.password)
    
    def _run(
        self,
        action: str,
        query: Optional[str] = None,
        index: Optional[str] = None,
        earliest_time: str = "-1h",
        latest_time: str = "now",
        max_results: int = 100,
        metric_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute Splunk operation.
        
        Args:
            action: Operation to perform
            query: Splunk search query
            index: Index to search
            earliest_time: Start time for search
            latest_time: End time for search
            max_results: Maximum results
            metric_name: Specific metric name
            
        Returns:
            Dict containing operation result
        """
        try:
            if action == "search":
                return self._search_logs(
                    query=query or "*",
                    index=index or self.config.default_index,
                    earliest_time=earliest_time,
                    latest_time=latest_time,
                    max_results=max_results,
                )
            elif action == "get_metrics":
                return self._get_metrics(
                    metric_name=metric_name,
                    index=index or self.config.default_index,
                    earliest_time=earliest_time,
                    latest_time=latest_time,
                )
            elif action == "check_errors":
                return self._check_errors(
                    index=index or self.config.default_index,
                    earliest_time=earliest_time,
                    latest_time=latest_time,
                )
            else:
                return {"error": f"Unknown action: {action}"}
                
        except Exception as e:
            logger.error(f"Splunk operation failed: {str(e)}")
            return {"error": str(e), "success": False}
    
    async def _arun(self, *args, **kwargs) -> Dict[str, Any]:
        """Async version - not implemented, falls back to sync"""
        return self._run(*args, **kwargs)
    
    def _create_search_job(
        self,
        search_query: str,
        earliest_time: str,
        latest_time: str,
    ) -> Optional[str]:
        """
        Create a Splunk search job.
        
        Args:
            search_query: SPL query
            earliest_time: Start time
            latest_time: End time
            
        Returns:
            Search job ID (sid) or None if failed
        """
        url = f"{self.base_url}/services/search/jobs"
        
        payload = {
            "search": search_query,
            "earliest_time": earliest_time,
            "latest_time": latest_time,
            "output_mode": "json",
        }
        
        try:
            response = requests.post(
                url,
                auth=self.auth,
                data=payload,
                verify=self.config.verify_ssl,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            result = response.json()
            sid = result.get("sid")
            logger.info(f"Created Splunk search job: {sid}")
            return sid
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create search job: {str(e)}")
            return None
    
    def _wait_for_job(self, sid: str, timeout: int = 60) -> bool:
        """
        Wait for search job to complete.
        
        Args:
            sid: Search job ID
            timeout: Maximum wait time in seconds
            
        Returns:
            True if job completed successfully
        """
        url = f"{self.base_url}/services/search/jobs/{sid}"
        
        start_time = datetime.now()
        while (datetime.now() - start_time).seconds < timeout:
            try:
                response = requests.get(
                    url,
                    auth=self.auth,
                    params={"output_mode": "json"},
                    verify=self.config.verify_ssl,
                    timeout=10,
                )
                response.raise_for_status()
                
                entry = response.json().get("entry", [{}])[0]
                content = entry.get("content", {})
                
                if content.get("isDone"):
                    return True
                    
            except requests.exceptions.RequestException as e:
                logger.error(f"Error checking job status: {str(e)}")
                return False
        
        logger.warning(f"Search job {sid} timed out")
        return False
    
    def _get_search_results(self, sid: str, max_results: int) -> List[Dict[str, Any]]:
        """
        Get results from completed search job.
        
        Args:
            sid: Search job ID
            max_results: Maximum results to retrieve
            
        Returns:
            List of search results
        """
        url = f"{self.base_url}/services/search/jobs/{sid}/results"
        
        params = {
            "output_mode": "json",
            "count": max_results,
        }
        
        try:
            response = requests.get(
                url,
                auth=self.auth,
                params=params,
                verify=self.config.verify_ssl,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            
            results = response.json().get("results", [])
            return results
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get search results: {str(e)}")
            return []
    
    def _search_logs(
        self,
        query: str,
        index: str,
        earliest_time: str,
        latest_time: str,
        max_results: int,
    ) -> Dict[str, Any]:
        """
        Search Splunk logs.
        
        Args:
            query: Search query
            index: Index to search
            earliest_time: Start time
            latest_time: End time
            max_results: Maximum results
            
        Returns:
            Dict with search results
        """
        # Build SPL query
        if not query.startswith("search"):
            query = f"search {query}"
        
        full_query = f"{query} index={index}"
        
        # Create search job
        sid = self._create_search_job(full_query, earliest_time, latest_time)
        if not sid:
            return {"success": False, "error": "Failed to create search job"}
        
        # Wait for completion
        if not self._wait_for_job(sid, timeout=self.config.search_timeout):
            return {"success": False, "error": "Search job timed out"}
        
        # Get results
        results = self._get_search_results(sid, max_results)
        
        logger.info(f"Splunk search returned {len(results)} results")
        return {
            "success": True,
            "results": results,
            "count": len(results),
            "query": full_query,
        }
    
    def _get_metrics(
        self,
        metric_name: Optional[str],
        index: str,
        earliest_time: str,
        latest_time: str,
    ) -> Dict[str, Any]:
        """
        Get system metrics from Splunk.
        
        Args:
            metric_name: Specific metric to retrieve
            index: Index to search
            earliest_time: Start time
            latest_time: End time
            
        Returns:
            Dict with metrics data
        """
        # Build metrics query
        if metric_name:
            query = f"search index={index} metric_name={metric_name} | stats avg(value) as avg_value, max(value) as max_value, min(value) as min_value by metric_name"
        else:
            query = f"search index={index} | stats avg(cpu_percent) as avg_cpu, avg(memory_percent) as avg_memory, avg(disk_percent) as avg_disk"
        
        sid = self._create_search_job(query, earliest_time, latest_time)
        if not sid:
            return {"success": False, "error": "Failed to create search job"}
        
        if not self._wait_for_job(sid):
            return {"success": False, "error": "Search job timed out"}
        
        results = self._get_search_results(sid, max_results=100)
        
        logger.info(f"Retrieved {len(results)} metric data points")
        return {
            "success": True,
            "metrics": results,
            "count": len(results),
        }
    
    def _check_errors(
        self,
        index: str,
        earliest_time: str,
        latest_time: str,
    ) -> Dict[str, Any]:
        """
        Check for errors in logs.
        
        Args:
            index: Index to search
            earliest_time: Start time
            latest_time: End time
            
        Returns:
            Dict with error information
        """
        # Search for common error patterns
        query = f'search index={index} (ERROR OR CRITICAL OR FATAL OR "Exception" OR "failed") | stats count by source, log_level | sort -count'
        
        sid = self._create_search_job(query, earliest_time, latest_time)
        if not sid:
            return {"success": False, "error": "Failed to create search job"}
        
        if not self._wait_for_job(sid):
            return {"success": False, "error": "Search job timed out"}
        
        results = self._get_search_results(sid, max_results=50)
        
        total_errors = sum(int(r.get("count", 0)) for r in results)
        
        logger.info(f"Found {total_errors} errors in logs")
        return {
            "success": True,
            "total_errors": total_errors,
            "error_breakdown": results,
            "has_errors": total_errors > 0,
        }


def create_splunk_tool(config: SplunkConfig) -> SplunkTool:
    """
    Factory function to create Splunk tool.
    
    Args:
        config: Splunk configuration
        
    Returns:
        Configured SplunkTool instance
    """
    return SplunkTool(config=config)

# Made with Bob
