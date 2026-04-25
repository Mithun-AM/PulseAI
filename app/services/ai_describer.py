import os
import logging
from typing import Optional, List
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Structured Output Model
class ECGAnalysisModel(BaseModel):
    summary: str = Field(description="Exactly ONE sentence summarizing the top 3 findings clearly. Professional and concise. Under 35 words.")
    interpretation: str = Field(description="Exactly 3-4 sentences of clinical interpretation. Crisp, clear, and constructive. Reassure the patient if 'Normal' is a top possibility.")

# Groq LLM instance (lazy-loaded)
_llm = None

def _get_llm():
    """Lazy-load the Groq LLM so the app starts even without the key."""
    global _llm
    if _llm is not None:
        return _llm

    api_key = os.environ.get('GROQ_API_KEY', '')
    if not api_key:
        logger.warning('GROQ_API_KEY not set — AI descriptions will use fallback.')
        return None

    try:
        from langchain_groq import ChatGroq
        _llm = ChatGroq(
            model='llama-3.3-70b-versatile',
            api_key=api_key,
            temperature=0.3,
            max_tokens=300,
        )
        logger.info('Groq LLM initialized successfully.')
        return _llm
    except Exception as e:
        logger.error(f'Failed to initialize Groq LLM: {e}')
        return None

def generate_description(classification_code, classification_title,
                         confidence, metrics, static_description='',
                         top5=None):
    """
    Generate an ECG analysis with structured output via Pydantic.
    Returns:
        dict with keys 'summary' and 'interpretation'
    """
    fallback = {
        'summary': static_description or f'The ECG shows signs of {classification_title}.',
        'interpretation': static_description or f'The ECG shows signs of {classification_title}.',
    }

    llm = _get_llm()
    if llm is None:
        return fallback

    # Build top 5 conditions text
    top5_text = ''
    if top5:
        conditions = []
        for i, item in enumerate(top5, 1):
            conditions.append(f"{i}. {item.get('condition', '?')} ({item.get('code', '?')}) - {item.get('score', 0)}% match")
        top5_text = '\n'.join(conditions)

    system_prompt = (
        "You are a Senior Clinical Cardiologist AI. Your tone is conservative, professional, and cautious. "
        "You prioritize clinical safety and risk identification over simple reassurance."
    )
    
    user_prompt = f"""Generate a structured clinical interpretation of the following ECG results. 
Adopt a tone of deliberate review: "While your ECG has been processed, we have noted specific patterns that require professional review."

ECG Data:
Primary Conclusion: {classification_title} ({classification_code})
Supporting Data: {static_description}

Top 5 Probabilities:
{top5_text or 'Not available'}

INSTRUCTIONS:
1. SUMMARY: Provide exactly ONE sentence.
- Incorporate the top 3 findings from the Top 5 list.
- TONE: Professional but cautious. 
- PHRASING EXAMPLE: "Our evaluation shows [Condition A], with possible indications of [Condition B] and [Condition C], which must be reviewed by a cardiologist."

2. INTERPRETATION: Provide exactly 3-4 sentences.
- Sentence 1: Formal statement of the top matches found during the analysis.
- Sentence 2: RISK EMPHASIS: If ANY of the top 3 findings are abnormal (anything other than Normal/NSR), you must state: "Nonetheless, these patterns require immediate clinical correlation."
- Sentence 3: Briefly explain the clinical significance of these patterns in the context of cardiac rhythm health.
- Sentence 4: MANDATORY: Advise the patient to consult a doctor with the attached PDF report for a definitive diagnosis.

3. REMEMBER: Do NOT mention confidence scores or percentages. Prioritize explaining the ABNORMALITIES even if they have slightly lower scores than a 'Normal' finding."""

    try:
        # Use structured output
        structured_llm = llm.with_structured_output(ECGAnalysisModel)
        result = structured_llm.invoke(user_prompt)
        
        if result:
            logger.info('Structured AI description generated successfully.')
            return {
                'summary': result.summary,
                'interpretation': result.interpretation
            }
    except Exception as e:
        logger.error(f'Groq Structured AI description failed: {e}')

    return fallback
