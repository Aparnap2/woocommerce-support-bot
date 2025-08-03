"""Application configuration using Pydantic settings."""

from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Database Configuration
    database_url: str = Field(..., env="DATABASE_URL")
    
    # Redis Configuration
    redis_url: str = Field(..., env="REDIS_URL")
    
    # OpenRouter Configuration
    openrouter_api_key: str = Field(..., env="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1", 
        env="OPENROUTER_BASE_URL"
    )
    openrouter_primary_model: str = Field(
        default="anthropic/claude-3-haiku", 
        env="OPENROUTER_PRIMARY_MODEL"
    )
    openrouter_fallback_models: str = Field(
        default="openai/gpt-4o-mini,google/gemini-pro", 
        env="OPENROUTER_FALLBACK_MODELS"
    )
    
    # Application Configuration
    app_name: str = Field(default="SupportBot Pro", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=False, env="DEBUG")
    secret_key: str = Field(..., env="SECRET_KEY")
    
    # HTTP Configuration
    http_referer: str = Field(default="http://localhost:3000", env="HTTP_REFERER")
    x_title: str = Field(default="SupportBot Pro", env="X_TITLE")
    
    # WooCommerce Configuration
    woocommerce_url: str = Field(default="https://example.com", env="WOOCOMMERCE_URL")
    woocommerce_consumer_key: str = Field(default="ck_test", env="WOOCOMMERCE_CONSUMER_KEY")
    woocommerce_consumer_secret: str = Field(default="cs_test", env="WOOCOMMERCE_CONSUMER_SECRET")
    woocommerce_webhook_secret: str = Field(default="webhook_secret", env="WOOCOMMERCE_WEBHOOK_SECRET")
    
    # WordPress OAuth Configuration
    wordpress_client_id: str = Field(default="wp_client_id", env="WORDPRESS_CLIENT_ID")
    wordpress_client_secret: str = Field(default="wp_client_secret", env="WORDPRESS_CLIENT_SECRET")
    wordpress_redirect_uri: str = Field(default="http://localhost:8000/auth/wordpress/callback", env="WORDPRESS_REDIRECT_URI")
    
    # Neo4j Configuration
    neo4j_uri: str = Field(default="bolt://localhost:7687", env="NEO4J_URI")
    neo4j_username: str = Field(default="neo4j", env="NEO4J_USERNAME")
    neo4j_password: str = Field(default="neo4j_password", env="NEO4J_PASSWORD")
    neo4j_database: str = Field(default="neo4j", env="NEO4J_DATABASE")
    
    class Config:
        env_file = ".env"
        case_sensitive = False
    
    @property
    def fallback_models_list(self) -> List[str]:
        """Convert comma-separated fallback models to list."""
        return [model.strip() for model in self.openrouter_fallback_models.split(",")]


# Global settings instance
settings = Settings()