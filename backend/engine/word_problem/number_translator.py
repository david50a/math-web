"""
Natural Language Number Translator for Word Problem Engine.
Converts written number words and phrases (both English and Hebrew)
into numeric representations for downstream math parsing and solving.
"""

import re
from typing import Union, List, Optional

UNITS = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4,
    'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
    'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
    'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
    'eighteen': 18, 'nineteen': 19
}

TENS = {
    'twenty': 20, 'thirty': 30, 'forty': 40, 'fourty': 40,
    'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90
}

SCALES = {
    'thousand': 1_000,
    'million': 1_000_000,
    'billion': 1_000_000_000,
    'trillion': 1_000_000_000_000
}

# --- Hebrew Number Dictionaries ---
HEBREW_UNITS = {
    'אפס': 0, 'אחד': 1, 'אחת': 1,
    'שניים': 2, 'שתיים': 2, 'שני': 2, 'שתי': 2,
    'שלושה': 3, 'שלוש': 3, 'ארבעה': 4, 'ארבע': 4,
    'חמישה': 5, 'חמש': 5, 'שישה': 6, 'שש': 6,
    'שבעה': 7, 'שבע': 7, 'שמונה': 8, 'תשעה': 9, 'תשע': 9
}

HEBREW_TEENS = {
    'אחד עשר': 11, 'אחת עשרה': 11,
    'שנים עשר': 12, 'שניים עשר': 12, 'שתים עשרה': 12, 'שתיים עשרה': 12,
    'שלושה עשר': 13, 'שלוש עשרה': 13,
    'ארבעה עשר': 14, 'ארבע עשרה': 14,
    'חמישה עשר': 15, 'חמש עשרה': 15,
    'שישה עשר': 16, 'שש עשרה': 16,
    'שבעה עשר': 17, 'שבע עשרה': 17,
    'שמונה עשר': 18, 'שמונה עשרה': 18,
    'תשעה עשר': 19, 'תשע עשרה': 19
}

HEBREW_TENS = {
    'עשרה': 10, 'עשר': 10,
    'עשרים': 20, 'שלושים': 30, 'ארבעים': 40, 'חמישים': 50,
    'שישים': 60, 'שבעים': 70, 'שמונים': 80, 'תשעים': 90
}

HEBREW_HUNDREDS = {
    'מאה': 100, 'מאתיים': 200,
    'שלוש מאות': 300, 'שלושה מאות': 300,
    'ארבע מאות': 400, 'ארבעה מאות': 400,
    'חמש מאות': 500, 'חמישה מאות': 500,
    'שש מאות': 600, 'שישה מאות': 600,
    'שבע מאות': 700, 'שבעה מאות': 700,
    'שמונה מאות': 800,
    'תשע מאות': 900, 'תשעה מאות': 900
}

HEBREW_SCALES = {
    'אלף': 1000,
    'אלפיים': 2000,
    'מיליון': 1_000_000
}


def words_to_int(words: Union[List[str], str]) -> Optional[int]:
    """
    Parses a sequence of words (or a single string phrase) into an integer.
    Supports units, tens, hundred, and scales (thousand, million, billion, trillion).
    Returns None if words cannot be parsed.
    """
    if isinstance(words, str):
        val = parse_words_number(words)
        return int(round(val)) if val is not None else None

    total = 0
    current = 0
    has_num = False

    for w in words:
        if w in ('and', '&'):
            continue
        elif w in UNITS:
            current += UNITS[w]
            has_num = True
        elif w in TENS:
            current += TENS[w]
            has_num = True
        elif w == 'hundred':
            current = (current if current != 0 else 1) * 100
            has_num = True
        elif w in SCALES:
            total += (current if current != 0 else 1) * SCALES[w]
            current = 0
            has_num = True
        else:
            return None

    if has_num:
        return total + current
    return None


def parse_words_number(phrase: str) -> Optional[Union[int, float]]:
    """
    Parses a single number phrase including negative prefixes and decimal points.
    Example: 'three point five' -> 3.5, 'negative forty two' -> -42.
    """
    clean = phrase.strip().lower()
    if not clean:
        return None

    is_neg = False
    if clean.startswith(('negative ', 'minus ')):
        is_neg = True
        clean = re.sub(r'^(?:negative|minus)\s+', '', clean).strip()

    words = clean.split()
    if not words:
        return None

    if 'point' in words:
        p_idx = words.index('point')
        int_words = words[:p_idx]
        dec_words = words[p_idx + 1:]

        int_val = words_to_int(int_words) if int_words else 0
        if int_val is None:
            return None

        dec_digits = []
        for dw in dec_words:
            if dw in UNITS and UNITS[dw] < 10:
                dec_digits.append(str(UNITS[dw]))
            elif dw in TENS:
                dec_digits.append(str(TENS[dw]))
            else:
                return None
        if not dec_digits:
            return None

        val = float(f'{int_val}.' + ''.join(dec_digits))
        return -val if is_neg else val

    val = words_to_int(words)
    if val is not None:
        return -val if is_neg else val
    return None


def words_to_number(text: str) -> Union[int, float]:
    """
    Converts written English or Hebrew number phrases into an int or float.
    Raises ValueError if translation fails.
    """
    clean = text.replace('-', ' ')
    val = parse_words_number(clean)
    if val is not None:
        if isinstance(val, float) and val.is_integer():
            return int(val)
        return val

    # Hebrew fallback
    translated = translate_words_to_numbers(text).strip()
    try:
        f = float(translated)
        return int(f) if f.is_integer() else f
    except ValueError:
        pass

    raise ValueError(f"Cannot convert text to number: '{text}'")


def translate_hebrew_numbers(s: str) -> str:
    """Translates written Hebrew number words into standard digits."""
    # 1. Multipliers
    s = re.sub(r'\bפי\s+(?:שניים|שתיים|2)\b', '2 times', s)
    s = re.sub(r'\bפי\s+(?:שלושה|שלוש|3)\b', '3 times', s)
    s = re.sub(r'\bפי\s+(?:ארבעה|ארבע|4)\b', '4 times', s)

    # 2. Fractions and mixed numbers
    s = re.sub(r'\b(?:שניים|שתיים|2)\s+ו-?חצי\b', '2.5', s)
    s = re.sub(r'\b(?:אחד|אחת|1)\s+ו-?חצי\b', '1.5', s)
    s = re.sub(r'\b(?:שלושה|שלוש|3)\s+ו-?חצי\b', '3.5', s)
    s = re.sub(r'\b(?:ארבעה|ארבע|4)\s+ו-?חצי\b', '4.5', s)
    s = re.sub(r'\bחצי\b', '0.5', s)
    s = re.sub(r'\bרבע\b', '0.25', s)
    s = re.sub(r'\bשלושה\s+רבעים\b', '0.75', s)

    # 3. Hundreds + (tens + units / teens / tens / units)
    for h_name, h_val in sorted(HEBREW_HUNDREDS.items(), key=lambda x: -len(x[0])):
        # Hundred + tens + units (e.g. מאה עשרים וחמישה)
        for t_name, t_val in HEBREW_TENS.items():
            if t_val < 20:
                continue
            for u_name, u_val in HEBREW_UNITS.items():
                if u_val == 0:
                    continue
                val = h_val + t_val + u_val
                p = rf'\b{h_name}\s+(?:ו-?)?{t_name}\s+ו-?{u_name}\b'
                s = re.sub(p, str(val), s)

        # Hundred + teens
        for teen_name, teen_val in HEBREW_TEENS.items():
            val = h_val + teen_val
            p = rf'\b{h_name}\s+(?:ו-?)?{teen_name}\b'
            s = re.sub(p, str(val), s)

        # Hundred + tens
        for t_name, t_val in HEBREW_TENS.items():
            val = h_val + t_val
            p = rf'\b{h_name}\s+(?:ו-?)?{t_name}\b'
            s = re.sub(p, str(val), s)

        # Hundred + units
        for u_name, u_val in HEBREW_UNITS.items():
            if u_val == 0:
                continue
            val = h_val + u_val
            p = rf'\b{h_name}\s+(?:ו-?)?{u_name}\b'
            s = re.sub(p, str(val), s)

        # Standalone hundred
        s = re.sub(rf'\b{h_name}\b', str(h_val), s)

    # 4. Tens + units (e.g. עשרים וחמישה)
    for t_name, t_val in sorted(HEBREW_TENS.items(), key=lambda x: -len(x[0])):
        if t_val < 20:
            continue
        for u_name, u_val in sorted(HEBREW_UNITS.items(), key=lambda x: -len(x[0])):
            if u_val == 0:
                continue
            val = t_val + u_val
            p = rf'\b{t_name}\s+ו-?{u_name}\b'
            s = re.sub(p, str(val), s)

    # 5. Teens (e.g. חמישה עשר)
    for teen_name, teen_val in sorted(HEBREW_TEENS.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf'\b{teen_name}\b', str(teen_val), s)

    # 6. Standalone tens (e.g. שישים)
    for t_name, t_val in sorted(HEBREW_TENS.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf'\b{t_name}\b', str(t_val), s)

    # 7. Units (e.g. שניים, שתיים, שני -> 2, etc.)
    for u_name, u_val in sorted(HEBREW_UNITS.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf'\b{u_name}\b', str(u_val), s)

    # 8. Percentages: e.g. 20 אחוז -> 20 %
    s = re.sub(r'(\d+)\s*(?:אחוזים|אחוז|%)', r'\1 %', s)

    return s


def translate_words_to_numbers(text: str) -> str:
    """
    Scans a problem statement and converts written number expressions
    (in English and Hebrew) to digits, preserving non-numeric idioms.
    """
    s = text

    # Protect idioms containing number words
    s = re.sub(r'\bone\s+another\b', '__ONE_ANOTHER__', s, flags=re.I)
    s = re.sub(r'\bone\s+by\s+one\b', '__ONE_BY_ONE__', s, flags=re.I)
    s = re.sub(r'\bat\s+once\b', '__AT_ONCE__', s, flags=re.I)
    s = re.sub(r'\bone\s+or\s+(?:both|more)\b', '__ONE_OR_MORE__', s, flags=re.I)

    # Dimensional phrases
    s = re.sub(r'\bthree-dimensional\b', '3-dimensional', s, flags=re.I)
    s = re.sub(r'\btwo-dimensional\b', '2-dimensional', s, flags=re.I)
    s = re.sub(r'\bone-dimensional\b', '1-dimensional', s, flags=re.I)

    # Multipliers
    s = re.sub(r'\btwice\b', '2 times', s, flags=re.I)
    s = re.sub(r'\bthrice\b', '3 times', s, flags=re.I)
    s = re.sub(r'\bdouble\b(?!\s+(?:integral|precision|layer|check|entry|quotes?))', '2 times', s, flags=re.I)
    s = re.sub(r'\btriple\b(?!\s+(?:integral|point|layer|check))', '3 times', s, flags=re.I)
    s = re.sub(r'\bquadruple\b', '4 times', s, flags=re.I)

    # Fractions / mixed fractions
    def repl_mixed(m):
        whole = m.group(1).lower()
        frac_word = m.group(2).lower()
        if 'half' in frac_word:
            f_val = 0.5
        elif 'quarter' in frac_word or 'fourth' in frac_word:
            f_val = 0.25
        elif 'three' in frac_word:
            f_val = 0.75
        else:
            f_val = None

        if f_val is None:
            return m.group(0)

        if whole.isdigit():
            return f'{float(whole) + f_val:g}'

        w_val = parse_words_number(whole)
        if w_val is not None:
            return f'{w_val + f_val:g}'

        return m.group(0)

    s = re.sub(r'\b([a-zA-Z]+|\d+)\s+and\s+(?:a\s+)?(half|quarter|fourth|three\s+quarters?)\b', repl_mixed, s, flags=re.I)
    s = re.sub(r'\b(?:a\s+)?half\b', '0.5', s, flags=re.I)
    s = re.sub(r'\b(?:a\s+|one\s+)?quarter\b', '0.25', s, flags=re.I)
    s = re.sub(r'\bthree\s+quarters?\b', '0.75', s, flags=re.I)
    s = re.sub(r'\bthree\s+fourths?\b', '0.75', s, flags=re.I)
    s = re.sub(r'\bone\s+third\b', '1/3', s, flags=re.I)
    s = re.sub(r'\btwo\s+thirds\b', '2/3', s, flags=re.I)

    # Hyphenated numbers e.g. forty-two -> forty two
    s = re.sub(r'\b(twenty|thirty|forty|fourty|fifty|sixty|seventy|eighty|ninety)-(one|two|three|four|five|six|seven|eight|nine)\b', r'\1 \2', s, flags=re.I)

    # Percent
    s = re.sub(r'\bpercent\b', '%', s, flags=re.I)

    # Full written number words regex
    num_words_regex = re.compile(
        r'\b(?:(?:negative|minus)\s+)?(?:(?:(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fourty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)\b(?:\s+(?:and\s+)?|\s*-\\s*))*(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fourty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion))(?:\s+point(?:\s+(?:zero|one|two|three|four|five|six|seven|eight|nine))+)?\b',
        re.IGNORECASE
    )

    _one_referent_re = re.compile(
        r'^\s+(?:of\b|(?:leg|side|edge|base|angle|diagonal|radius|diameter|dimension|arm|'
        r'number|integer|value|root|factor|term|part|piece|end|'
        r'car|train|pipe|worker|tap|pump|cyclist|runner|plane|boat|vehicle|person|box|tank|container|solution)\b)',
        re.IGNORECASE,
    )

    def repl_num_seq(m):
        matched = m.group(0)
        # Preserve English determiner/pronoun "one" before entity/geometric nouns or "of"
        # e.g. "one leg is 5 cm", "one of the sides" — NOT a numeric measurement of 1.
        if matched.lower() == "one" and _one_referent_re.match(s[m.end():]):
            return matched
        num = parse_words_number(matched)
        if num is not None:
            if isinstance(num, float) and num.is_integer():
                return str(int(num))
            return f'{num:g}'
        return matched

    s = num_words_regex.sub(repl_num_seq, s)

    # Hebrew translation
    s = translate_hebrew_numbers(s)

    # Restore idioms
    s = s.replace('__ONE_ANOTHER__', 'one another')
    s = s.replace('__ONE_BY_ONE__', 'one by one')
    s = s.replace('__AT_ONCE__', 'at once')
    s = s.replace('__ONE_OR_MORE__', 'one or more')

    return s
