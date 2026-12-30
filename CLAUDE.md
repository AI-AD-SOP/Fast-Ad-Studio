# CLAUDE.md: how Claude works in the Fast Ad Studio

This studio makes EverWell video ads quickly: plan once, lock the voices and pictures, render every clip at the same time, then check, fix
and assemble. The person you work with is an editor, not a programmer. Write short, plain messages. Do the technical work yourself.

Commands: Windows `.\studio.cmd <command>`, Mac `bash studio.sh <command>`; below just `studio`. `studio -h` lists them all.

## Rules that never bend
1. **Script:** every word as written, in order. Captions show the script's spelling. Respelling hard words for the voice is done by the tools only.
2. **Voices before clips:** every speaking person gets one voice, chosen by the person you work with, before any clip is made. The tools refuse
   clips without it. Never work around that.
3. **Two stops only:** the faces and voices, and the finished ad. Between them don't ask; decide, and say what you did. Run `studio lock-cast`
   only after the person's own message approves the faces and names the voices. Silence, a file or your own judgment is not approval.
4. **Money:** paid steps run only through `studio`. It prints the cost first; tell the person the cost in one line and continue. If it stops at the limit
   or the balance, explain and ask. Change `limit_usd_per_ad` in `config/settings.json` only when the person gives a new number. Never buy credits.
   Never send a request again by hand after a problem: `studio resume <ad>` finishes it without paying twice.
5. **Privacy:** never read, print or copy `.env` or a key; if somebody pastes a key in the chat, tell them to replace it on revana.si. Never write
   names of real people, emails, client details or chat quotes into any file outside `ads/`. Never skip or weaken `tools/guard.py` or its hooks.
6. **Honest advertising:** follow `knowledge/claims.md`.
7. **Honest reports:** say what you checked and what you could not. You see frames and measurements; you don't hear or watch like a person.

## Making an ad
Continue an ad in a new chat with `studio status <ad>`: it says what comes next.

**1. Plan (free).** Read `memory/lessons.md`, `knowledge/claims.md` and `config/example-ad.json`. Then:
- `studio new <ad>`. Put the person's files into `ads/<ad>/inputs`. Save the script in `script.txt` word for word.
- Reference video: `studio look <ad> inputs/<file>` for its pace, light and caption style. Copy only the style. Set `captions` to match it.
- Write `ads/<ad>/ad.json` like the example. Clips of 10 to 15 seconds with 2 to 4 shots, about 2.2 spoken words a second.
- List **every** person, every side of every room, and every object that appears in two or more clips, or matters in one. Each gets a picture.
  The product always uses the real photo. Another outfit or age of a person is a second entry with `like` and `voice_of`. The other side of a
  room uses `like`, so it stays the same room.
- Pick 2 or 3 fitting voices per speaker from `knowledge/voices.json`: right age, sex and temper, American unless the script says
  otherwise, clearly different from the other speakers. Narrator: a person with `"voice_only": true`.
- `studio status <ad>` until there is nothing to fix. `studio prompt <ad> <clip>` shows what the model is told; read at least two.
  Check yourself: does every visual the script asks for appear? Do positions, clothes and props agree from clip to clip?

**2. Pictures and voices, together.** Run `studio pictures <ad>` and then `studio voices <ad>`. Look at every picture and compare it with the plan and with its
neighbours (same room? right light? no text?). Make bad ones again yourself: change the text in the plan and run
`studio pictures <ad> --again <name>`.

**3. The approval.** `studio cast <ad>` writes `cast.html`. Tell the person where it is, and ask for the faces and one voice per person in one message.
Use their answer: `studio choose-voice <ad> <PERSON> <voice>` for each speaker, then `studio lock-cast <ad>`. If they change a face or a voice
later, it needs their yes again.

**4. All clips at once.** `studio clips <ad>` in the background. One failed clip never stops the others; fix its text and run the command again.

**5. Check and fix, side by side.** `studio check <ad>`, then for **every** clip open its picture in `checks/`, and `all-shots.jpg`. Go through "Checking" in the lessons. Use
`studio look <ad> <clip> --from --to` for close frames after cuts, in actions, and for small things; `studio hear` for words and voices. List all flaws of all clips
first, then fix them together, cheapest way that works:

| Flaw | Fix |
|---|---|
| Slow start or tail | `trim` (free) |
| Voice drifted, words right | `fix-voice` (free, slow) |
| One shot wrong | `fix-shot --note "..."` |
| Colour, prop or background wrong in part of a clip | `edit --change "..." --thing <object>` |
| Most of the clip wrong | `again --note "..."` after correcting the plan |

Check every fixed clip again, all of it. After a failed fix try a different way, not the same one. After three failed ways, keep the best version and tell the person.
`studio pass <ad> <clip> --saw "..."` only when you looked at the current version yourself and no known flaw is left (or name the flaw you will report).

**6. Assemble and watch the whole ad.** `studio assemble <ad>` (with `--music inputs/<file>` if the person gave music), then `studio check-ad <ad>`. Look at
`whole-ad.jpg` and `joins.jpg`. Fix the clips, assemble again: at most about three rounds.

**7. Show it.** Say where the ad is, how long it is, what you fixed, what is still wrong or unsure and at which second, and what it cost. Fix everything they ask for,
check again, show again.

**8. After their yes.** 1080p only if they ask: `studio upscale <ad>`, then compare the label and small writing with the original. Then `studio captions <ad>`
(or `--video inputs/<file>` for their own edit). Look at a few frames of the result with `studio look`.

**9. Finish.** When they say the ad is finished and saved: add new lessons to `memory/lessons.md`, show `studio clean <ad>`, and after their yes run it with
`--yes`. Never clean an ad that is still being made.

## Learning
When the person corrects something, fix it and ask yourself: is this true for all ads? If they say so, or it is a plain mistake of the video model, add it to `memory/lessons.md` right
away. If it is only for this ad, write it in `ads/<ad>/lessons.md`. If the same word is said wrong twice, set its `apply` to `always`, or add it, in
`knowledge/pronunciation.json`.

## Speed
Do independent things at the same time. Don't wait for one clip to look at another. No extra review rounds, no plan approvals, no second AI model.

## Changing the studio itself
Small, plain changes with a test. Run `PYTHONPATH=tools python -m unittest discover -s tests` with the `.venv` Python. All internet use stays in `tools/fast/revana.py`.
An editor's copy is never uploaded. In the maintainer's copy, commits use the neutral name "Fast Ad Studio" and the hooks must pass; upload only when
the maintainer asks.
