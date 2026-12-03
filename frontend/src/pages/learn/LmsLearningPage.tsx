import { ArrowDown, ArrowLeft, ArrowUp, BookOpen, CheckCircle2, ExternalLink, LockKeyhole, RefreshCw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Backdrop } from '@/components/art/backdrops'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type LmsQuestion, type LmsQuiz, useLmsActivity, useLmsAsset, useLmsAttempts, useLmsDocument, useLmsLibrary, useLmsPlayer, useLmsPlayerWeek, useLmsProgress, useLmsStartQuiz, useLmsSubmitQuiz } from '@/features/learning/lms'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { LmsYouTube } from './LmsYouTube'
import { LmsDelivery } from './LmsDelivery'
import { LmsWork } from './LmsWork'
import { LmsReflection } from './LmsReflection'
import { LmsAchievement } from './LmsAchievement'

export function LmsLibraryCards() {
  const query = useLmsLibrary()
  const materials = query.data?.pages.flatMap(page => page.items).filter(item => !item.enrollment_id) ?? []
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!materials.length) return null
  return <section aria-label="Assigned learning materials" className="my-6 grid gap-3"><h2 className="text-lg font-semibold">Your learning materials</h2><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{materials.map(item => <Card key={item.id} className="animate-reveal p-5"><BookOpen className="mb-3 size-6 text-primary" /><h3 className="mb-4 font-semibold">{item.title}</h3>{item.group_label ? <p className="mb-3 text-sm text-muted">{item.group_label}</p> : null}<Button asChild variant="secondary"><Link to={`/learn/materials/${item.id}`}>Continue learning</Link></Button></Card>)}</div>{query.hasNextPage ? <Button variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Load more materials</Button> : null}</section>
}

function QuizImage({ access, component, asset, alt }: { access: string; component: string; asset: string; alt: string }) {
  const query = useLmsAsset(access, component, asset)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  return query.data ? <img src={query.data.url} alt={alt} className="max-h-72 max-w-full object-contain" /> : <Skeleton className="h-32" />
}

export function Question({ question, value, change, access, component, preview = false }: { question: LmsQuestion; value: unknown; change: (value: unknown) => void; access: string; component: string; preview?: boolean }) {
  const answerIds = Array.isArray(value) ? value as (number | string)[] : []
  return <fieldset className="grid gap-3 rounded-xl border border-border p-4"><legend className="max-w-full px-2 font-medium"><span className="prose max-w-none break-words dark:prose-invert" dangerouslySetInnerHTML={{ __html: question.text }} /></legend>{question.imageAssetId && !preview ? <QuizImage access={access} component={component} asset={question.imageAssetId} alt="Question diagram" /> : question.imageUrl ? <img src={question.imageUrl} alt="Question diagram" className="max-h-72 max-w-full object-contain" /> : null}
    {['single_choice', 'true_false', 'multiple_choice'].includes(question.type) ? question.answers.map(answer => <label key={answer.id} className="flex items-start gap-3 rounded-lg bg-surface-2 p-3 text-sm"><input className="mt-0.5" type={question.type === 'multiple_choice' ? 'checkbox' : 'radio'} name={`q-${question.id}`} checked={question.type === 'multiple_choice' ? answerIds.includes(answer.id) : value === answer.id} onChange={() => change(question.type === 'multiple_choice' ? answerIds.includes(answer.id) ? answerIds.filter(id => id !== answer.id) : [...answerIds, answer.id] : answer.id)} /><span className="prose max-w-none dark:prose-invert" dangerouslySetInnerHTML={{ __html: answer.text ?? '' }} /></label>)
      : ['matching', 'image_matching'].includes(question.type) ? question.answers.map(answer => <label key={answer.id} className="grid gap-2 text-sm sm:grid-cols-2 sm:items-center"><span>{answer.imageAssetId && !preview ? <QuizImage access={access} component={component} asset={answer.imageAssetId} alt={answer.label ?? 'Match this image'} /> : answer.imageUrl ? <img src={answer.imageUrl} alt={answer.label ?? 'Match this image'} className="max-h-32 max-w-full" /> : answer.label ?? answer.left}</span><NativeSelect aria-label={`Match ${answer.label ?? answer.left}`} value={String((value as Record<string, string> | undefined)?.[String(answer.id)] ?? '')} onChange={event => change({ ...(typeof value === 'object' && value ? value : {}), [String(answer.id)]: event.target.value })}><option value="">Choose a match</option>{question.rightOptions?.map((right, index) => <option key={`${right}-${index}`} value={right}>{right}</option>)}</NativeSelect></label>)
        : question.type === 'ordering' ? <div className="grid gap-2">{(answerIds.length ? answerIds : question.answers.map(answer => answer.id)).map((id, index, order) => <div key={id} className="flex items-center gap-2 rounded-lg bg-surface-2 p-3"><span className="min-w-0 flex-1 text-sm">{question.answers.find(answer => answer.id === id)?.text}</span>{([-1, 1] as const).map(direction => <Button key={direction} type="button" size="icon-sm" variant="ghost" aria-label={`Move item ${direction === -1 ? 'up' : 'down'}`} disabled={index + direction < 0 || index + direction >= order.length} onClick={() => { const moved = [...order]; [moved[index], moved[index + direction]] = [moved[index + direction], moved[index]]; change(moved) }}>{direction === -1 ? <ArrowUp /> : <ArrowDown />}</Button>)}</div>)}</div>
          : <Textarea aria-label="Your answer" value={question.type === 'keywords' && Array.isArray(value) ? value.join(', ') : typeof value === 'string' ? value : ''} placeholder={question.type === 'keywords' ? 'Separate keywords with commas' : 'Enter your answer'} onChange={event => change(question.type === 'keywords' ? event.target.value.split(',').map(word => word.trim()).filter(Boolean) : event.target.value)} />}
  </fieldset>
}

function Quiz({ access, component }: { access: string; component: string }) {
  const start = useLmsStartQuiz(access, component)
  const history = useLmsAttempts(access, component)
  const [quiz, setQuiz] = useState<LmsQuiz | null>(null)
  return <div className="grid gap-4">{history.error ? <ErrorState message={history.error.message} onRetry={() => void history.refetch()} /> : null}{history.data?.items.filter(attempt => attempt.status === 'graded').map(attempt => <p key={attempt.id} className="rounded-lg bg-surface-2 p-3 text-sm">Attempt {attempt.attempt_no}: {String(attempt.result.grade_pct)}% · {attempt.result.timed_out ? 'Time limit ended' : attempt.result.passed ? 'Passed' : 'Not passed'}</p>)}{!quiz ? <Button loading={start.isPending} onClick={() => start.mutate(undefined, { onSuccess: setQuiz, onError: error => toast.error(error.message) })}>{history.data?.items.some(item => item.status === 'in_progress') ? 'Resume quiz' : 'Start quiz'}</Button> : <ActiveQuiz key={quiz.id} quiz={quiz} access={access} component={component} />}</div>
}

function ActiveQuiz({ quiz, access, component }: { quiz: LmsQuiz; access: string; component: string }) {
  const submit = useLmsSubmitQuiz(access)
  const draftKey = `lms-quiz:${access}:${quiz.id}`
  const [answers, setAnswers] = useState<Record<string, unknown>>(() => {
    try { const saved = sessionStorage.getItem(draftKey); if (saved) { const parsed: unknown = JSON.parse(saved); if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Record<string, unknown> } } catch { /* Storage may be unavailable in a private browser. */ }
    return Object.fromEntries(quiz.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)]))
  })
  const remaining = () => Math.max(0, Math.ceil((new Date(quiz.started_at).getTime() + quiz.duration_seconds * 1000 - Date.now()) / 1000))
  const [seconds, setSeconds] = useState(remaining)
  const latest = useRef(answers)
  const timed = useRef(false)
  const send = submit.mutate
  useEffect(() => { latest.current = answers; try { sessionStorage.setItem(draftKey, JSON.stringify(answers)) } catch { /* A full storage quota must not prevent submission. */ } }, [answers, draftKey])
  const finished = !!submit.data
  useEffect(() => {
    if (!quiz.duration_seconds || finished) return
    const update = () => { const left = Math.max(0, Math.ceil((new Date(quiz.started_at).getTime() + quiz.duration_seconds * 1000 - Date.now()) / 1000)); setSeconds(left); if (!left && !timed.current) { timed.current = true; send({ attempt: quiz.id, answers: latest.current }) } }
    const timer = window.setInterval(update, 1000)
    update()
    return () => window.clearInterval(timer)
  }, [quiz.duration_seconds, quiz.started_at, quiz.id, send, finished])
  useEffect(() => { if (submit.data) { try { sessionStorage.removeItem(draftKey) } catch { /* Storage is optional. */ } } }, [submit.data, draftKey])
  if (submit.data) return <Card className="p-5"><h3 className="font-semibold">Quiz submitted</h3><p className="mt-2 text-sm text-muted">Your result and this attempt have been saved.</p><p className="mt-3 text-lg font-semibold">{String(submit.data.result.grade_pct ?? '')}% · {submit.data.result.passed ? 'Passed' : 'Not passed'}</p></Card>
  return <form className="grid gap-5" onSubmit={event => { event.preventDefault(); send({ attempt: quiz.id, answers }, { onError: error => toast.error(error.message) }) }}><p className="text-sm text-muted">Attempt {quiz.attempt_no}{quiz.duration_seconds ? ` · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} remaining` : ''}</p>{submit.error ? <ErrorState message={submit.error.message} onRetry={() => send({ attempt: quiz.id, answers })} /> : null}{quiz.questions.map(question => <Question key={question.id} access={access} component={component} question={question} value={answers[String(question.id)]} change={value => setAnswers(previous => ({ ...previous, [String(question.id)]: value }))} />)}<Button type="submit" loading={submit.isPending}>Submit answers</Button></form>
}

function LearningDocument({ access, component, asset }: { access: string; component: string; asset: string }) {
  const query = useLmsDocument(access, component, asset)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <div className="grid gap-3"><p role="status" className="text-sm text-muted">Preparing document preview…</p><Skeleton className="h-80" /></div>
  return <iframe className="h-[65vh] min-h-80 w-full rounded-xl border border-border" title="Learning document preview" src={query.data.url} />
}

function Asset({ access, component, asset, position, refresh }: { access: string; component: string; asset: string; position: number; refresh: () => void }) {
  const query = useLmsAsset(access, component, asset)
  const save = useLmsProgress(access, component)
  const last = useRef(0)
  const resume = useRef(position)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-72" />
  const url = query.data.url
  const parsed = new URL(url)
  const youtube = ['youtube.com', 'www.youtube.com', 'youtu.be'].includes(parsed.hostname)
  const youtubeId = parsed.hostname === 'youtu.be' ? parsed.pathname.slice(1) : parsed.searchParams.get('v') ?? parsed.pathname.split('/').at(-1)
  const driveId = parsed.pathname.match(/\/file\/d\/([^/]+)/)?.[1] ?? parsed.searchParams.get('id')
  const embedded = query.data.kind === 'drive_embed' && driveId ? `https://drive.google.com/file/d/${encodeURIComponent(driveId)}/preview`
    : query.data.kind === 'spotify_embed' ? `https://open.spotify.com/embed/${parsed.pathname.replace(/^\/embed\//, '').replace(/^\//, '')}`
      : query.data.kind === 'soundcloud_embed' ? url
        : query.data.kind === 'vimeo_embed' ? `https://player.vimeo.com/video/${encodeURIComponent(parsed.pathname.split('/').filter(Boolean).at(-1) ?? '')}${parsed.search}` : null
  const update = (media: HTMLMediaElement, done = false) => { resume.current = media.currentTime; if (done || Date.now() - last.current >= 15_000) { last.current = Date.now(); save.mutate({ position_sec: Math.floor(media.currentTime), complete: done, response: null }, { onError: error => { if (done) toast.error(error.message) } }) } }
  return <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-3">{youtube ? <LmsYouTube access={access} component={component} videoId={youtubeId ?? ''} position={position} />
    : embedded ? <iframe className="h-[55vh] min-h-64 w-full rounded-xl border border-border" title="Learning media" src={embedded} allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen />
      : query.data.kind === 'external_link' ? <p className="rounded-xl bg-surface-2 p-5 text-sm text-muted">Open this learning resource in a new tab. The provider may ask you to sign in.</p>
    : query.data.kind === 'video' ? <video className="aspect-video w-full rounded-xl bg-black" controls src={url} onLoadedMetadata={event => { event.currentTarget.currentTime = resume.current; update(event.currentTarget) }} onTimeUpdate={event => update(event.currentTarget)} onEnded={event => update(event.currentTarget, true)} />
      : query.data.kind === 'podcast' ? <audio className="w-full" controls src={url} onLoadedMetadata={event => { event.currentTarget.currentTime = resume.current; update(event.currentTarget) }} onTimeUpdate={event => update(event.currentTarget)} onEnded={event => update(event.currentTarget, true)} />
        : query.data.kind === 'image' ? <img src={url} alt="Activity material" className="max-h-[65vh] max-w-full rounded-xl object-contain" /> : ['powerpoint', 'document'].includes(query.data.kind) ? <LearningDocument access={access} component={component} asset={asset} />
          : <iframe className="h-[65vh] min-h-80 w-full rounded-xl border border-border" title="Learning resource" src={url} />}
    <div className="flex flex-wrap gap-2"><Button variant="ghost" size="sm" onClick={() => { refresh(); void query.refetch() }}><RefreshCw /> Refresh file</Button><Button asChild variant="ghost" size="sm"><a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink /> Open resource</a></Button></div>
  </div>
}

function Activity({ access, component }: { access: string; component: string }) {
  const query = useLmsActivity(access, component)
  const save = useLmsProgress(access, component)
  const [response, setResponse] = useState('')
  const [assetId, setAssetId] = useState('')
  useEffect(() => { setResponse(query.data?.response ?? '') }, [query.data?.response])
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-96" />
  const activity = query.data
  const asset = activity.assets.find(item => item.id === assetId) ?? activity.assets[0]
  return <article className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5"><header><Badge>{activity.kind}</Badge><h1 className="mt-3 break-words text-2xl font-bold tracking-tight">{activity.title}</h1></header>{activity.assets.length > 1 ? <label className="grid gap-2 text-sm font-medium">Learning resource<NativeSelect value={asset?.id ?? ''} onChange={event => setAssetId(event.target.value)}>{activity.assets.map((item, index) => <option key={item.id} value={item.id}>{item.kind === 'video' ? 'Video' : item.kind === 'podcast' ? 'Audio' : item.kind === 'powerpoint' ? 'Slides' : 'Reading file'} {index + 1}</option>)}</NativeSelect></label> : null}{asset ? <Asset key={asset.id} access={access} component={component} asset={asset.id} position={activity.position_sec} refresh={() => { setAssetId(''); void query.refetch() }} /> : null}{activity.body.trim() ? <div className="prose min-w-0 max-w-none overflow-x-auto break-words dark:prose-invert [&>div+div]:mt-5 [&_p+p]:mt-3 [&_h2]:mt-5 [&_h2]:font-semibold" dangerouslySetInnerHTML={{ __html: activity.body }} /> : null}{activity.kind === 'quiz' ? <Quiz access={access} component={component} /> : activity.kind === 'assignment' ? <LmsWork access={access} component={component} /> : activity.reflection_work_required ? null : <><label className="grid gap-2 text-sm font-medium">Your notes or reflection<Textarea value={response} maxLength={20000} onChange={event => setResponse(event.target.value)} /></label><div className="flex flex-wrap gap-3"><Button variant="secondary" loading={save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: false }, { onSuccess: () => toast.success('Saved'), onError: error => toast.error(error.message) })}>Save notes</Button>{["live_session", "recording_placeholder"].includes(activity.kind) ? <p className="self-center text-sm text-muted">{activity.completed ? "Completed" : "Use the sessions and recordings panel for this activity."}</p> : <Button disabled={activity.completed || save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: true }, { onSuccess: () => toast.success('Activity completed'), onError: error => toast.error(error.message) })}>{activity.completed ? <CheckCircle2 /> : null}{activity.completed ? 'Completed' : 'Complete activity'}</Button>}</div></>}{activity.reflection_work_required ? <LmsReflection access={access} component={component} /> : null}</article>
}

export function LmsLearningPage() {
  const { accessId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const query = useLmsPlayer(accessId)
  const weekId = params.get('week') ?? ''
  const selected = params.get('activity') ?? ''
  const week = useLmsPlayerWeek(accessId, query.data ? weekId : '')
  const activities = week.data?.pages.flatMap(page => page.week.components) ?? []
  const activity = activities.find(item => item.id === selected)
  const chooseWeek = (id: string) => setParams(previous => {
    const next = new URLSearchParams(previous)
    if (weekId === id) next.delete('week'); else next.set('week', id)
    next.delete('activity')
    return next
  })
  const chooseActivity = (id: string, targetWeek = weekId) => setParams(previous => {
    const next = new URLSearchParams(previous)
    if (targetWeek) next.set('week', targetWeek)
    next.set('activity', id)
    return next
  })
  return <main className="relative isolate min-h-screen px-4 py-6 text-base leading-relaxed sm:px-8"><Backdrop variant="storyboard" /><div className="relative z-10 mx-auto max-w-7xl">
    <Button asChild variant="ghost"><Link to="/learn"><ArrowLeft /> My learning</Link></Button>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="mt-6 h-96" /> : <>
      <header className="mt-5 flex flex-wrap items-center justify-between gap-4"><div><h1 className="text-2xl font-semibold">{query.data.title}</h1><p className="mt-2 text-muted">{query.data.completed_count} / {query.data.component_count} activities completed</p></div>{!selected && query.data.resume_component_id ? <Button onClick={() => chooseActivity(query.data!.resume_component_id!, query.data!.resume_week_id ?? '')}>Continue learning</Button> : null}</header>
      <LmsAchievement access={accessId} />
      {query.data.has_delivery ? <LmsDelivery access={accessId} component={selected} openByDefault={!!activity && ['live_session', 'recording_placeholder'].includes(activity.kind)} /> : null}
      <div className="mt-6 grid min-w-0 items-start gap-6 lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="grid max-h-[50dvh] gap-3 overflow-y-auto rounded-2xl border border-border bg-surface p-4 lg:sticky lg:top-6 lg:max-h-[calc(100dvh-9rem)]" aria-label="Course contents">
          <h2 className="text-lg font-semibold">Weeks</h2>
          {query.data.weeks.map(item => <section key={item.id} className="border-t border-border pt-3">
            <button type="button" aria-expanded={weekId === item.id} className={`min-h-12 w-full rounded-xl p-3 text-left font-semibold ${weekId === item.id ? 'bg-primary-soft text-primary' : 'hover:bg-surface-2'}`} onClick={() => chooseWeek(item.id)}>{item.title}<span className="mt-1 block text-sm font-normal text-muted">{item.completed_count} / {item.component_count} completed</span></button>
            {weekId === item.id ? <div className="mt-2 grid gap-2">{week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : !week.data ? <Skeleton className="h-32" /> : <nav aria-label={item.title} className="grid gap-1">{activities.map(child => <button type="button" key={child.id} aria-current={selected === child.id ? 'page' : undefined} className={`flex min-h-12 items-start gap-2 rounded-xl p-3 text-left ${selected === child.id ? 'bg-primary-soft text-primary' : 'hover:bg-surface-2'}`} onClick={() => chooseActivity(child.id)}>{child.locked ? <LockKeyhole className="mt-1 size-4 shrink-0" /> : child.completed ? <CheckCircle2 className="mt-1 size-4 shrink-0 text-success" /> : <BookOpen className="mt-1 size-4 shrink-0" />}<span>{child.title}<span className="mt-1 block text-sm capitalize text-muted">{child.kind.replaceAll('_', ' ')}{child.required != null ? ` · ${child.required ? 'Required' : 'Optional'}` : ''}</span></span></button>)}</nav>}{week.hasNextPage ? <Button variant="ghost" loading={week.isFetchingNextPage} onClick={() => void week.fetchNextPage()}>More activities</Button> : null}</div> : null}
          </section>)}
        </aside>
        <Card className="min-w-0 p-5 sm:p-7">{activity?.locked ? <div className="grid gap-4"><EmptyState icon={<LockKeyhole />} title="This activity is locked" body="Pay its course stage or choose a content offer to unlock this activity." />{query.data.course_slug ? <Button asChild variant="secondary"><Link to={`/courses/${query.data.course_slug}`}>View course access options</Link></Button> : null}<Button asChild variant="ghost"><Link to="/account/instalments">Your course payments</Link></Button></div> : selected && weekId && !week.data ? <Skeleton className="h-80" /> : selected ? <Activity key={selected} access={accessId} component={selected} /> : <EmptyState icon={<BookOpen />} title={weekId ? 'Choose an activity' : 'Choose a week'} body="Only the week and activity you open will load. Your saved learning progress is preserved." />}</Card>
      </div>
    </>}
  </div></main>
}
