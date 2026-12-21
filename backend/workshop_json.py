"""Conservative JSON decoding for generated manuscripts. Only recover fully parsed values in known daily envelopes."""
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


def daily_prefix(raw, expected):
    """Read a strict single-section prefix. Never synthesize a string or item field."""
    if len(raw) > 64000:
        return None
    # Only accept this known envelope, with metadata before items.
    head = re.match(r'\{\s*(?:"title"\s*:\s*"[^"\\\x00-\x1f]*"\s*,\s*)?"sections"\s*:\s*\[\s*\{', raw)
    if not head:
        return None
    decoder = json.JSONDecoder(object_pairs_hook=_unique)
    pos = head.end()
    section = {}
    try:
        while True:
            field = re.compile(r'\s*"(heading|passage|reading|items)"\s*:\s*').match(raw, pos)
            if not field or field[1] in section:
                return None
            pos = field.end()
            if field[1] == 'items':
                break
            value, pos = decoder.raw_decode(raw, pos)
            if not isinstance(value, str):
                return None
            section[field[1]] = value
            comma = re.compile(r'\s*,').match(raw, pos)
            if not comma:
                return None
            pos = comma.end()
        if not section.get('heading') or raw[pos:pos+1] != '[':
            return None
        pos += 1
        items = section['items'] = []
        while True:
            pos = re.compile(r'\s*').match(raw, pos).end()
            try:
                item, pos = decoder.raw_decode(raw, pos)
            except json.JSONDecodeError as exc:
                if (items and expected and len(items) < expected and raw[pos:pos+1] in ('', '{')
                        and (exc.pos == len(raw) or exc.msg.startswith('Unterminated string'))):
                    return section, False
                return None
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                     for k in ('text','answer','explanation')):
                return None
            items.append(item)
            pos = re.compile(r'\s*').match(raw, pos).end()
            if raw[pos:pos+1] == ',':
                pos += 1
                continue
            tail = ''.join(raw[pos:].split())
            if tail not in ('', ']', ']}', ']}]'):
                return None
            if expected and len(items) < expected and not tail:
                return section, False
            if (expected and len(items) == expected) or (not expected and tail):
                return section, True
            return None
    except ValueError:
        return None
