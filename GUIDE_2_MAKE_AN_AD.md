# Guide 2: Make an ad

First time? Set up your computer first: [Windows](GUIDE_1_SET_UP_WINDOWS.md) or [Mac](GUIDE_1_SET_UP_MAC.md).

**The whole job:** start → approve the faces and voices → Claude makes the whole ad → watch it → captions → finish.

**You need:**
- [ ] The **final script**. Claude never changes the words.
- [ ] A **reference video**: an ad with the look you want. Only its style is copied, not its story.

## Step 1. Start
1. In the Claude app, open the **Code** tab, then your project folder.
2. Start a **new chat** (one chat per ad) and attach the script and the reference video.
3. Send this, with your own ad name:

> Make a new EverWell Black ad called **[ad name]**. The script and the reference video are attached. Follow the steps in CLAUDE.md, and stop only
> for the faces and voices, and when the ad is finished.

If the script has several hooks, say which one to use.

**What happens next:** Claude plans the ad. Then it makes a picture of every character, room and important object, and two or three
voices for everybody who speaks.

## Step 2. Approve the faces and the voices
Claude tells you when the page `ads/[ad name]/cast.html` is ready. Double-click it. It opens in your browser.

- [ ] Look at each face: age, body, hair and clothes
- [ ] Play every voice and pick **one per character**

Then answer in one message:

- **Good?** *"The faces are approved. Anna: Bella. Dan: Brian."*
- **Not good?** Say what to change: *"Make the grandmother older and give her grey hair. Give Dan deeper voices to choose from."*

If Claude asks for permission to lock the cast, click **Allow**.

**Take your time here.** Every clip copies these faces and voices, so a mistake now means making clips again. The studio makes no clip until
every voice is chosen.

## Step 3. Wait
Claude makes all the clips at the same time. Then it checks every one, fixes what is wrong, puts the ad together, and watches it
again. Keep the computer on and awake. You don't have to do anything.

**You should see:** a message that the ad is ready, what Claude fixed, and anything it could not fix.

## Step 4. Watch the ad
It is in `ads/[ad name]/final`. Watch it once with sound and once looking only at the picture:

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

## Step 5. Get your captions
**No other changes?** Send: *"Add the captions."*

**Want to trim or add music yourself first?** Use CapCut or another app. The separate clips are in `ads/[ad name]/clips`. Don't add captions
there. Put your exported video into `ads/[ad name]/inputs` and send: *"Caption the video in the inputs folder."*

Claude saves a new video with `- captions` in its name. Watch it once and check the spelling.

Need 1080p? Ask **before** the captions: *"Upscale the ad to 1080p, then add the captions."* This costs credits.

## Step 6. Finish
1. Save the final video to your Google Drive.
2. Tell Claude: *"The ad is finished and saved. Save what you learned and clean up."*
3. Claude shows what it will delete and asks first. Say yes once your video is safely in Drive.

## If something goes wrong
| Problem | Send this |
|---|---|
| You closed the app | Open a new chat: *"Continue the [ad name] ad."* Everything is saved, and nothing is paid for twice. |
| A voice sounds different in one place | *"At 0:23 Dan's voice sounds different. Put his locked voice back."* |
| One word sounds wrong | Say who, at what second, and what it should sound like. Claude can fix just that part. |
| Claude stops because of the spending limit | Decide if this ad may cost more, then say the new limit: *"The spending limit is $100 per ad."* |
| Claude says a claim is new or looks wrong | Ask the team lead. Don't change the script yourself. |
| It seems stuck | *"Check the status and resume. Don't start anything twice."* |
| The same mistake keeps coming back | *"Stop. Explain why this keeps failing and give me two different ways to fix it."* |
| Claude says you hit your usage limit | Wait until the time it shows, then: *"Continue the [ad name] ad."* |
| You want to know the cost | *"How much has this ad cost so far?"* |

## Three rules
1. **Never put your key in the chat,** in a screenshot or on GitHub.
2. **Never ask for pictures that promise a medical result.** Use only the approved script.
3. **Check the faces and voices carefully before you approve them.** Every clip copies them.
