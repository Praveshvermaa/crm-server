from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine
from app.api.router import api_router


app = FastAPI(
    title="Agentic CRM Copilot",
    description="An AI-powered CRM assistant for managing and qualifying sales leads.",
    version="1.0.0"
)

app.include_router(api_router, prefix="/api") 

@app.get("/")
def root():
    return "Agentic CRM Copilot is running"

@app.get("/health")
async def health_check():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        return {"status": "healthy", "database": "connected"}

    except Exception as e:
        return {
            "status": "unhealthy",
          
            "error": str(e),  "database": "disconnected",
        }