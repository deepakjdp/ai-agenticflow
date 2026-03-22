#!/bin/bash
# Startup script for Agentic AI Ops System on Render.com

set -e  # Exit on error

echo "=========================================="
echo "Starting Agentic AI Ops System"
echo "=========================================="

# Print environment info
echo "Environment: ${ENVIRONMENT:-production}"
echo "Python version: $(python --version)"
echo "Working directory: $(pwd)"

# Create necessary directories
echo "Creating directories..."
mkdir -p logs data/vector_db

# Check if required environment variables are set
echo "Checking environment variables..."
required_vars=(
    "OPENAI_API_KEY"
    "DB_HOST"
    "DB_NAME"
    "DB_USERNAME"
    "DB_PASSWORD"
)

missing_vars=()
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        missing_vars+=("$var")
    fi
done

if [ ${#missing_vars[@]} -ne 0 ]; then
    echo "ERROR: Missing required environment variables:"
    printf '  - %s\n' "${missing_vars[@]}"
    echo "Please set these variables in Render dashboard."
    exit 1
fi

echo "All required environment variables are set."

# Run database migrations (if applicable)
echo "Running database migrations..."
# Uncomment when migrations are implemented
# python -m alembic upgrade head

# Test database connection
echo "Testing database connection..."
python -c "
import psycopg2
import os
import sys

try:
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME'),
        user=os.getenv('DB_USERNAME'),
        password=os.getenv('DB_PASSWORD')
    )
    conn.close()
    print('✓ Database connection successful')
except Exception as e:
    print(f'✗ Database connection failed: {e}', file=sys.stderr)
    sys.exit(1)
"

# Test OpenAI API key
echo "Testing OpenAI API connection..."
python -c "
import openai
import os
import sys

try:
    openai.api_key = os.getenv('OPENAI_API_KEY')
    # Simple test - just check if key is set
    if not openai.api_key or openai.api_key == 'your-openai-api-key-here':
        raise ValueError('Invalid OpenAI API key')
    print('✓ OpenAI API key configured')
except Exception as e:
    print(f'✗ OpenAI API key validation failed: {e}', file=sys.stderr)
    sys.exit(1)
"

# Set default port if not provided
export PORT=${PORT:-10000}

echo "=========================================="
echo "Starting FastAPI application on port $PORT"
echo "=========================================="

# Start the application with production settings
exec uvicorn agentic_ops_ai.main:app \
    --host 0.0.0.0 \
    --port "$PORT" \
    --workers 4 \
    --log-level info \
    --access-log \
    --no-use-colors \
    --proxy-headers \
    --forwarded-allow-ips='*'

# Made with Bob
