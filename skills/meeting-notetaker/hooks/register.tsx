import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { MeetingInput, MeetingView } from '../types'

// The meeting-notetaker skill's recorder (meeting.py) names the meeting it is
// recording in ~/.meeting-notetaker.json and, in that meeting's folder, keeps
// transcript.md, status.json (twice a second) and, written by Claude, notes.md.
// This module reads those files and draws them; it writes one file, `.stop`,
// which is how the recorder is told to finish.

const PANE = 'meeting-notetaker'
const TITLE = 'Meeting'
const BARS = ' ▁▂▃▄▅▆▇█'
const LINES_KEPT = 40
const TAIL_BYTES = 12000
// A recorder that has not reported for this long has stopped without saying so.
const SILENT_AFTER_S = 6
const END_PROMPT =
  'The person pressed End meeting in the meeting panel. The recorder is ' +
  'finishing its last words: wrap the meeting up now, as the meeting-notetaker ' +
  'skill says under "After the meeting".'

const NONE: MeetingView = {
  state: 'none',
  folder: '',
  name: '',
  startedAt: null,
  now: null,
  inputs: [],
  lines: [],
  notes: '',
}

// Change the tag when MeetingView's fields change: a value an earlier version
// stored outlives a reload and is then read as NONE.
const view = atom({ plugin: 'meeting-notetaker', key: 'view' } as const, NONE, {
  shape: 'view-1',
})

type Status = {
  state?: string
  at?: number
  startedAt?: number
  inputs?: Record<
    string,
    { levels?: number[]; isSpeaking?: boolean; heardAt?: number | null }
  >
}

// What the last tick read, so an unchanged file is not read again and an
// unchanged view is not written again. A reload starts these over, which only
// costs one read.
let isPolling = false
let lastJson = ''
let openedFor = ''
let transcript = { folder: '', size: -1, lines: [] as string[] }
let notes = { folder: '', stamp: '', text: '' }

async function readJson<T>($: EngineInterface, path: string): Promise<T | undefined> {
  try {
    return JSON.parse(await $.fs.read(path)) as T
  } catch {
    // Missing, or caught mid-write: the next tick reads it.
    return undefined
  }
}

async function readTranscript($: EngineInterface, folder: string): Promise<string[]> {
  const path = `${folder}/transcript.md`
  try {
    const { size } = await $.fs.stat(path)
    if (transcript.folder === folder && transcript.size === size) {
      return transcript.lines
    }
    const offset = Math.max(0, size - TAIL_BYTES)
    const text = size === 0 ? '' : await $.fs.read(path, { offset, length: size - offset })
    const lines = text.split('\n').filter(line => line.trim() !== '')
    // A tail that starts mid-file starts mid-line.
    if (offset > 0) lines.shift()
    transcript = { folder, size, lines: lines.slice(-LINES_KEPT) }
  } catch {
    transcript = { folder, size: -1, lines: [] }
  }

  return transcript.lines
}

async function readNotes($: EngineInterface, folder: string): Promise<string> {
  const path = `${folder}/notes.md`
  try {
    const { size, mtimeMs } = await $.fs.stat(path)
    const stamp = `${size}:${mtimeMs}`
    if (notes.folder !== folder || notes.stamp !== stamp) {
      notes = { folder, stamp, text: await $.fs.read(path) }
    }
  } catch {
    notes = { folder, stamp: '', text: '' }
  }

  return notes.text
}

async function snapshot($: EngineInterface, home: string): Promise<MeetingView> {
  const current = await readJson<{ folder?: string }>($, `${home}/.meeting-notetaker.json`)
  const folder = current?.folder
  if (folder === undefined || folder === '') return NONE

  const status = await readJson<Status>($, `${folder}/status.json`)
  const now = Math.floor((await $.clock.now()) / 1000)
  let state: MeetingView['state'] = 'old'
  if (status !== undefined) {
    const isLive = status.state === 'recording' || status.state === 'starting'
    const isReporting = now - (status.at ?? 0) <= SILENT_AFTER_S
    state = !isLive ? 'ended' : !isReporting ? 'silent' : status.state === 'starting' ? 'starting' : 'recording'
  }
  const isRunning = state === 'recording' || state === 'starting'
  const inputs: MeetingInput[] = Object.entries(status?.inputs ?? {}).map(
    ([label, one]) => ({
      label,
      levels: one.levels ?? [],
      isSpeaking: one.isSpeaking === true,
      heardAt: one.heardAt ?? null,
    }),
  )

  return {
    state,
    folder,
    name: folder.split('/').pop() ?? folder,
    startedAt: status?.startedAt ?? null,
    // Only a running meeting carries the clock, so a finished one redraws nothing.
    now: isRunning ? now : null,
    inputs: isRunning ? inputs : [],
    lines: await readTranscript($, folder),
    notes: await readNotes($, folder),
  }
}

async function poll($: EngineInterface, home: string): Promise<void> {
  if (isPolling) return
  isPolling = true
  try {
    const seen = await snapshot($, home)
    const json = JSON.stringify(seen)
    if (json !== lastJson) {
      lastJson = json
      await update($, view, () => seen)
    }
    // Open the panel once for each meeting as its recording starts. Unasked,
    // a narrow terminal keeps it waiting until the person types /meeting.
    const isStarting = seen.state === 'starting' || seen.state === 'recording'
    if (isStarting && openedFor !== seen.folder) {
      openedFor = seen.folder
      void $.ui.open({ id: PANE, title: TITLE })
    }
  } finally {
    isPolling = false
  }
}

function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const two = (n: number) => String(n).padStart(2, '0')
  const h = Math.floor(s / 3600)

  return (h > 0 ? `${h}:` : '') + `${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`
}

function ago(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))

  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`
}

// Loudness on a decibel scale, so quiet speech still moves the meter:
// -60 dB and under is empty, 0 dB is full.
function meter(levels: number[]): string {
  return levels
    .slice(-12)
    .map(peak => {
      const db = 20 * Math.log10(Math.max(peak, 0.000001))
      const filled = Math.round(Math.min(1, Math.max(0, (db + 60) / 60)) * 8)

      return BARS[filled]
    })
    .join('')
    .padEnd(12, ' ')
}

function heard(input: MeetingInput, now: number): string {
  const isMic = input.label === 'You'
  const isFlat = input.levels.length >= 6 && input.levels.every(peak => peak === 0)
  // A microphone the system keeps from this app delivers exact silence.
  if (isMic && isFlat) return 'no signal: check microphone permission'
  if (input.isSpeaking) return isMic ? 'hearing you' : 'hearing the call'
  if (input.heardAt === null) return isFlat ? 'silent' : 'no speech yet'

  return `quiet for ${ago(now - input.heardAt)}`
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'meeting',
      description: 'Show the meeting panel: live notes, transcript and microphone',
    })
    const home = await $.env.get('HOME')
    if (home !== undefined) {
      // A tick that fails (a file vanished between two reads) is the next tick's to redo.
      $.clock.every(500, () => void poll($, home).catch(() => undefined))
    }

    return next(e)
  })

  on('command.run', { command: 'meeting' }, async $ => {
    const opened = await $.ui.open({ id: PANE, title: TITLE })

    return {
      text: opened.isPlaced ? 'Meeting panel opened.' : 'The meeting panel could not be shown here.',
    }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Markdown } = $.ui.resolve(e)
    const v = await read($, view)
    const now = v.now ?? 0
    const room = Math.max(3, Math.min(8, Math.floor((e.viewport?.rows ?? 30) / 4)))
    const isRunning = v.state === 'recording' || v.state === 'starting'
    // Speech under way has no line yet: a line is written when the speaker pauses.
    const isHeard = v.state === 'recording' && v.inputs.some(input => input.isSpeaking)

    const end = async () => {
      // Read the folder again: the one drawn may no longer be the meeting running.
      const home = await $.env.get('HOME')
      if (home === undefined) return
      const current = await readJson<{ folder?: string }>($, `${home}/.meeting-notetaker.json`)
      if (current?.folder === undefined) return
      // The recorder ends on this file, and reads who asked from it.
      await $.fs.write(`${current.folder}/.stop`, 'panel')
      $.ui.toast('Ending the meeting. Claude will write up the notes.')
      const info = await $.session.info()
      if (info.state?.status === 'idle') {
        await $.prompt.submit({ text: END_PROMPT, consent: 'Pressed End meeting in the meeting panel' })
      } else {
        // Claude is mid-turn, most likely waiting on the transcript: tell that turn.
        void $.prompt.submit({ text: END_PROMPT, wait: false })
      }
    }

    if (v.state === 'none') {
      return (
        <Box flexDirection="column">
          <Text dimColor>No meeting yet.</Text>
          <Text dimColor>Ask Claude to take notes on a meeting and it shows here as it runs.</Text>
        </Box>
      )
    }

    return (
      <Box flexDirection="column">
        {v.state === 'starting' && <Text color="warning">○ Starting the recorder…</Text>}
        {v.state === 'recording' && (
          <Text color="error" bold>
            ● Recording {v.startedAt === null ? '' : clock(now - v.startedAt)}
          </Text>
        )}
        {v.state === 'silent' && (
          <Text color="warning">
            The recorder has stopped reporting. Its log is recorder.log in the meeting folder.
          </Text>
        )}
        {v.state === 'ended' && <Text bold>■ Ended</Text>}
        <Text dimColor>{v.name}</Text>

        {v.state === 'recording' && (
          <Box flexDirection="column" marginTop={1}>
            {v.inputs.map(input => (
              <Text>
                {input.label === 'You' ? 'Mic  ' : 'Call '}
                {meter(input.levels)} {heard(input, now)}
              </Text>
            ))}
            {!v.inputs.some(input => input.label === 'You') && v.startedAt !== null && now - v.startedAt > 8 && (
              <Text color="warning">Mic  no audio yet: check microphone permission</Text>
            )}
          </Box>
        )}

        {isRunning && (
          <Box marginTop={1}>
            <Button key="end" label="End meeting" variant="primary" hotkey="e" onPress={end} />
          </Box>
        )}

        <Box flexDirection="column" marginTop={1}>
          <Text bold>Transcript</Text>
          {v.lines.length === 0 && !isHeard && (
            <Text dimColor>{isRunning ? 'Nothing said yet. A line appears at each pause.' : 'Empty.'}</Text>
          )}
          {v.lines.slice(-room).map(line => (
            <Text maxLines={4}>{line.replace(/^\[(\d\d:\d\d:\d\d)\] /, '$1 ')}</Text>
          ))}
          {isHeard && <Text dimColor>… hearing speech; the text lands at the next pause</Text>}
        </Box>

        <Box flexDirection="column" marginTop={1}>
          <Text bold>Notes</Text>
          {v.notes.trim() === '' ? (
            <Text dimColor>Claude writes the notes here as the meeting goes.</Text>
          ) : (
            <Markdown text={v.notes} />
          )}
        </Box>
      </Box>
    )
  })
}
