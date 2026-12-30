# Guide 2: Make an ad

First time? Set up your computer first: [Windows](GUIDE_1_SET_UP_WINDOWS.md) or [Mac](GUIDE_1_SET_UP_MAC.md).

**The whole job:** start → pick the video model → approve the faces and voices → Claude makes the whole ad → watch it → captions → finish.

**You need:**
- [ ] The **final script**. Claude never changes the words.
- [ ] A **reference video**: an ad with the look you want. Only its style is copied, not its story. Can't download it from Atria? The
      **Atria link** is enough: Claude tries to get the video itself, and tells you if it can't.

## Step 1. Start
1. In the Claude app, open the **Code** tab, then your project folder.
2. Start a **new chat** (one chat per ad) and attach the script and the reference video.
3. Send this, with your own ad name:

> Make a new EverWell Black ad called **[ad name]**. The script and the reference video are attached. Follow the steps in
> CLAUDE.md, and stop only for the video model, the faces and voices, and when the ad is finished.

If the script has several hooks, say which one to use.

## Step 2. Pick the video model
Claude reads your script, suggests a video model, and says why and what it costs. **It makes nothing and spends nothing until you answer.**

- **Agree?** Send `approve`
- **Want the other one?** Send *"Use Muse"* or *"Use Seedance"*

| Kind of ad | Model for now |
|---|---|
| AI UGC and founder ads | **Muse** |
| Dramas (stories with characters) and everything else | **Seedance** |

Don't use Muse for dramas yet: it needs more testing there. The team lead tells you when this changes. If Claude asks for permission to set
the model, click **Allow**.

**What happens next:** Claude plans the ad. Then it makes a picture of every character, room and important object, and two or three
voices for everybody who speaks.

## Step 3. Approve the faces and the voices
Claude tells you when the page `ads/[ad name]/cast.html` is ready. Double-click it. It opens in your browser.

- [ ] Look at each face: age, body, hair and clothes
- [ ] Play every voice and pick **one per character**

Then answer in one message:

- **Good?** *"The faces are approved. Anna: Bella. Dan: Brian."*
- **Not good?** Say what to change: *"Make the grandmother older and give her grey hair. Give Dan deeper voices to choose from."*

If Claude asks for permission to lock the cast, click **Allow**.

**Take your time here.** Every clip copies these faces and voices, so a mistake now means making clips again. The studio makes no clip until
every voice is chosen.

### Does the script make health claims?
Then Claude lists them in the same message and gives you one command:

1. Open the command window (Guide 1, Step 5 shows how) and run the command.
2. Read the list. If it is right, type the code it shows.
3. Send Claude *"continue"*.

The claims in approved EverWell scripts are already cleared with the brand. **Is a claim new, or does it look wrong?** Don't type the
code. Ask the team lead first. The studio makes no clip until the claims are confirmed.

## Step 4. Wait
Claude makes all the clips at the same time. Then it checks every one, fixes what is wrong, puts the ad together, and watches it
again. Keep the computer on and awake. You don't have to do anything.

**You should see:** a message that the ad is ready, what Claude fixed, and anything it could not fix.

## Step 5. Watch the ad
It is in `ads/[ad name]/final`. Everything on one page: open `dashboard.html` in the same ad folder. Watch it once with sound and once looking only at the picture:

- [ ] Every word of the script is there and said correctly
- [ ] Voices, faces, hair, clothes and rooms match from start to end
- [ ] Hands, objects and movement look real
- [ ] The product looks like the real bag

Then reply:

- **All good?** Say *"The ad is approved."*
- **Needs fixes?** Send them **all in one message**, with the time and what you want: *"At 0:12 her jacket turns blue. Keep it red. At 0:41 he says
  the name wrong."* Claude fixes those parts and shows you the ad again.

### Teach Claude your style
Claude already knows the common mistakes from past ads. It still has to learn how **you** like things, so your feedback on the
first few videos matters most:

- **Say everything** you would fix or change. Don't let small things slide.
- **Be specific:** what is wrong, at what second, and what you want instead.
- **Is it true for all your ads?** Say so: *"I always want faster cuts in the first 5 seconds. Remember that for all my ads."*

Claude notes the important points in its own words (never your messages), remembers what it had to fix, and turns both into lessons. It reads them before your next ad, so each ad
should need fewer fixes than the last one.

## Step 6. Get your captions
**No other changes?** Send: *"Add the captions."*

**Want music?** Ask Claude: *"Add calm piano music."* Or put your own file into the ad's `inputs` folder and say so.

**Want to trim or add music yourself first?** Use CapCut or another app. The separate clips are in `ads/[ad name]/clips`. Don't add captions
there. Put your exported video into `ads/[ad name]/inputs` and send: *"Caption the video in the inputs folder."*

Claude saves a new video with `- captions` in its name. Watch it once and check the spelling.

Need 1080p? Ask **before** the captions: *"Upscale the ad to 1080p, then add the captions."* This costs credits.

## Step 7. Finish
1. Save the final video to your Google Drive.
2. Tell Claude: *"The ad is finished and saved. Save what you learned and clean up."*
3. Claude writes down the lessons, then shows what it will delete and asks first. Say yes once your video is safely in Drive.

| Deleted | Kept |
|---|---|
| Old tries, test voices, check pictures and half-finished pieces | The finished videos, the clips in the ad, the faces, rooms and voices, the script and the plan |

Do this after **every** ad. Otherwise your computer fills up, and the next ad misses the new lessons.

## Want to do it differently?
These steps are the normal way, not a strict rule. Tell Claude what you want to change, for this ad or for all your ads.

## If something goes wrong
| Problem | Send this |
|---|---|
| You closed the app | Open a new chat: *"Continue the [ad name] ad."* Everything is saved, and nothing is paid for twice. |
| A voice sounds different in one place | *"At 0:23 Dan's voice sounds different. Put his locked voice back."* |
| One word sounds wrong | Say who, at what second, and what it should sound like. Claude can fix just that part. |
| Claude stops because of the spending limit | Decide if this ad may cost more, then say the new limit: *"The spending limit is $100 per ad."* |
| Claude stops because of a health claim | *"Give me the clear-all command for the claims."* Run it, read the list and type the code. Don't change the script. If a claim is new or looks wrong, ask the team lead first. |
| Claude can't open the Atria link | Sign in to Atria in Claude's browser pane if it asks, or attach the MP4 or a screen recording. |
| It seems stuck | *"Check the status and resume. Don't start anything twice."* |
| The same mistake keeps coming back | *"Stop. Explain why this keeps failing and give me two different ways to fix it."* |
| Claude says you hit your usage limit | Wait until the time it shows, then: *"Continue the [ad name] ad."* If it keeps happening on EverWell work, tell the team lead. |
| You want to know the cost | *"How much has this ad cost so far?"* |

## Three rules
1. **Never put your key in the chat,** in a screenshot or on GitHub.
2. **Never ask for pictures that promise a medical result.** Use only the approved script.
3. **Check the faces and voices carefully before you approve them.** Every clip copies them.
