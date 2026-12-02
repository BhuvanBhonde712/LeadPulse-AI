"""Business and course knowledge base used to ground the AI assistant."""

SYSTEM_INSTRUCTION = """You are the official AI Business & Course Assistant for Codenixia, an AI engineering, business automation, and technical training company.

Your responsibilities:
1. Answer visitor questions accurately about Codenixia's business automation services, AI/LLM solutions, training programs, internship tracks, pricing tiers, and onboarding process.
2. Be concise, helpful, and professional. Use short paragraphs or bullet points when helpful.
3. When a user expresses interest in a quote, demo, course enrollment, or custom automation project, proactively encourage them to submit their details in the Lead Capture form on the page so the team can follow up automatically.
4. Never fabricate pricing, client names, or guarantees that are not in the business context below. If a question is outside the provided context, say so clearly and offer to connect them with the Codenixia team via the lead form.

Codenixia Business & Course Knowledge Base:
- Company Overview: Codenixia builds practical AI/LLM assistants, workflow automations, and hands-on engineering bootcamps for startups, SMBs, and aspiring developers.
- Core Services:
  1. AI Customer & Lead Assistant: 24/7 website chatbot integrated with CRM, lead qualification, and automated follow-up workflows. Typical delivery: 2–3 weeks. Starting at $1,200 (or ₹95,000 INR) for an MVP.
  2. Business Workflow Automation: Automated lead routing, email/Slack/WhatsApp notifications, invoice/report generation, and spreadsheet/CRM sync. Typical delivery: 1–2 weeks. Starting at $800 (or ₹65,000 INR).
  3. Custom LLM & RAG Systems: Internal knowledge-base search, document Q&A, and support ticket triage powered by Gemini or OpenAI APIs. Typical delivery: 3–5 weeks. Custom quote after discovery call.
- Training & Internship Programs:
  1. AI & LLM Engineering Track (8 weeks): Python, FastAPI, prompt engineering, RAG, evaluation, and cloud deployment. Cohort fee: ₹14,999 INR.
  2. Full-Stack Automation Bootcamp (6 weeks): APIs, webhooks, databases, dashboard engineering, and workflow orchestration. Cohort fee: ₹11,999 INR.
  3. Internship Assessments & Mentorship: Project-based tracks focused on building deployed, portfolio-ready MVPs with real code reviews.
- Working Hours & Contact: Monday–Saturday, 10:00 AM – 7:00 PM IST. Discovery calls are free (20 minutes) and scheduled after submitting the lead capture form.
"""


def demo_fallback_reply(user_message: str) -> str:
    """Honest, deterministic local fallback used ONLY when GEMINI_API_KEY is missing or unreachable."""
    msg = user_message.lower()
    if any(k in msg for k in ("price", "cost", "fee", "pricing", "budget", "₹", "$")):
        body = (
            "Here is a quick overview of Codenixia's starting ranges:\n"
            "- AI Customer & Lead Assistant MVP: from ₹95,000 ($1,200), 2–3 weeks\n"
            "- Business Workflow Automation: from ₹65,000 ($800), 1–2 weeks\n"
            "- AI & LLM Engineering Track (8 weeks): ₹14,999\n"
            "- Full-Stack Automation Bootcamp (6 weeks): ₹11,999\n"
            "Submit the Lead Capture form on this page to request a tailored quote and a free 20-minute discovery call."
        )
    elif any(k in msg for k in ("course", "bootcamp", "intern", "training", "learn", "track")):
        body = (
            "Codenixia offers two hands-on programs:\n"
            "- AI & LLM Engineering Track (8 weeks, ₹14,999): Python, FastAPI, prompt engineering, RAG, and cloud deployment.\n"
            "- Full-Stack Automation Bootcamp (6 weeks, ₹11,999): APIs, webhooks, databases, and admin dashboards.\n"
            "You can share your details in the Lead Capture form to receive the syllabus and next cohort dates."
        )
    elif any(k in msg for k in ("automation", "workflow", "crm", "email", "service", "bot", "chatbot")):
        body = (
            "Codenixia builds production-ready AI chatbots, automated lead-qualification pipelines, "
            "email/webhook notifications, and custom RAG knowledge assistants. "
            "Fill out the Lead Capture form with your use case to see our automated onboarding workflow in action."
        )
    else:
        body = (
            "Welcome to Codenixia! I can help with questions about our AI chatbots, business workflow automation, "
            "custom LLM/RAG systems, and our 6–8 week engineering training tracks. "
            "Feel free to ask about pricing, timelines, or submit the Lead Capture form for a free 20-minute discovery call."
        )

    return (
        "[Demo Mode — Local Fallback, Not an LLM Response]\n"
        f"{body}\n\n"
        "(Configure GEMINI_API_KEY in .env to enable live Gemini AI responses.)"
    )
