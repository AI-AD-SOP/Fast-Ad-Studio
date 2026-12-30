"""Health and product claims. Claude lists every claim line in the plan; the person confirms once, in their own command window,
that the brand has approved exactly those words. No clip is made before that. A changed script or list needs a new yes.
The confirmation is a record of the brand's approval, not scientific proof."""
import hashlib
import json
import re
import secrets
import sys
import time

from . import Stop

HINT = re.compile(r"\b(cures?|treats?|heals?|heal(ed|ing)|prevents?|revers(e|es|ed)|lower(s|ed)?|reduc(e|es|ed)|boosts?|supports?|clinical(ly)?|"
                  r"stud(y|ies)|proven|doctors?|cardiologists?|blood pressure|cholesterol|plaque|arter(y|ies)|symptoms?|milligrams?|mg)\b", re.I)


def fingerprint(ad):
    from .plan import squash
    script = squash((ad.dir / "script.txt").read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps([script, ad.plan["claims"]], sort_keys=True).encode()).hexdigest()


def problems(ad):
    """(errors, warnings) of the list itself."""
    listed, lines, err = ad.plan.get("claims"), ad.lines(), []
    if not isinstance(listed, list):
        return ["claims is missing: list every line that makes a health or product claim, or write [] if there is none"], []
    for c in listed:
        if not c.get("id") or c.get("line") not in lines or not c.get("about"):
            err.append(f"claims: each one needs an id, the id of its script line, and about (what is claimed): {c}")
        elif c.get("prohibited"):
            err.append(f"claim {c['id']} (line {c['line']}) is marked prohibited: nothing can clear it. The person asks the team lead for a new script")
    if len({c.get("id") for c in listed}) != len(listed):
        err.append("two claims have the same id")
    known = {c.get("line") for c in listed}
    loose = [i for i, x in lines.items() if i not in known and HINT.search(x["text"])]
    return err, [f"line {i} sounds like a health claim but is not in claims: {lines[i]['text'][:70]!r}" for i in loose]


def cleared(ad):
    return not ad.plan["claims"] or (ad.state["claims"] or {}).get("fingerprint") == fingerprint(ad)


def listing(ad):
    lines = ad.lines()
    return [f"{c['id']} (line {c['line']}, {lines[c['line']]['who']}): \"{lines[c['line']]['text']}\"  Claim: {c['about']}" for c in ad.plan["claims"]]


def clear_all(ad, ask=input):
    """Only the person runs this: it needs a real command window and a typed code."""
    if not sys.stdin.isatty():
        raise Stop("The person runs this themselves in a command window (Guide 1, Step 5). Claude can't.")
    from .plan import problems as plan_problems
    err = plan_problems(ad)[0]
    if err:
        raise Stop("The plan is not ready, so the claims can't be confirmed yet:\n  " + "\n  ".join(err))
    if cleared(ad):
        print("There is nothing to confirm: every claim is already cleared, or the script makes none.")
        return
    seen, code = fingerprint(ad), f"{secrets.randbelow(9000) + 1000}"
    print(f"Claims in {ad.name}:\n")
    for x in listing(ad):
        print("  " + x)
    print("\nBy typing the code you confirm that the EverWell brand has approved these claims, word for word.\n"
          "Is one new, or does it look wrong? Don't type the code. Ask the team lead first.\n")
    if ask(f"Type {code} to confirm: ").strip() != code:
        raise Stop("The code didn't match. Nothing was confirmed.")
    now = type(ad)(ad.name)                              # read again: Claude may have changed the plan while this window waited
    if fingerprint(now) != seen:
        raise Stop("The script or the claims changed while you were reading. Nothing was confirmed; run the command again.")
    now.state["claims"] = {"fingerprint": seen, "at": time.strftime("%Y-%m-%d %H:%M")}
    (now.dir / "claims-confirmation.md").write_text(
        f"# Claims in {now.name}\n\nConfirmed on {now.state['claims']['at']}: the person at the computer confirmed in the command window that the "
        "EverWell brand has approved these claims. This is a record of that confirmation, not scientific proof.\n\n"
        + "\n".join("- " + x for x in listing(now)) + "\n", encoding="utf-8")
    now.save()
    print('Confirmed. Now send Claude: "continue"')
