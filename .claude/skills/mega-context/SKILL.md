---
name: mega-context
description: Plan a whole ad before anything is made - script, people, voices, places, things, positions, clips and shots - so that all clips can be rendered at the same time and still match. Use when a new ad starts, when its plan has to change, or when planning was interrupted.
---

# Planning the whole ad

All clips are rendered together, so the plan is the only thing that holds them together. It is `ads/<ad>/ad.json`; `config/example-ad.json` shows the
form. Planning is free. `studio status <ad>` says what is missing and where to continue.

1. **Read:** the script twice, `memory/lessons.md`, `memory/my-style.md` if it is there, `knowledge/claims.md`, `knowledge/ad-craft.md`, and for
   Seedance the prompting part of the `seedance-2-5` skill. Something the studio doesn't know about this kind of ad? Use `ad-research`, one question.
2. **The video model is agreed first** (`CLAUDE.md`, step 1). Nothing is planned in detail before the answer.
3. **Write the plan** yourself, or give it to the `creative-director` agent for a long script (over about 90 seconds). One author only.
4. **Free checks:** `studio status <ad>` until there is nothing to fix. Never change the script to get past a check.
5. **One review, both at the same time:** `plan-reviewer` (story, pictures, honesty) and `continuity-reviewer` (does every clip match its neighbours). Give each only the
   ad's name. Fix what is right about their findings in the plan. No second round, unless a finding made you change the structure of the ad.
6. **Read two prompts** as the video model gets them: `studio prompt <ad> <clip>`. Is every visual of the script there? Is anything said that is only true later?
7. Go on with the pictures and voices. The person doesn't approve the plan.

**Hard words:** put ingredients, drug names and abbreviations on shots where the speaker's mouth is not seen, so a wrong take is easy to fix.
