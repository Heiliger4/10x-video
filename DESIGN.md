# Design

## Brief (written before generating pictures)

- **Story:** the Ethiopian legend of Kaldi, a young goat herder whose goats dance after eating red berries; he tastes them, brings them to monks, the roasted berries become coffee, and coffee travels from Ethiopia to the world. Full text in [STORY.md](STORY.md).
- **Audience:** Ethiopian families and the diaspora, and coffee lovers abroad who have never heard where coffee comes from.
- **Where they watch:** on a phone, in a social feed (vertical 9:16 is the main cut), shared in family chats; the 16:9 cut is for YouTube.
- **Intent (what they should feel at the end):** proud and curious. Every cup of coffee carries an Ethiopian story, told as a beloved legend, not as verified history.
- **One-line test:** if a viewer can retell "the goats found coffee in Ethiopia" to someone else the next day, the film worked.

## Decisions and why

| Decision | Why |
|---|---|
| Keep the full 253-word narration (150.6 s film) instead of trimming to 90 s | My choice: every scene of the legend matters to them. Trade-off accepted knowingly: the film runs past the 60–90 s target, and feeds may cut attention earlier. To revisit after the radio-cut test. |
| English narration, English subtitles | Reaches the diaspora's children and non-Ethiopian coffee drinkers. |
| An Amharic version with the same pictures, its own timing, and English subtitles burned in | For grandparents and relatives at home, for whom the legend is theirs; English subtitles keep it watchable for the diaspora's children in the same family chat. An Amharic `.srt` is exported beside it. The translation was hand-corrected after the model mixed in other scripts (EXPERIMENTS E13) and still needs a native speaker's check. |
| Calm, unhurried documentary voice (Charon) | Folklore told like a grandparent tells it; measured at 1.75 words/s. |
| Six scenes, 14 shots, each with a stated reason (in `storyboard.json`) | Wide shots to establish place, close-ups for the berries and Kaldi's reactions, a return to Kaldi and the goats at the end so the dancing goats become the motif that closes the film. |
| Cinematic documentary reconstruction, warm natural light, film grain | Matches the "historical folklore documentary" genre; keeps generated people looking like a reconstruction rather than news footage. |
| Fixed character descriptions for Kaldi, the goats and the monk | Consistency comes from what the model is given each time (see ARCHITECTURE.md, prompt building). |
| Slow Ken Burns moves, alternating direction | Gentle motion suits the tone and is the fallback the brief recommends; Wan 2.2 clips can replace individual shots later. |
| Music sparse, krar and strings, D minor (tizita), 76 bpm, ducked under the voice | The voice is the spine; music should support, not compete. Tizita is the mode of Ethiopian songs of memory and longing, which fits a legend retold across generations. The drum comes in only when the goats dance and leaves for the monastery. |
| End card states it is AI-assisted and that Kaldi's story is a legend | Honesty about both how it was made and what is history versus folklore. |

## User test 1 — radio cut (narration + placeholder music, no pictures)

**Status: not run yet.** To run: play `outputs/final/work/mix_en.wav` (narration + score, no pictures; `mix_am.wav` for Amharic listeners) to at least three people from the audience (in person or on Slack). Ask: what is the story about? Where did you lose interest? What would you tell a friend about it?

| Who (role, not name) | Where | What they said | Where attention dropped |
|---|---|---|---|
| _1_ | | | |
| _2_ | | | |
| _3_ | | | |

**What I will change because of it:** _to fill in_

## User test 2 — near-final cut

**Status: not run yet.** Show `outputs/final/film_en_9x16.mp4` (and `film_am_9x16.mp4` to Amharic speakers) on a phone to at least three people from the audience.

| Who | What they said | What changed in `storyboard.json` |
|---|---|---|
| _1_ | | |
| _2_ | | |
| _3_ | | |

## Known weak shots (my own review, before user tests)

| Shot | Problem | Planned fix |
|---|---|---|
| s4_1 | The monk reads as a European monk with a crucifix, not Ethiopian Orthodox | Prompt: Ethiopian Orthodox hand cross, dark skin, highland church, ochre robe |
| s4_3 | Monks' robes came out red instead of ochre | Repeat colour in prompt; try other seeds/provider |
| s5_2 | One member of the "Ethiopian family" doesn't read as Ethiopian | Make the family description explicit and fixed in `characters` |
| s6_2 | Goats stand still instead of dancing, weakening the final callback | Prompt the motion explicitly; best candidate for a Wan 2.2 clip |
