"""
Configuration Management for Agentic AI Ops System

This module handles all configuration settings including API keys, endpoints,
and system parameters. Uses environment variables with fallback defaults.
"""

import os
from typing import Dict, List, Optional
from pydantic import BaseModel, Field, validator
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class OpenAIConfig(BaseModel):
    """OpenAI API configuration"""
    api_key: str = Field(..., description="OpenAI API key")
    model: str = Field(default="gpt-4-turbo-preview", description="Model to use")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2000, ge=1)
    timeout: int = Field(default=60, ge=1, description="Request timeout in seconds")
    
    @validator("api_key")
    def validate_api_key(cls, v):
        if not v or v == "your-api-key-here":
            raise ValueError("Valid OpenAI API key is required")
        return v


class ServiceNowConfig(BaseModel):
    """ServiceNow integration configuration"""
    instance_url: str = Field(..., description="ServiceNow instance URL")
    username: str = Field(..., description="ServiceNow username")
    password: str = Field(..., description="ServiceNow password")
    api_version: str = Field(default="v1", description="API version")
    timeout: int = Field(default=30, ge=1)
    
    # Ticket defaults
    default_assignment_group: str = Field(default="IT Operations")
    default_category: str = Field(default="Infrastructure")
    auto_assign: bool = Field(default=True)
    
    @validator("instance_url")
    def validate_url(cls, v):
        if not v.startswith(("http://", "https://")):
            raise ValueError("Instance URL must start with http:// or https://")
        return v.rstrip("/")


class SplunkConfig(BaseModel):
    """Splunk integration configuration"""
    host: str = Field(..., description="Splunk host")
    port: int = Field(default=8089, ge=1, le=65535)
    username: str = Field(..., description="Splunk username")
    password: str = Field(..., description="Splunk password")
    scheme: str = Field(default="https", pattern="^(http|https)$")
    verify_ssl: bool = Field(default=True)
    timeout: int = Field(default=30, ge=1)
    
    # Query defaults
    default_index: str = Field(default="main")
    max_results: int = Field(default=1000, ge=1)
    search_timeout: int = Field(default=300, ge=1)


class OutlookConfig(BaseModel):
    """Outlook/Email configuration"""
    smtp_server: str = Field(..., description="SMTP server address")
    smtp_port: int = Field(default=587, ge=1, le=65535)
    username: str = Field(..., description="Email username")
    password: str = Field(..., description="Email password")
    from_address: str = Field(..., description="From email address")
    use_tls: bool = Field(default=True)
    timeout: int = Field(default=30, ge=1)
    
    # Email defaults
    default_recipients: List[str] = Field(default_factory=list)
    cc_recipients: List[str] = Field(default_factory=list)
    
    @validator("from_address")
    def validate_email(cls, v):
        if "@" not in v:
            raise ValueError("Invalid email address")
        return v


class DatabaseConfig(BaseModel):
    """Database configuration for health checks"""
    host: str = Field(..., description="Database host")
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(..., description="Database name")
    username: str = Field(..., description="Database username")
    password: str = Field(..., description="Database password")
    driver: str = Field(default="postgresql", description="Database driver")
    pool_size: int = Field(default=5, ge=1)
    max_overflow: int = Field(default=10, ge=0)
    timeout: int = Field(default=30, ge=1)


class MonitoringConfig(BaseModel):
    """Monitoring and alerting configuration"""
    check_interval: int = Field(default=60, ge=1, description="Check interval in seconds")
    anomaly_threshold: float = Field(default=2.0, ge=0.0, description="Standard deviations for anomaly")
    alert_cooldown: int = Field(default=300, ge=0, description="Cooldown between alerts in seconds")
    
    # Metric thresholds
    cpu_threshold: float = Field(default=80.0, ge=0.0, le=100.0)
    memory_threshold: float = Field(default=85.0, ge=0.0, le=100.0)
    disk_threshold: float = Field(default=90.0, ge=0.0, le=100.0)
    response_time_threshold: float = Field(default=5000.0, ge=0.0, description="Response time in ms")
    error_rate_threshold: float = Field(default=5.0, ge=0.0, le=100.0, description="Error rate percentage")


class RemediationConfig(BaseModel):
    """Automated remediation configuration"""
    enabled: bool = Field(default=True, description="Enable auto-remediation")
    require_approval_critical: bool = Field(default=True)
    require_approval_high: bool = Field(default=False)
    max_attempts: int = Field(default=3, ge=1)
    retry_delay: int = Field(default=60, ge=1, description="Delay between retries in seconds")
    
    # Allowed actions
    allowed_actions: List[str] = Field(
        default_factory=lambda: [
            "restart_service",
            "clear_cache",
            "scale_resources",
            "rollback_deployment",
            "kill_process"
        ]
    )
    
    # Restricted actions (require approval)
    restricted_actions: List[str] = Field(
        default_factory=lambda: [
            "delete_data",
            "modify_database",
            "change_firewall",
            "shutdown_system"
        ]
    )


class LearningConfig(BaseModel):
    """Machine learning and knowledge base configuration"""
    enabled: bool = Field(default=True)
    min_confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    similarity_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    max_knowledge_entries: int = Field(default=10000, ge=1)
    update_frequency: int = Field(default=3600, ge=1, description="Update frequency in seconds")
    
    # Vector database for similarity search
    vector_db_path: str = Field(default="./data/vector_db")
    embedding_model: str = Field(default="text-embedding-ada-002")


class LoggingConfig(BaseModel):
    """Logging configuration"""
    level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    log_file: str = Field(default="logs/agentic_ops.log")
    max_bytes: int = Field(default=10485760, ge=1, description="Max log file size in bytes")
    backup_count: int = Field(default=5, ge=0)
    console_output: bool = Field(default=True)


class APIConfig(BaseModel):
    """FastAPI server configuration"""
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000, ge=1, le=65535)
    reload: bool = Field(default=False, description="Auto-reload on code changes")
    workers: int = Field(default=4, ge=1)
    
    # Security
    api_key_enabled: bool = Field(default=True)
    api_keys: List[str] = Field(default_factory=list)
    cors_origins: List[str] = Field(default_factory=lambda: ["*"])
    
    # Rate limiting
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_requests: int = Field(default=100, ge=1)
    rate_limit_period: int = Field(default=60, ge=1, description="Period in seconds")


class Config(BaseModel):
    """Main configuration class combining all sub-configurations"""
    
    # Sub-configurations
    openai: OpenAIConfig
    servicenow: ServiceNowConfig
    splunk: SplunkConfig
    outlook: OutlookConfig
    database: DatabaseConfig
    monitoring: MonitoringConfig
    remediation: RemediationConfig
    learning: LearningConfig
    logging: LoggingConfig
    api: APIConfig
    
    # Global settings
    environment: str = Field(default="development", pattern="^(development|staging|production)$")
    debug: bool = Field(default=False)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def load_config() -> Config:
    """
    Load configuration from environment variables.
    
    Returns:
        Config: Loaded configuration object
        
    Raises:
        ValueError: If required configuration is missing or invalid
    """
    try:
        config = Config(
            openai=OpenAIConfig(
                api_key=os.getenv("OPENAI_API_KEY", ""),
                model=os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview"),
                temperature=float(os.getenv("OPENAI_TEMPERATURE", "0.7")),
                max_tokens=int(os.getenv("OPENAI_MAX_TOKENS", "2000")),
            ),
            servicenow=ServiceNowConfig(
                instance_url=os.getenv("SERVICENOW_INSTANCE_URL", ""),
                username=os.getenv("SERVICENOW_USERNAME", ""),
                password=os.getenv("SERVICENOW_PASSWORD", ""),
                default_assignment_group=os.getenv("SERVICENOW_ASSIGNMENT_GROUP", "IT Operations"),
            ),
            splunk=SplunkConfig(
                host=os.getenv("SPLUNK_HOST", ""),
                port=int(os.getenv("SPLUNK_PORT", "8089")),
                username=os.getenv("SPLUNK_USERNAME", ""),
                password=os.getenv("SPLUNK_PASSWORD", ""),
            ),
            outlook=OutlookConfig(
                smtp_server=os.getenv("SMTP_SERVER", ""),
                smtp_port=int(os.getenv("SMTP_PORT", "587")),
                username=os.getenv("EMAIL_USERNAME", ""),
                password=os.getenv("EMAIL_PASSWORD", ""),
                from_address=os.getenv("EMAIL_FROM", ""),
            ),
            database=DatabaseConfig(
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", "5432")),
                database=os.getenv("DB_NAME", "agentic_ops"),
                username=os.getenv("DB_USERNAME", ""),
                password=os.getenv("DB_PASSWORD", ""),
            ),
            monitoring=MonitoringConfig(
                check_interval=int(os.getenv("MONITOR_INTERVAL", "60")),
                anomaly_threshold=float(os.getenv("ANOMALY_THRESHOLD", "2.0")),
            ),
            remediation=RemediationConfig(
                enabled=os.getenv("REMEDIATION_ENABLED", "true").lower() == "true",
                require_approval_critical=os.getenv("REQUIRE_APPROVAL_CRITICAL", "true").lower() == "true",
            ),
            learning=LearningConfig(
                enabled=os.getenv("LEARNING_ENABLED", "true").lower() == "true",
                vector_db_path=os.getenv("VECTOR_DB_PATH", "./data/vector_db"),
            ),
            logging=LoggingConfig(
                level=os.getenv("LOG_LEVEL", "INFO"),
                log_file=os.getenv("LOG_FILE", "logs/agentic_ops.log"),
            ),
            api=APIConfig(
                host=os.getenv("API_HOST", "0.0.0.0"),
                port=int(os.getenv("API_PORT", "8000")),
                api_key_enabled=os.getenv("API_KEY_ENABLED", "true").lower() == "true",
                api_keys=os.getenv("API_KEYS", "").split(",") if os.getenv("API_KEYS") else [],
            ),
            environment=os.getenv("ENVIRONMENT", "development"),
            debug=os.getenv("DEBUG", "false").lower() == "true",
        )
        return config
    except Exception as e:
        raise ValueError(f"Failed to load configuration: {str(e)}")


def get_config() -> Config:
    """
    Get the global configuration instance.
    
    Returns:
        Config: Configuration object
    """
    global _config
    if _config is None:
        _config = load_config()
    return _config


# Global configuration instance
_config: Optional[Config] = None


# Example usage and validation
if __name__ == "__main__":
    try:
        config = load_config()
        print("Configuration loaded successfully!")
        print(f"Environment: {config.environment}")
        print(f"Debug mode: {config.debug}")
        print(f"API host: {config.api.host}:{config.api.port}")
    except Exception as e:
        print(f"Configuration error: {e}")

# Made with Bob
