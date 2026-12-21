"""Shared student-facing copy rules. Subject-specific layout lives separately."""
import re

COMMON = """
成品只写给使用者看的内容。不输出留几行、插入横线、分页等制作指令。保留限字、分值等真正的作答要求。
材料、条件和选项须齐全，不引用看不到的标记或图片。核对题号、答案、分值和解析，避免重复和相互泄题。讲义与练习按用途区分。
"""

# Only remove explicit production notes. In particular, preserve “用两行诗回答”.
_COUNT = r'[一二两三四五六七八九十0-9]+(?:\s*[-—–~～至到]\s*[一二两三四五六七八九十0-9]+)?'
_NOTE = re.compile(
    rf'(?:[（(【]\s*)?(?:请|建议)?(?:第{_COUNT}题|每(?:小)?题|各题)?'
    rf'(?:后|下方)?(?:各|均)?(?:请)?(?<!保)(?:预留|留出|留)\s*{_COUNT}\s*行\s*(?:供学生|用于|供)?'
    r'(?:书写|作答|答题|填写答案|横线)?(?:空间|区域|区)?(?=[）)】。；;，,！!\s]|$)(?:[）)】])?'
    r'|(?:[（(【])?(?:此处|请)(?:插入答题横线|预留答题区域)(?=[）)】。；;，,！!\s]|$)(?:[）)】])?')


def clean(text):
    if not _NOTE.search(text):
        return text
    result = []
    for line in text.splitlines():
        if _NOTE.search(line):
            line = _NOTE.sub('', line).strip()
            line = re.sub(r'[；;，,]\s*([。；;]|$)', r'\1', line)
            if not line.strip('。；;，, ') or line.rstrip('：:。 ') in ('作答指令', '【作答指令】'):
                continue
        result.append(line)
    return '\n'.join(result).strip()


def clean_section(section):
    section.heading = clean(section.heading)
    section.passage = clean(section.passage)
    for item in section.items:
        item.text = clean(item.text)
