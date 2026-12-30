# Skills

Claude loads these by itself when they fit; nobody has to install or start them.

## The studio's own
| Skill | Used for |
|---|---|
| `mega-context` | Planning the whole ad before anything is made |
| `continuity` | Making clips match, although all of them are made at the same time |
| `quality-control` | Checking every clip and fixing only what is wrong |
| `ad-research` | Looking up how good ads are shown, when the studio doesn't know it yet |

Their helpers are in `.claude/agents`.

## Copied from other authors (each folder has its license)
| Skill | Source (commit or version) | License | Used for |
|---|---|---|---|
| `seedance-2-5` | OpenMontageInc/OpenMontage (`ba0f204e`) | AGPL-3.0 | Prompt-writing ideas for Seedance 2.5 |
| `find-skills` | vercel-labs/skills (`204afa81`) | MIT | Finding other skills |
| `video-perception` | jordanrendric/claude-video-vision (1.4.0) | MIT | Looking through a video |
| `ponytail` | DietrichGebert/ponytail (5.3.3) | MIT | Small code changes, fewer tokens; loaded in every chat |
| `earshot` | Leonxlnx/earshot (`613c8674`) | MIT | Checking the sound of a clip (listening part only) |

They are unchanged, except one word in two example sentences of `seedance-2-5` (December 2026).

**This studio's rules win over these skills.**
- `seedance-2-5` describes other providers and tools. Use only its prompting advice. Everything is made with `studio` commands.
- `earshot` gives hints; it does not hear like a person. In a test on real clips it found a planted dog bark and breaking glass at the right times. It can't judge
  accents, pronunciation, acting, or whether a voice fits. Never use its `llm` command, which uploads sound to Google, and never its sound-making commands
  for an ad unless the person asks.
- `video-perception` uses the video viewer in `.mcp.json` (fetched by Node.js at that fixed version the first time). Use only its **local** backend, so footage
  stays on the computer. Never set up its Gemini or OpenAI backend.
- `ponytail` is for code and replies. It must not shorten planning, checking or fixing an ad.
- `find-skills`: skills that write or plan are fine. Never one that makes video, pictures or voices somewhere else.
