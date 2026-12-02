import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { NativeSelect } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useReviewDelivery, useReviewRecording } from '@/features/console/lms-review'
import { duration } from '@/lib/format'
import { DemoBunnyFrame } from './LmsLearnerDemo'
import { useDemoPlayback } from '@/features/console/lms-demo-playback'

function RecordingPreview({ source, occurrence, artifact }: { source: string; occurrence: string; artifact: string }) {
  const query = useReviewRecording(source, occurrence, artifact, true)
  const playback = useDemoPlayback()
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-64" />
  return query.data.kind === 'bunny_embed' ? <DemoBunnyFrame title="Session recording preview" url={query.data.url} className="aspect-video w-full rounded-xl border border-border" /> : <video className="aspect-video w-full rounded-xl bg-black" src={query.data.url} controls preload="metadata" onPlay={playback?.start} onPause={playback?.pause} onEnded={playback?.pause} />
}

export function LmsDeliveryPreview({ source, component, learnerPreview = false }: { source: string; component: string; learnerPreview?: boolean }) {
  const [mode, setMode] = useState('mix')
  const [playing, setPlaying] = useState<string | null>(null)
  const query = useReviewDelivery(source, mode, true, component)
  const sessions = query.data?.sessions.filter(item => item.component_ids.includes(component))
  return <section className="grid gap-5 border-t border-border pt-6"><div className="flex flex-wrap items-center justify-between gap-3"><h3 className="text-lg font-semibold">Sessions and recordings</h3><NativeSelect className="w-full sm:w-52" aria-label="Preview delivery mode" value={mode} onChange={event => setMode(event.target.value)}><option value="mix">Preview Mix</option><option value="live">Preview Live</option><option value="recorded">Preview Recorded</option></NativeSelect></div>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !sessions ? <Skeleton className="h-32" /> : sessions.length ? sessions.map(item => <div key={item.id} className="grid gap-4 rounded-xl border border-border p-5"><h4 className="font-semibold">Session {item.session_number}</h4><p>{new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: item.timezone }).format(new Date(item.start_at))} · {item.timezone}</p><p className="text-sm text-muted">{item.can_join ? 'The learner will see a join-session button.' : mode === 'recorded' ? 'Recording access. No live meeting link.' : 'This live session has ended or its meeting link is unavailable.'}</p>{item.join_url && (!learnerPreview || item.can_join) ? <div className="flex flex-wrap gap-2"><Button asChild variant="secondary"><a href={item.join_url} target="_blank" rel="noopener noreferrer">{learnerPreview ? 'Join live session' : 'Open Teams link'}</a></Button>{!learnerPreview ? <Button variant="ghost" onClick={() => void navigator.clipboard.writeText(item.join_url!)}>Copy Teams link</Button> : null}</div> : null}{item.recordings.map(asset => <div key={asset.id} className="grid gap-3">{asset.state === 'ready' ? <><Button variant="secondary" onClick={() => setPlaying(playing === asset.id ? null : asset.id)}>{playing === asset.id ? 'Close recording' : 'Preview recording'}{asset.duration_seconds ? ` · ${duration(asset.duration_seconds)}` : ''}</Button>{playing === asset.id ? <RecordingPreview source={source} occurrence={item.id} artifact={asset.id} /> : null}</> : <p className="text-sm text-muted">Recording: {asset.state}</p>}</div>)}{!item.recordings.length ? <p className="text-muted">No recording is available yet.</p> : null}</div>) : <p className="text-muted">No source sessions are linked to this activity.</p>}
  </section>
}
