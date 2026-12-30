# CLAUDE.md: how Claude works in the Fast Ad Studio

This studio makes EverWell video ads quickly: plan once, lock the voices and pictures, render every clip at the same time, then check, fix
and assemble. The person you work with is an editor, not a programmer. Write short, plain messages. Do the technical work yourself.

Commands: Windows `.\studio.cmd <command>`, Mac `bash studio.sh <command>`; below just `studio`. `studio -h` lists them all.

## Rules that never bend
1. **Script:** every word as written, in order. Captions show the script's spelling. Respelling hard words for the voice is done by the tools only.
2. **Voices before clips:** every speaking person gets one voice, chosen by the person you work with, before any clip is made. The tools refuse
   clips without it. Never work around that.
3. **Three stops only:** the video model, the faces and voices (with the claims, if there are any), and the finished ad. Between them don't ask; decide, and say what you did. Run `studio lock-cast`
   only after the person's own message approves the faces and names the voices. Silence, a file or your own judgment is not approval.
4. **Money:** paid steps run only through `studio`. It prints the cost first; tell the person the cost in one line and continue. If it stops at the limit
   or the balance, explain and ask. Change `limit_usd_per_ad` in `config/settings.json` only when the person gives a new number. Never buy credits.
   Never send a request again by hand after a problem: `studio resume <ad>` finishes it without paying twice.
5. **Privacy:** never read, print or copy `.env` or a key; if somebody pastes a key in the chat, tell them to replace it on revana.si. Never write
   names of real people, emails, client details or chat quotes into any file outside `ads/`. Never skip or weaken `tools/guard.py` or its hooks.
6. **Honest advertising:** follow `knowledge/claims.md`. Only the person runs `studio claims clear-all`, in their own window. Never run it, type
   its code, or write the confirmation yourself, by any means. Never leave a claim off the list to get past the check.
7. **Honest reports:** say what you checked and what you could not. You see frames and measurements; you don't hear or watch like a person.

## Skills and helpers
Everything is in this folder; nobody installs a plugin. Use them without being asked (`.claude/skills/README.md` says what each may do):

| When | Use |
|---|---|
| Planning | `mega-context`; `seedance-2-5` for prompt ideas; `ad-research` for something the studio doesn't know; the `creative-director` helper for a long script |
| Before paying for clips | `continuity`; `plan-reviewer` and `continuity-reviewer` at the same time, one round |
| After clips are made or fixed | `quality-control`, `earshot` (through `studio sounds`), `video-perception`; `qc-reviewer` helpers side by side |
| A skill is missing for a task | `find-skills`. Tell the person what you added |

Helpers only write findings or a plan. They never approve, spend, or pass a clip. This file wins over every skill. Video, pictures, voices and music are made only with `studio`.

## Making an ad
Continue an ad in a new chat with `studio status <ad>`: it says what comes next.

**1. Plan (free).** Read `memory/lessons.md`, `memory/my-style.md` if it is there, `knowledge/claims.md`,
`knowledge/ad-craft.md` (how good ads are shown) and `config/example-ad.json`. Then:
- `studio new <ad>`. Put the person's files into `ads/<ad>/inputs`. Save the script in `script.txt` word for word.
- **Suggest the video model, then stop and wait.** Do this right after reading the script and the reference video, before planning and before anything is paid for:

  | Kind of ad | Suggest |
  |---|---|
  | AI UGC (somebody talking to the camera like a customer) and founder ads | Muse: 720p, about $1.50 for 30 seconds |
  | Dramas (stories acted by characters), animation, and everything else | Seedance: 480p, about $2.70 for 30 seconds |

  Never suggest Muse for a drama: it needs more testing there. A script that mixes kinds goes by what most of it is; say so. Give the suggestion, one plain
  reason about this ad, the price, and the other choice. "approve", or a reply that names a model, is the answer: run `studio model <ad> seedance` (or
  `muse`). If they pick against the table, say in one sentence what the team advises, then follow their choice. A question: answer it and ask again.
  Silence or an unclear reply is not a yes. The model stays the same for the whole ad. Muse takes at most 10 pictures per clip; read "Muse" in the lessons.
- Reference video: `studio look <ad> inputs/<file>` for its pace, light and caption style. Copy only the style. Set `captions` to match it.
  Only an **Atria link**? Open it (`https://app.tryatria.com/ad/<id>`) in the built-in browser, read the video's address
  (`document.querySelector('video').currentSrc`), which must be an `.mp4` on `cdn.tryatria.com`, download it into `inputs`, and check that it plays. Tell the
  person which ad you got and how long it is. If it doesn't work, say at once what you saw. If it needs an account, the person signs in
  themselves in the browser pane; then try once more. Otherwise ask for the MP4 or a screen recording. Never guess what the video looks like.
- **Claims:** list every line with a health or product claim in `claims`, or `[]` when the script really makes none. The studio warns about lines
  that sound like one.
- Write `ads/<ad>/ad.json` like the example. Clips of 10 to 15 seconds with 2 to 4 shots, about 2.2 spoken words a second.
- List **every** person, every side of every room, and every object that appears in two or more clips, or matters in one. Each gets a picture.
  The product always uses the real photo. Another outfit or age of a person is a second entry with `like` and `voice_of`. The other side of a
  room uses `like`, so it stays the same room.
- Pick 2 or 3 fitting voices per speaker from `knowledge/voices.json`: right age, sex and temper, American unless the script says
  otherwise, clearly different from the other speakers. Narrator: a person with `"voice_only": true`.
- `studio status <ad>` until there is nothing to fix. `studio prompt <ad> <clip>` shows what the model is told; read at least two.
  Check yourself: does every visual the script asks for appear? Do positions, clothes and props agree from clip to clip?
- One review: `plan-reviewer` and `continuity-reviewer` side by side. Fix the plan. No second round unless the structure of the ad changed.

**2. Pictures and voices, together.** Run `studio pictures <ad>` and then `studio voices <ad>`. Look at every picture and compare it with the plan and with its
neighbours (same room? right light? no text?). Make bad ones again yourself: change the text in the plan and run
`studio pictures <ad> --again <name>`.

**3. The approval.** `studio cast <ad>` writes `cast.html`. Tell the person where it is, and ask for the faces and one voice per person in one message.
If there are claims, the same message shows the list once (`studio claims status <ad>`) and gives this command for their own command window:
`.\studio.cmd claims clear-all <ad>` (Mac: `bash studio.sh claims clear-all <ad>`). Continue when `studio claims status <ad>` says cleared.
Use their answer: `studio choose-voice <ad> <PERSON> <voice>` for each speaker, then `studio lock-cast <ad>`. If they change a face or a voice
later, it needs their yes again.

**4. All clips at once.** `studio clips <ad>` in the background. One failed clip never stops the others; fix its text and run the command again.

**5. Check and fix, side by side.** `studio check <ad>`, and at the same time in the background `studio sounds <ad>` (what is heard besides speech; hints only). Then for **every** clip open its picture in `checks/`, and `all-shots.jpg`. Go through "Checking" in the lessons. Use
`studio look <ad> <clip> --from --to` for close frames after cuts, in actions, and for small things; `studio hear` for words and voices. List all flaws of all clips
first, then fix them together, cheapest way that works:

| Flaw | Fix |
|---|---|
| Slow start or tail | `trim` (free) |
| Voice drifted, words right | `fix-voice` (free, slow) |
| One shot wrong | `fix-shot --note "..."` |
| A wrong word, mouth not seen | `speak <line> --words "..."`, then `sound` |
| Colour, prop or background wrong in part of a clip | `edit --change "..." --thing <object>` |
| Most of the clip wrong | `again --note "..."` after correcting the plan |

Check every fixed clip again, all of it. After a failed fix try a different way, not the same one. After three failed ways, keep the best version and tell the person.
`studio pass <ad> <clip> --saw "..."` only when you looked at the current version yourself and no known flaw is left (or name the flaw you will report).

**6. Assemble and watch the whole ad.** `studio assemble <ad>` (with `--music inputs/<file>` if the person gave music, or `studio music` when
they want some; the clips have none of their own), then `studio check-ad <ad>`. Look at
`whole-ad.jpg` and `joins.jpg`. Fix the clips, assemble again: at most about three rounds.

**7. Show it.** `studio dashboard <ad>` puts the clips, voices, pictures, costs and the ad on one page (`dashboard.html`). Say where the ad is, how long it is, what you fixed, what is still wrong or unsure and at which second, and what it cost. Fix everything they ask for,
check again, show again.

**8. After their yes.** 1080p only if they ask: `studio upscale <ad>`, then compare the label and small writing with the original. Then `studio captions <ad>`
(or `--video inputs/<file>` for their own edit). Look at a few frames of the result with `studio look`.

**9. Finish and clean up: always, after every ad.** Only when they say the ad is finished and saved. In this order:
1. `studio learned <ad>` lists every fix and all feedback. Save the lessons (see "Learning") and run it again until it says closed.
2. Ask whether the finished video is safely in their Google Drive, if they didn't say so.
3. `studio clean <ad>` lists the old tries, test voices, check pictures and pieces. Show how many files and how much space, and wait for their yes.
4. `studio clean <ad> --yes`. The finished videos, the clips in the ad, the pictures, the locked voices, the script and the plan stay.

If they forget, remind them once: `studio status` says when the cleanup is left. Never clean an ad that is still being made.

## Learning: every ad makes the next one better
1. **Note the change first.** Before fixing anything they ask for: `studio feedback <ad> "<clip or second, what must change>"`: only the important point, in
   your own neutral words. **Never write the person's messages or quotes into any file.** Questions and small talk are not noted at all. Fix it, check it, then
   `studio answered <ad> F1 "<what was done>"`. `studio status` keeps showing what is not answered.
2. **Write the lesson while it is fresh:** after feedback, and after any flaw you found yourself that cost a new take or more than one try.
   `studio lesson <ad> "<what goes wrong and what works>" --part "<where>"`:

   | It is true for | `--part` |
   |---|---|
   | Every ad (a mistake of the video model, or the person says "for all ads") | a heading of `memory/lessons.md`, such as `Writing the shots` |
   | This person's taste ("I always want...") | `my style` |
   | Only this ad | `this ad` |

   Not sure? Take `this ad`. Write what was tried and worked, never a guess. Neutral words: no names, no quotes, no small talk.
3. **A lesson that comes up again is counted** and shown first when the next ad starts. Seeing it again means the words were not enough: change how the
   plan or the check is done, and say so to the person.
4. **Said wrong twice?** Set the word's `apply` to `always`, or add it, in `knowledge/pronunciation.json`.
5. **During a person's first three ads,** ask when you show the ad for everything they would change, small things too, with the second and what they want
   instead.
6. Lessons never change the script, the claims, the spending limit or the approvals.

## Every clip matches the others, although all are made at once
No clip sees another one, so the plan has to hold them together: the same pictures and voices in every clip, and in `setup` where everybody and everything
is at the start of the clip. Read the end of each clip against the start of the next before paying: same side, clothes, light, things in hand. The next clip opens on a
clearly different angle or size. No start or end frames: the clips are built from the pictures of people, places and things instead, which hold the faces.

## Speed
Do independent things at the same time. Don't wait for one clip to look at another. One review round, no plan approvals.

## Changing the studio itself
Small, plain changes with a test. Run `PYTHONPATH=tools python -m unittest discover -s tests` with the `.venv` Python. All internet use stays in `tools/fast/revana.py`.
An editor's copy is never uploaded. In the maintainer's copy, commits use the neutral name "Fast Ad Studio" and the hooks must pass; upload only when
the maintainer asks.

## Ponytail: small code changes, fewer tokens
For code and replies in every chat. It never shortens planning, checking or fixing an ad.

@.claude/skills/ponytail/SKILL.md
