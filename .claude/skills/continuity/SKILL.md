---
name: continuity
description: Make clips match although all of them are rendered at the same time - same faces, voices, rooms, clothes, light, props and positions, and natural cuts at every join. Use while planning, before paying for clips, when two clips don't fit together, and after a clip was made again.
---

# Clips that match

No clip sees another one. What must match has to be in the plan before anything is paid for.

**Before the clips are made**
1. **Pictures:** everything seen in two or more clips has one picture: every person (and each other outfit or age), every side of every room, every prop, the product.
2. **Voices:** everybody who speaks has one locked voice.
3. **Read each join in the plan,** the end of one clip against the start of the next:

   | Same moment goes on | Another time or place |
   |---|---|
   | Same side of the picture, seat, clothes, light, things in hand | A change the viewer notices at once: light, clothes, place |
   | The next clip starts after the movement is finished; nothing happens twice | Say in `setup` what is different |

   Always: another angle or another size on the first shot. Never the same framing on both sides of a join.
4. **Write it into `setup`** of both clips: who sits or stands where, on which side, what lies where, which light.
5. **Second look:** the `continuity-reviewer` agent, at the same time as `plan-reviewer`.

**After the clips are made**
6. `studio check <ad>` puts all shots side by side in `checks/all-shots.jpg`. Go through it row by row: hair, glasses, clothes, walls, windows, light, things on the table.
7. When two clips disagree, keep the one that follows the plan and the pictures, and fix the other. Smallest fix first (`quality-control`).
8. A room or prop came out well in one clip and wrong in another? `studio frame <ad> <clip> <second> <name>` saves that picture. Use it as `file` of the place or thing, run
   `studio pictures`, and make the wrong clip or shot again. Take a frame without people and without writing.
9. After assembling, look at `checks/joins.jpg`: the last picture before and the first after every join.

A clip that was made again needs the check with **both** neighbours again. Never say something matches when you could not see it: say so instead.
