# GTA Online freight-train footage review

Reviewed December 6, 2026. The story explains how the Cluckin’ Bell Farm Raid briefly lets players drive a freight train into a factory. The beat plan uses the existing [GameSpot story](https://www.gamespot.com/articles/gta-5-now-lets-players-do-something-theyve-almost-never-been-able-to-before/1100-6521764/) and [mission guide](https://www.gamespot.com/articles/gta-online-cluckin-bell-farm-raid-how-to-get-the-train-key-and-steal-the-train/1100-6521718/).

I matched all five current Commons source SHA-1 values to the saved manifest and all five local derivative SHA-256 values to the saved extracts. Visual review sampled each cached portrait at 0.4, 2 and 4 seconds. The time ranges below are proposed cuts from the original source, anchored to those samples. They are illustrative footage for the GTA story.

| Beat and decision | Source window | Visual evidence | Credit and license review |
|---|---|---|---|
| **Open with the moving locomotive** | 9.9–11.5 s | A blue locomotive approaches head-on. Cut before the side of the train fills the crop. | Александр Пасичный, Commons records a 2020 YouTube license review. [Commons](https://commons.wikimedia.org/?curid=80078478) |
| **Explain the rail route** | 46.9–50.5 s | Overhead perspective shows the locomotive, parallel rails and freight cars. Use as rail context alongside a separately labeled mission route graphic. | rustam79, Commons records a 2017 license review. [Commons](https://commons.wikimedia.org/?curid=63059793) |
| **Supporting footage for the freight detail** | 45.9–49.5 s | Moving boxcars show scale and speed. The crop misses the locomotive and driver. | Isma Monfort Vialcanet, Commons records a 2020 YouTube license review. [Commons](https://commons.wikimedia.org/?curid=79588672) |
| **Reserve** | 8.9–12.5 s | The close side view of the green locomotive repeats the passing-train beat. | cargokill, Commons records a 2016 license review. [Commons](https://commons.wikimedia.org/?curid=48896800) |
| **Reserve** | 48.9–52.5 s | A red locomotive approaches and passes. Similar framing to the opener. | Ian Dmitriyevitch, Commons records a 2016 license review. Preserve this creator credit even though the separate attribution metadata is empty. [Commons](https://commons.wikimedia.org/?curid=47402008) |

All five Commons records list [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), which allows commercial reuse and adaptation with attribution. The public records provide a source chain and dated review; the repository’s separate commercial clearance is still open. For any approved use, retain the named creator, source link, license link and edits (excerpted, muted, vertically cropped). Keep the original soundtrack muted. This review did not grant approval or modify a rights marker.

**Remaining visual gap.** None of the five shots shows a player driving, the factory entry, or the earlier Derailed mission. Label the trains as real-world illustration. Use a source-backed original track diagram or eligible GTA footage to deliver the factory-route payoff. The three proposed clips can support that explanation after clearance. The current deck alone repeats the same train-passing idea and leaves the payoff invisible.

## Review cut plan

The [original six-second mission diagram](media/freight-mission-diagram.mp4) depicts the source-backed sequence of taking the train, following the tracks and reaching the factory. Its straight track is schematic. The original illustration uses no game assets, external footage, voiceover or music. Reproduce it with `python scripts/freight_route_preview.py preview.mp4` using Pillow, FFmpeg and DejaVu Sans.

| Story beat | Proposed visual | Review condition |
|---|---|---|
| Hook with the unusual chance to drive a train | Blue locomotive approaches, source 9.9–11.5 s. Label it “Real-world illustration.” | Commercial clearance for the source clip. |
| Explain how the raid uses the train | Use the first half of the diagram to show control and travel. Use the overhead source shot at 46.9–50.5 s only if the narration needs extra context. | The animated diagram is the primary explanation. Clear the overhead shot before adding it. |
| Deliver the factory-entry payoff | Play the diagram through arrival at the factory and hold the last step. | The diagram describes a sequence. It does not represent an exact in-game rail route. |
| Close on why player control was unusual | Use the 45.9–49.5 s boxcar window only if the script needs a visual bridge, then use the existing full CTA. | Time the shots to the final narration after clearance. Leave the two similar passing cuts in reserve. |

The diagram passed full FFmpeg decode and three sampled frames show the start, moving marker and factory arrival. The review MP4 is silent, 540 × 960, 30 fps and 6.0 seconds. The assembled Short remains pending. For an AI-motion experiment, replace only the optional overhead illustration and keep the diagram as the factual payoff. Compare the same beat for clarity, misleading detail and visual repetition before considering any audience test.

### Overhead comparison

The [3.6-second overhead motion test](media/freight-overhead-illustration.mp4) uses original Pillow shapes and FFmpeg encoding. It fully decoded at 540 × 960, 30 fps. It is a procedural animation, with no video-model inference or external assets. The freight train moves across a simple pair of tracks with a permanent “Illustration” label.

At the same 3.6-second duration, the Commons overhead shot has more real texture and rail-yard detail, while the animation isolates the train and direction of travel. The animation introduces a second diagram-like beat alongside the existing mission diagram and adds no new fact. Keep it as a fallback and retain the mission diagram for the factory payoff. The AI-video comparison remains open. This workspace had no accessible GPU or installed video model, so no paid or hosted inference was attempted.

### Offline fallback opener replay

The same 21-candidate replay selected the freight-train story when the original overhead animation was supplied as a reviewed **offline** window. The selected hook is 0.0–1.8 seconds of the labeled animation. The payoff is the separate 0.0–6.0 second mission diagram. The assets have distinct hashes and no external clips entered this replay. The animation decoded successfully.

This demonstrates a complete footage plan using original assets. The hook remains a stylized illustration, and the two visual styles should be evaluated in an assembled preview before judging creative quality. The preferred real-world opener remains pending commercial clearance. The replay made no writer, renderer, or uploader calls.

### Narrated offline playback

The 7.41-second playback test joined the 1.8-second overhead opener to the mission diagram. It used two excerpts from the saved ChristopherNeural narration at 1.30–5.98 s and 7.05–9.78 s, with the diagram timing adjusted to match. FFmpeg decoded the complete 540 × 960, 30 fps MP4. Sampled frames confirmed both illustrations and the factory arrival. Offline Whisper transcribed both intended sentences and placed “factory” at 6.86–7.08 s, overlapping the diagram's arrival at about 6.9 s. The local preview hash is `fdf350d486d12dd355534f517d89cd7820bf72d5e8b861426f3fa2a402a4f3d2`.

The payoff synchronization works. The cut reaches the diagram before the narration says “train” at about 2.6 s. The diagram also holds for about 2.9 seconds while the opening sentence finishes. A tighter opening line would let the animation and narration land sooner. The preview is a voice-only timing test at −20.6 LUFS and −3.1 dBTP. Final mastering, captions, music and CTA are outside this excerpt. The preview stayed local.

The revised 6.33-second cut uses the same narration excerpts and clips. It plays the opening excerpt at 1.30×, extends the moving overhead shot to 3.6 seconds, and removes the added 2.88-second diagram hold. The complete file decoded. Offline transcription placed “train” at 2.00–2.22 s under the moving shot. A frame at 5.90 s showed the marker at the factory while transcription placed “factory” at 5.78–6.02 s. The transcript misrecognized part of the mission name in the faster read, so natural delivery still needs a listening review. The local recut SHA-256 is `eb6e742a740aadc354da9952f69d618f123369b6e17675190e4baa422a029068`.

### Complete original-visual offline edit

The 28.10-second local MP4 combines the saved ChristopherNeural narration, existing authorized preview music, one- or two-word captions from saved alignment, the original moving overhead hook and route diagram, two original explanatory cards, and the full V1 CTA. The five external train extracts were excluded. The full 1080 × 1920, 60 fps export decoded successfully. Sampled frames show the moving train with “train,” factory arrival with “factory,” readable captions, and a clean transition into the CTA. CTA source comparisons matched Like, Subscribe, Share, Social and Bell in order, with a 5.17-second tail starting at approximately 22.90 seconds.

The first mastering pass missed the target. An offline derivative kept the encoded picture intact and measured −15.3 LUFS and −1.5 dBTP after limiting. Caption legibility was inspected in samples, and narration/music balance still needs a listening review. The static Derailed comparison from 16.50 seconds to the CTA is the weakest visual beat. It repeats the rail motif for more than six seconds, and an original animated comparison or cleared source footage would make that distinction clearer. The final preview stayed local. SHA-256 `0f358d0dae5bc3e1c49bb1aab161985fe347714a4046597558428ded0b4e1015`.

### Original comparison revision

The revised offline export replaces the late rail card with a three-state comparison of Cluckin’ Bell Farm Raid and Derailed. The last state explains the shared exception: players briefly drive a train. Frame inspection showed both mission labels and the saved word captions. The full export decoded, and all five CTA phase comparisons passed again. The AAC stream hash matched the earlier mastered export, preserving its measured mix. Offline transcription recovered the full comparison line from the mixed audio. Subjective listening remains open. Revised file SHA-256 `8aed539c71a99b32fee469d3af79f804ee6b63a5e8411aaee6fd03d07e8a589a`.

The original graphic explains a specific comparison instead of filling time with a repeated train visual. YouTube reviews originality across the channel, including whether videos give viewers materially different value. Copyright permissions and the reused-content policy are separate. Review recent uploads together before treating offline originality tests as release evidence. [YouTube monetization policies](https://support.google.com/youtube/answer/1311392)
