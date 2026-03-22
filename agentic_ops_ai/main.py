"""
Main FastAPI Application

Entry point for the Agentic AI Ops system with REST API endpoints.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime
import uuid

from fastapi import FastAPI, HTTPException, Depends, Security, status
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

from .agent_decision_flow import create_workflow, AgentDecisionFlow
from .models.state_models import (
    AgentState,
    Alert,
    Severity,
    IncidentStatus,
)
from .config import get_config, Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/agentic_ops.log"),
        logging.StreamHandler(),
    ]
)

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Agentic AI Ops System",
    description="Intelligent incident response and remediation system using AI agents",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Load configuration
config = get_config()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.api.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Key security
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    """Verify API key"""
    if not config.api.api_key_enabled:
        return "disabled"
    
    if not api_key or api_key not in config.api.api_keys:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return api_key


# Global workflow instance
workflow: Optional[AgentDecisionFlow] = None


@app.on_event("startup")
async def startup_event():
    """Initialize workflow on startup"""
    global workflow
    logger.info("Starting Agentic AI Ops System...")
    try:
        workflow = create_workflow(config)
        logger.info("Workflow initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize workflow: {str(e)}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down Agentic AI Ops System...")


# Request/Response Models

class AlertRequest(BaseModel):
    """Request model for creating an alert"""
    source: str = Field(..., description="Alert source")
    severity: Severity = Field(..., description="Alert severity")
    title: str = Field(..., description="Alert title")
    description: str = Field(..., description="Alert description")
    affected_systems: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IncidentRequest(BaseModel):
    """Request model for creating an incident"""
    alerts: List[AlertRequest] = Field(..., description="List of alerts")
    severity: Severity = Field(..., description="Incident severity")
    context: Dict[str, Any] = Field(default_factory=dict)


class IncidentResponse(BaseModel):
    """Response model for incident"""
    incident_id: str
    status: str
    severity: str
    created_at: str
    updated_at: str
    alerts_count: int
    ticket_number: Optional[str] = None
    root_cause: Optional[str] = None
    resolution_status: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: str
    version: str
    components: Dict[str, str]


# API Endpoints

@app.get("/", tags=["General"])
async def root():
    """Root endpoint"""
    return {
        "message": "Agentic AI Ops System",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse, tags=["General"])
async def health_check():
    """
    Health check endpoint.
    
    Returns system health status and component availability.
    """
    components = {
        "workflow": "healthy" if workflow else "unhealthy",
        "config": "healthy",
    }
    
    return HealthResponse(
        status="healthy" if all(v == "healthy" for v in components.values()) else "degraded",
        timestamp=datetime.utcnow().isoformat(),
        version="1.0.0",
        components=components,
    )


@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Incidents"],
)
async def create_incident(
    request: IncidentRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Create a new incident and process it through the workflow.
    
    This endpoint:
    1. Creates an incident from the provided alerts
    2. Processes it through the complete agent workflow
    3. Returns the final incident state
    """
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Workflow not initialized",
        )
    
    try:
        # Convert alert requests to Alert objects
        alerts = [
            Alert(
                alert_id=str(uuid.uuid4()),
                source=alert.source,
                severity=alert.severity,
                title=alert.title,
                description=alert.description,
                affected_systems=alert.affected_systems,
                raw_data=alert.metadata,
            )
            for alert in request.alerts
        ]
        
        # Create incident
        initial_state = workflow.create_incident(
            alerts=alerts,
            severity=request.severity,
            context=request.context,
        )
        
        logger.info(f"Created incident: {initial_state.incident_id}")
        
        # Process incident through workflow
        final_state = workflow.process_incident(initial_state)
        
        # Build response
        response = IncidentResponse(
            incident_id=final_state.incident_id,
            status=final_state.status.value,
            severity=final_state.severity.value,
            created_at=final_state.created_at.isoformat(),
            updated_at=final_state.updated_at.isoformat(),
            alerts_count=len(final_state.alerts),
            ticket_number=final_state.ticket.ticket_number if final_state.ticket else None,
            root_cause=final_state.root_cause_analysis.primary_cause if final_state.root_cause_analysis else None,
            resolution_status="resolved" if final_state.status == IncidentStatus.RESOLVED else "pending",
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Failed to create incident: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create incident: {str(e)}",
        )


@app.get(
    "/incidents/{incident_id}",
    response_model=Dict[str, Any],
    tags=["Incidents"],
)
async def get_incident(
    incident_id: str,
    api_key: str = Depends(verify_api_key),
):
    """
    Get incident details by ID.
    
    Returns the current state and history of an incident.
    """
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Workflow not initialized",
        )
    
    try:
        # Get incident status from workflow
        status_info = workflow.get_incident_status(incident_id)
        
        if not status_info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {incident_id} not found",
            )
        
        return status_info
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get incident: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get incident: {str(e)}",
        )


@app.post(
    "/incidents/{incident_id}/retry",
    response_model=IncidentResponse,
    tags=["Incidents"],
)
async def retry_incident(
    incident_id: str,
    api_key: str = Depends(verify_api_key),
):
    """
    Retry a failed incident.
    
    Attempts to reprocess an incident that previously failed.
    """
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Retry functionality not yet implemented",
    )


@app.get(
    "/incidents",
    response_model=List[Dict[str, Any]],
    tags=["Incidents"],
)
async def list_incidents(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 10,
    api_key: str = Depends(verify_api_key),
):
    """
    List incidents with optional filtering.
    
    Query parameters:
    - status: Filter by incident status
    - severity: Filter by severity level
    - limit: Maximum number of results
    """
    # This would query a database or state store
    # For now, return empty list
    return []


@app.post(
    "/alerts/webhook",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Alerts"],
)
async def alert_webhook(
    alert: AlertRequest,
    api_key: str = Depends(verify_api_key),
):
    """
    Webhook endpoint for receiving alerts from monitoring systems.
    
    Automatically creates an incident if alert severity is high enough.
    """
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Workflow not initialized",
        )
    
    try:
        # Check if alert severity warrants incident creation
        if alert.severity in [Severity.CRITICAL, Severity.HIGH]:
            # Create incident from alert
            incident_request = IncidentRequest(
                alerts=[alert],
                severity=alert.severity,
                context={"source": "webhook"},
            )
            
            # Process incident asynchronously (in production, use background tasks)
            response = await create_incident(incident_request, api_key)
            
            return {
                "message": "Alert received and incident created",
                "incident_id": response.incident_id,
            }
        else:
            # Log alert but don't create incident
            logger.info(f"Alert received: {alert.title} (severity: {alert.severity.value})")
            return {
                "message": "Alert received and logged",
                "action": "no_incident_created",
            }
            
    except Exception as e:
        logger.error(f"Failed to process alert webhook: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process alert: {str(e)}",
        )


@app.get(
    "/metrics",
    response_model=Dict[str, Any],
    tags=["Monitoring"],
)
async def get_metrics(
    api_key: str = Depends(verify_api_key),
):
    """
    Get system metrics and statistics.
    
    Returns metrics about incident processing, agent performance, etc.
    """
    # This would aggregate metrics from a metrics store
    return {
        "total_incidents": 0,
        "resolved_incidents": 0,
        "failed_incidents": 0,
        "average_resolution_time": 0,
        "success_rate": 0.0,
    }


@app.get(
    "/config",
    response_model=Dict[str, Any],
    tags=["Configuration"],
)
async def get_configuration(
    api_key: str = Depends(verify_api_key),
):
    """
    Get current system configuration (sanitized).
    
    Returns configuration without sensitive data.
    """
    return {
        "environment": config.environment,
        "debug": config.debug,
        "monitoring": {
            "check_interval": config.monitoring.check_interval,
            "anomaly_threshold": config.monitoring.anomaly_threshold,
        },
        "remediation": {
            "enabled": config.remediation.enabled,
            "max_attempts": config.remediation.max_attempts,
        },
        "learning": {
            "enabled": config.learning.enabled,
            "min_confidence": config.learning.min_confidence,
        },
    }


# Error handlers

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    logger.error(f"HTTP error: {exc.status_code} - {exc.detail}")
    return {
        "error": exc.detail,
        "status_code": exc.status_code,
    }


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return {
        "error": "Internal server error",
        "status_code": 500,
    }


# Main entry point
def main():
    """Run the FastAPI application"""
    uvicorn.run(
        "agentic_ops_ai.main:app",
        host=config.api.host,
        port=config.api.port,
        reload=config.api.reload,
        workers=config.api.workers if not config.api.reload else 1,
        log_level=config.logging.level.lower(),
    )


if __name__ == "__main__":
    main()

# Made with Bob
