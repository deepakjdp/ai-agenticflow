# Security, Deployment, and Operations Guide

This document covers security and compliance requirements, deployment architecture, monitoring strategies, and testing approaches for the agentic AI operations support system.

---

## Table of Contents

1. [Security & Compliance](#1-security--compliance)
2. [Deployment Architecture](#2-deployment-architecture)
3. [Monitoring & Observability](#3-monitoring--observability)
4. [Testing Strategy](#4-testing-strategy)

---

## 1. Security & Compliance

### 1.1 Authentication & Authorization

#### OAuth2/OIDC Implementation

```python
# security/auth.py
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
from typing import Optional

# Configuration
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class User:
    def __init__(self, username: str, email: str, roles: list):
        self.username = username
        self.email = email
        self.roles = roles

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """Validate token and return current user"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Get user from database
    user = get_user_from_db(username)
    if user is None:
        raise credentials_exception
    
    return user

def require_role(required_role: str):
    """Decorator to require specific role"""
    async def role_checker(current_user: User = Depends(get_current_user)):
        if required_role not in current_user.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions"
            )
        return current_user
    return role_checker
```

#### Role-Based Access Control (RBAC)

```python
# security/rbac.py
from enum import Enum
from typing import List, Dict

class Role(Enum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"
    AI_AGENT = "ai_agent"

class Permission(Enum):
    # Incident permissions
    CREATE_INCIDENT = "create_incident"
    UPDATE_INCIDENT = "update_incident"
    DELETE_INCIDENT = "delete_incident"
    VIEW_INCIDENT = "view_incident"
    
    # Agent permissions
    EXECUTE_AGENT = "execute_agent"
    APPROVE_REMEDIATION = "approve_remediation"
    
    # System permissions
    MANAGE_USERS = "manage_users"
    VIEW_AUDIT_LOGS = "view_audit_logs"
    CONFIGURE_SYSTEM = "configure_system"

# Role-Permission mapping
ROLE_PERMISSIONS: Dict[Role, List[Permission]] = {
    Role.ADMIN: [
        Permission.CREATE_INCIDENT,
        Permission.UPDATE_INCIDENT,
        Permission.DELETE_INCIDENT,
        Permission.VIEW_INCIDENT,
        Permission.EXECUTE_AGENT,
        Permission.APPROVE_REMEDIATION,
        Permission.MANAGE_USERS,
        Permission.VIEW_AUDIT_LOGS,
        Permission.CONFIGURE_SYSTEM,
    ],
    Role.OPERATOR: [
        Permission.CREATE_INCIDENT,
        Permission.UPDATE_INCIDENT,
        Permission.VIEW_INCIDENT,
        Permission.EXECUTE_AGENT,
        Permission.APPROVE_REMEDIATION,
        Permission.VIEW_AUDIT_LOGS,
    ],
    Role.VIEWER: [
        Permission.VIEW_INCIDENT,
        Permission.VIEW_AUDIT_LOGS,
    ],
    Role.AI_AGENT: [
        Permission.CREATE_INCIDENT,
        Permission.UPDATE_INCIDENT,
        Permission.VIEW_INCIDENT,
        Permission.EXECUTE_AGENT,
    ]
}

def has_permission(user: User, permission: Permission) -> bool:
    """Check if user has specific permission"""
    for role in user.roles:
        if permission in ROLE_PERMISSIONS.get(Role(role), []):
            return True
    return False
```

### 1.2 Secrets Management

#### AWS Secrets Manager Integration

```python
# security/secrets.py
import boto3
import json
from typing import Dict
from functools import lru_cache

class SecretsManager:
    """Manage secrets using AWS Secrets Manager"""
    
    def __init__(self, region_name: str = "us-east-1"):
        self.client = boto3.client('secretsmanager', region_name=region_name)
    
    @lru_cache(maxsize=128)
    def get_secret(self, secret_name: str) -> Dict:
        """Retrieve secret from AWS Secrets Manager"""
        try:
            response = self.client.get_secret_value(SecretId=secret_name)
            return json.loads(response['SecretString'])
        except Exception as e:
            logger.error(f"Failed to retrieve secret {secret_name}: {str(e)}")
            raise
    
    def rotate_secret(self, secret_name: str):
        """Trigger secret rotation"""
        try:
            self.client.rotate_secret(SecretId=secret_name)
            logger.info(f"Secret rotation initiated for {secret_name}")
        except Exception as e:
            logger.error(f"Failed to rotate secret {secret_name}: {str(e)}")
            raise

# Usage
secrets_manager = SecretsManager()

# Get database credentials
db_credentials = secrets_manager.get_secret("ai-ops/database")
DB_USERNAME = db_credentials['username']
DB_PASSWORD = db_credentials['password']

# Get API keys
api_keys = secrets_manager.get_secret("ai-ops/api-keys")
OPENAI_API_KEY = api_keys['openai']
SERVICENOW_PASSWORD = api_keys['servicenow']
```

### 1.3 Data Encryption

#### Encryption at Rest and in Transit

```python
# security/encryption.py
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2
import base64

class DataEncryption:
    """Handle data encryption/decryption"""
    
    def __init__(self, master_key: str):
        self.fernet = Fernet(master_key.encode())
    
    def encrypt(self, data: str) -> str:
        """Encrypt sensitive data"""
        return self.fernet.encrypt(data.encode()).decode()
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        return self.fernet.decrypt(encrypted_data.encode()).decode()
    
    @staticmethod
    def generate_key(password: str, salt: bytes) -> bytes:
        """Generate encryption key from password"""
        kdf = PBKDF2(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))

# Encrypt sensitive fields in database
class EncryptedField:
    """SQLAlchemy custom type for encrypted fields"""
    
    def __init__(self, encryption: DataEncryption):
        self.encryption = encryption
    
    def process_bind_param(self, value, dialect):
        """Encrypt before storing"""
        if value is not None:
            return self.encryption.encrypt(value)
        return value
    
    def process_result_value(self, value, dialect):
        """Decrypt after retrieving"""
        if value is not None:
            return self.encryption.decrypt(value)
        return value
```

### 1.4 Audit Logging

```python
# security/audit.py
from datetime import datetime
from typing import Dict, Optional
import logging

class AuditLogger:
    """Comprehensive audit logging"""
    
    def __init__(self):
        self.logger = logging.getLogger("audit")
    
    def log_action(
        self,
        user: str,
        action: str,
        resource: str,
        resource_id: Optional[str] = None,
        details: Optional[Dict] = None,
        ip_address: Optional[str] = None,
        status: str = "success"
    ):
        """Log user action for audit trail"""
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "user": user,
            "action": action,
            "resource": resource,
            "resource_id": resource_id,
            "details": details,
            "ip_address": ip_address,
            "status": status
        }
        
        self.logger.info(f"AUDIT: {audit_entry}")
        
        # Store in database for compliance
        self._store_audit_log(audit_entry)
    
    def _store_audit_log(self, entry: Dict):
        """Store audit log in database"""
        # Implementation to store in audit_logs table
        pass

# Usage in API endpoints
@app.post("/incidents")
async def create_incident(
    incident_data: IncidentCreate,
    current_user: User = Depends(get_current_user),
    request: Request = None
):
    audit_logger.log_action(
        user=current_user.username,
        action="CREATE_INCIDENT",
        resource="incident",
        details=incident_data.dict(),
        ip_address=request.client.host
    )
    # ... create incident logic
```

### 1.5 Compliance Requirements

#### GDPR Compliance

```python
# compliance/gdpr.py
from datetime import datetime, timedelta

class GDPRCompliance:
    """GDPR compliance utilities"""
    
    @staticmethod
    def anonymize_pii(data: Dict) -> Dict:
        """Anonymize personally identifiable information"""
        pii_fields = ['email', 'phone', 'name', 'ip_address']
        
        for field in pii_fields:
            if field in data:
                data[field] = "***REDACTED***"
        
        return data
    
    @staticmethod
    def data_retention_check(created_at: datetime, retention_days: int = 365) -> bool:
        """Check if data should be deleted per retention policy"""
        retention_date = datetime.utcnow() - timedelta(days=retention_days)
        return created_at < retention_date
    
    @staticmethod
    def export_user_data(user_id: str) -> Dict:
        """Export all user data (GDPR right to access)"""
        # Collect all user data from various tables
        user_data = {
            "incidents": get_user_incidents(user_id),
            "audit_logs": get_user_audit_logs(user_id),
            "preferences": get_user_preferences(user_id)
        }
        return user_data
    
    @staticmethod
    def delete_user_data(user_id: str):
        """Delete all user data (GDPR right to erasure)"""
        # Delete or anonymize user data
        anonymize_user_incidents(user_id)
        delete_user_preferences(user_id)
        # Keep audit logs but anonymize user info
        anonymize_audit_logs(user_id)
```

---

## 2. Deployment Architecture

### 2.1 AWS Deployment Architecture

```yaml
# infrastructure/terraform/main.tf
terraform {
  required_version = ">= 1.0"
  
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  
  backend "s3" {
    bucket = "ai-ops-terraform-state"
    key    = "prod/terraform.tfstate"
    region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region
}

# VPC Configuration
module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  
  name = "ai-ops-vpc"
  cidr = "10.0.0.0/16"
  
  azs             = ["us-east-1a", "us-east-1b", "us-east-1c"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24", "10.0.103.0/24"]
  
  enable_nat_gateway = true
  enable_vpn_gateway = false
  
  tags = {
    Environment = "production"
    Project     = "ai-ops"
  }
}

# ECS Cluster
resource "aws_ecs_cluster" "main" {
  name = "ai-ops-cluster"
  
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

# RDS PostgreSQL
resource "aws_db_instance" "postgres" {
  identifier           = "ai-ops-db"
  engine              = "postgres"
  engine_version      = "15.4"
  instance_class      = "db.t3.large"
  allocated_storage   = 100
  storage_encrypted   = true
  
  db_name  = "ai_ops_system"
  username = "admin"
  password = data.aws_secretsmanager_secret_version.db_password.secret_string
  
  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name
  
  backup_retention_period = 7
  backup_window          = "03:00-04:00"
  maintenance_window     = "mon:04:00-mon:05:00"
  
  multi_az               = true
  skip_final_snapshot    = false
  final_snapshot_identifier = "ai-ops-db-final-snapshot"
  
  tags = {
    Environment = "production"
  }
}

# ElastiCache Redis
resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "ai-ops-redis"
  engine              = "redis"
  node_type           = "cache.t3.medium"
  num_cache_nodes     = 1
  parameter_group_name = "default.redis7"
  engine_version      = "7.0"
  port                = 6379
  
  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.redis.id]
  
  tags = {
    Environment = "production"
  }
}

# Application Load Balancer
resource "aws_lb" "main" {
  name               = "ai-ops-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets           = module.vpc.public_subnets
  
  enable_deletion_protection = true
  
  tags = {
    Environment = "production"
  }
}

# ECS Task Definition
resource "aws_ecs_task_definition" "app" {
  family                   = "ai-ops-app"
  network_mode            = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                     = "2048"
  memory                  = "4096"
  execution_role_arn      = aws_iam_role.ecs_execution.arn
  task_role_arn           = aws_iam_role.ecs_task.arn
  
  container_definitions = jsonencode([
    {
      name  = "ai-ops-app"
      image = "${aws_ecr_repository.app.repository_url}:latest"
      
      portMappings = [
        {
          containerPort = 8000
          protocol      = "tcp"
        }
      ]
      
      environment = [
        {
          name  = "ENVIRONMENT"
          value = "production"
        }
      ]
      
      secrets = [
        {
          name      = "DB_PASSWORD"
          valueFrom = aws_secretsmanager_secret.db_password.arn
        },
        {
          name      = "OPENAI_API_KEY"
          valueFrom = aws_secretsmanager_secret.openai_key.arn
        }
      ]
      
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.app.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ecs"
        }
      }
    }
  ])
}

# ECS Service
resource "aws_ecs_service" "app" {
  name            = "ai-ops-service"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.app.arn
  desired_count   = 3
  launch_type     = "FARGATE"
  
  network_configuration {
    subnets          = module.vpc.private_subnets
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = false
  }
  
  load_balancer {
    target_group_arn = aws_lb_target_group.app.arn
    container_name   = "ai-ops-app"
    container_port   = 8000
  }
  
  depends_on = [aws_lb_listener.app]
}
```

### 2.2 Kubernetes Deployment (Alternative)

```yaml
# kubernetes/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ai-ops-app
  namespace: ai-ops
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ai-ops-app
  template:
    metadata:
      labels:
        app: ai-ops-app
    spec:
      containers:
      - name: ai-ops-app
        image: your-registry/ai-ops-app:latest
        ports:
        - containerPort: 8000
        env:
        - name: ENVIRONMENT
          value: "production"
        - name: DB_HOST
          valueFrom:
            secretKeyRef:
              name: ai-ops-secrets
              key: db-host
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: ai-ops-secrets
              key: db-password
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: ai-ops-secrets
              key: openai-api-key
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: ai-ops-service
  namespace: ai-ops
spec:
  selector:
    app: ai-ops-app
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: ai-ops-hpa
  namespace: ai-ops
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: ai-ops-app
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

### 2.3 CI/CD Pipeline

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-dev.txt
      
      - name: Run tests
        run: |
          pytest --cov=. --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      
      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v1
      
      - name: Build and push Docker image
        env:
          ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
          ECR_REPOSITORY: ai-ops-app
          IMAGE_TAG: ${{ github.sha }}
        run: |
          docker build -t $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG .
          docker push $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG
          docker tag $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG $ECR_REGISTRY/$ECR_REPOSITORY:latest
          docker push $ECR_REGISTRY/$ECR_REPOSITORY:latest

  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      
      - name: Deploy to ECS
        run: |
          aws ecs update-service \
            --cluster ai-ops-cluster \
            --service ai-ops-service \
            --force-new-deployment
      
      - name: Wait for deployment
        run: |
          aws ecs wait services-stable \
            --cluster ai-ops-cluster \
            --services ai-ops-service
```

---

## 3. Monitoring & Observability

### 3.1 Prometheus Metrics

```python
# monitoring/metrics.py
from prometheus_client import Counter, Histogram, Gauge, Info
import time

# Metrics definitions
incident_counter = Counter(
    'incidents_total',
    'Total number of incidents',
    ['severity', 'status', 'system']
)

agent_execution_duration = Histogram(
    'agent_execution_duration_seconds',
    'Agent execution duration',
    ['agent_name', 'status']
)

active_incidents = Gauge(
    'active_incidents',
    'Number of active incidents',
    ['severity']
)

llm_api_calls = Counter(
    'llm_api_calls_total',
    'Total LLM API calls',
    ['model', 'status']
)

llm_api_cost = Counter(
    'llm_api_cost_dollars',
    'Total LLM API cost in dollars'
)

system_info = Info('system', 'System information')

# Usage in code
def track_incident_creation(severity: str, system: str):
    """Track incident creation"""
    incident_counter.labels(
        severity=severity,
        status='new',
        system=system
    ).inc()
    
    active_incidents.labels(severity=severity).inc()

def track_agent_execution(agent_name: str):
    """Decorator to track agent execution time"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'
            
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'error'
                raise
            finally:
                duration = time.time() - start_time
                agent_execution_duration.labels(
                    agent_name=agent_name,
                    status=status
                ).observe(duration)
        
        return wrapper
    return decorator
```

### 3.2 OpenTelemetry Tracing

```python
# monitoring/tracing.py
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

# Initialize tracer
trace.set_tracer_provider(TracerProvider())
tracer = trace.get_tracer(__name__)

# Configure OTLP exporter
otlp_exporter = OTLPSpanExporter(
    endpoint="http://otel-collector:4317",
    insecure=True
)

# Add span processor
span_processor = BatchSpanProcessor(otlp_exporter)
trace.get_tracer_provider().add_span_processor(span_processor)

# Instrument FastAPI
FastAPIInstrumentor.instrument_app(app)

# Usage in code
@tracer.start_as_current_span("analyze_incident")
async def analyze_incident(incident_id: str):
    """Analyze incident with tracing"""
    span = trace.get_current_span()
    span.set_attribute("incident.id", incident_id)
    
    # Analysis logic
    with tracer.start_as_current_span("query_splunk"):
        logs = await splunk.search_errors()
        span.set_attribute("logs.count", len(logs))
    
    with tracer.start_as_current_span("llm_analysis"):
        analysis = await llm.analyze(logs)
        span.set_attribute("analysis.confidence", analysis.confidence)
    
    return analysis
```

### 3.3 Logging Configuration

```python
# monitoring/logging_config.py
import logging
import json
from datetime import datetime

class JSONFormatter(logging.Formatter):
    """Format logs as JSON for structured logging"""
    
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        if hasattr(record, 'incident_id'):
            log_data["incident_id"] = record.incident_id
        
        if hasattr(record, 'user'):
            log_data["user"] = record.user
        
        return json.dumps(log_data)

# Configure logging
def setup_logging():
    """Setup structured logging"""
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    
    # Set specific log levels
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
```

### 3.4 Alerting Rules

```yaml
# monitoring/prometheus-alerts.yml
groups:
  - name: ai_ops_alerts
    interval: 30s
    rules:
      - alert: HighIncidentRate
        expr: rate(incidents_total[5m]) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High incident creation rate"
          description: "Incident creation rate is {{ $value }} per second"
      
      - alert: AgentExecutionFailure
        expr: rate(agent_execution_duration_seconds_count{status="error"}[5m]) > 0.1
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Agent execution failures detected"
          description: "Agent {{ $labels.agent_name }} is failing"
      
      - alert: HighLLMCost
        expr: increase(llm_api_cost_dollars[1h]) > 100
        labels:
          severity: warning
        annotations:
          summary: "High LLM API costs"
          description: "LLM costs exceeded $100 in the last hour"
      
      - alert: DatabaseConnectionPoolExhausted
        expr: pg_stat_activity_count > 80
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Database connection pool near exhaustion"
          description: "Active connections: {{ $value }}"
```

---

## 4. Testing Strategy

### 4.1 Unit Testing

```python
# tests/test_servicenow_adapter.py
import pytest
from unittest.mock import Mock, patch, AsyncMock
from adapters.servicenow_adapter import ServiceNowAdapter

@pytest.fixture
def servicenow_adapter():
    """Create ServiceNow adapter for testing"""
    config = Mock()
    config.instance_url = "https://test.service-now.com"
    config.username = "test_user"
    config.password = "test_pass"
    return ServiceNowAdapter(config)

@pytest.mark.asyncio
async def test_create_incident_success(servicenow_adapter):
    """Test successful incident creation"""
    with patch.object(servicenow_adapter.incident_resource, 'create') as mock_create:
        mock_create.return_value.one.return_value = {
            'number': 'INC0010001',
            'sys_id': '12345'
        }
        
        result = await servicenow_adapter.create_incident(
            short_description="Test incident",
            description="Test description",
            severity=2,
            category="database"
        )
        
        assert result['number'] == 'INC0010001'
        mock_create.assert_called_once()

@pytest.mark.asyncio
async def test_create_incident_retry_on_failure(servicenow_adapter):
    """Test retry logic on failure"""
    with patch.object(servicenow_adapter.incident_resource, 'create') as mock_create:
        mock_create.side_effect = [
            Exception("Connection error"),
            Exception("Connection error"),
            Mock(one=Mock(return_value={'number': 'INC0010001'}))
        ]
        
        result = await servicenow_adapter.create_incident(
            short_description="Test",
            description="Test",
            severity=2,
            category="test"
        )
        
        assert result['number'] == 'INC0010001'
        assert mock_create.call_count == 3
```

### 4.2 Integration Testing

```python
# tests/integration/test_workflow.py
import pytest
from agents.workflow import AIOperationsWorkflow

@pytest.mark.integration
@pytest.mark.asyncio
async def test_end_to_end_workflow(
    servicenow_adapter,
    splunk_adapter,
    outlook_adapter,
    database_adapter
):
    """Test complete workflow from detection to resolution"""
    
    # Setup
    workflow = AIOperationsWorkflow(
        servicenow_adapter=servicenow_adapter,
        splunk_adapter=splunk_adapter,
        outlook_adapter=outlook_adapter,
        database_adapter=database_adapter,
        openai_api_key="test-key"
    )
    
    # Execute workflow
    result = await workflow.run()
    
    # Assertions
    assert result['status'] == 'closed'
    assert result['servicenow_ticket'] is not None
    assert len(result['resolution_steps']) > 0
    assert len(result['emails_sent']) > 0
```

### 4.3 Performance Testing

```python
# tests/performance/test_load.py
import asyncio
import time
from locust import HttpUser, task, between

class AIOperationsUser(HttpUser):
    wait_time = between(1, 3)
    
    @task(3)
    def create_incident(self):
        """Simulate incident creation"""
        self.client.post("/api/incidents", json={
            "short_description": "Performance test incident",
            "description": "Load testing",
            "severity": "medium",
            "system": "test"
        })
    
    @task(2)
    def get_incidents(self):
        """Simulate incident retrieval"""
        self.client.get("/api/incidents")
    
    @task(1)
    def trigger_agent(self):
        """Simulate agent execution"""
        self.client.post("/api/agents/monitor/execute")

# Run with: locust -f tests/performance/test_load.py --host=http://localhost:8000
```

### 4.4 Test Coverage Report

```bash
# Generate coverage report
pytest --cov=. --cov-report=html --cov-report=term

# Coverage requirements
# - Overall coverage: >90%
# - Critical paths: 100%
# - Integration points: >95%
```

---

## Summary

This comprehensive guide covers:

1. **Security & Compliance**: Authentication, authorization, encryption, audit logging, and GDPR compliance
2. **Deployment Architecture**: AWS/Kubernetes deployment with IaC and CI/CD pipelines
3. **Monitoring & Observability**: Prometheus metrics, OpenTelemetry tracing, structured logging, and alerting
4. **Testing Strategy**: Unit tests, integration tests, performance tests, and coverage requirements

These components ensure the agentic AI operations support system is secure, scalable, observable, and maintainable in production environments.