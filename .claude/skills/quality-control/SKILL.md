---
name: quality-control
description: Check every clip of an ad and the assembled ad - words, voices, sounds, faces, hands, rooms, props, product, joins - and fix only what is wrong, cheapest way first. Use after clips are made, after every fix, before showing the ad, and to study a reference ad.
---

# Checking and fixing

1. **Measure all clips at once (free):** `studio check <ad>` (words against the script, voices against the locked ones, cuts, black or still pictures) and, in the background,
   `studio sounds <ad>` (what is heard besides speech, about a minute per clip). A sound label is a hint: look and listen at that second with `studio look` and
   `studio hear`. If the sound checker is missing, say that the sounds were not checked.
2. **Look at every clip:** its picture in `checks/`, and `all-shots.jpg`. Go through "Checking" in `memory/lessons.md`. For a closer look: `studio look <ad> <clip> --from --to`,
   or the `video-perception` tools with the local backend.
3. **Independent eyes:** for ads with more than about four clips start `qc-reviewer` agents side by side, three or four clips each, while you look yourself. Their findings are
   hints until you saw the flaw in the frames.
4. **List all flaws of all clips, then fix them together,** cheapest way that works:
   free (`trim`, `back`, `fix-voice`, `sound`) → one shot (`fix-shot`) → a part of the picture (`edit`) → the whole clip (`again`).
   A wrong word where the mouth is not seen: `studio speak <ad> <line> --words "..."`, then `studio sound`. Say the cost in one line before paid fixes.
5. **Check every fixed clip again,** all of it, with both neighbours. A failed fix is not repeated: change the way. After three failed ways keep the best version and tell the person.
6. `studio pass <ad> <clip> --saw "..."` only for a version you looked at yourself.
7. **The whole ad:** `studio assemble <ad>`, `studio check-ad <ad>`, then `whole-ad.jpg` and `joins.jpg`.
8. **Tell the person** what was measured, what you only saw in frames, what you fixed, and what needs their ears and eyes, with the second.
9. **Learn:** a flaw that cost a new take or several tries becomes a lesson (`studio lesson`).

**A hard word is said wrong:** set its `apply` in `knowledge/pronunciation.json`, make the smallest part again; after two failed takes use another spelling there. The transcript may show the
respelling: that alone is not a mistake.

**A reference ad:** `studio look <ad> inputs/<file>` for pace, light, sizes of shots and caption style. Never copy its story, words, characters or claims, and never call it successful without numbers.
