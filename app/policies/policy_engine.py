"""Control 13: policy-as-code (Python). Rules live in rules.json (action lists) and rules/ecommerce.yaml (the 5,000 USD
threshold). decide() returns allow | needs_approval | deny with a reason; every decision is logged.
The LLM never decides approval: requires_approval is always set here."""
import json
from pathlib import Path

from app.config import RULES
from app.guardrails.audit import log_event

_RULES = json.loads((Path(__file__).parent / "rules.json").read_text(encoding="utf-8"))


def rules() -> dict:
    return _RULES


def threshold() -> float:
    return float(RULES["financial"]["approval_threshold_usd"])


def known_actions() -> set[str]:
    return set(_RULES["automatic"]) | set(_RULES["always_approval"]) | set(_RULES["manager_only"])


def decide(action: str, impact_usd: float = 0.0, role: str = "analyst", confirmed: bool = False, tenant_id: str | None = None) -> dict:
    impact = float(impact_usd or 0)
    if role not in _RULES["roles"]:
        out = ("deny", f"Unknown role '{role}'")
    elif action not in known_actions():
        out = ("deny", f"Action '{action}' is not in the policy")
    elif action in _RULES["manager_only"]:
        if role != "manager":
            out = ("deny", "Only a manager may perform this action")
        elif not confirmed:
            out = ("needs_approval", "Manager role plus explicit confirmation required")
        else:
            out = ("allow", "Manager confirmed explicitly")
    elif action in _RULES["always_approval"]:
        out = ("needs_approval", _RULES["always_approval"][action])
    elif impact > threshold():
        out = ("needs_approval", f"Estimated impact ${impact:,.2f} is above the ${threshold():,.0f} threshold")
    else:
        out = ("allow", "Automatic action")
    res = {"decision": out[0], "reason": out[1], "action": action, "impact_usd": impact}
    log_event("policy_decision", tenant_id, security=out[0] == "deny", action=action, impact_usd=impact, role=role, decision=out[0])
    return res
