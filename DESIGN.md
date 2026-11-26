# Design

## Brief (written before generating pictures)

- **Story:** the Ethiopian legend of Kalid, a young goat herder whose goats dance after eating red berries; he tastes them, brings them to monks, the roasted berries become coffee, and coffee travels from Ethiopia to the world. Full text in [STORY.md](STORY.md).
- **Audience:** Ethiopian families and the diaspora, and coffee lovers abroad who have never heard where coffee comes from.
- **Where they watch:** on a phone, in a social feed (vertical 9:16 is the main cut), shared in family chats; the 16:9 cut is for YouTube.
- **Intent (what they should feel at the end):** proud and curious. Every cup of coffee carries an Ethiopian story, told as a beloved legend, not as verified history.
- **One-line test:** if a viewer can retell "the goats found coffee in Ethiopia" to someone else the next day, the film worked.

## Decisions and why

| Decision | Why |
|---|---|
| Keep the full 253-word narration (150.6 s film) instead of trimming to 90 s | My choice: every scene of the legend matters to them. Trade-off accepted knowingly: the film runs past the 60–90 s target, and feeds may cut attention earlier. To revisit after the radio-cut test. |
| English narration, English subtitles | Reaches the diaspora's children and non-Ethiopian coffee drinkers. |
| An Amharic version with the same pictures, its own timing, and Amharic subtitles burned in | For grandparents and relatives at home, for whom the legend is theirs. I first burned English subtitles into the Amharic film so the diaspora's children could follow; on review this was not good (Amharic listeners read one language and hear another), so the film now carries Amharic subtitles, and the English text for the same timing is a separate `.srt` (`subtitles_am_en.srt`). The translation was hand-corrected after the model mixed in other scripts (EXPERIMENTS E13) and still needs a native speaker's check. |
| Calm, unhurried documentary voice (Charon) | Folklore told like a grandparent tells it; measured at 1.75 words/s. |
| Six scenes, 14 shots, each with a stated reason (in `storyboard.json`) | Wide shots to establish place, close-ups for the berries and Kalid's reactions, a return to Kalid and the goats at the end so the dancing goats become the motif that closes the film. |
| Cinematic documentary reconstruction, warm natural light, film grain | Matches the "historical folklore documentary" genre; keeps generated people looking like a reconstruction rather than news footage. |
| Fixed character descriptions for Kalid, the goats and the monk | Consistency comes from what the model is given each time (see ARCHITECTURE.md, prompt building). |
| Slow Ken Burns moves, alternating direction | Gentle motion suits the tone and is the fallback the brief recommends; Wan 2.2 clips can replace individual shots later. |
| Music sparse, krar and strings, D minor (tizita), 76 bpm, ducked under the voice | The voice is the spine; music should support, not compete. Tizita is the mode of Ethiopian songs of memory and longing, which fits a legend retold across generations. The drum comes in only when the goats dance and leaves for the monastery. |
| End card states it is AI-assisted and that Kalid's story is a legend | Honesty about both how it was made and what is history versus folklore. |

## User test 1 — radio cut (narration + score, no pictures)

**Status: run, 5 listeners (26 Nov 2026).** Audio only (`radio_cut_ENGLISH.mp3`, `radio_cut_AMHARIC.mp3`), shared on WhatsApp and in person. Asked: what is the story about? Where did you get bored or confused? What would you tell a friend? Summary of their written comments below (roles, not names).

| Who | Heard | Where | What they said | Where it dropped |
|---|---|---|---|---|
| University student, 24, Addis Ababa | Amharic | WhatsApp | Story clear, mostly understood. Some words not pronounced naturally; sentence structure a little off. | ~0:24–0:25 |
| Software engineer, 27, Addis Ababa | Amharic | In person | Message understandable, good overall. Subject and verb do not agree; sounds like a direct translation from English. Asked for a native speaker to review the grammar. | 1:07–1:09 |
| University student, 22, Addis Ababa | Amharic | WhatsApp | Could follow it but some parts needed effort. Words sound mechanical, not like everyday speech. | not given |
| Marketing professional, 29, Addis Ababa | English | In person | Content introduced clearly. The voice sounds like reading word by word; pauses and emphasis could be better. Wants it more conversational. Mentioned the voice reading "the prompt". | not given |
| Content creator, 26, Addis Ababa | English and Amharic | WhatsApp | English voice somewhat robotic when reading the prompt. Amharic: pronunciation difficulty and some sentences without natural subject–verb agreement. | both |

**What the comments show**

- 5 of 5 understood the story, so the one-line test holds even with the audio problems.
- Three separate problems: (1) the English voice read the style instruction aloud before each scene ("Read as a calm, warm documentary narrator..."), which two listeners heard as "the prompt" and as robotic reading; (2) Amharic grammar from the machine translation; (3) Amharic TTS pronunciation that sounds mechanical.
- The Amharic timestamps fall in scene 2 (starts 0:20, listener at 0:24–0:25: the sentence about the goats finding the tree) and scene 4 (starts 0:58, listener at 1:07–1:09: the monks' reaction and roasting sentences). Scene 4's second sentence has no stated subject in the Amharic ("were not sure about this strange fruit"), which is a likely cause of the agreement complaint; to be confirmed by a native speaker.

**What I changed because of it**

- English: removed the style instruction from the English narration (`voice.style_by_lang.en = ""`), regenerated all 6 scenes, and checked each transcript for the instruction. The English narration is now 101.7 s of speech; shot timing, music and both films were rebuilt from it. (The Amharic version had the same fix earlier, after a similar complaint.)
- Amharic text: I reviewed it as a native speaker and judged the text good, so the grammar complaints are about how the voice reads it, not the words. Marked `reviewed: true`.
- Amharic voice: replaced Gemini TTS with Microsoft's am-ET-AmehaNeural (see EXPERIMENTS E18), chosen by listening to samples of the same scenes with Gemini, Ameha and Mekdes.
- Still open: re-test the new Amharic voice with the same three Amharic listeners.
- English delivery (pauses, emphasis, "conversational") is not addressed by removing the prefix alone; to retest after the next cut.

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
