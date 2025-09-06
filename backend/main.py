"""
Horizon EchoLife - Main FastAPI Application
Digital Health Twin Platform
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import time
from datetime import datetime
import json
from pathlib import Path

# Import routers
from api.v1 import auth, patients, diagnostics, predictions, simulations, admin
from core.config import settings
from core.database import engine, Base
from core.logging import setup_logging, audit_logger
from core.security import SecurityMiddleware
from services.ml_service import MLService

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application lifecycle events"""
    # Startup
    logger.info("Starting Horizon EchoLife application")
    
    # Initialize database tables
    Base.metadata.create_all(bind=engine)
    
    # Initialize ML models
    ml_service = MLService()
    await ml_service.initialize_models()
    app.state.ml_service = ml_service
    
    # Log startup completion
    audit_logger.info({
        "event": "application_startup",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.VERSION
    })
    
    yield
    
    # Shutdown
    logger.info("Shutting down Horizon EchoLife application")
    await ml_service.cleanup()
    audit_logger.info({
        "event": "application_shutdown",
        "timestamp": datetime.utcnow().isoformat()
    })

# Create FastAPI app
app = FastAPI(
    title="Horizon EchoLife API",
    description="Digital Health Twin Platform - Diagnosis, Prediction, and Simulation",
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
)

# Add security middleware
app.add_middleware(SecurityMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add trusted host middleware
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS
)

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests with audit trail"""
    request_id = str(time.time())
    start_time = time.time()
    
    # Log request
    audit_logger.info({
        "event": "request_received",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "client": request.client.host if request.client else None,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    # Process request
    response = await call_next(request)
    
    # Log response
    process_time = time.time() - start_time
    audit_logger.info({
        "event": "request_completed",
        "request_id": request_id,
        "status_code": response.status_code,
        "process_time": process_time,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = str(process_time)
    
    return response

# Medical disclaimer middleware
@app.middleware("http")
async def add_medical_disclaimer(request: Request, call_next):
    """Add medical disclaimer to all diagnostic/prediction responses"""
    response = await call_next(request)
    
    if any(path in request.url.path for path in ["/diagnose", "/predict", "/simulate"]):
        response.headers["X-Medical-Disclaimer"] = (
            "Horizon EchoLife may make mistakes. Please always cross-check with "
            "a certified medical professional. This AI diagnosis is meant to enhance "
            "the efficiency of medical professionals, not to replace them."
        )
    
    return response

# Include routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(patients.router, prefix="/api/v1/patients", tags=["Patients"])
app.include_router(diagnostics.router, prefix="/api/v1/diagnostics", tags=["Diagnostics"])
app.include_router(predictions.router, prefix="/api/v1/predictions", tags=["Predictions"])
app.include_router(simulations.router, prefix="/api/v1/simulations", tags=["Simulations"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with system information"""
    return {
        "application": "Horizon EchoLife",
        "version": settings.VERSION,
        "status": "operational",
        "disclaimer": (
            "This is a medical AI system. All outputs must be verified by "
            "qualified medical professionals before clinical use."
        ),
        "endpoints": {
            "api_docs": "/api/docs",
            "health": "/health",
            "metrics": "/metrics"
        }
    }

# Health check endpoint
@app.get("/health")
async def health_check():
    """System health check endpoint"""
    try:
        # Check database connection
        from core.database import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
    
    # Check ML models
    ml_status = "healthy" if hasattr(app.state, 'ml_service') else "not initialized"
    
    return {
        "status": "healthy" if db_status == "healthy" and ml_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "database": db_status,
            "ml_models": ml_status,
            "api": "healthy"
        }
    }

# Metrics endpoint
@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics endpoint"""
    # This would integrate with prometheus_client
    # For now, return basic metrics
    return {
        "requests_total": 0,  # Would be tracked
        "requests_duration_seconds": 0,  # Would be tracked
        "ml_predictions_total": 0,  # Would be tracked
        "active_users": 0,  # Would be tracked
    }

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    audit_logger.error({
        "event": "unhandled_exception",
        "error": str(exc),
        "path": request.url.path,
        "method": request.method,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An unexpected error occurred. Please try again later.",
            "request_id": request.headers.get("X-Request-ID", "unknown")
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=settings.ENVIRONMENT == "development",
        log_config={
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                },
            },
        }
    )
