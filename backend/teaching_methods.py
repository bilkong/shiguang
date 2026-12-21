"""Local teaching methods. Only the short execution text enters model requests."""
import re

STAGES = ['商品策划', '原稿制作', '课程规划', '资料修改']
TRIGGERS = {
    '系列训练': r'系列|连续训练|分阶段|每日|每天|按天|[一二三四五六七八九十百两\d]+\s*(?:天|周|课时)',
    '整本书': r'名著|整本书|全书|昆虫记|西游记|红星照耀中国|朝花夕拾|骆驼祥子|水浒传|儒林外史',
    '选择题': r'选择题|单选|多选|四选一|选出正确|选出错误',
    '分层训练': r'分层|分级训练|基础.{0,6}(?:提升|进阶|拔高)|不同水平',
}
CONDITIONS = ['练习或试卷', *TRIGGERS]


def stage_for(scene):
    return scene if scene in ('商品策划', '课程规划') else '原稿制作'


def valid_stage(scene, stage):
    default = stage_for(scene)
    return stage == default or (default == '原稿制作' and stage == '资料修改')


def applies(condition, scene, hints):
    if condition in ('练习或试卷', '选择题') and scene not in ('专项练习', '智能出卷'):
        return False
    if condition not in TRIGGERS:
        return True
    # Inspect the last relevant clause so an explicit exclusion wins over an earlier mention.
    for clause in reversed(re.split(r'[，,。；;\n]', hints)):
        if re.search(TRIGGERS[condition], clause):
            return not re.search(r'(?:不要|不出|不含|不设|不做|取消|去掉|无需|禁止|排除|不安排|不需要|不使用|不加).{0,6}(?:' + TRIGGERS[condition] + ')', clause)
    return False


# key, name, scope, editor notes, execution text
METHODS = [
    ('backward', '逆向教学设计', dict(stage='商品策划'),
     '先确定学习结果，再选择能证明结果的学生作品或作答。比如训练概括能力，可要求用一句话交代人物、事件和结果，由此判断哪些材料值得保留。',
     '从学生最终能独立完成的任务倒推各文件的作用，明确用什么表现判断学会了。'),
    ('sequence', '教学递进设计', dict(stage='商品策划', condition='系列训练'),
     '在既定周期内逐步撤去提示。例如先提供人物关系图，再让学生补图，最后独立梳理陌生章节。单次练习无需扩展为打卡计划。',
     '在既定周期内从示范、提示练习过渡到独立迁移，后段换材料复现前段难点。'),
    ('bloom', '布鲁姆认知分层', dict(condition='练习或试卷'),
     '按目标选择认知活动。辨认概念与解释原因要求不同，迁移题可换一个情境让学生重新判断。单项训练无需凑齐六个层次。',
     '按目标选认知层次，用推理步数调难度。'),
    ('reading', '阅读理解命题', dict(subject='语文', topic='阅读理解', condition='练习或试卷'),
     '先圈定支持结论的语句，再设计问题。记叙文可比较人物前后两次动作，说明文可让学生判断删词后适用范围的变化。避免多道题都在问主旨。',
     '依证设问，考点互补，比较题明确维度，避免凭常识作答。'),
    ('writing', '作文教学设计', dict(subject='语文', topic='写作'),
     '围绕一个具体写作困难提供帮助。比如写人物时，让学生把“紧张”换成一个可观察的动作，再看读者能否读出情绪。考试题面不提供范文或构思答案。',
     '围绕读者与表达目的选择素材；讲评时聚焦一个可修改的细节，说明修改怎样改变读者感受。'),
    ('book', '名著整本书阅读', dict(subject='语文', condition='整本书'),
     '用一个人物、观察方法或主题串联不同章节。比如《昆虫记》可比较两次观察中作者如何区分现象与推测。版本未确定时不依赖特定页码。',
     '以问题串联原著细节，区分事实与推断，勿虚构引文、章节、页码。'),
    ('options', '干扰项设计', dict(condition='选择题'),
     '每个错误选项应反映可解释的误解，例如把先后关系当成因果。核对选项是否重叠，不能靠字数或语气猜出正确项。',
     '已有选择题的干扰项取自不同常见误解，选项句式和长度相近，核对正确项数量。'),
    ('explain', '答案解析设计', dict(condition='练习或试卷'),
     '解析要帮助学生复用解法。例如指出题干中的限制词，解释它怎样排除一个看似合理的答案。直接识记题可简答。',
     '推理题解析提炼同类题可复用的判断方法。'),
    ('mistakes', '易错点分析', dict(scene='专项练习'),
     '区分错误现象与原因。例如漏看“不正确”属于审题失误，可示范先圈限定词。优先处理有代表性的误区。',
     '易错题解析点明误判步骤及自查方法。'),
    ('tier', '分层训练设计', dict(condition='分层训练'),
     '不同层次围绕同一目标。基础层给线索，进阶层要求独立判断，挑战层换情境迁移。避免仅增加题量或超出学段。',
     '按要求分层时保持核心目标一致，通过减少提示、变换情境拉开难度，不靠堆题。'),
]
