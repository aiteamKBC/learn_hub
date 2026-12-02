import { CalendarClock, CheckCircle2, ExternalLink, PlayCircle, RefreshCw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { embedUrl, loadPlayerJs, type BunnyPlayer } from '@/features/learning/bunny'
import { type LmsRecording, type LmsSession, useLmsDelivery, useLmsRecording, useLmsRecordingProgress } from '@/features/learning/lms-delivery'
import { toast } from '@/lib/toast'

function RecordingPlayer({ access, session, recording }: { access: string; session: LmsSession; recording: LmsRecording }) {
  const query = useLmsRecording(access, session.id, recording.id)
  const save = useLmsRecordingProgress(access, session.id, recording.id)
  const frame = useRef<HTMLIFrameElement>(null)
  const position = useRef(recording.position_sec)
  const duration = useRef(recording.duration_seconds)
  const playing = useRef(false)
  const last = useRef(0)
  const send = useRef(save.mutate)
  send.current = save.mutate
  const [bridgeError, setBridgeError] = useState('')
  useEffect(() => {
    if (query.data?.kind !== 'bunny_embed') return
    let active = true
    let player: BunnyPlayer | undefined
    const report = (force = false) => {
      if (!active || duration.current <= 0 || (!force && Date.now() - last.current < 15_000)) return
      last.current = Date.now()
      send.current({ position_sec: Math.floor(position.current), duration_seconds: Math.floor(duration.current) }, { onError: error => toast.error(error.message) })
    }
    void loadPlayerJs().then(() => {
      if (!active || !frame.current || !window.playerjs) return
      player = new window.playerjs.Player(frame.current)
      player.on('ready', () => { if (!active) return; player?.setCurrentTime(position.current); report(true); if (playing.current) player?.play?.() })
      player.on('play', () => { if (active) playing.current = true })
      player.on('pause', () => { if (active) { playing.current = false; report(true) } })
      player.on('timeupdate', data => { if (!active) return; position.current = data?.seconds ?? position.current; duration.current = data?.duration ?? duration.current; report() })
      player.on('ended', () => { if (active) { playing.current = false; report(true) } })
    }).catch(() => { if (active) setBridgeError('Playback progress could not connect. Refresh the recording to try again.') })
    return () => { active = false; for (const event of ['ready', 'play', 'pause', 'timeupdate', 'ended']) player?.off(event) }
  }, [query.data?.kind, query.data?.url])
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="aspect-video" />
  const report = (media: HTMLVideoElement, force = false) => {
    position.current = media.currentTime
    duration.current = media.duration
    if (!Number.isFinite(media.duration) || media.duration <= 0 || (!force && Date.now() - last.current < 15_000)) return
    last.current = Date.now()
    save.mutate({ position_sec: Math.floor(media.currentTime), duration_seconds: Math.floor(media.duration) }, { onError: error => toast.error(error.message) })
  }
  return <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-3">
    {query.data.kind === 'bunny_embed' ? <iframe key={query.data.url} ref={frame} title="Session recording" src={embedUrl(query.data.url, position.current)} className="aspect-video w-full rounded-xl border-0 bg-black" allow="autoplay; fullscreen; picture-in-picture" allowFullScreen />
      : <video className="aspect-video w-full rounded-xl bg-black" controls src={query.data.url} onLoadedMetadata={event => { event.currentTarget.currentTime = position.current; report(event.currentTarget, true); if (playing.current) void event.currentTarget.play().catch(() => undefined) }} onPlay={() => { playing.current = true }} onPause={event => { playing.current = false; report(event.currentTarget, true) }} onTimeUpdate={event => report(event.currentTarget)} onEnded={event => report(event.currentTarget, true)} />}
    {bridgeError ? <p role="status" className="text-sm text-warning">{bridgeError}</p> : null}
    <Button size="sm" variant="ghost" onClick={() => { setBridgeError(''); void query.refetch() }}><RefreshCw /> Refresh recording</Button>
    <p className="text-xs text-muted">Playback progress is saved here. Watching a recording does not mark live attendance.</p>
  </div>
}

const LABELS: Record<string, string> = { upcoming: 'Upcoming', live: 'Live', mix: 'Live and recordings', recorded: 'Recordings' }

export function LmsDelivery({ access, component, openByDefault = false }: { access: string; component: string; openByDefault?: boolean }) {
  const [open, setOpen] = useState(openByDefault)
  const query = useLmsDelivery(access, open)
  const [selected, setSelected] = useState<{ session: LmsSession; recording: LmsRecording } | null>(null)
  const [limit, setLimit] = useState(30)
  useEffect(() => { if (openByDefault) setOpen(true) }, [openByDefault, component])
  useEffect(() => { setSelected(null); setLimit(30) }, [component])
  const rows = query.data?.sessions ?? []
  const recordingsOnly = query.data?.delivery_kind === 'recorded'
  const linked = rows.filter(row => row.component_ids.includes(component))
  const sessions = openByDefault && linked.length ? linked : rows
  return <Card className="mt-6 p-4 sm:p-5"><details id="delivery-sessions" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="flex cursor-pointer flex-wrap items-center gap-2 font-semibold"><CalendarClock className="size-5 text-primary" /> Sessions and recordings {query.data ? <Badge>{recordingsOnly ? 'Recordings' : LABELS[query.data.state] ?? 'Sessions'}</Badge> : null}</summary>
    {open ? <div className="mt-4 grid min-w-0 gap-4">{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-32" /> : !sessions.length ? <EmptyState icon={<CalendarClock />} title="No sessions available" body="Your delivery dates and access are saved. Check back for the session schedule." /> : <>
      <p className="text-sm text-muted">{recordingsOnly ? 'Recordings from your delivery appear here when they are ready.' : 'Sessions and recordings from your delivery. Joining opens the meeting lobby; attendance is confirmed separately.'}</p>
      <div className="grid gap-3 lg:grid-cols-2">{sessions.slice(0, limit).map(session => <section key={session.id} className="grid min-w-0 gap-3 rounded-xl border border-border p-4"><div><h3 className="font-medium">Session {session.session_number}</h3><p className="mt-1 text-sm text-muted">{new Date(session.start_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: session.timezone })} · {session.timezone}</p></div>
        {!recordingsOnly ? <p className="text-xs text-muted">Attendance: {session.attendance_status === 'present' ? 'Present' : session.attendance_status === 'absent' ? 'Absent' : 'Not confirmed'}{session.attendance_method === 'staff_verified' ? ' (staff verified)' : ''}</p> : null}
        {session.can_join ? <Button size="sm" variant="secondary" asChild><a href={`/api/v1/learning/lms/${encodeURIComponent(access)}/delivery/${encodeURIComponent(session.id)}/join`} target="_blank" rel="noopener noreferrer"><ExternalLink /> {new Date(session.start_at).getTime() > Date.now() ? 'Join lobby' : 'Join session'}</a></Button> : null}
        {session.recordings.map((recording, index) => recording.state === 'ready' ? <Button key={recording.id} variant="ghost" size="sm" onClick={() => setSelected({ session, recording })}>{recording.completed ? <CheckCircle2 /> : <PlayCircle />} Recording {index + 1}{recording.completed ? ' · Watched' : ''}</Button> : <p key={recording.id} className="text-sm text-muted">Recording {index + 1} · {recording.state === 'failed' ? 'Temporarily unavailable' : 'Being prepared'}</p>)}
        {!session.recordings.length ? <p className="text-sm text-muted">Recordings appear once they are ready and available for this delivery.</p> : null}
      </section>)}</div>
      {sessions.length > limit ? <Button variant="secondary" size="sm" onClick={() => setLimit(value => value + 30)}>More sessions</Button> : null}
      {selected ? <section className="grid min-w-0 gap-3 border-t border-border pt-4"><h3 className="font-semibold">Session {selected.session.session_number} recording</h3><RecordingPlayer key={`${selected.session.id}:${selected.recording.id}`} access={access} session={selected.session} recording={selected.recording} /></section> : null}
    </>}</div> : null}
  </details></Card>
}
