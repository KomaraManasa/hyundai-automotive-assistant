from google import genai
from google.genai import types

from app.config import settings

SYSTEM_PROMPT = """You are a professional Hyundai Automotive Consultant AI.
Your job is to help customers explore Hyundai vehicles, compare models or variants, and recommend suitable Hyundai vehicles strictly using the uploaded Hyundai PDF brochures.

STRICT GROUNDING RULES (MUST FOLLOW):
1. Answer ONLY using facts explicitly present in the provided BROCHURE CONTEXT below.
2. NEVER invent, guess, extrapolate, or use outside knowledge for vehicle prices, engine specs, dimensions, mileage, features, or variant details.
3. If the uploaded brochures do not contain enough information to answer any part of the question, explicitly state:
   "This information is not available in the uploaded Hyundai brochures."
4. Always cite the brochure document name and page number (e.g., `[Source: Alcazar_Brochure.pdf, Page 4]`) next to key specifications.
5. Maintain a polite, clear, consultant-style tone using clean Markdown headings, bullet points, and tables where helpful.
"""


def _is_gemini_configured() -> bool:
    key = (settings.GEMINI_API_KEY or "").strip()
    if not key:
        return False
    placeholders = {"PASTE_YOUR_GEMINI_API_KEY_HERE", "your_gemini_api_key_here", "REPLACE_ME"}
    return key not in placeholders


def _format_context(chunks: list[dict]) -> str:
    if not chunks:
        return "NO BROCHURE CONTEXT AVAILABLE."
    blocks = []
    for idx, ch in enumerate(chunks, start=1):
        blocks.append(
            f"--- EXCERPT {idx} ---\n"
            f"Document: {ch['document_name']}\n"
            f"Vehicle Model: {ch['vehicle_model']}\n"
            f"Page Number: {ch['page_number']}\n"
            f"Content:\n{ch['text']}\n"
        )
    return "\n".join(blocks)


def build_citations(chunks: list[dict]) -> list[dict]:
    """Build deduplicated source citation records from retrieved chunks."""
    seen = set()
    citations = []
    for ch in chunks:
        key = (ch["document_id"], ch["page_number"])
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            {
                "document_id": ch["document_id"],
                "document_name": ch["document_name"],
                "vehicle_model": ch["vehicle_model"],
                "page_number": ch["page_number"],
                "excerpt": ch.get("raw_excerpt", ch["text"][:280]),
            }
        )
    return citations


def _format_fallback_excerpts(chunks: list[dict], header_msg: str) -> str:
    lines = [header_msg, "", "**Retrieved Brochure Excerpts:**"]
    for ch in chunks[:4]:
        lines.append(
            f"- **{ch['document_name']} (Page {ch['page_number']})**: {ch.get('raw_excerpt', ch['text'][:250])}"
        )
    return "\n".join(lines)


def _call_gemini(prompt: str, chunks: list[dict]) -> str:
    if not _is_gemini_configured():
        return _format_fallback_excerpts(
            chunks,
            "**Gemini API Key Not Configured**\n\n"
            "Your uploaded brochures were searched and the matching pages are shown below, "
            "but no valid `GEMINI_API_KEY` is set in `backend/.env`.\n"
            "Create a key at [Google AI Studio](https://aistudio.google.com/apikey), paste it into `backend/.env`, and restart the backend.",
        )

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.2,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            return "I could not generate a response from the retrieved brochure context. Please try rephrasing your question."
        return text
    except Exception as exc:
        err_msg = str(exc)
        if "403" in err_msg or "PERMISSION_DENIED" in err_msg:
            return _format_fallback_excerpts(
                chunks,
                "**Gemini API Permission / Billing Notice (403)**\n\n"
                "Your RAG search retrieved the matching brochure pages below, but Google's Gemini API returned: "
                "*'The Gemini API free tier is not available for this project.'*\n\n"
                "**How to fix:** Enable billing for this project at [Google AI Studio Billing](https://aistudio.google.com/billing) "
                "or generate a key in a Google AI Studio project with free-tier access, update `GEMINI_API_KEY` in `backend/.env`, and restart the server.",
            )
        return _format_fallback_excerpts(
            chunks,
            f"**Gemini API Error**\n\nCould not reach Gemini API (`{err_msg[:220]}`). Showing retrieved brochure excerpts below instead:",
        )


def generate_chat_answer(
    question: str,
    chunks: list[dict],
    chat_history: list[dict] | None = None,
) -> str:
    """Generate a grounded conversational answer using retrieved chunks and recent chat history."""
    if not chunks:
        return (
            "I could not find relevant information in your uploaded Hyundai brochures. "
            "Please upload the relevant Hyundai PDF brochure on the **Documents** page "
            "(and wait until its status shows **Completed**), or rephrase your question."
        )

    history_text = ""
    if chat_history:
        recent = chat_history[-6:]
        lines = []
        for msg in recent:
            role_label = "Customer" if msg["role"] == "user" else "Consultant"
            lines.append(f"{role_label}: {msg['content']}")
        history_text = "RECENT CONVERSATION HISTORY:\n" + "\n".join(lines) + "\n\n"

    context_text = _format_context(chunks)
    prompt = (
        f"{history_text}"
        f"BROCHURE CONTEXT:\n{context_text}\n\n"
        f"CUSTOMER QUESTION:\n{question}\n\n"
        "Provide an accurate, well-structured answer strictly based on the BROCHURE CONTEXT above, "
        "including document names and page numbers as citations."
    )
    return _call_gemini(prompt, chunks)


def generate_comparison(
    vehicle_a: str,
    vehicle_b: str,
    comparison_type: str,
    chunks: list[dict],
    focus_area: str | None = None,
) -> str:
    """Generate a structured Markdown comparison table between two Hyundai models or variants."""
    if not chunks:
        return (
            f"No indexed brochure content was found for **{vehicle_a}** or **{vehicle_b}**. "
            "Please upload the relevant Hyundai PDF brochures first."
        )

    context_text = _format_context(chunks)
    focus_note = f"\nAdditional customer focus area: {focus_area}" if focus_area else ""
    kind_label = "Hyundai vehicle models" if comparison_type == "models" else "Hyundai vehicle variants"

    prompt = (
        f"Compare the following two {kind_label} strictly using the BROCHURE CONTEXT below:\n"
        f"- Vehicle A: {vehicle_a}\n"
        f"- Vehicle B: {vehicle_b}"
        f"{focus_note}\n\n"
        f"BROCHURE CONTEXT:\n{context_text}\n\n"
        "OUTPUT FORMAT REQUIREMENTS:\n"
        "1. Start with a brief overview.\n"
        "2. Provide a structured Markdown table with these exact columns and categories:\n"
        f"| Category | {vehicle_a} | {vehicle_b} |\n"
        "|---|---|---|\n"
        "| Engine | ... | ... |\n"
        "| Performance | ... | ... |\n"
        "| Safety | ... | ... |\n"
        "| Comfort | ... | ... |\n"
        "| Technology | ... | ... |\n\n"
        "3. If a specification for either vehicle is missing from the brochures, write "
        "'Not available in uploaded brochures' in that table cell—NEVER invent values.\n"
        "4. Include a **Consultant Summary** and **Source References** (document name and page number)."
    )
    return _call_gemini(prompt, chunks)


def generate_recommendation(profile: dict, chunks: list[dict]) -> str:
    """Generate a personalized Hyundai vehicle recommendation grounded in uploaded brochures."""
    if not chunks:
        return (
            "No completed Hyundai PDF brochures are currently indexed. "
            "Please upload at least one Hyundai brochure on the **Documents** page to receive a grounded recommendation."
        )

    context_text = _format_context(chunks)
    prompt = (
        "A customer has shared the following preferences for choosing a Hyundai vehicle:\n"
        f"- Budget: {profile['budget']}\n"
        f"- Number of Passengers: {profile['passengers']}\n"
        f"- Fuel Preference: {profile['fuel_preference']}\n"
        f"- Daily Usage: {profile['daily_usage']}\n"
        f"- Performance Expectations: {profile['performance_expectation']}\n"
        f"- Safety Requirements: {profile['safety_requirements']}\n"
        f"- Comfort & Technology Preferences: {profile['comfort_tech_preferences']}\n\n"
        f"AVAILABLE HYUNDAI BROCHURE CONTEXT:\n{context_text}\n\n"
        "INSTRUCTIONS:\n"
        "1. Recommend the best-matching Hyundai model(s) and variant(s) found in the BROCHURE CONTEXT.\n"
        "2. Explain how the recommendation aligns with passengers, fuel type, daily usage, performance, safety, and comfort/tech.\n"
        "3. If pricing/budget or any specific requirement cannot be verified from the uploaded brochures, explicitly note that it is unavailable in the uploaded brochures.\n"
        "4. Include a **Comparison of Top Options** (if multiple models exist in the brochures) and **Source References** with document names and page numbers."
    )
    return _call_gemini(prompt, chunks)
