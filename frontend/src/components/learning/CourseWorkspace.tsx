import { ArrowLeft, ArrowRight, BookOpenText, CalendarDays, CheckCircle2, ClipboardList, Clock3, Download, ExternalLink, FileText, Headphones, Lightbulb, ListChecks, PlayCircle, Presentation, type LucideIcon } from 'lucide-react'
import { type ComponentProps, type ReactNode, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { NativeSelect } from '@/components/ui/input'
import { cn } from '@/lib/cn'
import './course-workspace.css'

const TYPES: Record<string, { label: string; Icon: LucideIcon; tone: string }> = {
  video: { label: 'Video', Icon: PlayCircle, tone: 'video' },
  podcast: { label: 'Audio / podcast', Icon: Headphones, tone: 'audio' },
  audio: { label: 'Audio / podcast', Icon: Headphones, tone: 'audio' },
  reading: { label: 'Reading', Icon: BookOpenText, tone: 'reading' },
  article: { label: 'Reading', Icon: BookOpenText, tone: 'reading' },
  external_link: { label: 'Link', Icon: ExternalLink, tone: 'reading' },
  download: { label: 'Download', Icon: Download, tone: 'document' },
  quiz: { label: 'Quiz', Icon: ListChecks, tone: 'quiz' },
  assignment: { label: 'Assignment', Icon: ClipboardList, tone: 'assignment' },
  reflection: { label: 'Reflection', Icon: Lightbulb, tone: 'reflection' },
  powerpoint: { label: 'Presentation', Icon: Presentation, tone: 'presentation' },
  presentation: { label: 'Presentation', Icon: Presentation, tone: 'presentation' },
  pdf: { label: 'PDF document', Icon: FileText, tone: 'document' },
  document: { label: 'Document', Icon: FileText, tone: 'document' },
  live: { label: 'Live session', Icon: CalendarDays, tone: 'live' },
  live_session: { label: 'Live session', Icon: CalendarDays, tone: 'live' },
  recording_placeholder: { label: 'Recording', Icon: PlayCircle, tone: 'video' },
}

export function activityType(kind: string) {
  return TYPES[kind] ?? { label: kind.replaceAll('_', ' '), Icon: BookOpenText, tone: 'reading' }
}

/** Source identifiers and stored titles stay intact; only the visible terminology changes. */
export function sectionTitle(title: string) {
  return title.replace(/\bweeks?\b/gi, word => word.toLowerCase() === 'weeks' ? 'Sections' : 'Section')
}

export function ActivityIcon({ kind, className }: { kind: string; className?: string }) {
  const { Icon, tone } = activityType(kind)
  return <span aria-hidden="true" className={cn('course-type-icon', `course-tone-${tone}`, className)}><Icon strokeWidth={1.7} /></span>
}

export function ActivityHeading({ title, kind, context, duration, required, completed, children }: { title: string; kind: string; context?: string; duration?: string; required?: boolean | null; completed?: boolean; children?: ReactNode }) {
  const type = activityType(kind)
  return <header className="course-activity-heading">
    <ActivityIcon kind={kind} />
    <div className="min-w-0 flex-1">
      {context ? <p className="course-activity-context">{context}</p> : null}
      <h2>{title}</h2>
      <div className="course-activity-meta">
        <span className={cn('course-type-label', `course-tone-${type.tone}`)}><type.Icon />{type.label}</span>
        {duration ? <span><Clock3 />{duration}</span> : null}
        {required != null ? <span>{required ? 'Required' : 'Optional'}</span> : null}
        {completed != null ? <span className={cn('course-completion', completed && 'is-complete')}>{completed ? <CheckCircle2 /> : <span aria-hidden="true" className="course-status-dot" />}{completed ? 'Completed' : 'Not completed'}</span> : null}
        {children}
      </div>
    </div>
  </header>
}

export function ActivityNavigation({ previous, next, onPrevious, onNext, disabled = false }: { previous?: string; next?: string; onPrevious: () => void; onNext: () => void; disabled?: boolean }) {
  return <nav aria-label="Activity navigation" className="course-activity-navigation">
    <Button variant="secondary" disabled={disabled || !previous} onClick={onPrevious}><ArrowLeft /><span><small>Previous activity</small><strong>{previous ?? 'Start of this section'}</strong></span></Button>
    <Button variant="secondary" disabled={disabled || !next} onClick={onNext}><span><small>Next activity</small><strong>{next ?? 'End of this section'}</strong></span><ArrowRight /></Button>
  </nav>
}

export function CourseAudio(props: ComponentProps<'audio'>) {
  const audio = useRef<HTMLAudioElement>(null)
  const [speed, setSpeed] = useState('1')
  return <div className="course-audio-panel">
    <div className="flex items-center gap-3"><ActivityIcon kind="podcast" /><div><h3 className="font-semibold">Listen and learn</h3><p>Pause, revisit and listen at your own pace.</p></div></div>
    <audio {...props} ref={audio} controls className="w-full" onRateChange={event => { setSpeed(String(event.currentTarget.playbackRate)); props.onRateChange?.(event) }} />
    <label className="flex items-center justify-end gap-3 text-sm">Playback speed<NativeSelect aria-label="Playback speed" className="w-28 bg-surface text-text" value={speed} onChange={event => { if (audio.current) { audio.current.playbackRate = Number(event.target.value); setSpeed(event.target.value) } }}>{[0.75, 1, 1.25, 1.5, 2].map(rate => <option key={rate} value={rate}>{rate}×</option>)}</NativeSelect></label>
  </div>
}
