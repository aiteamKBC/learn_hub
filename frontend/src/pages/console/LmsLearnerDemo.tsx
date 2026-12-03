import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useReviewActivity, useReviewQuiz } from '@/features/console/lms-review'
import { DemoPlaybackContext, useDemoPlayback } from '@/features/console/lms-demo-playback'
import { clock, loadPlayerJs, type BunnyPlayer } from '@/features/learning/bunny'
import { Question } from '@/pages/learn/LmsLearningPage'

type Activity = NonNullable<ReturnType<typeof useReviewActivity>['data']>
type PreviewQuiz = NonNullable<Activity['quiz']>

export function DemoBunnyFrame({ url, title, className }: { url: string; title: string; className: string }) {
  const frame = useRef<HTMLIFrameElement>(null)
  const playback = useDemoPlayback()
  const [bridge, setBridge] = useState<'loading' | 'ready' | 'unavailable'>(() => window.playerjs ? 'ready' : 'loading')
  useEffect(() => {
    if (!playback) return
    let active = true
    void loadPlayerJs().then(() => { if (active) setBridge('ready') }).catch(() => { if (active) setBridge('unavailable') })
    return () => { active = false }
  }, [playback])
  useEffect(() => {
    if (!playback || bridge !== 'ready' || !frame.current || !window.playerjs) return
    let active = true
    const player = new window.playerjs.Player(frame.current) as BunnyPlayer & { getPaused?: (callback: (paused: boolean) => void) => void }
    player.on('ready', () => {
      if (!active) return
      player.on('play', () => { if (active) playback.start() })
      player.on('pause', () => { if (active) playback.pause() })
      player.on('ended', () => { if (active) playback.pause() })
      player.getPaused?.(paused => { if (active && !paused) playback.start() })
    })
    return () => { active = false; for (const event of ['ready', 'play', 'pause', 'ended']) player.off(event); playback.pause() }
  }, [url, playback, bridge])
  // Load the bridge before mounting its iframe so the initial ready event cannot be lost.
  if (playback && bridge === 'loading') return <Skeleton className={className} />
  return <div className="grid gap-3"><iframe ref={frame} src={url} title={title} className={className} allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen />{playback && bridge === 'unavailable' ? <p role="status" className="text-sm text-muted">The video timer could not connect. Use Start activity to time this preview.</p> : null}</div>
}

export function DemoActivity({ children }: { children: ReactNode }) {
  const accrued = useRef(0)
  const since = useRef<number | null>(null)
  const [seconds, setSeconds] = useState(0)
  const [running, setRunning] = useState(false)
  const [finished, setFinished] = useState(false)
  const pause = useCallback(() => {
    if (since.current !== null) accrued.current += Math.max(0, Date.now() - since.current)
    since.current = null
    setSeconds(Math.floor(accrued.current / 1000))
    setRunning(false)
  }, [])
  const start = useCallback(() => {
    if (since.current === null && !document.hidden) since.current = Date.now()
    setRunning(since.current !== null)
    setFinished(false)
  }, [])
  const controls = useMemo(() => ({ start, pause }), [start, pause])
  useEffect(() => {
    if (!running) return
    const timer = window.setInterval(() => setSeconds(Math.floor((accrued.current + (since.current === null ? 0 : Date.now() - since.current)) / 1000)), 1000)
    const visibility = () => { if (document.hidden) pause() }
    document.addEventListener('visibilitychange', visibility)
    return () => { window.clearInterval(timer); document.removeEventListener('visibilitychange', visibility) }
  }, [running, pause])
  return <DemoPlaybackContext.Provider value={controls}><section className="grid min-w-0 gap-6">
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-surface-2 p-4">
      <div><p className="font-semibold">Activity preview</p><p className="mt-1 text-sm text-muted">Time in preview <span aria-label="Activity preview timer" className="font-mono tabular-nums text-ink">{clock(seconds)}</span>{running ? ' · Running' : ' · Paused'}</p></div>
      <div className="flex flex-wrap gap-2">{!finished ? <><Button variant="secondary" onClick={running ? pause : start}>{running ? 'Pause timer' : seconds ? 'Resume timer' : 'Start activity'}</Button><Button variant="secondary" onClick={() => { pause(); setFinished(true) }}>Finish preview</Button></> : <Button variant="secondary" onClick={() => { accrued.current = 0; since.current = null; setSeconds(0); setFinished(false) }}>Reset preview</Button>}</div>
    </div>
    {finished ? <p role="status" className="rounded-xl bg-primary-soft p-4 font-medium">Activity preview finished. No learner progress or tokens were changed.</p> : null}
    {children}
    <p className="text-sm text-muted">The timer follows supported video/audio playback. Use Start activity for reading or an external player. This preview does not save learner time or charge tokens.</p>
  </section></DemoPlaybackContext.Provider>
}

export function DemoQuiz({ source, component, quiz, fingerprint }: { source: string; component: string; quiz: PreviewQuiz; fingerprint: string }) {
  const grade = useReviewQuiz(source, component)
  const initial = () => Object.fromEntries(quiz.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)]))
  const [answers, setAnswers] = useState<Record<string, unknown>>(initial)
  const [startedAt, setStartedAt] = useState<number | null>(null)
  const [seconds, setSeconds] = useState(quiz.duration_seconds)
  const latest = useRef(answers)
  const automatic = useRef(false)
  const send = grade.mutate
  useEffect(() => { latest.current = answers }, [answers])
  const finished = !!grade.data
  useEffect(() => {
    if (startedAt === null || finished) return
    const timer = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedAt) / 1000)
      const left = quiz.duration_seconds ? Math.max(0, quiz.duration_seconds - elapsed) : elapsed
      setSeconds(left)
      if (quiz.duration_seconds && left === 0 && !automatic.current) {
        automatic.current = true
        send({ fingerprint, answers: latest.current })
      }
    }, 1000)
    return () => window.clearInterval(timer)
  }, [startedAt, finished, quiz.duration_seconds, send, fingerprint])
  if (finished) return <section className="grid gap-4 rounded-xl border border-border bg-primary-soft p-5"><h3 className="text-xl font-semibold">Quiz submitted (demo)</h3><p role="status" className="text-xl font-semibold">{grade.data!.grade_pct}% · {grade.data!.passed ? 'Passed' : 'Not passed'}</p><p className="text-sm">No learner attempt, progress or token debit was saved.</p><Button variant="secondary" onClick={() => { grade.reset(); setAnswers(initial()); setStartedAt(null); setSeconds(quiz.duration_seconds); automatic.current = false }}>Try again</Button></section>
  if (startedAt === null) return <section className="grid gap-4 rounded-xl border border-border p-5"><h3 className="text-xl font-semibold">Quiz preview</h3><p>{quiz.questions.length} questions · {quiz.duration_seconds ? `${clock(quiz.duration_seconds)} time limit` : 'No time limit'}</p><p className="text-sm text-muted">Try the learner experience. Answers stay in this preview.</p><div><Button onClick={() => { setStartedAt(Date.now()); setSeconds(quiz.duration_seconds) }}>Start quiz</Button></div></section>
  return <form className="grid gap-6 [&_label]:text-base [&_textarea]:text-base" onSubmit={event => { event.preventDefault(); if (!grade.isPending) send({ fingerprint, answers }) }}>
    <div className="sticky top-3 z-10 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4"><span className="font-semibold">Quiz in progress · Demo</span><span aria-label="Quiz preview timer" className="font-mono text-lg tabular-nums">{clock(seconds)} {quiz.duration_seconds ? 'remaining' : 'elapsed'}</span></div>
    {grade.error ? <ErrorState message={grade.error.message} onRetry={() => send({ fingerprint, answers })} /> : null}
    <fieldset disabled={grade.isPending} className="grid gap-6">{quiz.questions.map(question => <Question preview key={question.id} question={question} value={answers[String(question.id)]} change={value => setAnswers(previous => ({ ...previous, [String(question.id)]: value }))} access="" component={component} />)}</fieldset>
    <div><Button type="submit" loading={grade.isPending}>Submit answers</Button></div>
  </form>
}

export function DemoResponse() {
  const [text, setText] = useState('')
  const [attachment, setAttachment] = useState('')
  const [submitted, setSubmitted] = useState(false)
  return <section className="grid gap-3 rounded-xl border border-border p-5"><h3 className="font-semibold">Your response</h3>{submitted ? <><p role="status" className="rounded-xl bg-primary-soft p-4">Response submitted (demo). No response or file was uploaded.</p><Button variant="secondary" onClick={() => setSubmitted(false)}>Edit demo response</Button></> : <><textarea className="min-h-32 rounded-xl border border-border bg-surface p-3" aria-label="Preview response" value={text} onChange={event => setText(event.target.value)} placeholder="Enter your response" /><label className="grid gap-2">Supporting file<input type="file" aria-label="Preview attachment" onChange={event => setAttachment(event.target.files?.[0]?.name ?? '')} /></label>{attachment ? <p className="text-sm text-muted">Selected for this demo: {attachment}</p> : null}<p className="text-sm text-muted">Demo only. Nothing is uploaded or submitted to a tutor.</p><div><Button disabled={!text.trim() && !attachment} onClick={() => setSubmitted(true)}>Submit response</Button></div></>}</section>
}
