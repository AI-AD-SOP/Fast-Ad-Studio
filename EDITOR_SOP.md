# Editor SOP: rules, costs and help

To make ads you only need the guides: set up your computer once ([Windows](GUIDE_1_SET_UP_WINDOWS.md) or
[Mac](GUIDE_1_SET_UP_MAC.md)), then [make an ad](GUIDE_2_MAKE_AN_AD.md). This page is for looking things up.

## Rules
1. **Keys stay private.** Everybody uses their own key and types it in themselves. Never put one in the chat, a screenshot or GitHub, and never send
   your project folder to anyone: your key is inside it. Somebody needs the project? Send them the [project page](https://github.com/AI-AD-SOP/Fast-Ad-Studio). Did a key get out? Delete it on
   revana.si at once and make a new one.
2. **Finish the script first.** If a line must change later, get a new final script.
3. **Health claims:** use only the approved script. Never ask for visuals that promise a medical result. The claims in approved EverWell
   scripts are already cleared with the brand: Claude gives you one command to confirm them. Is one new, or does it look wrong? Ask the
   team lead first.
4. **Video model, faces and voices first.** Approve the model Claude suggests, or name the other one. Pick one voice per character and approve the faces before any clip is made.
5. **One ad per chat, one chat at a time.** It also saves your Claude usage.
6. **EverWell work only.** Don't use the team's Claude for personal projects or other clients.
7. **Don't share your Claude login** with anyone.
8. **All video is made through Revana,** with this studio's own commands.

## Which video model
Claude suggests one for each ad and waits for your answer before it makes anything.

| Model | Use it for | Makes | 30 seconds cost about |
|---|---|---|---|
| **Seedance** | Dramas and everything else | 480p | $2.70 |
| **Muse** | AI UGC and founder ads. Not dramas yet: it needs more testing there. | 720p | $1.50 |

One ad uses one model from start to end. The final video can be upscaled to 1080p either way.

## Cost
Prices from December 2026, paid from your Revana credits:

| What | About |
|---|---|
| Video with Seedance | $0.09 per second, so $16 for a 3-minute ad without fixes |
| Video with Muse | $0.05 per second, so $9 for a 3-minute ad without fixes |
| A picture of a person, room or object | $0.04 |
| A voice to choose from | $0.04 |
| Making one shot again | $0.40 to $0.70 |
| Music (two tracks to choose from) | $0.06 |
| Separating voice and music | $0.07 |
| 1080p version | $0.015 per second, so $3 for a 3-minute ad |

Checking, voice repairs, putting the ad together and captions are free. Claude shows the cost before each paid step, then continues. It
stops when an ad would go over its limit of **$75**. You can change that: *"The spending limit is $100 per ad."*

## Your files are private
Scripts, faces, voices and videos stay in the `ads` folder on your computer. They are not uploaded to GitHub. Making a clip sends its pictures,
voice samples and lines to Revana. Your key is in a file called `.env` on your computer; don't open, copy or send it.

## If something goes wrong
Each guide ends with a help table. Also:

| What you see | What to do |
|---|---|
| Claude stops because of a health claim | Run `.\studio.cmd claims clear-all [ad name]` in PowerShell (Mac: `bash studio.sh claims clear-all [ad name]`), read the list, and type the code it shows. Then send Claude: *"continue"*. |
| You can't download a video from Atria | Send Claude the Atria link. It tries to get the video itself, and tells you if it can't. |
| The Revana key is missing or refused | Repeat Guide 1, Step 5. |
| The Revana balance is too low | Add credits to your Revana account. |

## Getting a newer version
**Your copy never changes by itself.** To get the newest version:

1. Finish the ad you are working on first.
2. Download the ZIP again from the [project page](https://github.com/AI-AD-SOP/Fast-Ad-Studio) (green **Code** button) and unzip it into a **new** folder, for example `Fast-Ad-Studio-2`. Never unzip it over the old folder.
3. Do Guide 1 again in the new folder, from Step 3, including your key.
4. Ask Claude to bring over your own lessons and your style from the old folder's `memory` folder.
5. Keep the old folder. Your earlier ads live there.

You can change your own copy: ask Claude. Nobody else's copy changes, and nothing you change reaches GitHub. If a change would help everyone,
tell the team lead.

---

## Setup checklist for Claude
For Claude, when an editor asks to set up a computer. Installing the items below is authorized; nothing else is. Skip what is already there.
Never read or write `.env`; the editor saves the key themselves (Guide 1, Step 5).

**Windows**
1. `winget install --id Python.Python.3.12 --exact --scope user`, `winget install --id Git.Git --exact`,
   `winget install --id Gyan.FFmpeg --exact`, `winget install --id OpenJS.NodeJS.LTS --exact`. If a new command is not found, ask the editor to restart the Claude app.
2. In the background: `py -3.12 tools/setup.py`

**Mac** (Apple chip)
1. Homebrew must be there: `/opt/homebrew/bin/brew`. If not, the editor does the Homebrew part of Guide 1, Step 4 themselves, because it
   needs their password.
2. `brew install python@3.12 git node ffmpeg-full`, then `brew unlink ffmpeg` (an error is fine) and `brew link --force --overwrite ffmpeg-full`. The
   regular FFmpeg on Homebrew can't write captions.
3. In the background: `/opt/homebrew/bin/python3.12 tools/setup.py`

**Both**
1. Run `studio ready` (Windows `.\studio.cmd ready`, Mac `bash studio.sh ready`). It lists what is ready and what is missing, and costs nothing.
   The key is missing until the editor has done Step 5.
2. Skills and helpers are in `.claude`, and the video viewer is in `.mcp.json`: the editor installs no plugins. Check that the `claude-video-vision` tools are
   loaded. If not, ask the editor to restart the Claude app and allow the project's tool server. Then call `video_configure` with backend `local`,
   so footage never leaves the computer.
3. If the folder was cloned with git, run `git remote remove origin`, so nothing can be uploaded from an editor's computer.
4. Report in plain language what is ready and what the editor still has to do.
