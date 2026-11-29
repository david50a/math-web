import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

try:
    from engine.word_problem.number_translator import translate_words_to_numbers
except ImportError:
    try:
        from ..word_problem.number_translator import translate_words_to_numbers
    except ImportError:
        def translate_words_to_numbers(text: str) -> str:
            return text

@dataclass
class InterpretedInput:
    """
    Layer 1 Output:
    Converts raw user input into structured text, tokens, clauses,
    and extracted mathematical notation without solving or committing to a domain.
    """
    raw_input: str
    normalized_text: str
    translated_numbers_text: str
    extracted_math_expressions: List[str] = field(default_factory=list)
    clauses: List[str] = field(default_factory=list)
    tokens: List[str] = field(default_factory=list)
    modality: str = "text"  # "text", "ocr", "voice", "handwriting", "math_notation"

def normalize_math_symbols(text: str) -> str:
    """Standardizes mathematical Unicode symbols and typographical artifacts."""
    replacements = {
        '×': ' * ',
        '÷': ' / ',
        '·': ' * ',
        '−': ' - ',
        '–': ' - ',
        '—': ' - ',
        '’': "'",
        '”': '"',
        '“': '"',
        '²': '^2',
        '³': '^3',
        '°': ' degrees ',
        '\\degree': ' degrees ',
        '\\%': '%',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text

def extract_embedded_math(text: str) -> List[str]:
    """Finds explicit mathematical equations like 3x + 5 = 20 or v = d/t."""
    # Match standard equality statements
    math_patterns = [
        r'[a-zA-Z0-9_\^\+\-\*/\(\)\s\.]+\s*=\s*[a-zA-Z0-9_\^\+\-\*/\(\)\s\.]+',
        r'\$[^\$]+\$',
        r'\\\([^\)]+\\\)'
    ]
    matches = []
    for pat in math_patterns:
        for m in re.finditer(pat, text):
            cand = m.group(0).strip(' $()\\')
            # Strip English command prefixes like 'Solve the equation', 'Find', etc.
            while re.match(r'^(?:solve|the|equation|calculate|find|given that|given|where)\s+', cand, flags=re.IGNORECASE):
                cand = re.sub(r'^(?:solve|the|equation|calculate|find|given that|given|where)\s+', '', cand, flags=re.IGNORECASE).strip()

            # Check if it has actual operators or equality and not just prose
            if '=' in cand and len(cand) >= 3 and any(c.isdigit() or c in "+-*/^" for c in cand):
                if cand not in matches:
                    matches.append(cand)
    return matches

def segment_into_clauses(text: str) -> List[str]:
    """Splits into sentences and logical prepositional clauses."""
    # Split on sentence terminals and coordinating conjunctions
    sentences = re.split(r'[\.\?!;\n]+', text)
    clauses = []
    for s in sentences:
        s_clean = s.strip()
        if not s_clean:
            continue
        # Split further on major connectors if clause is long
        sub = re.split(r',\s*(?:and|while|if|forming|with|where|given that)\s+', s_clean, flags=re.IGNORECASE)
        for part in sub:
            p_clean = part.strip()
            if p_clean:
                clauses.append(p_clean)
    return clauses

def interpret_input(raw_text: str, modality: str = "text") -> InterpretedInput:
    """
    Main entry point for Layer 1 — Input Interpretation.
    Extracts information from text, images/OCR, voice transcripts, or notation.
    """
    if not raw_text:
        return InterpretedInput(raw_input="", normalized_text="", translated_numbers_text="", modality=modality)

    # 1. Translate written numbers ("one hundred fifty" -> "150")
    translated = translate_words_to_numbers(raw_text)

    # 2. Normalize typographical & math symbols
    normalized = normalize_math_symbols(translated)
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    # 3. Extract explicit math notations
    extracted_math = extract_embedded_math(normalized)

    # 4. Segment into logical clauses
    clauses = segment_into_clauses(normalized)

    # 5. Extract word tokens
    tokens = [t.lower() for t in re.findall(r'[a-zA-Z0-9_\.\%]+', normalized)]

    return InterpretedInput(
        raw_input=raw_text,
        normalized_text=normalized,
        translated_numbers_text=translated,
        extracted_math_expressions=extracted_math,
        clauses=clauses,
        tokens=tokens,
        modality=modality
    )
