import json
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from .utils import llm_junior

def is_harmless(log_entry: dict) -> bool:
    """A low risk and no signs. Never true for a block: every block gets its review (FR-020)."""
    analysis = log_entry.get("sentinel_analysis", {})
    return (analysis.get("decision") != "BLOCK" and analysis.get("risk_score", 0) < 0.5
            and not analysis.get("anomaly_vectors", []))


def brain_triage(log_entry: dict):
    """
    Step 1: The Triage.
    Decides if the log is suspicious enough to investigate.
    If yes, extracts 'Search term' to find the relevant laws.
    """

    risk_score = log_entry.get("sentinel_analysis", {}).get("risk_score", 0)

    if is_harmless(log_entry):
        return {"status": "SAFE", "reason": "Low risk score and no anomalies."}

    print(f" Triage detected risk (Score: {risk_score}). Extracting context...")

    prompt = ChatPromptTemplate.from_template("""
    You are a Security Triage Officer.

    INSTRUCTIONS:
    1. Analyze the log.
    2. Identify 3-5 search terms for the policy database.
    3. Return ONLY the raw JSON list. Do not write "Here is the JSON" or any other text.

    Log: {log}

    JSON OUTPUT EXAMPLE:
    ["remote access policy", "vpn usage restrictions"]
    """)

    chain = prompt | llm_junior | JsonOutputParser()
    try:
        search_terms = chain.invoke({"log": json.dumps(log_entry)})
        return {"status": "INVESTIGATE", "search_terms": search_terms}
    except Exception as e:
        print(f" Triage Error: {e}")
        return {"status": "INVESTIGATE", "search_terms": ["general security policy", "suspicious activity"]}
