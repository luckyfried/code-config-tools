/** One audio input of the recorder: "You" is the microphone, "Them" the computer's audio. */
export type MeetingInput = {
  label: string
  /** Peak loudness of each recent half second, 0 to 1, oldest first. */
  levels: number[]
  isSpeaking: boolean
  /** When speech was last detected on this input, in seconds since the epoch; null before any. */
  heardAt: number | null
}

/**
 * What the panel draws: `none` before any meeting, `starting` while the
 * recorder loads its speech model, `recording` while it reports, `silent`
 * when a recorder that should be running has stopped reporting, `ended` once
 * it has finished, and `old` for a meeting recorded by a recorder that writes
 * no status.
 */
export type MeetingView = {
  state: 'none' | 'starting' | 'recording' | 'silent' | 'ended' | 'old'
  folder: string
  name: string
  /** Seconds since the epoch; null where the recorder did not say. */
  startedAt: number | null
  /** The clock the view was read at, in whole seconds; null while nothing runs. */
  now: number | null
  inputs: MeetingInput[]
  /** The transcript's last lines. */
  lines: string[]
  notes: string
}

declare module 'claude-code' {
  interface PluginState {
    'meeting-notetaker': { view: Shaped<MeetingView> }
  }
}
