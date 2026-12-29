# Chunks and small changes

## Join chunks

Each `--chunk k/N` file starts a whole number of seconds after the first frame of the selected range,
and the N chunks cover the range once. Keep N at or below the range's length in seconds, rounded up:
with more, some chunks are empty and fail.

1. Before joining, check each file's frame count with `ffprobe` against the `[a..b)` on its
   `rendered:` line. A chunk stopped part way can leave a file behind.
2. Write `target/check/parts.txt`, one line per chunk in order. Paths are relative to that file. Plain
   names (letters, digits, `.`, `_`, `-`) need no quoting:

```text
ffconcat version 1.0
file part-1.mp4
file part-2.mp4
```

3. Export the sound once, from the whole film, adding the `--set` values the picture was made with, then join without encoding the picture again:

```sh
./target/<film> --audio-out target/check/mix.wav
ffmpeg -v error -nostdin -f concat -i target/check/parts.txt -i target/check/mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -movflags +faststart target/final.mp4
```

For a silent film skip the export, and leave out the second input, `-map 1:a:0` and the audio options. For another file
type, use the sound codec that type needs. Every chunk must be made with the same flags, file suffix and
film source, because the join requires matching streams.

4. The joined file's frame count must equal the sum of the chunks. Then run every check in step 6 on
   the joined file, and look at both sides of each join.

## After a small change

- **Sound only:** run `./scripts/bloodshot verify <film>`, which rebuilds the film. Then export the mix
  with `./target/<film> --audio-out target/mix.wav`, adding the `--set` values the picture was made
  with, and join it to the existing picture as below. No frame is rendered again.
- **One shot:** a film kept as chunk files needs only the chunks that contain changed frames, then a
  new join. A single finished file cannot take a replaced shot without encoding again; render it as
  chunks from now on if more changes are likely.
- **Shared things** (a material, light, font, grade or helper used in several shots): every shot that
  uses it has changed. Render those too.
- **Length changed:** later frames move and chunk boundaries can move. Render all of it.

Re-time a changed shot before promising a new finish, and run all of step 6 on the new file.

To put new sound on an existing picture:

```sh
ffmpeg -v error -nostdin -i target/final.mp4 -i target/mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -movflags +faststart target/final-2.mp4
```
