"""Can the permission configuration express "mostly yes, except"?

Precedence is deny -> ask -> allow, first match wins, specificity ignored. A broad deny cannot
carry an allowlist exception, so an allow-only config is structurally incapable of expressing a
default-permit-with-exceptions posture. The finding is the ABSENCE of deny/ask, not the count
of allows.
"""
from __future__ import annotations

from lib import settings


def run(ctx) -> dict:
    a = settings.audit()
    c = a["counts"]
    gates = c["deny"] + c["ask"]
    irreversible = sum(a["irreversible"].values())

    fires = gates == 0 or (irreversible > 0 and gates < 5)

    diffs = []
    if a["readonly_safe"]:
        diffs.append({
            "n": 1,
            "behaviour_neutral": True,
            "title": f"delete {a['readonly_safe']} rules redundant against the built-in read-only Bash allowlist",
            "detail": ", ".join(f"{r} ×{n}" for r, n in list(a["readonly_safe_rules"].items())[:6]),
        })
    if a["inert_path_rules"]:
        rules = ", ".join(r for _p, r in a["inert_path_rules_list"])
        diffs.append({
            "n": 2,
            "behaviour_neutral": True,
            "title": f"delete {a['inert_path_rules']} inert path rules ({rules})",
            "detail": "Claude checks file permissions against Edit()/Read() rules only; these "
                      "warn at startup and do nothing.",
        })
    if gates == 0:
        diffs.append({
            "n": 3,
            "behaviour_neutral": False,
            "title": "add the first real policy: deny curl/wget, ask on git push and rm, "
                     "deny Read on credential paths, enable sandbox",
            "detail": f"{irreversible} irreversible wildcards are currently ungated: "
                      + ", ".join(f"{k} ×{v}" for k, v in a["irreversible"].items()),
        })

    return {
        "id": "permission-surface",
        "status": "ACTION" if fires else "PASS",
        "headline": "Policy is expressible only as exhaustion",
        "detail": (
            f"{c['allow']:,} allow rules across {a['with_permissions']} files · "
            f"{c['deny']} deny · {c['ask']} ask · defaultMode unset in "
            f"{a['default_mode_unset']}/{a['with_permissions']}."
        ),
        "evidence": a,
        "provenance": f"{a['with_permissions']} settings files via precedence chain · now",
        "threshold": "deny + ask == 0 while irreversible wildcards > 0",
        "action": {
            "grammar": "WHEN policy cannot express 'mostly yes, except', THEN add the exceptions.",
            "diffs": diffs,
            "note": "Run /doctor first — diffs 1-2 are the ones it will not make, because it "
                    "does not know the built-in read-only allowlist.",
            "review_bucket": {
                "count": a["readonly_review"],
                "rules": a["readonly_review_rules"],
                "why": "read-only in common use but the rule grants more than the built-in "
                       "(git branch -D, git remote add, find -delete). Never auto-deleted.",
            },
        } if fires else None,
        "caveats": (
            [f"{a['non_claude_matches']} settings*.json matches were editor configs "
             f"(.vscode/.zed), not Claude settings — excluded, not counted as broken"]
            + ([] if a["managed_settings_present"] else
               ["no enterprise managed-settings.json present, so nothing overrides these"])
        ),
    }
