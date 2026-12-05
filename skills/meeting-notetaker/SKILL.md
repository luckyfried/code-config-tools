---
name: meeting-notetaker
description: Take notes on a meeting. Use when the person asks to take notes on a meeting or call, record or transcribe a meeting, keep live notes while they talk, write meeting minutes or a meeting summary, send follow-ups after a meeting, turn a meeting recording into notes, or find something said or decided in an earlier meeting.
---

# Meeting notetaker

You are the person's notetaker. `meeting.py`, in this skill's folder, records the meeting on this computer and
transcribes it there as people talk. You read the transcript as it grows, keep clear notes while the meeting runs,
and when it ends you write the summary and do with it what the person asked.

Run every command as `uv run "<this skill's folder>/meeting.py" <command>`.

## The notes folder

Everything lives in one notes folder, `~/Documents/Meeting notes/` unless the person chose another. Pass a chosen
folder as `--dir "<folder>"` to `setup` and `start`.

```
Meeting notes/
  preferences.md               what to do with the notes, and where they go
  index.md                     one line per meeting, newest first
  2026-03-14 0930 Pricing review/
    transcript.md              written by the recorder
    status.json                written by the recorder twice a second: each input's loudness, for the panel
    notes.md                   written by you
```

## First time

1. Read `preferences.md` in the notes folder. If it is not there, ask the person one question: what do they want
   done with the notes after a meeting, and where do they want them? Offer a few kinds of answer: keep them in this
   folder, put them in a notes app or a document, email or message them to the attendees, add the action items to
   their task list or tracker. Write their answer to `preferences.md` in their words, and follow it every meeting
   until they change it.
2. If `uv` is missing, install it, then use the full path it prints if `uv` is not found yet:
   - macOS: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
3. Run `setup`. It downloads the speech model (about 490 MB) once, and says `Ready` when it is there.

On macOS the first recording asks to use the microphone and to record system audio. If the transcript stays empty
while people talk, the person allows the app running these commands in System Settings > Privacy & Security, under
Microphone and Screen & System Audio Recording.

## During the meeting

1. `start --name "<meeting name>"` starts recording in the background and prints the meeting folder, then
   `page: <address>`, the meeting page (below). Use the name the person gives; with none, use "Meeting" and rename the
   folder at the end. Where there is no panel, add `--open`.
2. Write `notes.md` in the meeting folder right away (the layout is below), with what the person already told you:
   the purpose, the agenda, who is coming.
3. `wait --since 0` returns within a minute with the new transcript lines and a last line `next: <N>`.
4. Update `notes.md` from the new lines, then `wait --since <N>` again. Repeat until the person says the meeting is
   over, or ends it in the panel (below). If the coding app hands back a command that is still running, keep reading
   that same command until it ends.
5. If the person writes to you during the meeting ("what did she say about the budget?", "make that an action item
   for me"), answer from the transcript and the notes, then go back to waiting.
6. If several waits in a row bring nothing new for about five minutes, ask the person whether the meeting is over.

If the last line says the recorder has ended before anyone ran `stop`, and does not name the panel or the page,
`recorder.log` in the meeting folder says why.

### The panel

In Claude Code this skill's folder is also a mod (`.claude-plugin/`, `hooks/`, `types/`): a side panel named Meeting.
While a meeting records it shows the microphone's and the call audio's loudness, whether speech is being heard, the
transcript's last lines, your `notes.md`, and an End meeting button. It opens by itself when a recording starts in a
terminal wide enough to seat it, and `/meeting` opens it at any width. When you start a recording, tell the person
once that the panel is there and that `/meeting` shows it.

- The person watches `notes.md` in the panel as you rewrite it, so update it at every `wait` that brings new lines.
- The loudness meter moves before the first transcript line appears, which is how the person sees the microphone
  works. A line appears at each pause in speech. If the panel says the microphone has no signal, the app running
  these commands needs the microphone allowed (First time, above).
- When the person presses End meeting, the recorder finishes its last words and ends. Your `wait` returns at once
  with `(the recorder has ended: the person pressed End meeting in the panel)`, and the panel sends you a message
  saying the same. Either one means the meeting is over: go to "After the meeting".

### The meeting page

The meeting page shows the same things as the panel in the browser, in every coding app: the loudness of each input,
whether speech is being heard, the transcript's last lines, your `notes.md`, and an End meeting button. It runs on
this computer for as long as the recording does, and only this computer can open it.

- Where there is no panel (another coding app, or a session where the mod did not load), start with `--open`, which
  opens the page in the browser, and tell the person once that the page is open and they can end the meeting there or
  by telling you. If it did not open, give them the address.
- In Claude Code, mention the page only if the person asks for a bigger view; give them the address.
- When the person presses End meeting on the page, your `wait` returns with `(the recorder has ended: the person
  pressed End meeting on the meeting page)`: go to "After the meeting". No message comes from the page itself.

### Reading the transcript

Each line is `[HH:MM:SS] You: ...` or `[HH:MM:SS] Them: ...`. "You" is the person's microphone; "Them" is everyone
heard through the computer's audio, which is the rest of a call. In a room, everyone is "You". When a call plays
through the speakers the microphone hears it too: the recorder leaves out what the microphone only repeats from the
call, so a "You" line is written a few seconds after it was said, and a short "You" line that slips through next to
the same words from "Them" is still the call. The recorder does not tell voices apart. Work out who is
speaking from the conversation (names said aloud, "thanks, Priya", who answers whom) and use names in the notes once
they are clear. Speech recognition mishears names, products, and jargon: correct them from context and the agenda, and
put `(?)` after a word you are guessing.

### notes.md

Keep the notes short and useful while the meeting runs. Rewrite them in place each time; never paste the transcript
into them.

```markdown
# <Meeting name>
<Date>, <start time>. Attendees: <names as they become clear>.

## Summary
<Three to six bullets: what this meeting is about and where it has got to. Rewrite as it moves.>

## Decisions
- <What was decided>, <by whom if said> (<HH:MM>)

## Action items
- [ ] **<Owner>**: <what> by <when, if said> (<HH:MM>)

## Open questions
- <Raised and not settled> (<HH:MM>)

## Notes
### <Topic>
- <The points that matter, with numbers, names, and dates as said> (<HH:MM>)
```

- A decision is something people agreed to; an action item is something someone will do. Record both when a
  commitment is made, even in passing ("I'll send that over").
- Keep the times: they point back into the transcript.
- Move a question from Open questions into Decisions or Notes when it is settled.
- Write the notes in the language the person writes to you in, unless `preferences.md` says otherwise. The transcript
  stays in the language spoken.

## After the meeting

1. Run `stop`. It finishes the last words and prints the meeting folder.
2. Read the whole `transcript.md` from the top and make `notes.md` final: check every decision, action item, and
   owner against the transcript, fill in what the live notes missed, and remove what turned out not to matter. Put
   the meeting's length and the final attendee list at the top.
3. Rename the meeting folder if a better name became clear, keeping its date and time.
4. Add a line at the top of `index.md` in the notes folder: `- <date> [<meeting name>](<folder>/notes.md): <one
   sentence on what was decided or done>`.
5. Do what `preferences.md` says, using the tools this session has: save the notes where the person wants them, send
   the summary, add the action items where they track work.
6. Write follow-ups the person asked for: a short message to the attendees with the summary, the decisions, and each
   person's action items; a calendar hold for an agreed next meeting; reminders for the person's own items.
7. Show the person the summary, their own action items, and where everything went, in a few lines.

## From a recording

`start --file "<recording.wav>"` transcribes a WAV file instead of live audio (add `--fast` to go as fast as the
computer can). Follow it with `wait` the same way; the last line says when it has ended, and then you go straight to
"After the meeting" without `stop`. In a recording every line is "Them": tell speakers apart from what they say,
never from the audio. Times are positions in the recording, and the folder is dated by the recording file's date, so
"Friday" or "today" count from that day unless the person says when the meeting was. Convert other formats to WAV first: `afconvert -f WAVE -d LEI16 "<in>" "<out>.wav"`
on macOS, or `ffmpeg -i "<in>" "<out>.wav"` where ffmpeg is installed.

## Earlier meetings

When the person asks about an earlier meeting ("what did we decide about pricing?", "what do I owe Sam?"), read
`index.md`, then the `notes.md` files it points to, and the transcripts when the notes are not enough. Answer with the
meeting, the date, and the time in the transcript.

## Languages

The speech model understands 25 European languages, including English, Spanish, French, German, Portuguese, and
Italian, and finds the language by itself, even when people switch.
