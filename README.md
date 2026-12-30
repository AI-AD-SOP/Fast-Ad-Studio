# Fast Ad Studio

A fast way of making EverWell ads for the whole team, running right inside Claude. You bring the final script and a reference video.
You approve the characters and their voices once. Then Claude makes all the clips at the same time, checks and fixes them, puts the ad
together, and shows you the finished video.

## Start here
1. **Set up your computer (once):** [Windows](GUIDE_1_SET_UP_WINDOWS.md) or [Mac](GUIDE_1_SET_UP_MAC.md) (M1 or newer)
2. **[Make an ad](GUIDE_2_MAKE_AN_AD.md)** (every time)

Those two guides are all you need. The other files and folders are for Claude.

## What you need
- Your seat on the company's **Claude Team plan** (the team lead sends the invite; you don't pay for it)
- A **Revana account** with credits, and its API key

## Good to know
- **You stop only three times:** to approve the video model, to approve the faces and voices, and to watch the finished ad.
- **Every character's voice is chosen before any clip is made.** The studio refuses to make clips until then.
- **Give Claude feedback, especially on your first few videos.** It is the most important part:
  [how to do it](GUIDE_2_MAKE_AN_AD.md#teach-claude-your-style).
- **EverWell work only.** The [team rules](EDITOR_SOP.md#rules) are short.
- **Health claims are confirmed first.** Claude lists them and you confirm them with one command.
- **It gets better with every ad.** Your feedback and every fix become lessons that Claude reads before the next ad.
- **Skills and plugins are included.** You don't install any.
- **Keep your key private.** Never put it in the chat, a screenshot or GitHub.
- **Rules, costs, and how to get a newer version:** [EDITOR_SOP.md](EDITOR_SOP.md)

<details>
<summary>For whoever maintains the system</summary>

**This project is public: everybody can read and copy it, and only the owner can change it.** Don't add editors as collaborators: on a personal GitHub
account a collaborator can change files. Editors download the ZIP and work in their own copy. Strangers can suggest changes (a "pull request"); never accept one
you didn't ask for. After an ad, ask Claude to upload the new lessons, then tell the team when they should download the new version.

| Where | What |
|---|---|
| `CLAUDE.md` | The rules and the steps Claude follows in every chat |
| `memory/lessons.md` | Lessons from past ads. It grows with every ad |
| `knowledge/` | Product photo, pronunciation, voices, honest-advertising rules, research on good ads |
| `config/settings.json` | Spending limit per ad, video model, caption font |
| `config/example-ad.json` | What a plan looks like |
| `.claude/skills/`, `.claude/agents/`, `.mcp.json` | Skills, helpers and the video viewer. They load by themselves |
| `tools/fast/` | The software. `tools/fast/revana.py` is the only file that uses the internet |
| `tools/guard.py` | The privacy check: no keys and no personal information on GitHub |
| `tests/` | `python -m unittest discover -s tests` (no internet, no credits) |
| `ads/`, `models/`, `.env`, `private-words.txt` | Private to each computer; never uploaded |

**Upload only through Claude, never by dragging files onto the GitHub website:** that skips the privacy check on your computer, and GitHub's own check
only runs after the file is already there. The ZIP for editors always comes from the green **Code** button, never from somebody's own folder.

**Before you upload a change:** run `tools/setup.py` once in your copy. It turns on the privacy check, which runs by itself before every
save and every upload, and it saves under the neutral name "Fast Ad Studio". Put names that must never appear online in `private-words.txt`, one per
line; that file stays on your computer. GitHub runs the check again after each upload.

</details>
