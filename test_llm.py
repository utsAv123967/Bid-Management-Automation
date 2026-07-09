import os
from dotenv import load_dotenv
load_dotenv(override=True)
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

llm = ChatOpenAI(
    model="google/gemini-2.5-flash",
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
try:
    res = llm.invoke([HumanMessage(content="Hello")])
    print("google/gemini-2.5-flash Success:", res.content)
except Exception as e:
    print("google/gemini-2.5-flash Error:", e)

llm2 = ChatOpenAI(
    model="google/gemini-2.0-flash-001",
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
try:
    res = llm2.invoke([HumanMessage(content="Hello")])
    print("google/gemini-2.0-flash-001 Success:", res.content)
except Exception as e:
    print("google/gemini-2.0-flash-001 Error:", e)

llm3 = ChatOpenAI(
    model="google/gemini-2.0-flash-lite-preview-02-05:free",
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
try:
    res = llm3.invoke([HumanMessage(content="Hello")])
    print("google/gemini-2.0-flash-lite-preview-02-05:free Success:", res.content)
except Exception as e:
    print("google/gemini-2.0-flash-lite-preview-02-05:free Error:", e)

llm4 = ChatOpenAI(
    model="google/gemini-2.0-pro-exp-02-05:free",
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
try:
    res = llm4.invoke([HumanMessage(content="Hello")])
    print("google/gemini-2.0-pro-exp-02-05:free Success:", res.content)
except Exception as e:
    print("google/gemini-2.0-pro-exp-02-05:free Error:", e)

llm5 = ChatOpenAI(
    model="openai/gpt-4o-mini",
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
try:
    res = llm5.invoke([HumanMessage(content="Hello")])
    print("openai/gpt-4o-mini Success:", res.content)
except Exception as e:
    print("openai/gpt-4o-mini Error:", e)
