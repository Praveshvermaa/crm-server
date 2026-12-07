
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.database import engine
from app.config.settings import settings
from app.agent.graph import build_graph
from app.api.router import api_router

from fastapi.middleware.cors import CORSMiddleware

from app.core.logging_config import setup_logging

setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):

    database_url = settings.DATABASE_URL.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1,
    )

    async with AsyncPostgresSaver.from_conn_string(
        database_url
    ) as checkpointer:

        await checkpointer.setup()

        app.state.checkpointer = checkpointer

        app.state.graph = build_graph(checkpointer)

        print("PostgreSQL checkpointer initialized")

        yield

        print("CRM Agent shutting down")


app = FastAPI(
    title="Agentic CRM Copilot",
    description="An AI-powered CRM assistant for managing and qualifying sales leads.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "database": "disconnected",
        }
