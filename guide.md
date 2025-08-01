# SupportBot Pro - Backend Foundation Setup Guide

## Overview

This guide covers the backend foundation setup for SupportBot Pro, an autonomous AI-powered e-commerce customer support agent with generative UI capabilities.

## Architecture Components

### 1. FastAPI Application Structure
- **Async Support**: Full async/await support throughout the application
- **CORS Middleware**: Configured for cross-origin requests
- **Lifespan Management**: Proper startup/shutdown handling for services
- **Health Checks**: Comprehensive health monitoring endpoints

### 2. OpenRouter Integration
- **Multi-Model Support**: Primary model with automatic fallback
- **Confidence Scoring**: Response quality assessment
- **Error Handling**: Graceful degradation when models fail
- **Structured Output**: Support for Pydantic model validation

### 3. PostgreSQL Database (SQLAlchemy 2.0)
- **Async Engine**: Modern SQLAlchemy 2.0 async patterns
- **Connection Pooling**: Optimized connection management
- **Migration Ready**: Base model structure for future migrations
- **Session Management**: Proper session lifecycle handling

### 4. Redis Client
- **Session Management**: Encrypted session storage with TTL
- **Caching**: High-performance data caching
- **Connection Pooling**: Efficient connection reuse
- **Error Resilience**: Graceful handling of Redis failures

## Installation & Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Environment Configuration
Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Required environment variables:
- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string  
- `OPENROUTER_API_KEY`: Your OpenRouter API key
- `SECRET_KEY`: Application secret key

### 3. Start External Services

#### PostgreSQL
```bash
# Using Docker
docker run --name supportbot-postgres -e POSTGRES_PASSWORD=password -e POSTGRES_DB=supportbot_pro -p 5432:5432 -d postgres:15

# Or install locally and create database
createdb supportbot_pro
```

#### Redis
```bash
# Using Docker
docker run --name supportbot-redis -p 6379:6379 -d redis:7-alpine

# Or install locally
redis-server
```

### 4. Test Setup
```bash
python test_setup.py
```

### 5. Start Development Server
```bash
python start_server.py
```

Or using uvicorn directly:
```bash
uvicorn app.main:app --reload
```

## API Endpoints

### Health Check
- `GET /health` - Comprehensive health check for all services
- `GET /` - Basic application information

## Configuration Details

### OpenRouter Models
- **Primary**: `anthropic/claude-3-haiku` (fast, cost-effective)
- **Fallback**: `openai/gpt-4o-mini`, `google/gemini-pro`

### Database Configuration
- **Engine**: PostgreSQL with asyncpg driver
- **Pool Settings**: Pre-ping enabled, 300s recycle time
- **Session**: Auto-flush disabled, expire on commit disabled

### Redis Configuration
- **Connection Pool**: 20 max connections
- **Session TTL**: 1 hour default
- **Retry**: Enabled on timeout

## Security Features

### Data Protection
- **Input Validation**: Pydantic schemas for all inputs
- **Session Encryption**: Secure session data storage
- **API Authentication**: Secure external API integration
- **Audit Logging**: Comprehensive access logging

### Environment Security
- **Secret Management**: Environment variable configuration
- **CORS**: Configurable cross-origin policies
- **Debug Mode**: Separate debug/production configurations

## Monitoring & Observability

### Health Checks
The `/health` endpoint provides detailed status for:
- Database connectivity
- Redis availability  
- OpenRouter service status
- Overall system health

### Logging
- **Structured Logging**: JSON-formatted logs
- **Log Levels**: Configurable based on debug mode
- **Service Logging**: Individual service log namespaces

## Development Workflow

### 1. Code Structure
```
app/
├── __init__.py
├── main.py              # FastAPI application
├── config.py            # Configuration management
├── database.py          # SQLAlchemy setup
├── redis_client.py      # Redis client wrapper
└── services/
    ├── __init__.py
    └── openrouter.py    # OpenRouter LLM service
```

### 2. Adding New Services
1. Create service module in `app/services/`
2. Add configuration to `app/config.py`
3. Initialize in `app/main.py` lifespan
4. Add health check to `/health` endpoint

### 3. Database Models
1. Create models inheriting from `app.database.Base`
2. Import in `app/main.py` for table creation
3. Use `AsyncSession` for database operations

## Production Considerations

### Environment Variables
- Use proper secret management (AWS Secrets Manager, etc.)
- Set `DEBUG=false` in production
- Configure appropriate CORS origins

### Database
- Use connection pooling with appropriate limits
- Enable SSL connections
- Regular backup strategy

### Redis
- Configure persistence if needed
- Set up clustering for high availability
- Monitor memory usage

### Monitoring
- Set up application performance monitoring
- Configure log aggregation
- Monitor health check endpoints

## Troubleshooting

### Common Issues

1. **Database Connection Failed**
   - Check PostgreSQL is running
   - Verify DATABASE_URL format
   - Check network connectivity

2. **Redis Connection Failed**
   - Check Redis is running
   - Verify REDIS_URL format
   - Check Redis memory limits

3. **OpenRouter API Errors**
   - Verify API key is valid
   - Check rate limits
   - Monitor fallback model usage

### Debug Mode
Enable debug mode for detailed logging:
```bash
export DEBUG=true
python start_server.py
```

## Next Steps

After completing the backend foundation:

1. **Implement LangGraph Agent Orchestration** (Task 2)
2. **Build Specialized E-commerce Agents** (Task 3)
3. **Add Authentication & Security** (Task 4)
4. **Integrate E-commerce Platforms** (Task 6)

The foundation provides the core infrastructure needed for all subsequent development phases.