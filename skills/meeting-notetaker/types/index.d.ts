export type MeetingInput = {
  label: string
  levels: number[]
  isSpeaking: boolean
  heardAt: number | null
}

export type MeetingView = {
  state: 'none' | 'starting' | 'recording' | 'silent' | 'ended' | 'old'
  folder: string
  name: string
  startedAt: number | null
  now: number | null
  inputs: MeetingInput[]
  lines: string[]
  notes: string
}

declare module 'claude-code' {
  interface PluginState {
    'meeting-notetaker': { view: Shaped<MeetingView> }
  }
}
