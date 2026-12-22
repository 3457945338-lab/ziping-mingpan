"""Chinese editorial layer for the 13-dimension single-chart report."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import chart_method
from report13 import clean_markdown
from report13_zh_applied import APPLIED_COPY
from report13_zh_checks import REALITY_CHECK_COPY
from report13_zh_closing import CLOSING_COPY
from report13_zh_depth import CASE_COPY, DEEP_COPY
from report13_zh_final_checks import FINAL_CHECK_COPY
from report13_zh_more import EXTRA_COPY
from report13_zh_phases import PHASE_COPY
from report13_zh_scenarios import SCENARIO_COPY
from report13_zh_surpass import SURPASS_COPY
from report_evidence import SOURCE_DIMENSIONS, evidence_count, select_evidence


NARRATIVE_PATH = (
    Path(__file__).resolve().parent.parent
    / "rules"
    / "T1019-单人六维解说"
    / "_产出"
    / "单人六维解说-六段-20261016.json"
)


DIMENSIONS_ZH: tuple[dict[str, str], ...] = (
    {"key": "overview", "code": "D01", "label": "命格总览"},
    {"key": "personality", "code": "D02", "label": "性格与行为"},
    {"key": "love", "code": "D03", "label": "感情与亲密"},
    {"key": "career", "code": "D04", "label": "事业与职业"},
    {"key": "wealth", "code": "D05", "label": "财富与资源"},
    {"key": "health", "code": "D06", "label": "健康与节律"},
    {"key": "family", "code": "D07", "label": "家庭与手足"},
    {"key": "children", "code": "D08", "label": "子女与照护"},
    {"key": "relocation", "code": "D09", "label": "迁移与变化"},
    {"key": "friends", "code": "D10", "label": "人际与网络"},
    {"key": "home", "code": "D11", "label": "居家与环境"},
    {"key": "inner_life", "code": "D12", "label": "内在与意义"},
    {"key": "parents", "code": "D13", "label": "父母与权威"},
)

CLAIM_BASIS_LABELS = {
    "fact": "命盘事实",
    "rule": "规则证据",
    "editorial": "编辑建议或边界",
}

CLAIM_FACT_REFS = {
    "overview": (
        "bazi.pillars",
        "bazi.shishen",
        "bazi.yongshen",
        "bazi.jishen",
        "bazi.dayun",
        "astrology.sun",
        "astrology.moon",
        "astrology.venus",
        "astrology.mars",
        "timeline.future",
    ),
    "personality": ("bazi.pillars.日", "bazi.shishen"),
    "love": (
        "bazi.pillars.日",
        "astrology.moon",
        "astrology.venus",
    ),
    "career": ("bazi.pillars.月", "bazi.shishen"),
    "wealth": ("bazi.yongshen", "bazi.jishen"),
    "health": ("bazi.pillars.月", "bazi.dayun"),
    "family": ("bazi.pillars.年", "bazi.pillars.月"),
    "children": ("bazi.shishen",),
    "relocation": ("bazi.dayun",),
    "friends": ("bazi.shishen",),
    "home": ("bazi.pillars.日", "bazi.pillars.月"),
    "inner_life": ("astrology.moon", "astrology.sun", "bazi.yongshen"),
    "parents": (
        "bazi.pillars.年",
        "bazi.pillars.月",
        "bazi.dayun",
    ),
}

DAY_MASTER_ZH: dict[str, dict[str, str]] = {
    "甲": {
        "image": "甲木像向上生长的树，重方向、原则和长期成长",
        "need": "需要有空间扎根，也需要一条值得坚持的路",
        "shadow": "压力大时容易把坚持变成不肯转弯",
    },
    "乙": {
        "image": "乙木像沿墙攀爬的藤，擅长找路径、借环境和连接资源",
        "need": "需要可通行的关系、及时反馈和能调整的空间",
        "shadow": "压力大时容易为了维持连接而不断让出边界",
    },
    "丙": {
        "image": "丙火像太阳，表达直接，重视热度、可见度和带动气氛",
        "need": "需要被看见，也需要可持续的支持，不能只靠自己燃烧",
        "shadow": "压力大时容易过度表现，随后迅速耗空",
    },
    "丁": {
        "image": "丁火像灯，注意力集中，能照亮细小但关键的地方",
        "need": "需要稳定的燃料、安静的空间和可信的回应",
        "shadow": "压力大时容易反复检查、担心，把细节变成内耗",
    },
    "戊": {
        "image": "戊土像山，重稳定、承诺和承担，习惯先把局面撑住",
        "need": "需要明确责任和可依靠的结构",
        "shadow": "压力大时容易把所有人的重量都接到自己身上",
    },
    "己": {
        "image": "己土像田，重培育、细节和日常照料，擅长让事情真正落地",
        "need": "需要清楚的范围，也需要劳动被看见",
        "shadow": "压力大时容易默默吸收别人的问题，最后分不清哪些是自己的责任",
    },
    "庚": {
        "image": "庚金像斧，重判断、速度和把问题切开",
        "need": "需要清楚规则、真实权限和可以执行的边界",
        "shadow": "压力大时容易把不同意见当成障碍，出手过硬",
    },
    "辛": {
        "image": "辛金像精工后的金属，重质感、分寸和细节是否诚实",
        "need": "需要体面、清楚的标准和被认真对待",
        "shadow": "压力大时容易把标准变成谁都无法通过的考试",
    },
    "壬": {
        "image": "壬水像江河，视野宽、流动快，擅长在变化中寻找通路",
        "need": "需要方向、边界和一个能让流动形成结果的结构",
        "shadow": "压力大时容易同时打开太多方向，迟迟不落点",
    },
    "癸": {
        "image": "癸水像雨露，感受细、观察深，对气氛和微小变化很敏感",
        "need": "需要安全感、安静消化时间和不被催促的表达空间",
        "shadow": "压力大时容易反复推演，把没有说出口的话想成结论",
    },
}

SIGN_ZH = {
    "白羊": "白羊座",
    "金牛": "金牛座",
    "双子": "双子座",
    "巨蟹": "巨蟹座",
    "狮子": "狮子座",
    "处女": "处女座",
    "天秤": "天秤座",
    "天蝎": "天蝎座",
    "射手": "射手座",
    "摩羯": "摩羯座",
    "水瓶": "水瓶座",
    "双鱼": "双鱼座",
}

REPORT_METHOD_ZH = (
    "阅读这份报告时，建议把信息分成四层。第一层是命盘事实：四柱、十神、五行轻重、喜用与忌神、"
    "大运和流年，这些由排盘引擎计算，不由正文临时改动。第二层是规则证据：每一条判断都应能对应命中的条件、"
    "古籍出处、原文片段和版本；没有命中条件的古文，只能作为背景知识，不能直接变成个人结论。"
    "第三层是现实翻译：把命理语言转换成可观察的行为、关系和生活条件，例如睡眠是否稳定、角色权限是否清楚、"
    "家庭责任是否集中、关系中是否允许拒绝。第四层才是行动与边界：动作要小到可以执行，也要有复盘日期，"
    "一旦涉及医疗、投资、法律或人身安全，必须交给现实中的专业判断。"
    "这四层如果顺序颠倒，就会出现两种错误：先有结论再找证据，或者只看一个相似词就给人定性。"
    "本报告尽量把每一步拆开，让你能够知道某个说法来自哪里、在什么条件下成立、又应在什么情况下停止使用。"
    "阅读时不需要一次记住全部内容，可以先挑最贴近当前处境的一维，核对事实、证据和现实表现，"
    "再用一个小行动验证。若某一维的正文与你长期经历明显不符，应优先检查输入信息、规则条件和阶段变化，"
    "而不是为了维持命盘权威强行解释。报告的目标是帮助你形成更清楚的判断，不是要求你服从一段文字。"
    "如果读完后只想立刻做一件事，先把最困扰你的现实问题写成一句可核对的话，再回到对应维度和证据，"
    "看它是否真的提供了新的条件、动作或边界。没有带来新判断的内容可以放下，能够帮助你行动的部分才值得保留。"
    "如果仍然拿不准，先不做不可逆决定，把问题带到下一次现实反馈中继续验证；事实改变后，结论也允许跟着改变，不必为了前后一致而坚持旧答案。请保留复查空间。"
)

DIMENSION_BRIDGE_ZH = {
    "personality": "日常行为要放回具体压力里看：触发是什么、第一反应保护了什么、事后是否愿意修复。",
    "love": "亲密关系先检查回应是否稳定：需要能否说清、拒绝是否被尊重、冲突后能否重新联系。",
    "career": "职业判断要把任务、权限、资源和成果放在一起看，不能只凭忙碌程度推断成长。",
    "wealth": "资源判断先守住现金流、最坏损失和退出条件，再讨论机会大小与合作关系。",
    "health": "健康观察只记录负荷、睡眠、恢复和症状变化；持续、严重或紧急情况交给医疗流程。",
    "family": "家庭责任要写清任务、费用、期限和替补，避免一次帮忙悄悄变成永久身份。",
    "children": "照护先确认安全与同意，再逐步交还选择；投入多少不能代替对方是否真正需要。",
    "relocation": "迁移判断要落到住所、收入、医疗、支持网络和回程条件，不能只看城市机会。",
    "friends": "人际交换先保护时间、隐私、信用和拒绝权，再判断关系是否值得长期投入。",
    "home": "共同生活要把噪音、空间、家务和例外写成可协商规则，安全始终高于整洁。",
    "inner_life": "内在观察先区分恢复与反刍，再用睡眠、联系和可行动步骤检验当前状态。",
    "parents": "权威互动先分清建议、命令、权限和后果；尊重角色不等于放弃决定权。",
}

DIMENSION_COPY: dict[str, dict[str, str]] = {
    "overview": {
        "mechanism": (
            "命格总览看的不是一句性格标签，而是你遇到选择时，习惯先守住什么、又愿意为什么改变。"
            "这种底色会让你在熟悉的环境里显得有主见，也会在某些阶段反复遇到同一类取舍。"
        ),
        "scene": (
            "比如换工作、搬城市或结束一段长期安排时，你最先考虑的不一定是眼前得失，"
            "而是这件事会不会破坏你赖以站稳的秩序。真正需要检查的是：这个秩序还在服务你，"
            "还是已经只是因为你害怕失去它才被保留。"
        ),
        "action": "遇到一次重要选择时，写下“我还想守住什么”和“我已经可以放下什么”，只各写一条。",
        "boundary": "命格不能决定职业、婚恋或人生成败，它只提供理解取舍方式的线索。",
    },
    "personality": {
        "mechanism": (
            "性格与行为要看压力出现后的第一反应，而不是轻松时的自我描述。"
            "你通常会用自己熟悉的方式恢复控制，这种方式在短期有效，长期却可能让别人只看见你的外壳。"
        ),
        "scene": (
            "例如收到一条含糊的批评，你可能立刻解释、反击，或者先沉默再反复推演。"
            "表面上是在处理那句话，实际在处理的是“我是否仍然可靠、是否仍然被接纳”。"
            "把触发点和真正担心的事分开，才有机会换一种回应。"
        ),
        "action": "下一次情绪上来时，先说“我现在担心的是……”，暂时不要评价对方是什么样的人。",
        "boundary": "这是行为倾向，不是固定人格，也不能用来给自己或别人贴标签。",
    },
    "love": {
        "mechanism": (
            "亲密关系里，你表达在意的方式不一定等于你希望被爱的方式。"
            "你可能通过做事、陪伴、讲清楚规则或留出空间来表达感情，但对方未必能自动读懂。"
        ),
        "scene": (
            "一次小争执后，一方想把话立刻说清，另一方却需要先安静。"
            "如果没有提前约定，沉默会被理解成冷淡，追问会被理解成逼迫。"
            "问题不一定是爱得不够，而是两个人修复关系的节奏不同。"
        ),
        "action": "和重要的人约定一个冲突后的暂停时长，并说明暂停结束后由谁先发出重新联系的信号。",
        "boundary": "命盘不能保证吸引力、忠诚或关系结果，真实行为和双方同意比象征匹配更重要。",
    },
    "career": {
        "mechanism": (
            "事业不是只看“适合什么行业”，更要看你在什么权限、节奏和反馈下能持续输出。"
            "你可能在有明确标准时很稳，在角色模糊时承担过多，然后才意识到自己一直在替系统补洞。"
        ),
        "scene": (
            "一个人长期做得很好，却始终没有正式权限，所有临时问题都会落到他这里。"
            "这不是能力不足，而是角色设计失败。需要看的不是再多努力多少，"
            "而是哪些责任应该被写进职位、预算或决策流程。"
        ),
        "action": "把当前最耗人的三项工作写出来，分别标记为“我的职责”“需要授权”“应该退出”。",
        "boundary": "事业维度不能预测升职、收入或创业结果，它只帮助识别工作方式和角色条件。",
    },
    "wealth": {
        "mechanism": (
            "财富与资源不仅指赚钱能力，也包括你如何判断价值、承担风险以及和别人分配利益。"
            "有的人擅长创造，有的人擅长守住，有的人在压力下会用消费换短暂安全感。"
        ),
        "scene": (
            "两个人都觉得自己很理性：一个把储蓄看成安全，一个把投入看成机会。"
            "如果不谈金额、时间和最坏结果，争论就会从数字问题变成“你不重视我”。"
            "先把可承受损失写出来，钱才不会被拿来替情绪说话。"
        ),
        "action": "为接下来一个月设三条线：固定支出、可自由支配金额、绝不触碰的共同储备。",
        "boundary": "这不是投资、税务或财务建议，命盘不能预测收益、债务或财富规模。",
    },
    "health": {
        "mechanism": (
            "健康与节律这一维只观察负荷、睡眠、恢复和压力信号，不把五行直接对应成脏腑。"
            "你有时会在还能撑住的时候忽略消耗，等到身体或情绪明显掉下来，才发现恢复空间早已不够。"
        ),
        "scene": (
            "一个常见循环是：任务变多，你先压缩睡眠；睡眠变少，判断变差；"
            "判断变差后，又需要更长时间补救。此时再加一个养生方法，未必比减少一个持续负荷更有效。"
            "先记录，再调整，比凭感觉硬扛可靠。"
        ),
        "action": "连续七天只记录睡眠、负荷和最先出现的疲劳信号，不急着给自己下诊断。",
        "boundary": (
            "健康边界：这是传统文化视角下的自我观察，不是诊断、治疗或脏腑预测。"
            "持续、严重或紧急症状请及时寻求合格医疗人员。"
        ),
    },
    "family": {
        "mechanism": (
            "家庭与手足这一维看的是忠诚、照顾和默认责任如何形成。"
            "很多家庭不会公开分配角色，却会在某个人最能撑事时，把越来越多任务自然推给他。"
        ),
        "scene": (
            "父母生病、手足遇到困难或家里需要有人协调时，最先站出来的人往往也会成为永久负责人。"
            "如果没有期限和替补，最初的善意会慢慢变成无法退出的身份。"
            "把“这次我帮”与“以后都归我”分开，是必要的边界。"
        ),
        "action": "对一项家庭请求同时说清楚：能帮什么、帮到什么时候、谁是替补。",
        "boundary": "命盘不能判断家人好坏，也不能替代真实沟通；控制、暴力或经济剥削需要现实保护。",
    },
    "children": {
        "mechanism": (
            "子女与照护不只指亲生子女，也包括照护晚辈、学生或依赖你的人。"
            "这一维看你如何理解责任、保护和允许对方独立。"
        ),
        "scene": (
            "照护者常把投入很多理解成负责，却忘了问对方是否需要、是否同意、是否还有选择。"
            "课程、安排和期待如果不断增加，最后可能只剩执行，没有真正的陪伴。"
        ),
        "action": "在下一次照护安排前问一句：“你现在需要陪伴、帮助，还是自己做决定？”",
        "boundary": "不能预测生育、孩子性格或照护结果，儿童安全和真实同意永远优先于命理解释。",
    },
    "relocation": {
        "mechanism": (
            "迁移与变化看的不是“适不适合出国”，而是你面对陌生环境时需要哪些支撑，"
            "以及什么条件会让你从适应变成硬撑。"
        ),
        "scene": (
            "两个人讨论搬家时，常常只比较城市机会，却忽略其中一方会失去熟悉的工作节奏、朋友和支持网络。"
            "搬家是共同事件，但成本不一定平均分配。可逆的试住、明确的预算和退出条件，比一句“去了再说”可靠。"
        ),
        "action": "在正式搬迁前设一次有期限的试行，并写下什么条件出现就暂停计划。",
        "boundary": "命盘不能保证某座城市更安全、更赚钱或更幸福，现实条件和亲身体验决定结果。",
    },
    "friends": {
        "mechanism": (
            "人际与网络这一维看交换、信任和边界。你可能很愿意帮人，也未必总能分清支持、"
            "被依赖和过度介入之间的差别。"
        ),
        "scene": (
            "朋友来求助时，你可能立刻给方案、联系人脉，甚至替对方承担后果。"
            "短期看是仗义，长期却会让对方失去自主，也让你在得不到回应时积累怨气。"
        ),
        "action": "下一次帮忙前先问：“你要我听、一起想办法，还是需要我实际出手？”",
        "boundary": "命盘不能判断朋友是否忠诚或可信，持续行为和现实安全才是依据。",
        "deepening": (
            "人际网络真正难处理的，往往不是要不要交朋友，而是帮助、信息和机会混在一起以后，双方是否还说得清边界。"
            "偶尔介绍一次资源，可以出于善意；长期把某个人当作免费渠道，却会让私人关系变成没有约定的合作。"
            "更稳妥的做法，是提前说明这次介绍的范围、能联系谁、不能承诺什么，以及后续由谁跟进。"
            "如果对方要求你替他说服别人、隐瞒真实用途或承担信用风险，就要把它从顺手帮忙改成正式判断。"
            "还要区分同圈层里的热闹与真正的支持：有人在你顺利时频繁出现，却在你拒绝、出错或失去资源后立刻消失，"
            "这段关系就需要重新估价。反过来，一个平时联系不多的人，若能在关键事实、时间和保密上守住承诺，"
            "他的可靠性反而更有证据。每季度可以挑三段重要关系，检查最近一次请求是否具体、拒绝后是否仍被尊重、"
            "信息有没有被转给未经同意的人、合作成果和风险是否分配清楚。不要靠一次饭局判断长期信任，"
            "也不必因为一次拒绝就否定整段关系。边界的目的不是把人分成好坏，而是让每个人知道什么可以期待、"
            "什么需要重新协商。当网络变成持续索取，先把时间、金钱、隐私和名誉四条线写清；"
            "涉及借贷、担保、共同经营或公开背书时，保留书面记录并咨询相应专业人士。"
            "命盘只能提示你在关系中的惯性，真实网络能否长久，仍由双方持续行为决定。"
            "当一次帮助开始影响你的休息、现金流或家庭责任时，也要让对方看见成本，"
            "而不是用沉默证明自己可靠；能被讨论的限制，才可能变成长期合作的条件。"
            "具体复盘时可以把每次请求记成四栏：对方真正需要什么、我愿意提供什么、哪些信息不能转交、"
            "这次帮助到何时结束。四栏能说清，善意就不容易变成默认义务；说不清时先补充事实，不要用更大承诺换取暂时和气。"
            "若合作涉及共同客户、分成或作品归属，应另立清楚记录，并把退出方法放在开始之前，"
            "这样关系即使结束，也不必靠猜测和指责处理利益。"
        ),
    },
    "home": {
        "mechanism": (
            "家既是私人的恢复场所，也是多人协商资源的现场。"
            "任务分配、空间权限和作息冲突如果不写明，最容易让同一个人长期承担隐形劳动。"
        ),
        "scene": (
            "一件没洗的碗，对一个人只是小事，对另一个人却可能意味着“我又要独自维持这个家”。"
            "争议表面上关于家务，背后常常是关于公平、被看见和是否有退路。"
        ),
        "action": "选一项最常引发怨气的家务，写清负责人、完成标准和临时替补。",
        "boundary": "命盘不能决定谁该做家务，也不能判断共同居住是否安全；现实分工和同意更重要。",
        "deepening": (
            "家的状态不能只看面积和装修，还要看人的身体能否在里面恢复。光线是否刺眼、噪音何时出现、床和桌椅是否合适、"
            "做饭与洗漱会不会互相堵住，这些细节每天都在消耗或补充精力。一个空间若让某个人长期没有固定位置，"
            "他即使拥有钥匙，也可能像临时借住。居家安排因此要同时谈三件事：物品放在哪里、任务由谁完成、"
            "每个人在什么时段可以不被干扰。共同生活里最容易遗漏的是例外情况，例如有人加班、生病、在家办公或有客人来访，"
            "原来的规则是否还有替补。把例外写出来，比要求所有人永远保持一致更现实。"
            "还可以观察家的使用顺序：回家后先做什么、谁最后收拾公共区域、卫生间在早晨是否排队、"
            "安静时间是否被手机和访客打断。顺序长期固定，往往说明真正的权力和负担也固定。若其中一方只会提出标准，"
            "另一方只能执行，家务就不是共同维护，而是单向管理。调整时先从最容易出问题的一处开始，"
            "约定完成标准、最晚时间、失败后的处理和不做时的替补，连续两周再看冲突是否下降。"
            "安全永远排在整洁之前：门锁、燃气、用电、消防通道、监控和私人空间若让人感到受控或无法求助，"
            "应优先寻求现实支持。命盘不能判断谁对谁错，也不能替代共同居住者的同意和可退出条件。"
            "如果房租、产权或收入差距让某一方不敢提出需求，家务争吵背后还叠加了退出能力；"
            "此时应把费用、居住期限和发生冲突时的临时去处一起谈清，而不是只要求多沟通。"
        ),
    },
    "inner_life": {
        "mechanism": (
            "内在与意义这一维看什么能让你恢复注意力，以及你何时需要独处、表达或安静消化。"
            "意义不一定来自宏大目标，也可能来自一个不再被迫表演的时刻。"
        ),
        "scene": (
            "当你安静下来，身边人可能马上问“怎么了”，并给出解决办法。"
            "但有时你要的不是答案，而是先被允许把感受说完。"
            "把陪伴、建议和独处分清，能减少很多不必要的误解。"
        ),
        "action": "每天留二十分钟不解决问题，只写一句“今天真正占据我注意力的是什么”。",
        "boundary": "这不能诊断抑郁、焦虑或创伤；持续困扰需要合格的专业支持。",
    },
    "parents": {
        "mechanism": (
            "父母与权威这一维看一个人如何面对规则、评价和许可。"
            "早年被认可或否定的方式，可能变成成年后面对上司、机构和长辈时的默认反应。"
        ),
        "scene": (
            "有的人一听到权威质疑就立刻证明自己，有的人先沉默，事后才想到要设边界。"
            "真正需要区分的是：对方是在提出可讨论的要求，还是在用评价迫使我放弃自主。"
        ),
        "action": "面对一次权威压力，先写清楚“我需要回应什么”和“我不接受什么”，再决定怎么答复。",
        "boundary": "命盘不能判断权威是否值得信任，真实行为、权限和安全必须单独评估。",
        "deepening": (
            "面对父母或权威，最先要分开的是角色、权限和现实后果。尊重一个人的年龄、职位或经验，"
            "不等于承认他可以决定你的婚姻、职业、身体、财务和信息。一个要求是否合理，要看它是否有明确范围、"
            "是否允许解释和拒绝、拒绝后会不会遭到羞辱或报复。父母说“都是为你好”，上司说“年轻人要多承担”，"
            "听上去都像关心，仍要回到具体事项：谁出钱、谁承担风险、谁拥有最终决定权、谁可以在事后追责。"
            "如果这些答案始终模糊，压力就会被包装成感情或忠诚。成熟的回应不必一次说服对方，可以先复述他真正担心的事，"
            "再说明自己的决定、可协商部分和不能越过的边界；对方继续施压时，只重复边界，不把全部旧账重新辩论。"
            "同时要留意自己的惯性：有人一被否定就立刻证明能力，有人先答应再后悔，有人为了避免冲突长期隐瞒。"
            "这三种反应都会暂时减轻压力，却让决定权慢慢离开自己。可以用一个小场景练习，把“我必须让所有人满意”"
            "改成“我需要回应事实、承担自己选择的后果，并允许对方失望”。若权威关系伴随威胁、羞辱、暴力、"
            "经济控制、扣留证件或限制联系，沟通话术不是首要任务，应先保存证据、联系可信的人，并寻求法律、"
            "医疗或安全机构的帮助。命盘可以提示你面对评价时的反应，不能证明谁值得服从，也不能替代现实权限和权利判断。"
            "边界还需要落到可检查的动作：哪些信息可以分享，哪些金额需要自己确认，哪些决定只属于本人，"
            "以及对方越线后你准备暂停联系、申请复核还是寻求第三方协助。说清后果并真实执行，比反复解释更有约束力。"
            "复盘时分别记录对方的要求、自己的回应和实际结果，避免只记住最激烈的争执。"
            "当边界连续得到尊重，可以逐步增加协商；当越线反复出现，就减少单独接触并引入可信任的第三方，不用靠一次谈话证明关系已经改变。"
        ),
    },
}


@lru_cache(maxsize=1)
def _narratives() -> dict[str, dict[str, Any]]:
    items = json.loads(NARRATIVE_PATH.read_text(encoding="utf-8"))
    return {str(item.get("dim")): item for item in items}


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u3400-\u9fff]", text))


def _sign_zh(value: str) -> str:
    value = str(value or "").strip()
    return SIGN_ZH.get(value, value or "未返回")


def _narrative_excerpt(profile: dict[str, Any], dimension_key: str) -> str:
    source_dimension = SOURCE_DIMENSIONS[dimension_key][0]
    score = (profile.get("self_six_dims") or {}).get(source_dimension)
    if score is None:
        return ""
    tier = "1-2" if score <= 2 else ("4-5" if score >= 4 else "3")
    text = ((_narratives().get(source_dimension) or {}).get("tiers") or {}).get(tier, "")
    paragraphs = [part.strip() for part in str(text).splitlines() if part.strip()]
    if not paragraphs:
        return ""
    index = next(
        (i for i, item in enumerate(DIMENSIONS_ZH) if item["key"] == dimension_key),
        0,
    )
    return paragraphs[index % len(paragraphs)]


def _day_master_focus(
    day_stem: str,
    day_profile: dict[str, str],
    dimension_key: str,
) -> str:
    image = day_profile["image"]
    need = day_profile["need"]
    need_phrase = need.removeprefix("需要")
    shadow = day_profile["shadow"]
    copy = {
        "overview": f"命格底盘是{image}；你长期{need}，而{shadow}。",
        "personality": f"压力出现时，{day_stem}日主容易把“{shadow}”当成保护自己。",
        "love": f"进入亲密关系后，你最希望对方看见的现实条件，是{need}。",
        "career": f"工作里，{day_stem}日主会围绕“{need}”判断一个角色是否值得长期投入；角色不清时，最容易出现的反应是“{shadow}”。",
        "wealth": f"面对钱和资源，{day_stem}日主最容易出现的偏差是：{shadow}。",
        "health": f"负荷升高时，{day_stem}日主需要留意“{shadow}”是否正在变成持续消耗。",
        "family": f"家庭责任出现时，{day_stem}日主会先确认自己能否得到{need_phrase}，再决定承担多少。",
        "children": f"进入照护关系，{day_stem}日主需要分辨“{need_phrase}”是自己的需要，还是对方真正需要。",
        "relocation": f"环境改变时，{day_stem}日主会先寻找能满足这些条件的环境：{need_phrase}；条件不足时，最容易出现的是“{shadow}”。",
        "friends": f"在人际网络中，{day_stem}日主希望交换能满足这些条件：{need_phrase}，而不是只要求持续付出。",
        "home": f"日常同住时，{day_stem}日主需要把“{need_phrase}”翻译成具体的空间、时间和家务规则。",
        "inner_life": f"安静下来时，{day_stem}日主会发现自己既{need}，也需要避免“{shadow}”。",
        "parents": f"面对父母或权威，{day_stem}日主最容易被触发的是“{shadow}”，最难说清的是“{need_phrase}”。",
    }
    return copy[dimension_key]


def _plain_rule_value(value: Any) -> str:
    text = clean_markdown(str(value))
    return text.strip("“”\"'（）()【】[] ")


def _dimension_chart_facts(
    profile: dict[str, Any],
    dimension_key: str,
    birth: dict[str, Any],
) -> str:
    if dimension_key == "overview":
        return _chart_facts(profile, birth)
    bazi = profile.get("bazi_self") or {}
    pillars = bazi.get("pillars") or {}
    ten_gods = bazi.get("shishen") or {}
    dayun = bazi.get("dayun") or []
    astrology = profile.get("astrology") or {}
    useful = _plain_rule_value(bazi.get("yongshen") or "未能确认")
    avoid = _plain_rule_value(bazi.get("jishen") or "未能确认")
    visible = "、".join(f"{key}柱{value}" for key, value in ten_gods.items() if value) or "未返回"
    copy = {
        "personality": f"性格部分先看日柱{pillars.get('日', '未返回')}与可见十神：{visible}。",
        "love": f"亲密关系先看日支{(pillars.get('日') or '')[1:2] or '未返回'}，以及月亮{_sign_zh(astrology.get('moon'))}和金星{_sign_zh(astrology.get('venus'))}。",
        "career": f"事业首先看月柱{pillars.get('月', '未返回')}与十神功能：{visible}。",
        "wealth": f"资源部分先核对喜用方向“{useful}”和需要回避的条件“{avoid}”。",
        "health": f"健康节律先看月令{pillars.get('月', '未返回')}与第一步大运{dayun[0] if dayun else '未返回'}。",
        "family": f"家庭责任先看年柱{pillars.get('年', '未返回')}和月柱{pillars.get('月', '未返回')}。",
        "children": f"照护与输出先看可见十神：{visible}，再结合现实中的责任分工。",
        "relocation": f"迁移先看前三步大运：{'、'.join(dayun[:3]) if dayun else '未返回'}。",
        "friends": f"人际网络先看十神分布：{visible}，它只说明互动功能，不判断朋友好坏。",
        "home": f"居家先看日支{(pillars.get('日') or '')[1:2] or '未返回'}和月支{(pillars.get('月') or '')[1:2] or '未返回'}。",
        "inner_life": f"内在状态先看月亮{_sign_zh(astrology.get('moon'))}、太阳{_sign_zh(astrology.get('sun'))}与喜用方向“{useful}”。",
        "parents": f"权威关系先看年柱{pillars.get('年', '未返回')}、月柱{pillars.get('月', '未返回')}和前三步大运。",
    }
    return copy[dimension_key]


def _chart_facts(profile: dict[str, Any], birth: dict[str, Any]) -> str:
    bazi = profile.get("bazi_self") or {}
    pillars = bazi.get("pillars") or {}
    ten_gods = bazi.get("shishen") or {}
    visible = "、".join(f"{key}柱为{value}" for key, value in ten_gods.items() if value) or "未返回"
    dayun = bazi.get("dayun") or []
    astrology = profile.get("astrology") or {}
    future = (profile.get("timeline") or {}).get("future") or []
    year = str(future[0].get("year")) if future else "未返回"
    hour_text = chart_method.format_birth_time(birth)
    birth_text = (
        f"{birth.get('y', '未提供')}年{birth.get('m', '未提供')}月"
        f"{birth.get('d', '未提供')}日"
        f"{hour_text}"
        f"，{birth.get('地点') or '地点未提供'}"
    )
    return (
        f"本报告对应的出生信息是{birth_text}。"
        f"这张盘的日柱为{pillars.get('日', '未返回')}，月柱为{pillars.get('月', '未返回')}，"
        f"年柱为{pillars.get('年', '未返回')}，时柱为{pillars.get('时') or '未提供'}。"
        f"十神功能为{visible}。喜用方向为{clean_markdown(str(bazi.get('yongshen') or '未能确认'))}；"
        f"需要留意的条件为{clean_markdown(str(bazi.get('jishen') or '未能确认'))}。"
        f"前三步大运为{'、'.join(dayun[:3]) if dayun else '未返回'}。"
        f"西占落点为太阳{_sign_zh(astrology.get('sun'))}、月亮{_sign_zh(astrology.get('moon'))}、"
        f"金星{_sign_zh(astrology.get('venus'))}、火星{_sign_zh(astrology.get('mars'))}。"
        f"第一个年度触发点为{year}年。"
    )


def build_13dim_report_zh(
    self_report: dict[str, Any],
    birth: dict[str, Any],
) -> dict[str, Any]:
    day_pillar = ((self_report.get("bazi_self") or {}).get("pillars") or {}).get("日", "")
    day_stem = day_pillar[:1]
    day_profile = DAY_MASTER_ZH.get(day_stem)
    if not day_profile:
        raise ValueError(f"unknown day stem: {day_stem!r}")
    dimensions: dict[str, Any] = {}
    for dimension in DIMENSIONS_ZH:
        key = dimension["key"]
        copy = DIMENSION_COPY[key]
        deep = DEEP_COPY[key]
        extra = EXTRA_COPY[key]
        dimension_facts = _dimension_chart_facts(self_report, key, birth)
        evidence = select_evidence(self_report, key, limit=8)
        source_works: list[str] = []
        for item in evidence["items"]:
            match = re.search(r"《([^》]+)", item.get("source", ""))
            work = match.group(1) if match else item.get("source", "")
            work = str(work).split("·", 1)[0].strip()
            if work and work not in source_works:
                source_works.append(work)
        works_text = "、".join(f"《{work}》" for work in source_works[:3]) or "未返回"
        evidence_text = (
            f"{dimension['label']}这一维采用 {len(evidence['items'])} 条规则证据，"
            f"主要来自{works_text}；{evidence['mapping_basis']}"
            f"具体条件和原文列在{dimension['label']}证据区，"
            f"不能把单条古文直接当成{dimension['label']}的个人结论。"
            if evidence["items"]
            else "本维暂未找到足够明确且可回查的规则证据，因此只保留条件化观察，不补写确定性结论。"
        )
        if key == "overview":
            narrative = _narrative_excerpt(self_report, key)
            narrative_label = "上游六维提示"
        else:
            narrative = DIMENSION_BRIDGE_ZH[key]
            narrative_label = "维度承接"
        paragraph_specs = [
            ("chart_fact", dimension_facts, (), "fact"),
            (
                "day_master",
                f"{_day_master_focus(day_stem, day_profile, key)}{copy['mechanism']}",
                (0, 1),
                "rule",
            ),
            ("portrait", deep["portrait"], (0,), "rule"),
            ("edge", deep["edge"], (1,), "rule"),
            ("cost", deep["cost"], (2,), "rule"),
            ("case", CASE_COPY[key], (3,), "rule"),
            ("scenario", SCENARIO_COPY[key], (1, 2), "rule"),
            ("scene", copy["scene"], (0,), "rule"),
            (
                "narrative",
                f"{dimension['label']}的{narrative_label}：{narrative}",
                (1,),
                "rule",
            ),
            ("misread", extra["misread"], (2,), "rule"),
            ("decision", extra["decision"], (3,), "rule"),
            ("stage", extra["stage"], (0, 1), "rule"),
            ("applied", APPLIED_COPY[key], (0, 2), "rule"),
            ("reality_check", REALITY_CHECK_COPY[key], (1, 3), "rule"),
            ("ninety_day_plan", PHASE_COPY[key], (0, 3), "rule"),
            ("practice", deep["practice"], (2, 3), "rule"),
            ("measure", deep["measure"], (0, 2), "rule"),
            (
                "evidence_note",
                evidence_text,
                tuple(range(len(evidence["items"]))),
                "rule",
            ),
            (
                "integration",
                (
                    f"{dimension['label']}需要和{('、'.join(SOURCE_DIMENSIONS[key]))}一起看，"
                    "再用阶段变化、现实条件和长期反馈校正。"
                    f"这一段说中了多少并不重要，重要的是你能否从{dimension['label']}里找到一个可观察事实和一个可执行动作。"
                ),
                (),
                "editorial",
            ),
            ("closing", CLOSING_COPY[key], (0,), "rule"),
            ("final_check", FINAL_CHECK_COPY[key], (1,), "rule"),
            ("action", f"可以怎么做：{copy['action']}", (), "editorial"),
            ("boundary", f"边界：{copy['boundary']}", (), "editorial"),
        ]
        if key == "wealth":
            decision_index = next(
                index
                for index, spec in enumerate(paragraph_specs)
                if spec[0] == "decision"
            )
            kind, paragraph, _, basis = paragraph_specs[decision_index]
            paragraph_specs[decision_index] = (kind, paragraph, (0, 2), basis)
        if copy.get("deepening"):
            paragraph_specs.insert(
                next(
                    index
                    for index, spec in enumerate(paragraph_specs)
                    if spec[0] == "applied"
                ),
                ("deepening", copy["deepening"], (0, 1, 2, 3), "rule"),
            )
        if key == "overview":
            paragraph_specs.insert(
                -2,
                (
                    "reading_method",
                    REPORT_METHOD_ZH,
                    (),
                    "editorial",
                ),
            )
        action_index = next(
            index
            for index, spec in enumerate(paragraph_specs)
            if spec[0] == "action"
        )
        surpass_check, surpass_review = SURPASS_COPY[key]
        paragraph_specs[action_index:action_index] = [
            ("surpass_check", surpass_check, (), "editorial"),
            ("surpass_review", surpass_review, (), "editorial"),
        ]
        claims = []
        for claim_index, (kind, paragraph, evidence_indexes, basis) in enumerate(
            paragraph_specs, 1
        ):
            if not paragraph:
                continue
            evidence_refs = [
                evidence["items"][index]["evidence_id"]
                for index in evidence_indexes
                if index < len(evidence["items"])
            ]
            if basis == "editorial":
                evidence_refs = []
            if basis == "rule" and len(evidence_refs) < 2:
                evidence_refs.extend(
                    item["evidence_id"]
                    for item in evidence["items"]
                    if item["evidence_id"] not in evidence_refs
                )
                evidence_refs = evidence_refs[:2]
            claims.append(
                {
                    "claim_id": f"{dimension['code']}-C{claim_index:02d}",
                    "kind": kind,
                    "text": paragraph,
                    "basis": basis,
                    "basis_label": CLAIM_BASIS_LABELS[basis],
                    "evidence_refs": evidence_refs,
                    "fact_refs": list(CLAIM_FACT_REFS[key]) if basis == "fact" else [],
                }
            )
        text = "\n\n".join(claim["text"] for claim in claims)
        dimensions[key] = {
            "key": key,
            "code": dimension["code"],
            "label": dimension["label"],
            "text": text,
            "claims": claims,
            "claim_ids": [claim["claim_id"] for claim in claims],
            "evidence": evidence,
            "fact_refs": {
                "day_pillar": ((self_report.get("bazi_self") or {}).get("pillars") or {}).get("日"),
                "month_pillar": ((self_report.get("bazi_self") or {}).get("pillars") or {}).get("月"),
                "useful_direction": (self_report.get("bazi_self") or {}).get("yongshen"),
            },
            "character_count": _cjk_count(text),
            "word_count": _cjk_count(text),
        }
    report = {
        "version": "report13-zh-v0.5",
        "language": "zh-CN",
        "birth": birth,
        "day_master": day_stem,
        "bazi": self_report.get("bazi_self") or {},
        "astrology": self_report.get("astrology") or {},
        "self_six_dims": self_report.get("self_six_dims") or {},
        "timeline": self_report.get("timeline") or {},
        "dimensions": dimensions,
        "metadata": {
            "dimension_count": len(dimensions),
            "word_count": sum(item["character_count"] for item in dimensions.values()),
            "text_unit": "字",
            "language": "zh-CN",
            "evidence_items": evidence_count({"dimensions": dimensions}),
            "claim_items": sum(len(item["claims"]) for item in dimensions.values()),
            "evidence_version": "单人六维规则表-古籍侧-20261015",
            "content_version": "report13-zh-v0.4",
            "evidence_chain_version": "g3-v1",
            "surpass_version": "g2r-v1",
            "claim_basis_counts": {
                basis: sum(
                    claim["basis"] == basis
                    for item in dimensions.values()
                    for claim in item["claims"]
                )
                for basis in CLAIM_BASIS_LABELS
            },
        },
    }
    if self_report.get("method_used"):
        report["method_used"] = self_report["method_used"]
        report["method_changes"] = self_report.get("method_changes") or {}
    return report


def render_markdown_zh(report: dict[str, Any]) -> str:
    birth = report.get("birth") or {}
    hour_text = chart_method.format_birth_time(birth)
    born_at = (
        f"{birth.get('y', '未提供')}年{birth.get('m', '未提供')}月"
        f"{birth.get('d', '未提供')}日{hour_text}，"
        f"{birth.get('地点', '地点未提供')}"
    )
    lines = [
        "# 子平命盘十三维单盘报告",
        "",
        f"出生信息：{born_at}；性别：{birth.get('gender', '未提供')}。",
        f"正文规模：{report['metadata']['word_count']} 个纯中文字符。",
        "",
    ]
    for index, dimension in enumerate(DIMENSIONS_ZH, 1):
        item = report["dimensions"][dimension["key"]]
        lines.extend(
            [
                f"## {index:02d}. {item['label']}",
                "",
                f"本维纯中文字符：{item['character_count']}。",
                "",
                item["text"],
                "",
            ]
        )
    return "\n".join(lines)
