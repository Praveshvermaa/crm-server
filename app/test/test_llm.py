from app.agent.llm import llm


response = llm.invoke(
    "Explain what a CRM system does in two sentences."
)

print(response.content)