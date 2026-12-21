"""Conservative JSON decoding for generated manuscripts. Never invent values or close a cut-off reply."""
import json
import re


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("重复字段")
        result[key] = value
    return result


def _fix_at_error(text, error):
    """Change punctuation at the decoder's failure point, never replace it across the text."""
    pos, msg = error.pos, error.msg
    if pos >= len(text):
        return None
    char = text[pos]
    if msg.startswith("Invalid control character") and char in "\r\n\t":
        return text[:pos] + json.dumps(char)[1:-1] + text[pos+1:]
    if msg.startswith("Invalid \\escape") and char == "\\":
        return text[:pos] + "\\" + text[pos:]
    if msg == "Expecting ':' delimiter" and char == "：":
        return text[:pos] + ":" + text[pos+1:]

    before = text[:pos].rstrip()
    prev = before[-1:]
    if (msg, char) in (("Expecting property name enclosed in double quotes", "}"),
                       ("Expecting value", "]")) and prev == ",":
        return before[:-1] + text[pos:]
    if msg != "Expecting ',' delimiter":
        return None
    if char == "，" and text[pos+1:].lstrip().startswith(('"', '{', '[')):
        return text[:pos] + "," + text[pos+1:]
    if (prev == "}" and char == "{") or (
        prev in ('"', ']', '}') and re.match(r'"[a-zA-Z_][a-zA-Z0-9_]*"\s*[:：]', text[pos:])
    ):
        return before + "," + text[len(before):]
    # A quote in prose such as 写出"导语"的作用 was read as the end of the string.
    # Don't swallow a following field, container boundary, or a second JSON object.
    closing_quote = char == '"' and (
        text[pos+1:].lstrip().startswith((',', '}', ']')) or
        re.match(r'\s*"[a-zA-Z_][a-zA-Z0-9_]*"\s*[:：]', text[pos+1:])
    )
    if prev == '"' and (closing_quote or (char not in '"{}[]:' and '"' in text[pos:])):
        return before[:-1] + '\\"' + text[len(before):]
    return None


def decode(raw):
    """Try strict JSON first. Bound work even for a long, repeatedly malformed response."""
    for attempt in range(65):
        try:
            return json.loads(raw, object_pairs_hook=_unique)
        except json.JSONDecodeError as error:
            if attempt == 64 or len(raw) > 64_000:
                raise
            fixed = _fix_at_error(raw, error)
            if fixed is None:
                raise
            raw = fixed
