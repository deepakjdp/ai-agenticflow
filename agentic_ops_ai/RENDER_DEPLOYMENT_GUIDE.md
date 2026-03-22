# Render.com Deployment Guide for Agentic AI Ops System

Complete step-by-step guide for deploying the Agentic AI Ops System to Render.com.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Render Account Setup](#render-account-setup)
3. [Deployment Methods](#deployment-methods)
4. [Blueprint Deployment (Recommended)](#blueprint-deployment-recommended)
5. [Manual Deployment](#manual-deployment)
6. [Environment Variables Configuration](#environment-variables-configuration)
7. [Database Setup](#database-setup)
8. [Post-Deployment Verification](#post-deployment-verification)
9. [Monitoring and Logs](#monitoring-and-logs)
10. [Troubleshooting](#troubleshooting)
11. [Cost Estimation](#cost-estimation)
12. [Scaling Considerations](#scaling-considerations)
13. [Security Best Practices](#security-best-practices)

---

## Prerequisites

Before deploying to Render.com, ensure you have:

### Required Accounts and Keys

- ✅ **Render.com Account** - Sign up at [render.com](https://render.com)
- ✅ **GitHub/GitLab Account** - For repository hosting
- ✅ **OpenAI API Key** - Get from [platform.openai.com](https://platform.openai.com)
- ✅ **ServiceNow Instance** - Access credentials
- ✅ **Splunk Instance** - Access credentials
- ✅ **Email/SMTP Server** - For notifications

### Local Development Setup

```bash
# Clone the repository
git clone <your-repo-url>
cd agentic_ops_ai

# Install dependencies locally for testing
pip install -r requirements.txt

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your credentials
```

### Repository Preparation

1. **Push code to GitHub/GitLab**:
   ```bash
   git add .
   git commit -m "Prepare for Render deployment"
   git push origin main
   ```

2. **Verify all deployment files exist**:
   - ✅ `render.yaml` - Blueprint configuration
   - ✅ `Dockerfile` - Container configuration
   - ✅ `render-start.sh` - Startup script
   - ✅ `.dockerignore` - Build exclusions
   - ✅ `health_check.py` - Health checks
   - ✅ `requirements.txt` - Python dependencies

---

## Render Account Setup

### 1. Create Render Account

1. Go to [render.com](https://render.com)
2. Click **"Get Started"**
3. Sign up with GitHub/GitLab (recommended) or email
4. Verify your email address

### 2. Connect Repository

1. In Render Dashboard, click **"New +"**
2. Select **"Blueprint"** (for automated setup)
3. Connect your GitHub/GitLab account
4. Grant Render access to your repository
5. Select the repository containing the agentic_ops_ai code

### 3. Add Payment Method (Optional)

- Free tier available for testing
- Add credit card for production deployments
- See [Cost Estimation](#cost-estimation) section

---

## Deployment Methods

### Method 1: Blueprint Deployment (Recommended)

**Pros:**
- ✅ Automated infrastructure setup
- ✅ All services configured together
- ✅ Environment variables linked automatically
- ✅ Easy to version control

**Cons:**
- ❌ Less granular control during initial setup

### Method 2: Manual Deployment

**Pros:**
- ✅ Full control over each service
- ✅ Can deploy services incrementally
- ✅ Easier to troubleshoot individual components

**Cons:**
- ❌ More time-consuming
- ❌ Manual environment variable linking
- ❌ Higher chance of configuration errors

---

## Blueprint Deployment (Recommended)

### Step 1: Deploy from Blueprint

1. **Navigate to Blueprint**:
   - Dashboard → **"New +"** → **"Blueprint"**

2. **Select Repository**:
   - Choose your connected repository
   - Branch: `main` (or your deployment branch)

3. **Configure Blueprint**:
   - Render will automatically detect `render.yaml`
   - Review the services to be created:
     - Web Service: `agentic-ai-ops`
     - PostgreSQL Database: `agentic-ai-ops-db`
     - Redis: `agentic-ai-ops-redis`

4. **Set Service Names** (optional):
   - Keep default names or customize
   - Names must be unique across Render

5. **Click "Apply"**:
   - Render will create all services
   - Initial deployment takes 5-10 minutes

### Step 2: Configure Environment Variables

After blueprint deployment, configure sensitive environment variables:

1. **Navigate to Web Service**:
   - Dashboard → `agentic-ai-ops` service

2. **Go to Environment Tab**:
   - Click **"Environment"** in left sidebar

3. **Add/Update Variables**:

   ```bash
   # Critical - Must be set manually
   OPENAI_API_KEY=sk-...your-key...
   API_KEYS=your-secure-api-key-1,your-secure-api-key-2
   
   # ServiceNow
   SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
   SERVICENOW_USERNAME=your-username
   SERVICENOW_PASSWORD=your-password
   
   # Splunk
   SPLUNK_HOST=your-splunk-host.com
   SPLUNK_USERNAME=your-username
   SPLUNK_PASSWORD=your-password
   
   # Email
   SMTP_SERVER=smtp.gmail.com
   EMAIL_USERNAME=your-email@example.com
   EMAIL_PASSWORD=your-app-password
   EMAIL_FROM=noreply@example.com
   ```

4. **Save Changes**:
   - Click **"Save Changes"**
   - Service will automatically redeploy

### Step 3: Verify Deployment

1. **Check Build Logs**:
   - Navigate to **"Logs"** tab
   - Verify build completes successfully
   - Look for: `"Starting Agentic AI Ops System"`

2. **Test Health Endpoint**:
   ```bash
   curl https://agentic-ai-ops.onrender.com/health
   ```
   
   Expected response:
   ```json
   {
     "status": "healthy",
     "timestamp": "2024-01-15T10:30:00Z",
     "version": "1.0.0",
     "components": {
       "workflow": "healthy",
       "config": "healthy"
     }
   }
   ```

3. **Access API Documentation**:
   - Open: `https://agentic-ai-ops.onrender.com/docs`
   - Verify Swagger UI loads
   - Test endpoints with API key

---

## Manual Deployment

### Step 1: Create PostgreSQL Database

1. **Create Database**:
   - Dashboard → **"New +"** → **"PostgreSQL"**
   - Name: `agentic-ai-ops-db`
   - Database Name: `agentic_ops`
   - Region: Choose closest to your users
   - Plan: **Starter** ($7/month) or **Free** (90 days)

2. **Note Connection Details**:
   - Internal Database URL (for app connection)
   - External Database URL (for admin access)
   - Save these for later use

### Step 2: Create Redis Instance

1. **Create Redis**:
   - Dashboard → **"New +"** → **"Redis"**
   - Name: `agentic-ai-ops-redis`
   - Region: Same as database
   - Plan: **Starter** ($10/month) or **Free** (90 days)

2. **Note Connection String**:
   - Copy Redis URL for environment variables

### Step 3: Create Web Service

1. **Create Web Service**:
   - Dashboard → **"New +"** → **"Web Service"**
   - Connect repository
   - Name: `agentic-ai-ops`
   - Region: Same as database and Redis
   - Branch: `main`
   - Root Directory: `agentic_ops_ai`

2. **Configure Build Settings**:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `bash render-start.sh`

3. **Configure Instance**:
   - Plan: **Starter** ($7/month) or **Free**
   - Environment: **Python 3**

4. **Add Environment Variables**:
   - See [Environment Variables Configuration](#environment-variables-configuration)

5. **Add Disk Storage** (optional):
   - Name: `agentic-ai-ops-data`
   - Mount Path: `/opt/render/project/data`
   - Size: 1 GB

6. **Configure Health Check**:
   - Path: `/health`
   - Initial Delay: 30 seconds
   - Period: 10 seconds
   - Timeout: 5 seconds

7. **Deploy**:
   - Click **"Create Web Service"**
   - Wait for deployment (5-10 minutes)

---

## Environment Variables Configuration

### Required Variables

These **must** be set for the application to function:

```bash
# OpenAI Configuration (REQUIRED)
OPENAI_API_KEY=sk-...your-openai-api-key...

# Database Configuration (Auto-populated from Render PostgreSQL)
DB_HOST=<from-render-database>
DB_PORT=5432
DB_NAME=agentic_ops
DB_USERNAME=<from-render-database>
DB_PASSWORD=<from-render-database>

# API Security (REQUIRED)
API_KEYS=your-secure-key-1,your-secure-key-2
```

### Optional but Recommended

```bash
# ServiceNow Integration
SERVICENOW_INSTANCE_URL=https://your-instance.service-now.com
SERVICENOW_USERNAME=your-username
SERVICENOW_PASSWORD=your-password
SERVICENOW_ASSIGNMENT_GROUP=IT Operations

# Splunk Integration
SPLUNK_HOST=your-splunk-host.com
SPLUNK_PORT=8089
SPLUNK_USERNAME=your-username
SPLUNK_PASSWORD=your-password
SPLUNK_SCHEME=https

# Email Notifications
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
EMAIL_USERNAME=your-email@example.com
EMAIL_PASSWORD=your-app-password
EMAIL_FROM=noreply@example.com

# Redis (Auto-populated from Render Redis)
REDIS_URL=<from-render-redis>
```

### Configuration Variables

```bash
# Application Settings
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=INFO

# API Configuration
API_HOST=0.0.0.0
API_PORT=10000
API_KEY_ENABLED=true

# Monitoring
MONITOR_INTERVAL=60
ANOMALY_THRESHOLD=2.0

# Remediation
REMEDIATION_ENABLED=true
REQUIRE_APPROVAL_CRITICAL=true
REQUIRE_APPROVAL_HIGH=false

# Learning
LEARNING_ENABLED=true
VECTOR_DB_PATH=/opt/render/project/data/vector_db
```

### Setting Environment Variables in Render

#### Via Dashboard:
1. Navigate to your web service
2. Click **"Environment"** in sidebar
3. Click **"Add Environment Variable"**
4. Enter key and value
5. Click **"Save Changes"**

#### Via Render CLI:
```bash
# Install Render CLI
npm install -g @render/cli

# Login
render login

# Set environment variable
render env set OPENAI_API_KEY=sk-your-key --service=agentic-ai-ops
```

---

## Database Setup

### Initial Database Configuration

The PostgreSQL database is automatically created by Render. Additional setup:

### 1. Connect to Database

```bash
# Using psql (install PostgreSQL client locally)
psql <EXTERNAL_DATABASE_URL>

# Or use Render's built-in shell
# Dashboard → Database → "Shell" tab
```

### 2. Create Tables (if needed)

```sql
-- Example: Create incidents table
CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    incident_id VARCHAR(255) UNIQUE NOT NULL,
    severity VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    data JSONB
);

-- Create index for faster queries
CREATE INDEX idx_incidents_status ON incidents(status);
CREATE INDEX idx_incidents_created_at ON incidents(created_at);
```

### 3. Database Migrations

For production, use Alembic for migrations:

```bash
# Install Alembic
pip install alembic

# Initialize Alembic
alembic init alembic

# Create migration
alembic revision --autogenerate -m "Initial schema"

# Apply migration
alembic upgrade head
```

Add to `render-start.sh`:
```bash
# Run migrations before starting app
python -m alembic upgrade head
```

### 4. Database Backups

Render automatically backs up PostgreSQL databases:
- **Starter Plan**: Daily backups, 7-day retention
- **Standard Plan**: Daily backups, 30-day retention
- **Pro Plan**: Daily backups, 90-day retention

Manual backup:
```bash
# Export database
pg_dump <EXTERNAL_DATABASE_URL> > backup.sql

# Restore database
psql <EXTERNAL_DATABASE_URL> < backup.sql
```

---

## Post-Deployment Verification

### 1. Health Check

```bash
# Check application health
curl https://agentic-ai-ops.onrender.com/health

# Expected response
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "version": "1.0.0",
  "components": {
    "workflow": "healthy",
    "config": "healthy"
  }
}
```

### 2. API Endpoint Tests

```bash
# Test root endpoint
curl https://agentic-ai-ops.onrender.com/

# Test with API key
curl -H "X-API-Key: your-api-key" \
  https://agentic-ai-ops.onrender.com/config

# Create test incident
curl -X POST \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{
    "alerts": [{
      "source": "test",
      "severity": "high",
      "title": "Test Alert",
      "description": "Testing deployment",
      "affected_systems": ["test-system"]
    }],
    "severity": "high",
    "context": {"test": true}
  }' \
  https://agentic-ai-ops.onrender.com/incidents
```

### 3. Component Health Checks

```bash
# Detailed health check
curl https://agentic-ai-ops.onrender.com/health | jq

# Check specific components
curl -H "X-API-Key: your-api-key" \
  https://agentic-ai-ops.onrender.com/metrics
```

### 4. Log Verification

1. **Navigate to Logs**:
   - Dashboard → Service → **"Logs"** tab

2. **Look for Success Messages**:
   ```
   ==========================================
   Starting Agentic AI Ops System
   ==========================================
   Environment: production
   ✓ Database connection successful
   ✓ OpenAI API key configured
   ==========================================
   Starting FastAPI application on port 10000
   ==========================================
   ```

3. **Check for Errors**:
   - No `ERROR` or `CRITICAL` log entries
   - All health checks passing

---

## Monitoring and Logs

### Render Dashboard Monitoring

1. **Metrics Tab**:
   - CPU usage
   - Memory usage
   - Request rate
   - Response time

2. **Logs Tab**:
   - Real-time log streaming
   - Filter by log level
   - Search functionality

3. **Events Tab**:
   - Deployment history
   - Service restarts
   - Configuration changes

### Application Logs

```bash
# View logs via Render CLI
render logs --service=agentic-ai-ops --tail

# Filter by level
render logs --service=agentic-ai-ops --level=error

# Export logs
render logs --service=agentic-ai-ops --since=24h > logs.txt
```

### Custom Monitoring

Add monitoring endpoints to your application:

```python
# In main.py
@app.get("/metrics")
async def get_metrics():
    return {
        "total_incidents": get_incident_count(),
        "active_incidents": get_active_count(),
        "average_resolution_time": get_avg_resolution_time(),
        "success_rate": calculate_success_rate()
    }
```

### External Monitoring (Recommended)

Integrate with monitoring services:

1. **Datadog**:
   ```bash
   pip install ddtrace
   ddtrace-run uvicorn agentic_ops_ai.main:app
   ```

2. **New Relic**:
   ```bash
   pip install newrelic
   newrelic-admin run-program uvicorn agentic_ops_ai.main:app
   ```

3. **Sentry** (Error Tracking):
   ```python
   import sentry_sdk
   sentry_sdk.init(dsn="your-sentry-dsn")
   ```

### Alerts Configuration

Set up alerts in Render:

1. **Navigate to Service Settings**
2. **Alerts Tab**
3. **Configure Alerts**:
   - High CPU usage (>80%)
   - High memory usage (>85%)
   - Service down
   - Failed health checks

---

## Troubleshooting

### Common Issues and Solutions

#### 1. Build Failures

**Symptom**: Build fails during deployment

**Solutions**:
```bash
# Check requirements.txt
pip install -r requirements.txt  # Test locally

# Verify Python version
python --version  # Should be 3.11+

# Check for missing system dependencies
# Add to Dockerfile if needed
```

#### 2. Application Won't Start

**Symptom**: Service shows "Starting" but never becomes healthy

**Check**:
1. **Logs for errors**:
   ```
   ERROR: Missing required environment variable: OPENAI_API_KEY
   ```

2. **Port configuration**:
   - Ensure app listens on `0.0.0.0:$PORT`
   - Render sets `PORT` environment variable

3. **Health check path**:
   - Verify `/health` endpoint exists
   - Returns 200 status code

**Fix**:
```bash
# Update start command in render.yaml
startCommand: bash render-start.sh

# Verify health check
curl http://localhost:10000/health
```

#### 3. Database Connection Errors

**Symptom**: `psycopg2.OperationalError: could not connect to server`

**Solutions**:
1. **Verify database is running**:
   - Dashboard → Database → Check status

2. **Check environment variables**:
   ```bash
   echo $DB_HOST
   echo $DB_NAME
   echo $DB_USERNAME
   ```

3. **Test connection manually**:
   ```bash
   psql $DATABASE_URL
   ```

4. **Check IP allowlist**:
   - Database → Settings → IP Allowlist
   - Add `0.0.0.0/0` for testing (not recommended for production)

#### 4. OpenAI API Errors

**Symptom**: `openai.error.AuthenticationError`

**Solutions**:
1. **Verify API key**:
   ```bash
   # Test locally
   export OPENAI_API_KEY=sk-...
   python -c "import openai; print(openai.Model.list())"
   ```

2. **Check key format**:
   - Should start with `sk-`
   - No extra spaces or quotes

3. **Verify billing**:
   - Check OpenAI account has credits
   - API key has proper permissions

#### 5. Memory Issues

**Symptom**: Service crashes with OOM (Out of Memory)

**Solutions**:
1. **Upgrade instance**:
   - Starter: 512 MB → Standard: 2 GB

2. **Optimize code**:
   ```python
   # Use generators instead of lists
   # Clear large objects after use
   # Implement pagination
   ```

3. **Monitor memory usage**:
   ```python
   import psutil
   print(f"Memory: {psutil.virtual_memory().percent}%")
   ```

#### 6. Slow Response Times

**Symptom**: API requests timeout or are very slow

**Solutions**:
1. **Add caching**:
   ```python
   from functools import lru_cache
   
   @lru_cache(maxsize=100)
   def expensive_operation():
       pass
   ```

2. **Use Redis for caching**:
   ```python
   import redis
   cache = redis.from_url(os.getenv("REDIS_URL"))
   ```

3. **Optimize database queries**:
   - Add indexes
   - Use connection pooling
   - Implement query caching

4. **Scale horizontally**:
   - Increase worker count in render.yaml
   - Use load balancing

#### 7. SSL/TLS Errors

**Symptom**: `SSL: CERTIFICATE_VERIFY_FAILED`

**Solutions**:
```python
# For Splunk (if using self-signed cert)
verify_ssl: false  # In config

# Or add certificate
import certifi
requests.get(url, verify=certifi.where())
```

### Debug Mode

Enable debug mode temporarily:

```bash
# Set environment variable
DEBUG=true

# Check logs for detailed output
render logs --service=agentic-ai-ops --tail
```

### Getting Help

1. **Render Support**:
   - Dashboard → Help → Contact Support
   - [Render Community Forum](https://community.render.com)

2. **Application Logs**:
   - Include relevant log snippets
   - Specify error messages

3. **System Information**:
   ```bash
   curl https://agentic-ai-ops.onrender.com/health
   ```

---

## Cost Estimation

### Render Pricing (as of 2024)

#### Free Tier
- **Web Service**: Free (with limitations)
  - 750 hours/month
  - Spins down after 15 min inactivity
  - Slower cold starts
- **PostgreSQL**: Free for 90 days
  - 256 MB RAM
  - 1 GB storage
- **Redis**: Free for 90 days
  - 25 MB storage

**Total Free Tier**: $0/month (limited time)

#### Starter Tier (Recommended for Production)
- **Web Service**: $7/month
  - 512 MB RAM
  - Always on
  - Fast response times
- **PostgreSQL**: $7/month
  - 256 MB RAM
  - 1 GB storage
  - Daily backups
- **Redis**: $10/month
  - 25 MB storage
  - Persistent

**Total Starter**: $24/month

#### Standard Tier (High Traffic)
- **Web Service**: $25/month
  - 2 GB RAM
  - Better performance
- **PostgreSQL**: $20/month
  - 1 GB RAM
  - 10 GB storage
- **Redis**: $50/month
  - 100 MB storage

**Total Standard**: $95/month

#### Pro Tier (Enterprise)
- **Web Service**: $85/month
  - 8 GB RAM
  - High performance
- **PostgreSQL**: $65/month
  - 4 GB RAM
  - 50 GB storage
- **Redis**: $200/month
  - 500 MB storage

**Total Pro**: $350/month

### Additional Costs

1. **Bandwidth**:
   - 100 GB/month included
   - $0.10/GB overage

2. **Disk Storage**:
   - $0.25/GB/month

3. **External Services**:
   - OpenAI API: Pay-per-use
   - ServiceNow: Existing license
   - Splunk: Existing license

### Cost Optimization Tips

1. **Start with Free/Starter Tier**:
   - Test and validate
   - Upgrade as needed

2. **Use Caching**:
   - Reduce API calls
   - Lower OpenAI costs

3. **Optimize Database**:
   - Regular cleanup
   - Archive old data

4. **Monitor Usage**:
   - Track bandwidth
   - Optimize queries

5. **Annual Billing**:
   - 20% discount on annual plans

---

## Scaling Considerations

### Vertical Scaling (Upgrade Instance)

**When to Scale Up**:
- CPU usage consistently >70%
- Memory usage >80%
- Slow response times
- Frequent timeouts

**How to Scale**:
1. Dashboard → Service → Settings
2. Change instance type
3. Save and redeploy

### Horizontal Scaling (Multiple Instances)

**Configure in render.yaml**:
```yaml
services:
  - type: web
    name: agentic-ai-ops
    scaling:
      minInstances: 2
      maxInstances: 10
      targetCPUPercent: 70
```

**Benefits**:
- High availability
- Load distribution
- Zero-downtime deployments

**Considerations**:
- Session management (use Redis)
- Database connection pooling
- Shared state management

### Database Scaling

1. **Read Replicas**:
   ```yaml
   databases:
     - name: agentic-ai-ops-db
       readReplicas: 2
   ```

2. **Connection Pooling**:
   ```python
   from sqlalchemy import create_engine
   
   engine = create_engine(
       DATABASE_URL,
       pool_size=20,
       max_overflow=40
   )
   ```

3. **Query Optimization**:
   - Add indexes
   - Use EXPLAIN ANALYZE
   - Implement caching

### Caching Strategy

1. **Redis Caching**:
   ```python
   import redis
   from functools import wraps
   
   cache = redis.from_url(os.getenv("REDIS_URL"))
   
   def cached(ttl=300):
       def decorator(func):
           @wraps(func)
           def wrapper(*args, **kwargs):
               key = f"{func.__name__}:{args}:{kwargs}"
               result = cache.get(key)
               if result:
                   return json.loads(result)
               result = func(*args, **kwargs)
               cache.setex(key, ttl, json.dumps(result))
               return result
           return wrapper
       return decorator
   ```

2. **Application-Level Caching**:
   ```python
   from functools import lru_cache
   
   @lru_cache(maxsize=1000)
   def get_configuration():
       return load_config()
   ```

### Load Testing

Before scaling, perform load testing:

```bash
# Install Apache Bench
apt-get install apache2-utils

# Test endpoint
ab -n 1000 -c 10 https://agentic-ai-ops.onrender.com/health

# Or use wrk
wrk -t12 -c400 -d30s https://agentic-ai-ops.onrender.com/health
```

---

## Security Best Practices

### 1. API Key Management

```bash
# Generate strong API keys
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Rotate keys regularly
# Use different keys for different environments
API_KEYS=prod-key-1,prod-key-2,prod-key-3
```

### 2. Environment Variables

- ✅ Never commit secrets to Git
- ✅ Use Render's environment variables
- ✅ Enable "Sync" for non-sensitive vars only
- ✅ Rotate credentials regularly

### 3. Database Security

```sql
-- Create read-only user for reporting
CREATE USER readonly WITH PASSWORD 'secure-password';
GRANT CONNECT ON DATABASE agentic_ops TO readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly;

-- Restrict IP access
-- Dashboard → Database → Settings → IP Allowlist
```

### 4. HTTPS/TLS

- ✅ Render provides free SSL certificates
- ✅ Automatic certificate renewal
- ✅ Force HTTPS redirects

### 5. Rate Limiting

```python
from fastapi import FastAPI
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app = FastAPI()
app.state.limiter = limiter

@app.get("/api/endpoint")
@limiter.limit("100/minute")
async def endpoint():
    return {"status": "ok"}
```

### 6. Input Validation

```python
from pydantic import BaseModel, validator

class AlertRequest(BaseModel):
    title: str
    description: str
    
    @validator('title')
    def validate_title(cls, v):
        if len(v) > 200:
            raise ValueError('Title too long')
        return v
```

### 7. Logging and Monitoring

```python
import logging

# Don't log sensitive data
logger.info(f"User {user_id} created incident")  # ✅
logger.info(f"API Key: {api_key}")  # ❌ Never do this
```

### 8. Dependency Updates

```bash
# Regular security updates
pip list --outdated
pip install --upgrade package-name

# Use dependabot (GitHub)
# .github/dependabot.yml
```

### 9. CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],  # Specific domains
    allow_credentials=True,
    allow_methods=["GET", "POST"],  # Specific methods
    allow_headers=["*"],
)
```

### 10. Security Headers

```python
from fastapi.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["agentic-ai-ops.onrender.com"]
)
```

---

## Continuous Deployment

### Auto-Deploy from Git

Render automatically deploys when you push to your branch:

```bash
# Make changes
git add .
git commit -m "Update feature"
git push origin main

# Render automatically:
# 1. Detects push
# 2. Builds new image
# 3. Runs tests (if configured)
# 4. Deploys with zero downtime
```

### Deploy Hooks

Trigger deployments via API:

```bash
# Get deploy hook URL from Render dashboard
curl -X POST https://api.render.com/deploy/srv-xxx?key=xxx
```

### Preview Environments

Create preview environments for pull requests:

```yaml
# render.yaml
services:
  - type: web
    name: agentic-ai-ops
    previewsEnabled: true
    previewsExpireAfterDays: 7
```

---

## Backup and Disaster Recovery

### Database Backups

1. **Automatic Backups** (Render):
   - Daily backups
   - Point-in-time recovery
   - Retention based on plan

2. **Manual Backups**:
   ```bash
   # Export database
   pg_dump $DATABASE_URL > backup-$(date +%Y%m%d).sql
   
   # Compress
   gzip backup-$(date +%Y%m%d).sql
   
   # Upload to S3 (optional)
   aws s3 cp backup-*.sql.gz s3://your-bucket/backups/
   ```

3. **Restore from Backup**:
   ```bash
   # Download backup
   aws s3 cp s3://your-bucket/backups/backup-20240115.sql.gz .
   
   # Decompress
   gunzip backup-20240115.sql.gz
   
   # Restore
   psql $DATABASE_URL < backup-20240115.sql
   ```

### Application State

1. **Persistent Disk**:
   - Mounted at `/opt/render/project/data`
   - Survives deployments
   - Regular backups recommended

2. **Redis Persistence**:
   - Automatic snapshots
   - AOF (Append-Only File) enabled

### Disaster Recovery Plan

1. **Document Recovery Steps**
2. **Test Recovery Procedures**
3. **Maintain Off-Site Backups**
4. **Monitor Service Health**
5. **Have Rollback Plan**

---

## Support and Resources

### Official Documentation

- [Render Docs](https://render.com/docs)
- [FastAPI Docs](https://fastapi.tiangolo.com)
- [LangChain Docs](https://python.langchain.com)

### Community

- [Render Community Forum](https://community.render.com)
- [GitHub Issues](https://github.com/your-repo/issues)

### Contact

- **Render Support**: support@render.com
- **Emergency**: Dashboard → Help → Contact Support

---

## Conclusion

You now have a complete guide for deploying the Agentic AI Ops System to Render.com. Follow the steps carefully, and don't hesitate to refer back to the troubleshooting section if you encounter issues.

### Quick Start Checklist

- [ ] Create Render account
- [ ] Connect GitHub repository
- [ ] Deploy using Blueprint
- [ ] Configure environment variables
- [ ] Verify health checks
- [ ] Test API endpoints
- [ ] Set up monitoring
- [ ] Configure alerts
- [ ] Document custom configurations
- [ ] Plan for scaling

**Happy Deploying! 🚀**

---

*Last Updated: 2024-01-15*
*Version: 1.0.0*