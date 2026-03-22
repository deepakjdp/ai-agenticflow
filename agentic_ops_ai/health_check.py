"""
Health Check Module for Agentic AI Ops System

Provides comprehensive health checks for all system components including
database, Redis, external APIs, and application status.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional
from datetime import datetime

import psycopg2
import requests
from openai import OpenAI

logger = logging.getLogger(__name__)


class HealthChecker:
    """Comprehensive health check for all system components"""
    
    def __init__(self, config):
        """
        Initialize health checker with configuration.
        
        Args:
            config: Application configuration object
        """
        self.config = config
        self.start_time = time.time()
    
    def check_database(self) -> Dict[str, Any]:
        """
        Check PostgreSQL database connectivity and health.
        
        Returns:
            Dict with status and details
        """
        try:
            start = time.time()
            conn = psycopg2.connect(
                host=self.config.database.host,
                port=self.config.database.port,
                database=self.config.database.database,
                user=self.config.database.username,
                password=self.config.database.password,
                connect_timeout=5
            )
            
            # Test query
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            conn.close()
            
            response_time = (time.time() - start) * 1000  # Convert to ms
            
            return {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "message": "Database connection successful"
            }
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "Database connection failed"
            }
    
    def check_redis(self) -> Dict[str, Any]:
        """
        Check Redis connectivity and health.
        
        Returns:
            Dict with status and details
        """
        try:
            import redis
            import os
            
            redis_url = os.getenv("REDIS_URL")
            if not redis_url:
                return {
                    "status": "not_configured",
                    "message": "Redis URL not configured"
                }
            
            start = time.time()
            r = redis.from_url(redis_url, socket_connect_timeout=5)
            r.ping()
            response_time = (time.time() - start) * 1000
            
            # Get Redis info
            info = r.info()
            
            return {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "version": info.get("redis_version", "unknown"),
                "connected_clients": info.get("connected_clients", 0),
                "used_memory_human": info.get("used_memory_human", "unknown"),
                "message": "Redis connection successful"
            }
        except ImportError:
            return {
                "status": "not_available",
                "message": "Redis client not installed"
            }
        except Exception as e:
            logger.error(f"Redis health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "Redis connection failed"
            }
    
    def check_openai(self) -> Dict[str, Any]:
        """
        Check OpenAI API connectivity.
        
        Returns:
            Dict with status and details
        """
        try:
            start = time.time()
            client = OpenAI(api_key=self.config.openai.api_key)
            
            # Simple API test - list models
            models = client.models.list()
            response_time = (time.time() - start) * 1000
            
            return {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "model": self.config.openai.model,
                "message": "OpenAI API accessible"
            }
        except Exception as e:
            logger.error(f"OpenAI health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "OpenAI API connection failed"
            }
    
    def check_servicenow(self) -> Dict[str, Any]:
        """
        Check ServiceNow API connectivity.
        
        Returns:
            Dict with status and details
        """
        try:
            if not self.config.servicenow.instance_url:
                return {
                    "status": "not_configured",
                    "message": "ServiceNow not configured"
                }
            
            start = time.time()
            url = f"{self.config.servicenow.instance_url}/api/now/table/incident"
            
            response = requests.get(
                url,
                auth=(self.config.servicenow.username, self.config.servicenow.password),
                params={"sysparm_limit": 1},
                timeout=10
            )
            response_time = (time.time() - start) * 1000
            
            if response.status_code == 200:
                return {
                    "status": "healthy",
                    "response_time_ms": round(response_time, 2),
                    "message": "ServiceNow API accessible"
                }
            else:
                return {
                    "status": "degraded",
                    "status_code": response.status_code,
                    "message": f"ServiceNow returned status {response.status_code}"
                }
        except Exception as e:
            logger.error(f"ServiceNow health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "ServiceNow connection failed"
            }
    
    def check_splunk(self) -> Dict[str, Any]:
        """
        Check Splunk API connectivity.
        
        Returns:
            Dict with status and details
        """
        try:
            if not self.config.splunk.host:
                return {
                    "status": "not_configured",
                    "message": "Splunk not configured"
                }
            
            start = time.time()
            url = f"{self.config.splunk.scheme}://{self.config.splunk.host}:{self.config.splunk.port}/services/server/info"
            
            response = requests.get(
                url,
                auth=(self.config.splunk.username, self.config.splunk.password),
                verify=self.config.splunk.verify_ssl,
                timeout=10
            )
            response_time = (time.time() - start) * 1000
            
            if response.status_code == 200:
                return {
                    "status": "healthy",
                    "response_time_ms": round(response_time, 2),
                    "message": "Splunk API accessible"
                }
            else:
                return {
                    "status": "degraded",
                    "status_code": response.status_code,
                    "message": f"Splunk returned status {response.status_code}"
                }
        except Exception as e:
            logger.error(f"Splunk health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "Splunk connection failed"
            }
    
    def check_email(self) -> Dict[str, Any]:
        """
        Check email/SMTP connectivity.
        
        Returns:
            Dict with status and details
        """
        try:
            import smtplib
            
            if not self.config.outlook.smtp_server:
                return {
                    "status": "not_configured",
                    "message": "Email not configured"
                }
            
            start = time.time()
            
            # Test SMTP connection
            if self.config.outlook.use_tls:
                server = smtplib.SMTP(
                    self.config.outlook.smtp_server,
                    self.config.outlook.smtp_port,
                    timeout=10
                )
                server.starttls()
            else:
                server = smtplib.SMTP_SSL(
                    self.config.outlook.smtp_server,
                    self.config.outlook.smtp_port,
                    timeout=10
                )
            
            server.login(self.config.outlook.username, self.config.outlook.password)
            server.quit()
            
            response_time = (time.time() - start) * 1000
            
            return {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "smtp_server": self.config.outlook.smtp_server,
                "message": "Email server accessible"
            }
        except Exception as e:
            logger.error(f"Email health check failed: {str(e)}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "message": "Email server connection failed"
            }
    
    def get_system_info(self) -> Dict[str, Any]:
        """
        Get system information and metrics.
        
        Returns:
            Dict with system information
        """
        uptime = time.time() - self.start_time
        
        return {
            "uptime_seconds": round(uptime, 2),
            "uptime_human": self._format_uptime(uptime),
            "timestamp": datetime.utcnow().isoformat(),
            "environment": self.config.environment,
            "version": "1.0.0"
        }
    
    def _format_uptime(self, seconds: float) -> str:
        """Format uptime in human-readable format"""
        days = int(seconds // 86400)
        hours = int((seconds % 86400) // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        if minutes > 0:
            parts.append(f"{minutes}m")
        parts.append(f"{secs}s")
        
        return " ".join(parts)
    
    async def check_all(self) -> Dict[str, Any]:
        """
        Run all health checks.
        
        Returns:
            Dict with all health check results
        """
        logger.info("Running comprehensive health checks...")
        
        # Run all checks
        checks = {
            "database": self.check_database(),
            "redis": self.check_redis(),
            "openai": self.check_openai(),
            "servicenow": self.check_servicenow(),
            "splunk": self.check_splunk(),
            "email": self.check_email(),
        }
        
        # Determine overall status
        statuses = [check["status"] for check in checks.values()]
        
        if all(s in ["healthy", "not_configured"] for s in statuses):
            overall_status = "healthy"
        elif any(s == "unhealthy" for s in statuses):
            overall_status = "unhealthy"
        else:
            overall_status = "degraded"
        
        return {
            "status": overall_status,
            "system": self.get_system_info(),
            "components": checks
        }


def create_health_checker(config) -> HealthChecker:
    """
    Factory function to create a health checker instance.
    
    Args:
        config: Application configuration
        
    Returns:
        HealthChecker instance
    """
    return HealthChecker(config)


# Example usage
if __name__ == "__main__":
    from config import get_config
    
    config = get_config()
    checker = HealthChecker(config)
    
    # Run health checks
    result = asyncio.run(checker.check_all())
    
    print(f"Overall Status: {result['status']}")
    print(f"Uptime: {result['system']['uptime_human']}")
    print("\nComponent Status:")
    for component, status in result['components'].items():
        print(f"  {component}: {status['status']}")

# Made with Bob
