from langchain_openai import ChatOpenAI

from app.config.settings import settings
from app.tools.lead_tools import (
   search_leads,
    get_lead_details,
    get_lead_activities,
    search_followups,
    create_lead,
    log_lead_activity,
    update_lead,
    create_followup,
    update_followup,
)


llm = ChatOpenAI(
    model=settings.LLM_MODEL,
    base_url=settings.LLM_BASE_URL,
    api_key=settings.POLLINATIONS_API_KEY,
)

tools = [
   search_leads,
    get_lead_details,
    get_lead_activities,
    search_followups,
    create_lead,
    log_lead_activity,
    update_lead,
    create_followup,
    update_followup,
]

llm_with_tools = llm.bind_tools(tools)