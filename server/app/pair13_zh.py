"""Chinese editorial layer for the two-chart 13-dimension report."""

from __future__ import annotations

import copy
import re
from typing import Any

import chart_method
from report13 import clean_markdown
from report13_zh import DAY_MASTER_ZH, DIMENSIONS_ZH


PAIR_COPY_ZH: dict[str, dict[str, str]] = {
    "overview": {
        "interaction": (
            "你们的底层差异，不在谁更有主见，而在两个人如何判断“这一阶段该守住什么”。"
            "你的日主是{a_day}，对方是{b_day}，两套节奏会把同一件人生选择带到不同方向。"
            "关系真正要解决的，是安排冲突时先保护哪个共同优先项，而不是证明谁的方式更正确。"
        ),
        "friction": "风险在于：一方以为事情已经商量完，另一方其实还没弄明白它会改变什么。",
        "action": "为下个月只定一个共同优先项，双方各写一条愿意承担的代价，并约定固定复盘日。",
        "boundary": "命盘能描述两套取舍方式，但不能替你们决定要过怎样的共同生活。",
    },
    "personality": {
        "interaction": (
            "你遇到压力时带着{a_day}的习惯，对方带着{b_day}的习惯。"
            "平时看起来可以互补，真正的差异往往在迟到、纠错或突然加码之后才出现。"
            "一个人越想恢复控制，另一个人越可能用沉默保护自己。"
        ),
        "friction": "一方把追问当负责，另一方把沉默当止损；双方都在保护关系，却可能同时让对方更紧张。",
        "action": "下一次争执，先各说一句“我刚才心里发生了什么”，第一轮不许回击或解释对方。",
        "boundary": "这描述的是互动习惯，不是固定人格，也不是谁好谁坏的判定。",
    },
    "love": {
        "interaction": (
            "亲密不是两个人都说“我爱你”就会自动对上。你的{a_day}盘有一套表达在意的方式，"
            "对方的{b_day}盘有另一套。你们需要的不是猜，而是把“什么会让你感到被在乎”说成可执行的动作。"
        ),
        "friction": "最常见的误伤不是没有付出，而是一方认真给出了爱，另一方接收到的却是冷淡或控制。",
        "action": "各自说出一个最容易识别为关心的具体动作，下一周主动做一次，并明确说出这是在意。",
        "boundary": "报告不能保证吸引、忠诚或长久，真实行为与双方同意比象征匹配更重要。",
    },
    "career": {
        "interaction": (
            "工作会通过时间、精力和决策权进入关系。你带着{a_day}盘的工作方式，"
            "对方带着{b_day}盘的节奏。真正需要商量的是：哪一种工作打断可以接受，哪一些私人时间不能被默认牺牲。"
        ),
        "friction": "当一方的加班被当成客观现实，另一方的安排被当成可以随便调整，怨气就会开始累积。",
        "action": "约定每周两个不能被工作默认占用的时段；若必须改变，由工作变化的一方提出替代时间。",
        "boundary": "命盘不能预测升职、收入或谁更有事业心，它只帮助看清工作方式的差异。",
    },
    "wealth": {
        "interaction": (
            "钱的问题常常不是金额，而是两个人对时间的看法不同。你的{a_day}盘如何判断价值，"
            "对方又如何理解安全和机会，会决定你们是提前商量，还是事后才发现彼此假设不同。"
        ),
        "friction": "一笔大支出如果由一方单独决定，另一方晚些才知道，争论就会从钱变成信任。",
        "action": "每月做一次三行钱的复盘：固定支出、各自可支配金额、共同储备；超过约定额度先谈再花。",
        "boundary": "这不是投资或财务建议，命盘不能预测财富、债务和收益。",
    },
    "health": {
        "interaction": (
            "共同生活需要容纳两种恢复成本。{a_day}盘和{b_day}盘可能在不同时间出现消耗，"
            "所以不能拿一个人的作息当标准。先观察睡眠、负荷和恢复，再谈谁该多撑一点。"
        ),
        "friction": "一方把疲惫当成自己不够强，另一方把疲惫当成应该减少安排；关心很容易变成互相指责。",
        "action": "连续七天记录睡眠、负荷和最早出现的疲劳信号，各自保护一个恢复时段。",
        "boundary": (
            "合参中的健康内容只用于观察作息与压力，不构成诊断、治疗或脏腑判断；"
            "持续、严重或紧急症状应交给合格医疗人员。"
        ),
    },
    "family": {
        "interaction": (
            "两边家庭对忠诚、义务和“谁能开口求助”有不同默认。你们的{a_day}与{b_day}底色，"
            "会让这些默认看起来像常识。关系要分清：哪些家庭请求属于共同决定，哪些只能由本人承担。"
        ),
        "friction": "外面的一个请求，可能在你们还没谈好时间、钱和权限前，就变成了忠诚测试。",
        "action": "下一次家庭请求先私下回答三件事：能做到什么、代价是什么、谁有权决定，再对外承诺。",
        "boundary": "命盘不能把家人判成好人或坏人；控制、暴力或经济剥削需要现实边界和外部帮助。",
    },
    "children": {
        "interaction": (
            "子女、晚辈或需要照顾的人，会让两个人对责任、保护和独立的看法变得具体。"
            "{a_day}与{b_day}的差异，不应被理解成谁更负责，而应变成一次清楚的照护分工。"
        ),
        "friction": "一个人可能默默成为默认照护者，另一个人却以为分工是双方自愿的。",
        "action": "各写一段自己愿意承担的照护责任、限制和需要的支持，先交换文字，再作承诺。",
        "boundary": "不能预测生育、孩子性格或照护结果，儿童安全和真实同意永远优先。",
    },
    "relocation": {
        "interaction": (
            "搬家是两个人共同的事件，但成本不一定平均分配。你的{a_day}盘和对方的{b_day}盘，"
            "对陌生环境、支持网络和可逆性的需要可能不同。不能只看机会，也要看谁在失去什么。"
        ),
        "friction": "一方在换工作与住所，另一方可能同时失去熟悉的节奏、朋友和能力感。",
        "action": "永久搬迁前先做一次有期限、有预算、有退出条件的试行，双方都要能说出暂停条件。",
        "boundary": "命盘不能保证某座城市更安全、更赚钱或更幸福，现实条件决定结果。",
    },
    "friends": {
        "interaction": (
            "朋友和网络不断考验“我们”和“各自空间”的边界。{a_day}盘与{b_day}盘对社交、"
            "隐私和邀请的习惯可能不同，需要提前约定，而不是临场解释。"
        ),
        "friction": "一方觉得被控制，另一方觉得被排除；问题往往出在计划或私人信息没有提前说清。",
        "action": "约定一种可以带朋友的晚上和一种只属于两个人的晚上，改变安排要提前提出。",
        "boundary": "命盘不能判断朋友是否忠诚或危险，持续行为和现实安全才是依据。",
    },
    "home": {
        "interaction": (
            "家会把两套习惯变成每天都能碰到的现实。{a_day}盘重视的一种秩序，未必是{b_day}盘自然会的秩序。"
            "家务、噪音和空间不能靠猜，要变成可以协商的条件。"
        ),
        "friction": "同一件没完成的家务，对一个人只是杂乱，对另一个人却可能意味着“我又在独自生活”。",
        "action": "挑出最容易积怨的一项家务，写清负责人、完成标准和临时替补，两周后复盘。",
        "boundary": "命盘不能决定谁该做家务，也不能判断共同居住是否安全，现实分工与同意更重要。",
    },
    "inner_life": {
        "interaction": (
            "安静、意义和独处要能被共同生活容纳。{a_day}盘与{b_day}盘进入内心世界的方式不同，"
            "但都需要空间。关键不是每一次沉默都去解决，而是分清陪伴、建议和独处。"
        ),
        "friction": "一方急着给办法，另一方只想先被理解；关心来得太快，反而像没有听见。",
        "action": "留二十分钟，只问一句“你现在需要我听、一起想办法，还是先安静一下”。",
        "boundary": "不能诊断抑郁、焦虑或创伤；持续困扰需要合格的专业支持。",
    },
    "parents": {
        "interaction": (
            "父母、上司和机构会把早年的权威脚本带回来。{a_day}盘与{b_day}盘面对评价和许可时可能反应不同，"
            "尤其在一方想先征求同意、另一方想立刻设边界的时候。"
        ),
        "friction": "一方等待许可，另一方把这看成没有保护关系；双方可能都不是在反对对方。",
        "action": "面对权威前先在私下定好决定，由一个人对外表达；可以接受提问，但不在公开场合重新拆边界。",
        "boundary": "合参不能证明某位长辈或上级值得信任；权限、行为、安全与申诉路径必须按现实证据单独核对。",
    },
}

PAIR_REVIEW_COPY_ZH: dict[str, str] = {
    "overview": (
        "共同复盘时，只看一个共同优先项是否真的被保护：这周谁为它让出了时间，"
        "哪个临时机会没有把它挤掉，出现分歧时两个人是重新确认顺序，还是各自按理解行动。"
        "写下下一周可以撤销的一项安排，并约定什么证据出现时继续、什么情况出现时暂停。"
    ),
    "personality": (
        "冲突后不要只问谁对谁错，做一次三步复盘：当时最明显的触发动作是什么，"
        "双方各自用了什么保护方式，下一次最早可以在哪个节点停下来。"
        "两个人都要说出一条自己可以改的动作，再由对方补充希望被怎样回应。"
        "复盘的目标是减少下一轮反应时间，不是把旧账重新审一遍。"
    ),
    "love": (
        "每周留一次二十分钟的在意核对：这一周哪个具体动作让你感到被重视，"
        "哪个安排在当下像被忽略，下周希望对方提前知道什么。"
        "说感受时带上一件事实，提要求时给出可执行动作，不把一次失误扩大成对整段关系的判决。"
        "如果两个人都能复述对方的需要，才算完成沟通。"
    ),
    "career": (
        "把工作对关系的打断记成一张小表：临时加班发生在什么时候，谁调整了吃饭、休息或家庭任务，"
        "下一次能否提前通知，是否有人连续两次承担同一代价。"
        "复盘时不比较谁的工作更重要，而是看补偿是否真实发生。"
        "如果改变只靠一方持续让步，就重新谈时段、替代任务和不可占用的共同时间。"
    ),
    "wealth": (
        "每月把共同花钱分成三栏：固定支出、各自无需报备的金额、需要共同确认的金额。"
        "再记录一次没有按约定发生的大额支出，说明谁知道得最晚、当时缺了哪条信息、下一次如何提前确认。"
        "讨论重点是规则有没有被执行，不把一次分歧升级成人格评价。"
        "所有涉及借贷、投资或合伙的事项，仍要以书面条件和独立判断为准。"
    ),
    "health": (
        "每两周对照一次恢复容量：各自睡了多久，最累的时段在哪里，谁承担了更多夜间或照护任务，"
        "哪些安排让一方连续透支。只交换观察，不互相诊断。"
        "先调整一项最明确的负荷，再观察精力、睡眠和情绪是否变化。"
        "出现持续或紧急症状时，按现实医疗流程处理。"
    ),
    "family": (
        "两边家庭再有请求时，先用同一套顺序处理：先由血缘一方私下说明事实，"
        "两个人确认时间、金额、照护和退出条件，再由固定的人对外答复。"
        "复盘时检查是否有人被迫在公开场合临时站队。"
        "如果外部压力伴随威胁、羞辱、经济控制或暴力，停止讨论面子，先执行安全和外部支持方案。"
    ),
    "children": (
        "照护复盘记录四件事：谁在什么时间负责，谁获得休息，孩子或依赖者学会了哪一步，"
        "出现突发情况时谁接手。只增加责任而不增加支持，不能算改善。"
        "双方需要轮流说明自己的容量，也要尊重被照护者的年龄、意愿和安全。"
        "任何分工都以真实同意和儿童安全为前提。"
    ),
    "relocation": (
        "迁移试行结束前做一次四方复盘：机会是否兑现，生活成本是否可控，支持网络是否建立，"
        "谁承担了更多孤独和通勤。两个人分别写下继续、调整和撤回的条件。"
        "复盘不追问谁当初坚持，只看现在的事实是否支持下一阶段。"
        "触发暂停线时按约定撤回，而不是用沉没成本强迫继续。"
    ),
    "friends": (
        "社交安排每两周核对一次：哪些活动需要共同出席，哪些可以单独参加，"
        "哪些私人信息不能转述，临时带人是否需要提前征得同意。"
        "如果一方感到被排除，先说具体场景和希望怎样被告知，不把对方的朋友整体判成威胁。"
        "规则的效果要看下一次安排是否更清楚、拒绝是否仍被尊重。"
    ),
    "home": (
        "居家试行只设一个观察目标，例如厨房恢复整洁的时间、夜间安静或早晨卫生间是否排队。"
        "一周后双方分别说最有效的安排和最想调整的一处，再决定是否延长。"
        "规则要有负责人、完成标准和替补，不能只评价谁更勤快。"
        "出现控制出入、监控、破坏物品或威胁时，立即转向安全处理。"
    ),
    "inner_life": (
        "独处和陪伴做一次明确约定：什么信号表示只想安静，什么说法表示需要建议，"
        "多长时间后重新确认，临时取消如何补回。"
        "复盘时不把沉默解释成冷淡，也不把追问解释成控制，只核对双方当时的真实需要。"
        "若一方持续陷入无望、惊恐或无法维持日常，应引入专业支持。"
    ),
    "parents": (
        "面对权威后的复盘只处理三件事：对方是否越过权限，两个人是否先形成内部顺序，"
        "拒绝或协商后出现了什么现实后果。下一次保留有效表达，删掉只会升级冲突的句子。"
        "如果权威持续报复、威胁或控制资源，应保存记录、寻找见证并调整接触方式。"
        "共同关系不要求任何一方用服从换取认可。"
    ),
}

PAIR_MECHANISM_THEME_ZH = {
    "overview": "先确认长期方向、现实承重和可撤回空间，再判断眼前机会",
    "personality": "压力出现后先恢复控制感，再决定解释、行动或退让",
    "love": "用稳定行动和清楚回应表达在意，但需要伴侣读懂具体信号",
    "career": "先确认责任、权限、资源和恢复成本，再判断是否长期投入",
    "wealth": "先看现金流、最坏损失和退出方式，再讨论机会与收益",
    "health": "先观察负荷、睡眠和恢复信号，再决定是否继续加码",
    "family": "先讲清任务、期限、费用和替补，再承诺长期承担",
    "children": "在保护和交还选择之间保持平衡，不把投入当成控制",
    "relocation": "先验证住所、收入、医疗、支持网络和回程条件",
    "friends": "先看拒绝、隐私和互惠，再判断关系能否长期投入",
    "home": "把噪音、空间、家务和例外变成可协商规则",
    "inner_life": "先区分恢复与反刍，再寻找意义或做决定",
    "parents": "先分清建议、命令、权限和后果，再回应权威压力",
}


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u3400-\u9fff]", text))


def _chart_anchor(profile: dict[str, Any], key: str) -> str:
    bazi = profile.get("bazi") or {}
    pillars = bazi.get("pillars") or {}
    shishen = "、".join(
        f"{pillar}{value}"
        for pillar, value in (bazi.get("shishen") or {}).items()
        if value
    ) or "十神未返回"
    dayun = bazi.get("dayun") or []
    first_dayun = dayun[0] if dayun else "首步大运未返回"
    day_pillar = pillars.get("日") or "日柱未返回"
    day_branch = day_pillar[1:2] if len(day_pillar) > 1 else "日支未返回"
    month_pillar = pillars.get("月") or "月柱未返回"
    month_branch = month_pillar[1:2] if len(month_pillar) > 1 else "月支未返回"
    astrology = profile.get("astrology") or {}
    anchors = {
        "overview": f"日柱{day_pillar}、月柱{month_pillar}与{first_dayun}",
        "personality": f"日柱{day_pillar}和{shishen}",
        "love": (
            f"日支{day_branch}、月亮{astrology.get('moon') or '未返回'}"
            f"和金星{astrology.get('venus') or '未返回'}"
        ),
        "career": f"月柱{month_pillar}和{shishen}",
        "wealth": (
            f"喜用方向“{clean_markdown(str(bazi.get('yongshen') or '未能确认'))}”"
            f"与回避条件“{clean_markdown(str(bazi.get('jishen') or '未能确认'))}”"
        ),
        "health": f"月柱{month_pillar}与{first_dayun}",
        "family": f"年柱{pillars.get('年') or '未返回'}和月柱{month_pillar}",
        "children": shishen,
        "relocation": f"前三步大运{'、'.join(dayun[:3]) if dayun else '未返回'}",
        "friends": shishen,
        "home": f"日支{day_branch}和月支{month_branch}",
        "inner_life": (
            f"月亮{astrology.get('moon') or '未返回'}、"
            f"太阳{astrology.get('sun') or '未返回'}"
            f"与喜用方向“{clean_markdown(str(bazi.get('yongshen') or '未能确认'))}”"
        ),
        "parents": (
            f"年柱{pillars.get('年') or '未返回'}、月柱{month_pillar}"
            f"与前两步大运{'、'.join(dayun[:2]) if dayun else '未返回'}"
        ),
    }
    return anchors[key]


def _person_mechanism(profile: dict[str, Any], key: str) -> str:
    day_stem = str(profile.get("day_master") or "未知")
    anchor = _chart_anchor(profile, key)
    theme = PAIR_MECHANISM_THEME_ZH[key]
    day_profile = DAY_MASTER_ZH.get(day_stem) or {}
    shadow = str(day_profile.get("shadow") or "把压力转成固定反应")
    shadow_phrase = shadow.removeprefix("压力大时容易")
    return (
        f"{day_stem}日主在这一维的命盘锚点是{anchor}；更常见的路径是{theme}；"
        f"负荷升高时容易{shadow_phrase}。"
    )


def _pair_evidence(evidence: dict[str, Any], owner: str) -> dict[str, Any]:
    paired = copy.deepcopy(evidence)
    for item in paired.get("items") or []:
        item["owner"] = owner
        item["pair_evidence_id"] = f"{owner}:{item.get('evidence_id')}"
    paired["owner"] = owner
    return paired


def _as_other_profile(profile: dict[str, Any]) -> dict[str, Any]:
    other = copy.deepcopy(profile)
    for dimension in (other.get("dimensions") or {}).values():
        dimension["text"] = re.sub(r"你(?!们)", "对方", str(dimension.get("text") or ""))
    return other


def build_pair13_report_zh(
    profile_a: dict[str, Any],
    profile_b: dict[str, Any],
    birth_a: dict[str, Any],
    birth_b: dict[str, Any],
    relation: dict[str, Any],
) -> dict[str, Any]:
    a_day = profile_a.get("day_master") or "未知"
    b_day = profile_b.get("day_master") or "未知"
    profile_b_view = _as_other_profile(profile_b)
    dimensions: dict[str, Any] = {}
    for dimension in DIMENSIONS_ZH:
        key = dimension["key"]
        copy = PAIR_COPY_ZH[key]
        joint_review = PAIR_REVIEW_COPY_ZH[key]
        interaction = copy["interaction"].format(a_day=a_day, b_day=b_day)
        a_dimension = (profile_a.get("dimensions") or {}).get(key) or {}
        b_dimension = (profile_b_view.get("dimensions") or {}).get(key) or {}
        a_mechanism = _person_mechanism(profile_a, key)
        b_mechanism = _person_mechanism(profile_b_view, key)
        evidence_a = _pair_evidence(
            a_dimension.get("evidence") or {"items": []},
            "A",
        )
        evidence_b = _pair_evidence(
            b_dimension.get("evidence") or {"items": []},
            "B",
        )
        a_refs = [
            item["pair_evidence_id"]
            for item in evidence_a.get("items") or []
        ]
        b_refs = [
            item["pair_evidence_id"]
            for item in evidence_b.get("items") or []
        ]
        evidence_note = (
            f"{dimension['label']}分别保留你的 {len(a_refs)} 条证据"
            f"和对方的 {len(b_refs)} 条证据。"
            f"{dimension['label']}的共同互动只比较双方各自命中的规则，"
            "不把单条古文直接变成关系结论；这一段仍要由真实沟通和行为验证。"
        )
        text = "\n\n".join(
            [
                f"你的机制：{a_mechanism}",
                f"对方的机制：{b_mechanism}",
                interaction,
                "最容易卡住的地方：" + copy["friction"],
                "共同行动：" + copy["action"],
                "共同复盘：" + joint_review,
                evidence_note,
                "边界：" + copy["boundary"],
            ]
        )
        claims = [
            {
                "claim_id": f"PAIR-{dimension['code']}-A1",
                "kind": "a_mechanism",
                "text": a_mechanism,
                "basis": "rule",
                "evidence_refs": a_refs,
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-B1",
                "kind": "b_mechanism",
                "text": b_mechanism,
                "basis": "rule",
                "evidence_refs": b_refs,
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C1",
                "kind": "interaction",
                "text": interaction,
                "basis": "editorial",
                "evidence_refs": [],
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C2",
                "kind": "friction",
                "text": copy["friction"],
                "basis": "editorial",
                "evidence_refs": [],
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C3",
                "kind": "action",
                "text": copy["action"],
                "basis": "editorial",
                "evidence_refs": [],
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C4",
                "kind": "evidence_note",
                "text": evidence_note,
                "basis": "editorial",
                "evidence_refs": [],
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C5",
                "kind": "joint_review",
                "text": joint_review,
                "basis": "editorial",
                "evidence_refs": [],
            },
            {
                "claim_id": f"PAIR-{dimension['code']}-C6",
                "kind": "boundary",
                "text": copy["boundary"],
                "basis": "editorial",
                "evidence_refs": [],
            },
        ]
        dimensions[key] = {
            "key": key,
            "code": dimension["code"],
            "label": dimension["label"],
            "a_mechanism": a_mechanism,
            "b_mechanism": b_mechanism,
            "a_signal": a_mechanism,
            "b_signal": b_mechanism,
            "interaction": interaction,
            "friction": copy["friction"],
            "action": copy["action"],
            "joint_review": joint_review,
            "boundary": copy["boundary"],
            "claims": claims,
            "claim_ids": [claim["claim_id"] for claim in claims],
            "evidence": {
                "a": evidence_a,
                "b": evidence_b,
                "mapping_note": (
                    "共同互动由 A、B 两套命盘机制对照生成；"
                    "A/B 的规则证据分别保留，不能伪称双方共享同一条规则。"
                ),
            },
            "text": text,
            "character_count": _cjk_count(text),
            "word_count": _cjk_count(text),
        }
    timing = relation.get("timing") or []
    report = {
        "version": "pair13-zh-v0.3",
        "language": "zh-CN",
        "people": {
            "a": {"label": "你", "birth": birth_a, "day_master": a_day, "report": profile_a},
            "b": {
                "label": "对方",
                "birth": birth_b,
                "day_master": b_day,
                "report": profile_b_view,
            },
        },
        "dimensions": dimensions,
        "relationship_context": {
            "opening": (
                "这份合参把两张完整的十三维命盘放在一起看，不给关系下一个总分。"
                "它要说明的是：两套机制在哪里互相支持、在哪里发生冲撞，以及每一维在现实生活中需要怎样处理。"
            ),
            "closing": (
                "这份报告不承诺关系一定长久，它提供的是共同语言："
                "帮助你们看清发生了什么、什么还能改变、什么需要明确边界。"
            ),
            "rhythm": clean_markdown(str(relation.get("compat_line") or "")),
            "timing": timing,
            "timeline_a": profile_a.get("timeline") or {},
            "timeline_b": profile_b.get("timeline") or {},
        },
        "metadata": {
            "dimension_count": len(dimensions),
            "word_count": sum(item["character_count"] for item in dimensions.values()),
            "text_unit": "字",
            "language": "zh-CN",
            "evidence_items_a": sum(
                len(((item.get("evidence") or {}).get("items") or []))
                for item in (profile_a.get("dimensions") or {}).values()
            ),
            "evidence_items_b": sum(
                len(((item.get("evidence") or {}).get("items") or []))
                for item in (profile_b_view.get("dimensions") or {}).values()
            ),
            "pair_content_version": "pair13-zh-v0.3",
            "single_content_version": "report13-zh-v0.4",
            "pair_surpass_version": "g4r-v1",
        },
    }
    if profile_a.get("method_used") or profile_b.get("method_used"):
        report["methods"] = {
            "a": profile_a.get("method_used"),
            "b": profile_b.get("method_used"),
        }
        report["method_changes"] = {
            "a": profile_a.get("method_changes"),
            "b": profile_b.get("method_changes"),
        }
    return report


def render_markdown_zh(report: dict[str, Any]) -> str:
    a = report["people"]["a"]
    b = report["people"]["b"]
    context = report.get("relationship_context") or {}
    a_hour = chart_method.format_birth_time(a["birth"])
    b_hour = chart_method.format_birth_time(b["birth"])
    lines = [
        "# 子平命盘双盘十三维报告",
        "",
        (
            f"你：{a['birth'].get('y')}年{a['birth'].get('m')}月{a['birth'].get('d')}日"
            f"{a_hour}，{a['birth'].get('地点')}，{a['day_master']}日主。"
        ),
        (
            f"对方：{b['birth'].get('y')}年{b['birth'].get('m')}月{b['birth'].get('d')}日"
            f"{b_hour}，{b['birth'].get('地点')}，{b['day_master']}日主。"
        ),
        "",
        str(context.get("opening") or ""),
        "",
        str(context.get("closing") or ""),
        "",
    ]
    for index, dimension in enumerate(DIMENSIONS_ZH, 1):
        item = report["dimensions"][dimension["key"]]
        lines.extend(
            [
                f"## {index:02d}. {item['label']}",
                "",
                f"你的机制：{item['a_mechanism']}",
                "",
                f"对方的机制：{item['b_mechanism']}",
                "",
                f"共同互动：{item['interaction']}",
                "",
                f"摩擦：{item['friction']}",
                "",
                f"共同行动：{item['action']}",
                "",
                f"共同复盘：{item['joint_review']}",
                "",
                f"边界：{item['boundary']}",
                "",
                (
                    f"双方证据：你 {len(item['evidence']['a']['items'])} 条；"
                    f"对方 {len(item['evidence']['b']['items'])} 条。"
                ),
                "",
            ]
        )
    return "\n".join(lines)
