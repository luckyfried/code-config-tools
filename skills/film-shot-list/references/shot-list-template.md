# Shot list template

Copy the blank form, fill it in, and save it beside the film's source. The worked example below shows
the arithmetic. Its product and words are invented for the example.

## Blank form

```markdown
# <Film name>: shot list, version <n>

Destination:
Size:            <width>×<height> px
Frame rate:      <fps>
Length:          <seconds> s = <frames> frames
Limits:          <what the destination allows> (<address>, checked <date>)
Covered areas:   <top, bottom, sides, in px or %> (<address>, checked <date>)
Sound:           silent | made for the film at <BPM> | <music file>, right to use it: <who said so>
Assumed:
Needed from you:
Approved:        list: no | stills: no

## Shots (end frames are exclusive)

| # | Start | End | Length | Overlap into next | Picture (file, or "drawn in code") | Sound and frame | Still |
|---|---|---|---|---|---|---|---|

Sum: <lengths> − <overlaps> = <film frames>

## Words on screen

| Shot | Exact words | Words | Clear from | Clear to | Held | Needed | Source |
|---|---|---|---|---|---|---|---|

## Material

| File | Pixel size | Where it came from, when |
|---|---|---|

## Changes

| Round | What they asked for | What changed |
|---|---|---|
```

How to fill the columns:

- **Clear from:** first frame where the last important word is fully visible and still.
- **Clear to:** last frame before the words start to leave or the next transition starts.
- **Held:** `clear to − clear from + 1`.
- **Needed:** `max(0.6, words / 3.5) × fps`, rounded up.
- **Source:** needed for every fact, quote, figure and product claim. Write "wording only" for a line
  that claims nothing.
- **Still:** a frame between "clear from" and "clear to".

## Worked example

```text
Destination:     a vertical feed
Size:            1080×1920 px
Frame rate:      30
Length:          15 s = 450 frames
Sound:           made for the film at 120 BPM, one beat = 15 frames
```

| # | Start | End | Length | Overlap into next | Picture | Sound and frame | Still |
|---|---|---|---|---|---|---|---|
| 1 | 0 | 96 | 96 | 12 | drawn in code | first beat, f0 | f60 |
| 2 | 84 | 210 | 126 | 0 | `captures/send.png`, 2160×2400 | press sound, f150 | f150 |
| 3 | 210 | 342 | 132 | 12 | `captures/reminders.png`, 2160×2400 | cut on beat 14, f210 | f300 |
| 4 | 330 | 450 | 120 | none | `brand/logo.svg` and type drawn in code | last chord, f330 | f420 |

Sum: (96 + 126 + 132 + 120) − (12 + 0 + 12) = 474 − 24 = **450**. The last end is 450. Both match.

Starts: 96 − 12 = 84, then 210 − 0 = 210, then 342 − 12 = 330.

| Shot | Exact words | Words | Clear from | Clear to | Held | Needed | Source |
|---|---|---|---|---|---|---|---|
| 1 | Your invoices, sent before lunch | 5 | 24 | 83 | 60 | 43 | the request |
| 2 | Pick a client. Press send. | 5 | 114 | 209 | 96 | 43 | `captures/send.png` |
| 3 | Reminders go out on their own until the bill is paid | 11 | 234 | 329 | 96 | 95 | `captures/reminders.png` |
| 4 | Try it at example.com | 4 | 354 | 449 | 96 | 35 | the request |

What the example shows:

- Shot 1's words stop counting at f83, because the transition starts at f84, although the shot runs
  to f95.
- Shot 3 passes by one frame. One more word would need 103 frames and fail.
- Counting only the shot lengths gives 474 frames, or 15.8 seconds. That is the common mistake: the
  overlaps were counted twice.
- A render timing sheet needs rows that do not overlap. Start each row where the previous one ends, so
  each transition is counted once: here 0 to 96, 96 to 210, 210 to 342 and 342 to 450.

## Mistakes to look for

| In the list | Why it fails |
|---|---|
| Shots of 4, 5, 5 and 5 s for a 15 s film | 19 s. No overlap was planned that removes 4 s. |
| "Headline about speed" | Not the words. Nobody can approve it or time it. |
| Nine words, held 30 frames at 30 fps | Needs 78. |
| "Screenshot of the dashboard" with no path | The file may not exist. |
| "Loved by thousands of teams", no source | A claim nobody gave you. |
| Size left blank "until export" | A different shape is a different composition. |
