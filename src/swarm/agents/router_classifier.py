from __future__ import annotations

import re
from dataclasses import dataclass

VALID_CATEGORIES = ("tech_support", "sales", "project_management", "marketing")


_PATTERNS: dict[str, list[str]] = {
    "tech_support": [
        r"\bbug(s)?\b",
        r"\berror(s)?\b",
        r"\bcrash(es|ed|ing)?\b",
        r"\bbroken\b",
        r"\bnot working\b",
        r"\bdoesn'?t work\b",
        r"\bissue(s)?\b",
        r"\bproblem(s)?\b",
        r"\bdebug(ging)?\b",
        r"\bdeploy(ment|ing)?\b",
        r"\blog(s)?\b",
        r"\bstuck\b",
        r"\bfail(s|ed|ing|ure)?\b",
        r"\b5\d\d error\b",
        r"\b404\b",
        r"\bexception\b",
        r"\bstack trace\b",
        r"\bconfigure?\b",
        r"\binstall(ation|ing)?\b",
        r"\bserver\b",
        r"\bendpoint\b",
        r"\boutage\b",
        r"\btech(nical)? support\b",
        r"\bdown\b",
    ],
    "sales": [
        r"\bprice(s|ing)?\b",
        r"\bplan(s)?\b",
        r"\bdemo\b",
        r"\bbuy\b",
        r"\bpurchase\b",
        r"\bupgrade\b",
        r"\bdowngrade\b",
        r"\bbilling\b",
        r"\binvoice\b",
        r"\bcontract\b",
        r"\bpartnership\b",
        r"\bcompare\b",
        r"\bcomparison\b",
        r"\btrial\b",
        r"\bsubscri(be|ption)\b",
        r"\bquote\b",
        r"\bcost(s)?\b",
        r"\bproduct (update|launch)\b",
        r"\blatest product\b",
        r"\btell me about your product\b",
        r"\bfeatures?\b",
        r"\bschedule a demo\b",
        r"\bschedule a (call|meeting)\b",
    ],
    "project_management": [
        r"\btask(s)?\b",
        r"\bproject(s)?\b",
        r"\bdeadline(s)?\b",
        r"\bsprint(s)?\b",
        r"\bmilestone(s)?\b",
        r"\bstatus\b",
        r"\bprogress\b",
        r"\btimeline\b",
        r"\bassign(ed|ment)?\b",
        r"\breassign\b",
        r"\bticket(s)?\b",
        r"\bkanban\b",
        r"\bbacklog\b",
        r"\bretrospective\b",
        r"\bplanning\b",
        r"\bcapacity\b",
        r"\bteam coordination\b",
    ],
    "marketing": [
        r"\blinkedin\b",
        r"\bpost(s|ing)?\b",
        r"\bcontent\b",
        r"\bdraft(s)?\b",
        r"\bpublish(ing|ed)?\b",
        r"\bsocial media\b",
        r"\bcampaign\b",
        r"\bhashtag(s)?\b",
        r"\bbrand voice\b",
        r"\bcontent calendar\b",
        r"\baudience\b",
        r"\bengagement\b",
        r"\bcontent pillar(s)?\b",
        r"\bscheduling\b",
    ],
}


@dataclass(frozen=True)
class ClassificationResult:
    classification: str
    confidence: float
    matched_keywords: tuple[str, ...]


def classify(user_message: str) -> ClassificationResult:
    if not user_message or not user_message.strip():
        return ClassificationResult("unknown", 0.0, ())

    text = user_message.lower()

    scores: dict[str, list[str]] = {category: [] for category in VALID_CATEGORIES}
    for category, patterns in _PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text):
                scores[category].append(pattern)

    ranked = sorted(
        scores.items(),
        key=lambda item: len(item[1]),
        reverse=True,
    )

    top_category, top_hits = ranked[0]
    runner_up_hits = ranked[1][1] if len(ranked) > 1 else []

    if not top_hits:
        return ClassificationResult("unknown", 0.0, ())

    # Tie between the leader and runner-up -> ambiguous.
    if len(top_hits) == len(runner_up_hits):
        return ClassificationResult("unknown", 0.0, tuple(top_hits))

    confidence = 0.95 if len(top_hits) >= 2 else 0.75
    return ClassificationResult(top_category, confidence, tuple(top_hits))
