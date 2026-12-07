import { LearningDetails } from '@/components/learning/LearningTools'
import { Avatar } from '@/components/ui/avatar'
import { LearnerCourseCoaching } from '@/features/commerce/coaching'
import { ArrowDown, ArrowLeft, ArrowUp, BookOpen, CheckCircle2, ExternalLink, ListTree, LockKeyhole, PanelLeftClose, RefreshCw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Logo } from '@/components/ui/logo'
import { Progress } from '@/components/ui/progress'
import { SectionCards } from '@/components/learning/SectionCards'
import { ActivityHeading, ActivityIcon, ActivityNavigation, CourseAudio, activityType, sectionTitle } from '@/components/learning/CourseWorkspace'
import { cn } from '@/lib/cn'
import { type LmsQuestion, type LmsQuiz, useLmsActivity, useLmsAsset, useLmsAttempts, useLmsDocument, useLmsLibrary, useLmsPlayer, useLmsPlayerWeek, useLmsProgress, useLmsStartQuiz, useLmsSubmitQuiz } from '@/features/learning/lms'
import { useInWorkspace } from '@/lib/course-links'
import { Link, useNavigate } from '@/lib/router'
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
  return <fieldset className="course-quiz-question grid gap-3 rounded-xl border border-border p-4"><legend className="max-w-full px-2 font-medium"><span className="prose max-w-none break-words dark:prose-invert" dangerouslySetInnerHTML={{ __html: question.text }} /></legend>{question.imageAssetId && !preview ? <QuizImage access={access} component={component} asset={question.imageAssetId} alt="Question diagram" /> : question.imageUrl ? <img src={question.imageUrl} alt="Question diagram" className="max-h-72 max-w-full object-contain" /> : null}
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
  return <section className="grid gap-5">{history.error ? <ErrorState message={history.error.message} onRetry={() => void history.refetch()} /> : null}{!quiz ? <div className="grid justify-items-start gap-5 rounded-xl bg-surface-2 p-6 sm:p-8"><ActivityIcon kind="quiz" /><div><h3 className="text-xl font-semibold">Check your understanding</h3><p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">Take your time to read each question. Your result will be saved to your learning record when you submit.</p></div><Button loading={start.isPending} onClick={() => start.mutate(undefined, { onSuccess: setQuiz, onError: error => toast.error(error.message) })}>{history.data?.items.some(item => item.status === 'in_progress') ? 'Resume quiz' : 'Start quiz'}</Button></div> : <ActiveQuiz key={quiz.id} quiz={quiz} access={access} component={component} />}{history.data?.items.some(attempt => attempt.status === 'graded') ? <LearningDetails title="Previous quiz results"><div className="grid gap-3">{history.data?.items.filter(attempt => attempt.status === 'graded').map(attempt => <p key={attempt.id} className="rounded-xl border border-border bg-surface-2 p-4 text-sm">Attempt {attempt.attempt_no}: {String(attempt.result.grade_pct)}% · {attempt.result.timed_out ? 'Time limit ended' : attempt.result.passed ? 'Passed' : 'Not passed'}</p>)}</div></LearningDetails> : null}</section>
}

function ActiveQuiz({ quiz, access, component }: { quiz: LmsQuiz; access: string; component: string }) {
  const submit = useLmsSubmitQuiz(access)
  const draftKey = `lms-quiz:${access}:${quiz.id}`
  const [answers, setAnswers] = useState<Record<string, unknown>>(() => {
    try { const saved = sessionStorage.getItem(draftKey); if (saved) { const parsed: unknown = JSON.parse(saved); if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Record<string, unknown> } } catch { /* Storage may be unavailable in a private browser. */ }
    return Object.fromEntries(quiz.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)]))
  })
  const [questionIndex, setQuestionIndex] = useState(0)
  const [reviewing, setReviewing] = useState(false)
  const questionHeading = useRef<HTMLHeadingElement>(null)
  useEffect(() => { questionHeading.current?.focus() }, [questionIndex, reviewing])
  const remaining = () => Math.max(0, Math.ceil((new Date(quiz.started_at).getTime() + quiz.duration_seconds * 1000 - Date.now()) / 1000))
  const [seconds, setSeconds] = useState(remaining)
  const latest = useRef(answers)
  const timed = useRef(false)
  const send = submit.mutate
  useEffect(() => { latest.current = answers; try { sessionStorage.setItem(draftKey, JSON.stringify(answers)) } catch { /* A full storage quota must not prevent submission. */ } }, [answers, draftKey])
  const finished = !!submit.data
  const answeredCount = quiz.questions.filter(question => { const answer = answers[String(question.id)]; return Array.isArray(answer) ? answer.length > 0 : typeof answer === 'string' ? !!answer.trim() : answer != null && (typeof answer !== 'object' || Object.keys(answer).length > 0) }).length
  useEffect(() => {
    if (!quiz.duration_seconds || finished) return
    const update = () => { const left = Math.max(0, Math.ceil((new Date(quiz.started_at).getTime() + quiz.duration_seconds * 1000 - Date.now()) / 1000)); setSeconds(left); if (!left && !timed.current) { timed.current = true; send({ attempt: quiz.id, answers: latest.current }) } }
    const timer = window.setInterval(update, 1000)
    update()
    return () => window.clearInterval(timer)
  }, [quiz.duration_seconds, quiz.started_at, quiz.id, send, finished])
  useEffect(() => { if (submit.data) { try { sessionStorage.removeItem(draftKey) } catch { /* Storage is optional. */ } } }, [submit.data, draftKey])
  if (submit.data) return <Card className="p-5"><h3 className="font-semibold">Quiz submitted</h3><p className="mt-2 text-sm text-muted">Your result and this attempt have been saved.</p><p className="mt-3 text-lg font-semibold">{String(submit.data.result.grade_pct ?? '')}% · {submit.data.result.passed ? 'Passed' : 'Not passed'}</p></Card>
  const answered = (id: string | number) => { const value = answers[String(id)]; return Array.isArray(value) ? value.length > 0 : typeof value === 'string' ? !!value.trim() : value != null && (typeof value !== 'object' || Object.keys(value).length > 0) }
  const question = quiz.questions[questionIndex]
  const go = (index: number) => { setQuestionIndex(index); setReviewing(false) }
  return <form className="course-quiz-flow grid gap-6" onSubmit={event => { event.preventDefault(); if (!reviewing) { setReviewing(true); return }; send({ attempt: quiz.id, answers }, { onError: error => toast.error(error.message) }) }}>
    <div className="grid gap-3 rounded-xl bg-surface-2 p-5"><div className="flex flex-wrap items-center justify-between gap-2"><p className="text-muted">Attempt {quiz.attempt_no}{quiz.duration_seconds ? ` · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} remaining` : ''}</p><span>{answeredCount} of {quiz.questions.length} answered</span></div><Progress value={quiz.questions.length ? answeredCount / quiz.questions.length * 100 : 0} label="Questions answered" /></div>
    {submit.error ? <ErrorState message={submit.error.message} onRetry={() => send({ attempt: quiz.id, answers })} /> : null}
    <h3 ref={questionHeading} tabIndex={-1} className="text-xl font-semibold">{reviewing ? 'Review your answers' : `Question ${questionIndex + 1} of ${quiz.questions.length}`}</h3>
    {reviewing ? <><p>Check any question before submitting. You can return to your answers.</p><div className="grid gap-2">{quiz.questions.map((item, index) => <Button key={item.id} type="button" variant="secondary" className="h-auto min-h-12 justify-between whitespace-normal text-left" onClick={() => go(index)}>Question {index + 1}<span>{answered(item.id) ? 'Answered' : 'Not answered — review'}</span></Button>)}</div><Button type="submit" className="justify-self-start" loading={submit.isPending}>Submit answers</Button></> : <>
      {question ? <Question key={question.id} access={access} component={component} question={question} value={answers[String(question.id)]} change={value => setAnswers(previous => ({ ...previous, [String(question.id)]: value }))} /> : null}
      <div className="flex flex-wrap justify-between gap-3"><Button type="button" variant="secondary" disabled={questionIndex === 0} onClick={() => go(questionIndex - 1)}>Previous question</Button><Button type="button" onClick={() => questionIndex < quiz.questions.length - 1 ? go(questionIndex + 1) : setReviewing(true)}>{questionIndex < quiz.questions.length - 1 ? 'Next question' : 'Review answers'}</Button></div>
      <LearningDetails title="Go to a question"><label className="grid gap-2">Choose a question<NativeSelect aria-label="Choose a question" value={questionIndex} onChange={event => go(Number(event.target.value))}>{quiz.questions.map((item, index) => <option key={item.id} value={index}>Question {index + 1} · {answered(item.id) ? 'Answered' : 'Not answered'}</option>)}</NativeSelect></label></LearningDetails>
    </>}
  </form>
}

function LearningDocument({ access, component, asset }: { access: string; component: string; asset: string }) {
  const query = useLmsDocument(access, component, asset)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <div className="grid gap-3"><p role="status" className="text-sm text-muted">Preparing document preview…</p><Skeleton className="h-80" /></div>
  return <iframe className="h-[65vh] min-h-80 w-full rounded-xl border border-border" title="Learning document preview" src={query.data.url} />
}

function Asset({ access, component, asset, position, refresh, title }: { access: string; component: string; asset: string; position: number; refresh: () => void; title: string }) {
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
      : query.data.kind === 'podcast' ? <CourseAudio heading={title} refreshSource={() => void query.refetch()} src={url} onLoadedMetadata={event => { event.currentTarget.currentTime = resume.current; update(event.currentTarget) }} onTimeUpdate={event => update(event.currentTarget)} onEnded={event => update(event.currentTarget, true)} />
        : query.data.kind === 'image' ? <img src={url} alt="Activity material" className="max-h-[65vh] max-w-full rounded-xl object-contain" /> : ['powerpoint', 'document'].includes(query.data.kind) ? <LearningDocument access={access} component={component} asset={asset} />
          : <iframe className="h-[65vh] min-h-80 w-full rounded-xl border border-border" title="Learning resource" src={url} />}
    <LearningDetails title="File options"><div className="flex flex-wrap gap-2"><Button variant="ghost" size="sm" onClick={() => { refresh(); void query.refetch() }}><RefreshCw /> Refresh file</Button><Button asChild variant="ghost" size="sm"><a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink /> Open resource</a></Button></div></LearningDetails>
  </div>
}

function Activity({ access, component, context, required }: { access: string; component: string; context?: string; required?: boolean | null }) {
  const query = useLmsActivity(access, component)
  const save = useLmsProgress(access, component)
  const [response, setResponse] = useState('')
  const [notice, setNotice] = useState('')
  const [assetId, setAssetId] = useState('')
  useEffect(() => { setResponse(query.data?.response ?? '') }, [query.data?.response])
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-96" />
  const activity = query.data
  const asset = activity.assets.find(item => item.id === assetId) ?? activity.assets[0]
  return <article className="course-learning-activity">
    <ActivityHeading title={activity.title} kind={activity.reflection_work_required ? 'reflection' : activity.kind} context={context} required={required} completed={activity.completed} />
    {activity.assets.length > 1 ? <label className="grid gap-2 text-sm font-medium">Learning resource<NativeSelect value={asset?.id ?? ''} onChange={event => setAssetId(event.target.value)}>{activity.assets.map((item, index) => <option key={item.id} value={item.id}>{item.kind === 'video' ? 'Video' : item.kind === 'podcast' ? 'Audio' : item.kind === 'powerpoint' ? 'Slides' : 'Reading file'} {index + 1}</option>)}</NativeSelect></label> : null}
    {asset ? <div className="course-content-card"><Asset key={asset.id} access={access} component={component} asset={asset.id} title={activity.title} position={activity.position_sec} refresh={() => { setAssetId(''); void query.refetch() }} /></div> : null}
    {activity.body.trim() ? <section aria-label="Activity material" className="course-content-card">{asset && ['video', 'podcast', 'audio', 'live_session', 'recording_placeholder'].includes(activity.kind) ? <LearningDetails title="Learning notes and transcript"><div className="course-reading min-w-0 overflow-x-auto" dangerouslySetInnerHTML={{ __html: activity.body }} /></LearningDetails> : <div className="course-reading min-w-0 overflow-x-auto" dangerouslySetInnerHTML={{ __html: activity.body }} />}</section> : null}
    {activity.kind === 'quiz' ? <div className="course-content-card"><Quiz access={access} component={component} /></div> : activity.kind === 'assignment' ? <div className="course-content-card"><LmsWork access={access} component={component} /></div> : activity.reflection_work_required ? null : <section className="course-complete-panel">
      <LearningDetails title={response ? 'Your notes' : 'Add personal notes (optional)'}><div className="course-notes"><label className="grid gap-3 font-semibold">Your notes<Textarea value={response} maxLength={20000} placeholder="Write what you learned and how you will apply it…" onChange={event => { setResponse(event.target.value); setNotice('') }} /></label><Button className="justify-self-start" variant="secondary" loading={save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: false }, { onSuccess: () => setNotice('Notes saved'), onError: error => toast.error(error.message) })}>Save notes</Button></div></LearningDetails>
      <div className="course-complete-action">{['live_session', 'recording_placeholder'].includes(activity.kind) ? <p className="text-muted">{activity.completed ? 'Completed' : 'Use Sessions and recordings for this activity.'}</p> : <><p>{activity.completed ? 'You have completed this activity.' : 'Finished with this activity?'}</p><Button disabled={activity.completed || save.isPending} loading={save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: true }, { onSuccess: () => setNotice('Activity completed'), onError: error => toast.error(error.message) })}>{activity.completed ? <CheckCircle2 /> : null}{activity.completed ? 'Completed' : 'Complete activity'}</Button></>}</div>
    </section>}
    {notice ? <p role="status" className="course-save-notice">{notice}</p> : null}
    {activity.reflection_work_required ? <LmsReflection access={access} component={component} /> : null}
  </article>
}

export function LmsLearningPage() {
  const { accessId = '', weekId: weekParam } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const inWorkspace = useInWorkspace()
  const query = useLmsPlayer(accessId)
  const [outlineOpen, setOutlineOpen] = useState(true)
  const [drawer, setDrawer] = useState(false)
  // A section opens on its own page; ?week= is still read so older links keep working.
  const weekId = weekParam ?? params.get('week') ?? ''
  const selected = params.get('activity') ?? ''
  const week = useLmsPlayerWeek(accessId, query.data ? weekId : '')
  const activities = week.data?.pages.flatMap(page => page.week.components) ?? []
  const activity = activities.find(item => item.id === selected)
  const coursePath = `/learn/materials/${accessId}`
  const sectionPath = (id: string) => `${coursePath}/sections/${id}`
  const chooseWeek = (id: string) => navigate(sectionPath(id))
  const chooseActivity = (id: string, targetWeek = weekId) => {
    if (targetWeek && targetWeek !== weekId) return navigate(`${sectionPath(targetWeek)}?activity=${encodeURIComponent(id)}`)
    setParams(previous => {
      const next = new URLSearchParams(previous)
      next.delete('week')
      next.set('activity', id)
      return next
    }, { preventScrollReset: true })
  }
  const section = query.data?.weeks.find(item => item.id === weekId)
  const index = activities.findIndex(item => item.id === selected)
  const previous = activities[index - 1]
  const next = activities[index + 1]
  const sectionIndex = query.data?.weeks.findIndex(item => item.id === weekId) ?? -1
  const previousSection = query.data?.weeks[sectionIndex - 1]
  const nextSection = query.data?.weeks[sectionIndex + 1]
  const pick = (id: string) => { chooseActivity(id); setDrawer(false) }
  const sectionPct = section?.component_count ? Math.round((section.completed_count / section.component_count) * 100) : 0
  const firstOpen = activities.find(item => !item.completed && !item.locked) ?? activities[0]
  const outline = <div className="course-outline" aria-label="Section contents">
    <div className="course-outline-header"><div className="min-w-0"><Link to={coursePath} className="mb-2 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-primary"><ArrowLeft className="size-4" />All sections</Link><h2><BookOpen />{section ? `Section ${sectionIndex + 1}` : 'Section'}</h2><p>{section ? `${section.completed_count} of ${section.component_count} activities completed` : ''}</p>{section ? <Progress value={sectionPct} label="Section progress" className="mt-2 h-1.5" /> : null}</div><Button variant="ghost" size="icon-sm" aria-label="Hide section contents" className="hidden min-[1100px]:inline-flex" onClick={() => setOutlineOpen(false)}><PanelLeftClose /></Button></div>
    <div className="course-outline-scroll" data-lenis-prevent>{week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : !week.data ? <Skeleton className="m-3 h-32" /> : <nav aria-label={section ? sectionTitle(section.title) : 'Section activities'} className="course-outline-activities">{activities.map(child => <button type="button" key={child.id} aria-current={selected === child.id ? 'page' : undefined} className="course-outline-activity" onClick={() => pick(child.id)}><ActivityIcon kind={child.kind} /><span><strong>{child.title}</strong><small>{activityType(child.kind).label}{child.required != null ? ` · ${child.required ? 'Required' : 'Optional'}` : ''}</small><small className={cn('course-outline-status', child.completed && 'is-complete')}>{child.locked ? <><LockKeyhole />Locked</> : child.completed ? <><CheckCircle2 />Completed</> : null}</small></span></button>)}{week.hasNextPage ? <Button variant="ghost" loading={week.isFetchingNextPage} onClick={() => void week.fetchNextPage()}>More activities</Button> : null}</nav>}</div>
  </div>
  const teachingTeam = query.data?.teaching_team?.length ? <details className="mb-5 rounded-xl border border-border bg-surface p-4"><summary className="cursor-pointer font-semibold">Your teaching team</summary><div className="mt-4 flex flex-wrap gap-5">{query.data.teaching_team.map(person => <div key={person.id} className="flex items-center gap-3"><Avatar name={person.name} src={person.avatar_url} /><div><p className="font-medium">{person.name}</p><p className="text-sm text-muted">{person.role === 'coach' ? 'Coach' : person.role === 'co_instructor' ? 'Coach' : person.role === 'lead_instructor' ? 'Lead instructor' : 'Instructor'}</p></div></div>)}</div></details> : null
  return <div className={cn('course-workspace calm-learning text-base leading-relaxed', inWorkspace ? 'is-in-workspace' : 'min-h-screen')}><div>
    {inWorkspace ? <Link to={weekId ? coursePath : '/learn'} className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-primary"><ArrowLeft className="size-4" />{weekId ? 'All sections' : 'My learning'}</Link> : <div className="course-brand-bar"><Link to="/learn" aria-label="My learning"><Logo /></Link><Link to={weekId ? coursePath : '/learn'} className="text-sm font-medium"><ArrowLeft className="size-4" />{weekId ? 'All sections' : 'My Learning'}</Link></div>}
    {query.error ? <div className="course-body"><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /></div> : !query.data ? <div className="course-body"><Skeleton className="h-24" /><Skeleton className="mt-6 h-[65vh]" /></div> : <>
      <header className="course-topline"><div className="course-title">{section ? <p className="text-sm font-medium text-muted">{query.data.title} · Section {sectionIndex + 1} of {query.data.weeks.length}</p> : null}<h1>{section ? sectionTitle(section.title) : query.data.title}</h1><p>{section ? `${section.component_count} activities` : `${query.data.weeks.length} Sections · ${query.data.component_count} activities`}</p></div><div className="course-progress"><div><span>{section ? 'Section progress' : 'Your progress'}</span><strong>{section ? sectionPct : Math.round(query.data.progress_pct)}%</strong></div><Progress value={section ? sectionPct : query.data.progress_pct} label={section ? 'Section progress' : 'Course progress'} className="h-2.5" /><p>{section ? `${section.completed_count} of ${section.component_count}` : `${query.data.completed_count} of ${query.data.component_count}`} activities completed</p></div></header>
      {!weekId ? <main className="course-body animate-reveal">
        {teachingTeam}
        <LearnerCourseCoaching access={accessId} />
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-xl font-semibold tracking-tight">Course sections</h2><p className="text-sm text-muted">Choose a section to see its activities and start learning.</p></div>{query.data.resume_component_id ? <Button onClick={() => chooseActivity(query.data!.resume_component_id!, query.data!.resume_week_id ?? '')}>Continue learning</Button> : null}</div>
        {query.data.weeks.length ? <SectionCards weeks={query.data.weeks} resumeWeek={query.data.resume_week_id} open={chooseWeek} /> : <div className="course-content-card"><EmptyState icon={<BookOpen />} title="No sections yet" body="This course has no sections to show yet." /></div>}
        {query.data.has_delivery ? <div className="mt-6"><LmsDelivery access={accessId} component="" openByDefault={false} /></div> : null}
        <LmsAchievement access={accessId} />
      </main> : !section ? <main className="course-body"><div className="course-content-card"><EmptyState icon={<BookOpen />} title="Section not found" body="This section is not part of the course any more." action={<Button asChild variant="secondary"><Link to={coursePath}>All sections</Link></Button>} /></div></main> : <main className="course-body"><div className={cn('course-columns', !outlineOpen && 'is-outline-hidden')}>
        {outlineOpen ? <aside>{outline}</aside> : null}
        <div className="course-main"><div className="course-view-tools"><Button variant="ghost" className="hidden min-[1100px]:inline-flex" aria-pressed={!outlineOpen} onClick={() => setOutlineOpen(value => !value)}>{outlineOpen ? 'Focus on activity' : 'Show section contents'}</Button></div>
          <Button variant="secondary" className="course-mobile-contents" onClick={() => { if (window.matchMedia('(min-width: 1100px)').matches) setOutlineOpen(true); else setDrawer(true) }}><ListTree />Section contents</Button>
          {activity?.locked ? <div className="course-content-card grid gap-4"><EmptyState icon={<LockKeyhole />} title="This activity is locked" body="Pay its course stage or choose a content offer to unlock this activity." />{query.data.course_slug ? <Button asChild variant="secondary"><Link to={`/courses/${query.data.course_slug}`}>View course access options</Link></Button> : null}<Button asChild variant="ghost"><Link to="/account/instalments">Your course payments</Link></Button></div> : selected && !week.data ? week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : <Skeleton className="h-80" /> : selected ? <Activity key={selected} access={accessId} component={selected} context={`${sectionTitle(section.title)}${index >= 0 ? ` · Activity ${index + 1} of ${section.component_count}` : ''}`} required={activity?.required} /> : <div className="course-content-card"><EmptyState icon={<BookOpen />} title={sectionPct >= 100 ? 'Section completed' : sectionPct > 0 ? 'Pick up where you left off' : 'Ready to start this section'} body="Choose an activity from the section contents, or start with the next one." action={firstOpen ? <Button onClick={() => chooseActivity(firstOpen.id)}>{sectionPct > 0 ? 'Continue' : 'Start learning'}</Button> : null} /></div>}
          {query.data.has_delivery ? <LmsDelivery access={accessId} component={selected} openByDefault={!!activity && ['live_session', 'recording_placeholder'].includes(activity.kind)} /> : null}
          {selected && index >= 0 ? <ActivityNavigation previous={previous?.title ?? (previousSection ? sectionTitle(previousSection.title) : undefined)} next={next?.title ?? (week.hasNextPage ? 'More activities in this section' : nextSection ? sectionTitle(nextSection.title) : undefined)} onPrevious={() => previous ? chooseActivity(previous.id) : previousSection && chooseWeek(previousSection.id)} onNext={() => next ? chooseActivity(next.id) : week.hasNextPage ? void week.fetchNextPage() : nextSection && chooseWeek(nextSection.id)} /> : null}
        </div>
      </div></main>}
      <Dialog open={drawer} onOpenChange={setDrawer}><DialogContent title="Section contents" side="left" className="course-outline-drawer w-[min(360px,92vw)]">{outline}</DialogContent></Dialog>
    </>}
  </div></div>
}
