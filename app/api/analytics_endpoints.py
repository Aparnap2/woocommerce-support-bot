"""
API endpoints for Support Analytics Agent with Python LangGraph and Neo4j Graphiti.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.agents.support_analytics_agent import support_analytics_agent
from app.models import CustomerContext

router = APIRouter(prefix="/api/agents/analytics", tags=["Support Analytics Agent"])


class AnalyticsRequest(BaseModel):
    """Request model for LangGraph analytics processing."""
    message: str
    conversation_history: List[Dict[str, Any]] = []
    customer_context: Optional[Dict[str, Any]] = None


class MetricsRequest(BaseModel):
    """Request model for specific metrics."""
    metrics: List[str]
    time_range: str = "last_7_days"
    filters: Dict[str, Any] = {}


@router.post("/dashboard")
async def generate_analytics_dashboard(request: AnalyticsRequest):
    """
    Generate analytics dashboard using Python LangGraph agent with Neo4j Graphiti.
    
    This endpoint uses LangGraph orchestration to handle analytics requests,
    fetch metrics data, analyze with Neo4j, and generate interactive dashboards.
    """
    try:
        # Check permissions (enterprise customers only)
        customer_context = request.customer_context
        if not customer_context or customer_context.get("support_tier") != "enterprise":
            raise HTTPException(
                status_code=403,
                detail="Analytics dashboards are available for enterprise customers only"
            )
        
        # Convert conversation history to LangChain messages
        conversation_messages = []
        for msg_data in request.conversation_history:
            role = msg_data.get("role", "user")
            content = msg_data.get("content", "")
            
            if role == "user":
                conversation_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                conversation_messages.append(AIMessage(content=content))
        
        # Process with LangGraph analytics agent
        result = await support_analytics_agent.process_analytics_query(
            request.message,
            conversation_messages,
            customer_context
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating analytics dashboard with LangGraph: {str(e)}"
        )


@router.post("/metrics")
async def get_specific_metrics(request: MetricsRequest):
    """
    Get specific metrics data for custom dashboards.
    
    This endpoint provides granular metrics data for building custom
    analytics views and reports.
    """
    try:
        # Mock metrics data (in real implementation, this would query databases)
        metrics_data = {}
        
        for metric in request.metrics:
            if metric == "ticket_count":
                metrics_data[metric] = {
                    "value": 312 if request.time_range == "last_7_days" else 45,
                    "trend": "up",
                    "change_percent": 12.5
                }
            elif metric == "response_time":
                metrics_data[metric] = {
                    "value": "3.1 minutes",
                    "trend": "down",
                    "change_percent": -8.2
                }
            elif metric == "satisfaction":
                metrics_data[metric] = {
                    "value": 4.1,
                    "trend": "up",
                    "change_percent": 2.5,
                    "breakdown": {
                        "5_star": 45,
                        "4_star": 35,
                        "3_star": 15,
                        "2_star": 3,
                        "1_star": 2
                    }
                }
            elif metric == "resolution_rate":
                metrics_data[metric] = {
                    "value": 0.87,
                    "trend": "stable",
                    "change_percent": 0.5
                }
        
        return {
            "metrics": metrics_data,
            "time_range": request.time_range,
            "filters_applied": request.filters,
            "last_updated": "2024-02-01T10:30:00Z"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching specific metrics: {str(e)}"
        )


@router.get("/insights")
async def get_neo4j_insights():
    """
    Get advanced insights from Neo4j Graphiti analysis.
    
    This endpoint provides deep customer behavior insights, patterns,
    and predictive analytics from graph database analysis.
    """
    try:
        # Mock Neo4j insights (in real implementation, this would query Neo4j Graphiti)
        neo4j_insights = {
            "customer_journey_patterns": {
                "most_common_path": ["order_inquiry", "status_check", "resolved"],
                "average_journey_length": 2.3,
                "escalation_rate": 0.15,
                "resolution_paths": [
                    {"path": ["inquiry", "resolved"], "frequency": 0.65},
                    {"path": ["inquiry", "escalation", "resolved"], "frequency": 0.25},
                    {"path": ["inquiry", "transfer", "resolved"], "frequency": 0.10}
                ]
            },
            "agent_performance_insights": {
                "top_skills": ["order_management", "product_knowledge", "empathy"],
                "improvement_areas": ["technical_support", "complex_refunds"],
                "collaboration_patterns": {
                    "most_collaborative": "Sarah Chen",
                    "knowledge_sharing_score": 0.78
                }
            },
            "customer_behavior_patterns": {
                "peak_contact_times": ["10:00-12:00", "14:00-16:00"],
                "seasonal_trends": ["higher_volume_holidays", "lower_summer"],
                "channel_preferences": {
                    "chat": 0.65,
                    "email": 0.25,
                    "phone": 0.10
                }
            },
            "predictive_analytics": {
                "churn_risk_indicators": ["multiple_refunds", "long_response_times"],
                "satisfaction_predictors": ["first_contact_resolution", "agent_empathy"],
                "volume_forecast": {
                    "next_week": "+15%",
                    "next_month": "+8%",
                    "confidence": 0.82
                }
            },
            "optimization_recommendations": [
                {
                    "area": "staffing",
                    "recommendation": "Increase agents during 14:00-16:00",
                    "impact": "Reduce response time by 25%"
                },
                {
                    "area": "training",
                    "recommendation": "Technical support training for all agents",
                    "impact": "Improve resolution rate by 12%"
                },
                {
                    "area": "automation",
                    "recommendation": "Automate order status inquiries",
                    "impact": "Free up 30% agent capacity"
                }
            ]
        }
        
        return neo4j_insights
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching Neo4j insights: {str(e)}"
        )


@router.get("/performance/{agent_id}")
async def get_agent_performance(agent_id: str, time_range: str = "last_30_days"):
    """
    Get individual agent performance metrics.
    
    This endpoint provides detailed performance data for specific agents
    including satisfaction scores, resolution rates, and improvement areas.
    """
    try:
        # Mock agent performance data
        agent_performance = {
            "agent_id": agent_id,
            "name": "Sarah Chen" if agent_id == "agent_001" else "Mike Rodriguez",
            "time_range": time_range,
            "metrics": {
                "tickets_handled": 156,
                "avg_response_time": "2.1 minutes",
                "satisfaction_score": 4.8,
                "resolution_rate": 0.95,
                "first_contact_resolution": 0.87,
                "escalation_rate": 0.05
            },
            "performance_trends": {
                "satisfaction": "improving",
                "response_time": "stable",
                "resolution_rate": "improving"
            },
            "strengths": [
                "Excellent customer empathy",
                "Strong product knowledge",
                "Efficient problem solving"
            ],
            "improvement_areas": [
                "Technical troubleshooting",
                "Complex refund policies"
            ],
            "customer_feedback": [
                "Very helpful and patient",
                "Resolved my issue quickly",
                "Great communication skills"
            ],
            "ranking": {
                "team_position": 1,
                "percentile": 95
            }
        }
        
        return agent_performance
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching agent performance: {str(e)}"
        )


@router.get("/trends")
async def get_support_trends(time_range: str = "last_90_days"):
    """
    Get support trends and patterns over time.
    
    This endpoint provides historical trends, seasonal patterns,
    and forecasting data for strategic planning.
    """
    try:
        # Mock trends data
        trends_data = {
            "time_range": time_range,
            "ticket_volume_trend": {
                "direction": "increasing",
                "rate": 0.12,  # 12% increase
                "seasonal_pattern": "higher_in_q4",
                "weekly_pattern": ["monday_peak", "friday_low"]
            },
            "satisfaction_trend": {
                "direction": "stable_improving",
                "current_score": 4.1,
                "target_score": 4.5,
                "improvement_rate": 0.02  # 2% per month
            },
            "issue_category_trends": [
                {"category": "order_status", "trend": "stable", "volume_change": 0.02},
                {"category": "refunds", "trend": "increasing", "volume_change": 0.15},
                {"category": "product_info", "trend": "decreasing", "volume_change": -0.08},
                {"category": "technical", "trend": "increasing", "volume_change": 0.22}
            ],
            "channel_usage_trends": {
                "chat": {"usage": 0.65, "trend": "increasing"},
                "email": {"usage": 0.25, "trend": "stable"},
                "phone": {"usage": 0.10, "trend": "decreasing"}
            },
            "forecasting": {
                "next_quarter_volume": "+18%",
                "peak_periods": ["black_friday", "holiday_season"],
                "staffing_recommendations": {
                    "current_staff": 12,
                    "recommended_staff": 15,
                    "peak_staff": 20
                }
            }
        }
        
        return trends_data
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching support trends: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint for the support analytics agent API."""
    return {
        "status": "healthy",
        "service": "support_analytics_agent_api",
        "version": "1.0.0",
        "langgraph_enabled": True,
        "neo4j_integration": "planned",
        "enterprise_only": True
    }