"""Subject guidance for Chinese-language teaching products in the workshop."""
import re


_SUBJECT = re.compile(r"语文|汉语|汉字|拼音|字词|识字|看图写话|习作|作文|现代文|文言文|古诗|古文|诗词|名著|病句|记叙文|议论文|说明文|散文|整本书阅读|阅读理解|阅读精练|阅读鉴赏")
_OTHER = re.compile(r"英语|英文|数学|物理|化学|生物|地理|历史|道德与法治|日语|法语")


def is_chinese(context, file_name="", instruction=""):
    brief = context.get("策划要求", {})
    title = context["商品"]
    if _OTHER.search(title) and "语文" not in title and "语文" not in file_name:
        return False
    for text in (file_name, title, instruction, brief.get("goal", ""),
                 brief.get("extra", ""), brief.get("audience", "")):
        if "语文" in text:
            return True
        if _OTHER.search(text):
            return False
        if _SUBJECT.search(text):
            return True
    return False


PLAN = """
语文商品策划：先确定学段、使用场景和学生具体卡在哪里，再选能检验进步的任务。低年级重识读与表达，高年级重概括与段落，初高中逐步增加证据分析、比较与论证。以用户实际要求为准。
每份 instruction 写清训练点、材料类型与适龄篇幅、任务量、学生要完成的动作和评价依据。不同文件分工明确，按需组合，不固定配齐讲义、练习、答案、范文。仅选相关方向：
· 阅读按文体选能力点，如记叙文用细节推断人物，说明文辨析限定词，议论文梳理论点与证据。题量服从材料，不让每篇机械覆盖所有考点。
· 写作按需求选择审题、选材、构思、片段修改或整篇评价。讲评要有具体修改对照，不靠堆范文和万能开头。
· 古诗文区分诵读、词句理解与鉴赏；字词病句放入语境；整本书阅读围绕具体情节和证据组织。未指定教材时不声称同步某册某课。
· 需要独立参考答案时关联 exercise 原稿，评分点与解析写进原稿要求，不能指望答案册另行创作。避免承诺自动批改、特殊格纸或未提供的插图。
"""

WRITE = """
语文原稿：按指定学段、文体和本文件目标选择下列适用规则，不添加无关板块。讲义和范例用 items 的 text 展示方法、具体示例和易错辨析，答案字段不放必读正文。
阅读题组：每组一个 section，heading 含篇名，完整原创选文放在同级 passage 字符串，分段换行并标段序，items 只放各题。多则材料分别标号。按天制作时同一天材料共用该天的 passage。不得只给梗概、写“原文略”或引用不存在的段落、图表。依据文本设问，核对题干引用与原文逐字一致。
写作：给具体情境、对象和任务。讲评展示原句、修改句及表达效果；练习提供可行构思和分档评价依据，允许不同立意，不把示例当唯一答案。原创示例不冒称考场真文。
古诗文核对篇名、作者、原句、释义，区分原文与改写，不编造名句、出处或真题。字音字形、成语和病句用完整语境，核对多音字与可接受的多种改法。
"""

EXERCISE = """
每题 answer 给出可直接核对的参考答案，explanation 写明依据和推理。阅读主观题指出段落、关键词句及其与结论的关系；开放题给示例、可接受的替代表述和判分边界。要求计分时在题干标分，解析逐点赋分并核对总分。选择题的选项直接写进 text，解析说明干扰项错因。题干、篇名和小节标题不得提前给出答案。
"""
