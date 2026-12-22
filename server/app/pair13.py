"""Build a two-chart report across the same 13 life dimensions."""

from __future__ import annotations

import re
from typing import Any

from report13 import DIMENSIONS, STEMS_EN, clean_markdown


PAIR_REPORT_VERSION = "pair13-v0.1"

# Each entry is written as a separate editorial unit. The shared task is to
# compare two mechanisms, not to repeat a score card in thirteen colours.
PAIR_COPY: dict[str, dict[str, str]] = {
    "overview": {
        "interaction": (
            "The relationship has to hold two different ways of organising a life. "
            "{a} tends to read direction through a {a_day} day chart, while {b} reads it "
            "through a {b_day} day chart. The useful question is not whose pace is more "
            "correct; it is which single priority the pair will protect when their timetables disagree."
        ),
        "friction": (
            "The recurring risk is that one person calls a shared decision settled before "
            "the other has had time to understand what it changes."
        ),
        "action": (
            "Choose one shared priority for the next month and write down the trade-off each "
            "person is accepting. Review it on a fixed date instead of renegotiating it during a bad week."
        ),
        "boundary": (
            "A chart can describe competing priorities, but it cannot decide which shared life "
            "either person is ready to build."
        ),
    },
    "personality": {
        "interaction": (
            "{a} meets pressure through the habits of a {a_day} day chart; {b} does the same "
            "through a {b_day} day chart. Because the outward styles can look compatible, the "
            "important difference often appears only after a delay, a correction or an unexpected demand."
        ),
        "friction": (
            "One person's attempt to regain control can be experienced by the other as pressure, "
            "while the first person experiences the other's retreat as refusal to engage."
        ),
        "action": (
            "In the next disagreement, each person says what happened inside them before proposing "
            "a solution. No one answers the other's account with a defence in the first round."
        ),
        "boundary": (
            "This dimension describes interaction habits, not fixed personalities or a verdict on character."
        ),
    },
    "love": {
        "interaction": (
            "Closeness is not produced by matching affection labels. {a} communicates care through "
            "the conditions of a {a_day} chart, and {b} does so through a {b_day} chart. The pair "
            "works better when each person names the form of care they can recognise without guessing."
        ),
        "friction": (
            "Affection can be sincerely offered and still missed. The damaging loop begins when "
            "one person concludes that the other does not care rather than that the signal was mistranslated."
        ),
        "action": (
            "Name one signal that reliably reads as care to each person, then use those two signals "
            "deliberately for a week. Keep the request concrete enough to be accepted or declined."
        ),
        "boundary": (
            "The report cannot promise attraction, fidelity or lasting love. Consent and repeated "
            "behaviour carry more weight than a symbolic match."
        ),
    },
    "career": {
        "interaction": (
            "Work shapes the relationship through time, energy and decision rights. {a} brings the "
            "career pattern of a {a_day} chart; {b} brings the pattern of a {b_day} chart. The pair "
            "needs a shared definition of which work demands can interrupt private life."
        ),
        "friction": (
            "Resentment grows when one schedule is treated as objective reality and the other is "
            "treated as a preference that should simply adapt."
        ),
        "action": (
            "Agree on two protected hours that neither job may consume by default. If work must break "
            "them, the person whose work changed should propose the replacement time."
        ),
        "boundary": (
            "Career direction can be compared, but it cannot predict promotion, income or the value "
            "either person places on ambition."
        ),
    },
    "wealth": {
        "interaction": (
            "Money becomes a relationship issue when two people use different time horizons. "
            "{a} approaches resources through a {a_day} day chart and {b} through a {b_day} day chart. "
            "The pair needs to compare saving, spending and risk before those choices become hidden assumptions."
        ),
        "friction": (
            "The practical conflict is often not money itself, but who gets to make a large decision "
            "unilaterally and who discovers the consequence later."
        ),
        "action": (
            "Hold a monthly money review with three lines: fixed costs, personal discretion and shared "
            "reserve. Any expense above an agreed threshold requires a conversation before commitment."
        ),
        "boundary": (
            "The chart does not predict wealth, debt or investment returns and must not be used as financial advice."
        ),
    },
    "health": {
        "interaction": (
            "A shared rhythm has to account for different recovery costs. The {a_day} chart and the "
            "{b_day} chart may place strain in different parts of a week, so the pair should observe "
            "sleep, workload and recovery instead of making one schedule the standard for both."
        ),
        "friction": (
            "One person may describe exhaustion as a personal failure while the other treats it as a "
            "signal to reduce the load; that difference can turn care into blame."
        ),
        "action": (
            "For seven days, record sleep, load and the first sign of depletion. Agree on one recovery "
            "window each and protect it as a practical appointment."
        ),
        "boundary": (
            "Health boundary: this is cultural reflection and self-observation, not diagnosis, treatment "
            "or organ prediction. Persistent, severe or urgent symptoms require a qualified medical professional."
        ),
    },
    "family": {
        "interaction": (
            "Each family brings a template for loyalty, obligation and who is allowed to ask for help. "
            "{a}'s {a_day} chart and {b}'s {b_day} chart can make those templates feel obvious rather "
            "than learned. The couple needs to decide which obligations are shared and which remain personal."
        ),
        "friction": (
            "A request from one family can become a test of the couple's loyalty before the partners "
            "have agreed on time, money or authority."
        ),
        "action": (
            "For the next family request, answer in three parts: what is possible, what it costs the "
            "couple, and who has the right to decide. Answer in private before giving an outside promise."
        ),
        "boundary": (
            "The chart cannot declare a relative supportive or harmful. Ongoing control, violence or "
            "financial exploitation requires real-world boundaries and appropriate outside help."
        ),
    },
    "children": {
        "interaction": (
            "Care expectations become visible when the couple discusses children, stepchildren, nieces "
            "or ageing dependants. The {a_day} and {b_day} charts may describe different ideas of "
            "responsibility, teaching and authority, so the pair should make those ideas explicit."
        ),
        "friction": (
            "One person can become the default caregiver while the other believes the division was "
            "freely chosen, simply because no one wrote down what each person expected."
        ),
        "action": (
            "Write one paragraph describing the care role each person is willing to take on, including "
            "the limits and the support they would need. Compare the paragraphs before making a promise."
        ),
        "boundary": (
            "This dimension does not predict fertility, a child's character or caregiving outcomes. "
            "Safeguarding, consent and professional advice decide what is appropriate."
        ),
    },
    "relocation": {
        "interaction": (
            "A move is a relationship decision as well as a practical one. {a}'s chart links change "
            "to a {a_day} pattern, while {b}'s links it to a {b_day} pattern. The pair should test "
            "mobility against support, reversibility and the life each person is giving up."
        ),
        "friction": (
            "The move looks like one shared event, but one person may be changing a job and home while "
            "the other is losing a network, routine or sense of competence."
        ),
        "action": (
            "Set one reversible trial before a permanent move: a date, a budget, the support available "
            "and the condition that would stop the plan. Both people must be able to name the stop condition."
        ),
        "boundary": (
            "The chart cannot guarantee that a city will be safer, richer or happier. Concrete conditions "
            "and first-hand experience decide the result."
        ),
    },
    "friends": {
        "interaction": (
            "Friends and networks keep exposing the boundary between togetherness and private space. "
            "{a}'s {a_day} chart and {b}'s {b_day} chart may differ on how much social contact feels "
            "supportive. The couple needs a shared rule for invitations, disclosure and availability."
        ),
        "friction": (
            "One person may feel controlled by a boundary while the other feels abandoned by an "
            "unannounced social plan or a confidence shared outside the couple."
        ),
        "action": (
            "Agree on one type of evening that stays open to friends and one that stays private. "
            "Changes are proposed in advance rather than explained after the fact."
        ),
        "boundary": (
            "Social style can be described, but the chart cannot judge whether a friendship is loyal "
            "or dangerous. Behaviour and safety provide that evidence."
        ),
    },
    "home": {
        "interaction": (
            "Home is where two habits become physical. The {a_day} chart may value one kind of order "
            "and the {b_day} chart another, so the couple should treat chores, noise and space as "
            "negotiated conditions rather than as tests of consideration."
        ),
        "friction": (
            "The same unfinished task can mean 'ordinary clutter' to one person and 'I am living alone' to the other."
        ),
        "action": (
            "Choose the one household task that repeatedly causes resentment. Give it an owner, a "
            "standard and a backup, then review the arrangement after two weeks."
        ),
        "boundary": (
            "The chart cannot decide who should perform a chore or whether a shared home is safe. "
            "Fairness, consent and practical capacity decide that."
        ),
    },
    "inner_life": {
        "interaction": (
            "Meaning and solitude can be shared only if the couple stops treating every quiet mood as a "
            "problem to fix. The {a_day} and {b_day} charts describe different routes into reflection; "
            "the relationship needs enough room for both without turning privacy into exclusion."
        ),
        "friction": (
            "One person offers solutions because closeness feels active, while the other hears advice "
            "before feeling understood."
        ),
        "action": (
            "Set aside twenty minutes with one rule: ask what kind of company is wanted before responding. "
            "The answer may be listening, practical help or time alone."
        ),
        "boundary": (
            "The chart cannot diagnose depression, anxiety or trauma. Persistent distress requires "
            "support from a qualified professional."
        ),
    },
    "parents": {
        "interaction": (
            "Authority learned in the family returns in how the pair handles rules, criticism and repair. "
            "The {a_day} chart and the {b_day} chart can make different reactions feel natural, especially "
            "when an older relative, manager or institution puts pressure on the couple."
        ),
        "friction": (
            "One person may seek permission before setting a boundary, while the other reads that delay "
            "as a failure to protect the relationship."
        ),
        "action": (
            "Before responding to an authority figure, agree on the decision in private and nominate one "
            "person to communicate it. Leave a route for questions, but do not reopen the boundary in public."
        ),
        "boundary": (
            "The chart cannot tell whether an authority figure is trustworthy. Conduct, consent and safety "
            "must be assessed from actual behaviour."
        ),
    },
}

LEGACY_RELATION_MAP = {
    "personality": ("communication", "rhythm"),
    "love": ("emotion", "expression", "stability"),
}


def _first_sentences(text: str, count: int = 2) -> str:
    text = clean_markdown(text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(sentences[:count]).strip()


def _dimension_signal(profile: dict[str, Any], key: str) -> str:
    dimension = (profile.get("dimensions") or {}).get(key) or {}
    paragraphs = [part for part in str(dimension.get("text", "")).split("\n\n") if part]
    # The first paragraph is chart data; the editorial page begins in the next one.
    source = paragraphs[1] if len(paragraphs) > 1 else (paragraphs[0] if paragraphs else "")
    return _first_sentences(source, 2)


def _legacy_signal(relation: dict[str, Any], key: str) -> dict[str, str]:
    wanted = LEGACY_RELATION_MAP.get(key, ())
    if not wanted:
        return {}
    dims = (relation.get("relation") or {}).get("dims") or []
    selected = []
    for item in dims:
        if item.get("key") in wanted:
            selected.append(
                {
                    "key": item["key"],
                    "description": clean_markdown(str(item.get("description") or "")),
                }
            )
    return {"dimensions": selected} if selected else {}


def build_pair13_report(
    profile_a: dict[str, Any],
    profile_b: dict[str, Any],
    birth_a: dict[str, Any],
    birth_b: dict[str, Any],
    relation: dict[str, Any],
    lang: str = "en",
) -> dict[str, Any]:
    """Return both full profiles plus 13 explicit pair interactions."""

    if lang == "zh":
        from pair13_zh import build_pair13_report_zh

        return build_pair13_report_zh(
            profile_a,
            profile_b,
            birth_a,
            birth_b,
            relation,
        )
    if lang != "en":
        raise ValueError(f"unsupported pair report language: {lang!r}")
    a_day_raw = profile_a.get("day_master") or "unknown"
    b_day_raw = profile_b.get("day_master") or "unknown"
    a_day = STEMS_EN.get(a_day_raw, "unknown")
    b_day = STEMS_EN.get(b_day_raw, "unknown")
    dimensions: dict[str, Any] = {}
    for dimension in DIMENSIONS:
        key = dimension["key"]
        spec = PAIR_COPY[key]
        a_signal = _dimension_signal(profile_a, key)
        b_signal = _dimension_signal(profile_b, key)
        a_mech = a_signal or f"Person A approaches {dimension['label'].lower()} through a {a_day} day chart."
        b_mech = b_signal or f"Person B approaches {dimension['label'].lower()} through a {b_day} day chart."
        interaction = spec["interaction"].format(
            a="Person A", b="Person B", a_day=a_day, b_day=b_day
        )
        joint_review = (
            f"After two weeks, check together whether the shared action for {dimension['label']} "
            f"made the recurring friction easier to spot without turning it into blame."
        )
        ev_a = profile_a["dimensions"][key].get("evidence") or {"items": []}
        ev_b = profile_b["dimensions"][key].get("evidence") or {"items": []}
        ev_a_ids = [
            f"A:{item['evidence_id']}"
            for item in (ev_a.get("items") or [])
            if item.get("evidence_id")
        ][:2]
        ev_b_ids = [
            f"B:{item['evidence_id']}"
            for item in (ev_b.get("items") or [])
            if item.get("evidence_id")
        ][:2]
        code = dimension["code"]
        claims = [
            {
                "claim_id": f"EN-PAIR-{code}-A",
                "kind": "a_mechanism",
                "basis": "rule",
                "basis_label": "Your Mechanism",
                "text": a_mech,
                "evidence_refs": ev_a_ids,
            },
            {
                "claim_id": f"EN-PAIR-{code}-B",
                "kind": "b_mechanism",
                "basis": "rule",
                "basis_label": "Partner's Mechanism",
                "text": b_mech,
                "evidence_refs": ev_b_ids,
            },
            {
                "claim_id": f"EN-PAIR-{code}-INT",
                "kind": "interaction",
                "basis": "rule",
                "basis_label": "Shared Interaction",
                "text": interaction,
                "evidence_refs": ev_a_ids[:1] + ev_b_ids[:1],
            },
            {
                "claim_id": f"EN-PAIR-{code}-FRI",
                "kind": "friction",
                "basis": "rule",
                "basis_label": "Friction Point",
                "text": spec["friction"],
                "evidence_refs": ev_a_ids[:1] + ev_b_ids[:1],
            },
            {
                "claim_id": f"EN-PAIR-{code}-ACT",
                "kind": "action",
                "basis": "practice",
                "basis_label": "Shared Action",
                "text": spec["action"],
                "evidence_refs": [],
            },
            {
                "claim_id": f"EN-PAIR-{code}-REV",
                "kind": "joint_review",
                "basis": "practice",
                "basis_label": "Joint Review",
                "text": joint_review,
                "evidence_refs": [],
            },
            {
                "claim_id": f"EN-PAIR-{code}-BND",
                "kind": "boundary",
                "basis": "boundary",
                "basis_label": "Reading Boundary",
                "text": spec["boundary"],
                "evidence_refs": [],
            },
        ]
        text = "\n\n".join(
            [
                interaction,
                "Friction: " + spec["friction"],
                "Shared action: " + spec["action"],
                "Boundary: " + spec["boundary"],
            ]
        )
        word_count = len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", text))
        dimensions[key] = {
            "key": key,
            "code": code,
            "label": dimension["label"],
            "a_mechanism": a_mech,
            "b_mechanism": b_mech,
            "a_signal": a_signal,
            "b_signal": b_signal,
            "interaction": interaction,
            "friction": spec["friction"],
            "action": spec["action"],
            "joint_review": joint_review,
            "boundary": spec["boundary"],
            "claims": claims,
            "claim_ids": [c["claim_id"] for c in claims],
            "evidence": {"a": ev_a, "b": ev_b},
            "legacy_signal": _legacy_signal(relation, key),
            "source_pages": {
                "a": profile_a["dimensions"][key].get("page_id", ""),
                "b": profile_b["dimensions"][key].get("page_id", ""),
            },
            "text": text,
            "character_count": word_count,
            "word_count": word_count,
        }
    if len(dimensions) != 13 or any(not item["text"] for item in dimensions.values()):
        raise AssertionError("pair report must contain 13 complete dimensions")
    report = {
        "version": PAIR_REPORT_VERSION,
        "language": "en",
        "people": {
            "a": {
                "label": "Person A",
                "birth": birth_a,
                "day_master": a_day_raw,
                "report": profile_a,
            },
            "b": {
                "label": "Person B",
                "birth": birth_b,
                "day_master": b_day_raw,
                "report": profile_b,
            },
        },
        "dimensions": dimensions,
        "relationship_context": {
            "opening": (
                "This pair reading places two complete 13-dimension charts side by side. "
                "It does not compress the relationship into a single verdict; it shows where the "
                "two mechanisms support each other, where they collide, and what each dimension asks "
                "the couple to do in ordinary life."
            ),
            "closing": (
                "The useful result is not a promise that the relationship will last. It is a shared "
                "language for the conditions that make it easier to tell what is happening, what can "
                "be changed and what needs a boundary."
            ),
            "rhythm": clean_markdown(str(relation.get("compat_line") or "")),
            "timing": relation.get("timing") or [],
            "timeline_a": (profile_a.get("timeline") or {}),
            "timeline_b": (profile_b.get("timeline") or {}),
        },
        "metadata": {
            "dimension_count": len(dimensions),
            "word_count": sum(item["word_count"] for item in dimensions.values()),
            "claim_items": sum(len(item.get("claims") or []) for item in dimensions.values()),
            "evidence_items": sum(
                len(((item.get("evidence") or {}).get("a") or {}).get("items") or [])
                + len(((item.get("evidence") or {}).get("b") or {}).get("items") or [])
                for item in dimensions.values()
            ),
            "text_unit": "words",
            "language": "en",
            "legacy_six_dim_coverage": {
                "used_in": sorted(LEGACY_RELATION_MAP),
                "note": (
                    "The legacy six-dimension facts are used only as cross-conditions for "
                    "Personality and Love. The other eleven dimensions use each chart's own mapping."
                ),
            },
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
