"""
Email/Outlook Integration Tool

LangChain tool for sending email notifications via SMTP.
"""

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Any, Dict, List, Optional
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from ..config import OutlookConfig

logger = logging.getLogger(__name__)


class EmailToolInput(BaseModel):
    """Input schema for Email tool"""
    action: str = Field(..., description="Action: send_email")
    recipients: List[str] = Field(..., description="List of recipient email addresses")
    subject: str = Field(..., description="Email subject")
    body: str = Field(..., description="Email body (supports HTML)")
    cc: Optional[List[str]] = Field(None, description="CC recipients")
    is_html: bool = Field(False, description="Whether body is HTML")
    priority: str = Field("normal", description="Email priority: low, normal, high")


class EmailTool(BaseTool):
    """
    LangChain tool for sending email notifications.
    
    Supports sending plain text and HTML emails with CC and priority settings.
    """
    
    name: str = "email_operations"
    description: str = """
    Send email notifications to stakeholders.
    Use this tool to notify teams about incidents, resolutions, and status updates.
    Supports HTML formatting and priority settings.
    """
    args_schema: type[BaseModel] = EmailToolInput
    
    config: OutlookConfig
    
    def __init__(self, config: OutlookConfig):
        """Initialize Email tool with configuration"""
        super().__init__()
        self.config = config
    
    def _run(
        self,
        action: str,
        recipients: List[str],
        subject: str,
        body: str,
        cc: Optional[List[str]] = None,
        is_html: bool = False,
        priority: str = "normal",
    ) -> Dict[str, Any]:
        """
        Execute email operation.
        
        Args:
            action: Operation to perform (send_email)
            recipients: List of recipient emails
            subject: Email subject
            body: Email body
            cc: CC recipients
            is_html: Whether body is HTML
            priority: Email priority
            
        Returns:
            Dict containing operation result
        """
        try:
            if action == "send_email":
                return self._send_email(
                    recipients=recipients,
                    subject=subject,
                    body=body,
                    cc=cc,
                    is_html=is_html,
                    priority=priority,
                )
            else:
                return {"error": f"Unknown action: {action}"}
                
        except Exception as e:
            logger.error(f"Email operation failed: {str(e)}")
            return {"error": str(e), "success": False}
    
    async def _arun(self, *args, **kwargs) -> Dict[str, Any]:
        """Async version - not implemented, falls back to sync"""
        return self._run(*args, **kwargs)
    
    def _send_email(
        self,
        recipients: List[str],
        subject: str,
        body: str,
        cc: Optional[List[str]] = None,
        is_html: bool = False,
        priority: str = "normal",
    ) -> Dict[str, Any]:
        """
        Send an email via SMTP.
        
        Args:
            recipients: List of recipient email addresses
            subject: Email subject
            body: Email body
            cc: CC recipients
            is_html: Whether body is HTML
            priority: Email priority (low, normal, high)
            
        Returns:
            Dict with send result
        """
        try:
            # Create message
            msg = MIMEMultipart("alternative")
            msg["From"] = self.config.from_address
            msg["To"] = ", ".join(recipients)
            msg["Subject"] = subject
            
            if cc:
                msg["Cc"] = ", ".join(cc)
            
            # Set priority
            if priority == "high":
                msg["X-Priority"] = "1"
                msg["Importance"] = "high"
            elif priority == "low":
                msg["X-Priority"] = "5"
                msg["Importance"] = "low"
            
            # Attach body
            if is_html:
                msg.attach(MIMEText(body, "html"))
            else:
                msg.attach(MIMEText(body, "plain"))
            
            # Combine all recipients
            all_recipients = recipients + (cc or [])
            
            # Connect to SMTP server and send
            with smtplib.SMTP(
                self.config.smtp_server,
                self.config.smtp_port,
                timeout=self.config.timeout,
            ) as server:
                if self.config.use_tls:
                    server.starttls()
                
                server.login(self.config.username, self.config.password)
                server.send_message(msg)
            
            logger.info(f"Email sent successfully to {len(all_recipients)} recipients")
            return {
                "success": True,
                "recipients": recipients,
                "cc": cc,
                "subject": subject,
                "message": "Email sent successfully",
            }
            
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {str(e)}")
            return {"success": False, "error": f"SMTP error: {str(e)}"}
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def send_incident_notification(
        self,
        incident_id: str,
        severity: str,
        description: str,
        ticket_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send incident notification email.
        
        Args:
            incident_id: Incident identifier
            severity: Incident severity
            description: Incident description
            ticket_number: ServiceNow ticket number
            
        Returns:
            Dict with send result
        """
        subject = f"[{severity.upper()}] Incident Alert: {incident_id}"
        
        body = f"""
        <html>
        <body>
            <h2>Incident Alert</h2>
            <p><strong>Incident ID:</strong> {incident_id}</p>
            <p><strong>Severity:</strong> <span style="color: {'red' if severity == 'critical' else 'orange'};">{severity.upper()}</span></p>
            <p><strong>Description:</strong> {description}</p>
            {f'<p><strong>ServiceNow Ticket:</strong> {ticket_number}</p>' if ticket_number else ''}
            <p><strong>Time:</strong> {self._get_timestamp()}</p>
            <hr>
            <p><em>This is an automated notification from the Agentic AI Ops System.</em></p>
        </body>
        </html>
        """
        
        recipients = self.config.default_recipients or []
        priority = "high" if severity in ["critical", "high"] else "normal"
        
        return self._send_email(
            recipients=recipients,
            subject=subject,
            body=body,
            is_html=True,
            priority=priority,
        )
    
    def send_resolution_notification(
        self,
        incident_id: str,
        resolution_summary: str,
        ticket_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send incident resolution notification.
        
        Args:
            incident_id: Incident identifier
            resolution_summary: Summary of resolution
            ticket_number: ServiceNow ticket number
            
        Returns:
            Dict with send result
        """
        subject = f"[RESOLVED] Incident {incident_id}"
        
        body = f"""
        <html>
        <body>
            <h2>Incident Resolved</h2>
            <p><strong>Incident ID:</strong> {incident_id}</p>
            <p><strong>Status:</strong> <span style="color: green;">RESOLVED</span></p>
            <p><strong>Resolution Summary:</strong></p>
            <p>{resolution_summary}</p>
            {f'<p><strong>ServiceNow Ticket:</strong> {ticket_number}</p>' if ticket_number else ''}
            <p><strong>Resolved At:</strong> {self._get_timestamp()}</p>
            <hr>
            <p><em>This is an automated notification from the Agentic AI Ops System.</em></p>
        </body>
        </html>
        """
        
        recipients = self.config.default_recipients or []
        
        return self._send_email(
            recipients=recipients,
            subject=subject,
            body=body,
            is_html=True,
            priority="normal",
        )
    
    def _get_timestamp(self) -> str:
        """Get formatted timestamp"""
        from datetime import datetime
        return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")


def create_email_tool(config: OutlookConfig) -> EmailTool:
    """
    Factory function to create Email tool.
    
    Args:
        config: Outlook/Email configuration
        
    Returns:
        Configured EmailTool instance
    """
    return EmailTool(config=config)

# Made with Bob
