import { ArrowDown, ArrowLeft, ArrowUp, BookOpen, CheckCircle2, ExternalLink, RefreshCw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Backdrop } from '@/components/art/backdrops'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type LmsQuestion, type LmsQuiz, useLmsActivity, useLmsAsset, useLmsAttempts, useLmsLibrary, useLmsPlayer, useLmsProgress, useLmsStartQuiz, useLmsSubmitQuiz } from '@/features/learning/lms'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { LmsYouTube } from './LmsYouTube'

export function LmsLibraryCards() {
  const query = useLmsLibrary()
  const materials = query.data?.pages.flatMap(page => page.items) ?? []
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!materials.length) return null
  return <section aria-label="Assigned learning materials" className="my-6 grid gap-3"><h2 className="text-lg font-semibold">Your learning materials</h2><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{materials.map(item => <Card key={item.id} className="animate-reveal p-5"><BookOpen className="mb-3 size-6 text-primary" /><h3 className="mb-4 font-semibold">{item.title}</h3><Button asChild variant="secondary"><Link to={`/learn/materials/${item.id}`}>Continue learning</Link></Button></Card>)}</div>{query.hasNextPage ? <Button variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Load more materials</Button> : null}</section>
}

function Question({ question, value, change }: { question: LmsQuestion; value: unknown; change: (value: unknown) => void }) {
  const answerIds = Array.isArray(value) ? value as number[] : []
  return <fieldset className="grid gap-3 rounded-xl border border-border p-4"><legend className="max-w-full px-2 font-medium">{question.text}</legend>{question.imageUrl ? <img src={question.imageUrl} alt="Question diagram" className="max-h-72 max-w-full object-contain" /> : null}
    {['single_choice', 'true_false', 'multiple_choice'].includes(question.type) ? question.answers.map(answer => <label key={answer.id} className="flex items-start gap-3 rounded-lg bg-surface-2 p-3 text-sm"><input className="mt-0.5" type={question.type === 'multiple_choice' ? 'checkbox' : 'radio'} name={`q-${question.id}`} checked={question.type === 'multiple_choice' ? answerIds.includes(answer.id) : value === answer.id} onChange={() => change(question.type === 'multiple_choice' ? answerIds.includes(answer.id) ? answerIds.filter(id => id !== answer.id) : [...answerIds, answer.id] : answer.id)} /><span>{answer.text}</span></label>)
      : ['matching', 'image_matching'].includes(question.type) ? question.answers.map(answer => <label key={answer.id} className="grid gap-2 text-sm sm:grid-cols-2 sm:items-center"><span>{answer.imageUrl ? <img src={answer.imageUrl} alt={answer.label ?? 'Match this image'} className="max-h-32 max-w-full" /> : answer.label ?? answer.left}</span><NativeSelect aria-label={`Match ${answer.label ?? answer.left}`} value={String((value as Record<string, string> | undefined)?.[String(answer.id)] ?? '')} onChange={event => change({ ...(typeof value === 'object' && value ? value : {}), [String(answer.id)]: event.target.value })}><option value="">Choose a match</option>{question.rightOptions?.map((right, index) => <option key={`${right}-${index}`} value={right}>{right}</option>)}</NativeSelect></label>)
        : question.type === 'ordering' ? <div className="grid gap-2">{(answerIds.length ? answerIds : question.answers.map(answer => answer.id)).map((id, index, order) => <div key={id} className="flex items-center gap-2 rounded-lg bg-surface-2 p-3"><span className="min-w-0 flex-1 text-sm">{question.answers.find(answer => answer.id === id)?.text}</span>{([-1, 1] as const).map(direction => <Button key={direction} type="button" size="icon-sm" variant="ghost" aria-label={`Move item ${direction === -1 ? 'up' : 'down'}`} disabled={index + direction < 0 || index + direction >= order.length} onClick={() => { const moved = [...order]; [moved[index], moved[index + direction]] = [moved[index + direction], moved[index]]; change(moved) }}>{direction === -1 ? <ArrowUp /> : <ArrowDown />}</Button>)}</div>)}</div>
          : <Textarea aria-label="Your answer" value={question.type === 'keywords' && Array.isArray(value) ? value.join(', ') : typeof value === 'string' ? value : ''} placeholder={question.type === 'keywords' ? 'Separate keywords with commas' : 'Enter your answer'} onChange={event => change(question.type === 'keywords' ? event.target.value.split(',').map(word => word.trim()).filter(Boolean) : event.target.value)} />}
  </fieldset>
}

function Quiz({ access, component }: { access: string; component: string }) {
  const start = useLmsStartQuiz(access, component)
  const submit = useLmsSubmitQuiz(access)
  const history = useLmsAttempts(access, component)
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  const [quiz, setQuiz] = useState<LmsQuiz | null>(null)
  if (submit.data) return <Card className="p-5"><h3 className="font-semibold">Quiz submitted</h3><p className="mt-2 text-sm text-muted">Your result and this attempt have been saved.</p><p className="mt-3 text-lg font-semibold">{String(submit.data.result.grade_pct ?? '')}% · {submit.data.result.passed ? 'Passed' : 'Not passed'}</p></Card>
  return <div className="grid gap-4">{history.data?.items.filter(attempt => attempt.status === 'graded').map(attempt => <p key={attempt.id} className="rounded-lg bg-surface-2 p-3 text-sm">Attempt {attempt.attempt_no}: {String(attempt.result.grade_pct)}% · {attempt.result.timed_out ? 'Time limit ended' : attempt.result.passed ? 'Passed' : 'Not passed'}</p>)}{!quiz ? <Button loading={start.isPending} onClick={() => start.mutate(undefined, { onSuccess: result => { setQuiz(result); setAnswers(Object.fromEntries(result.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)]))) }, onError: error => toast.error(error.message) })}>Start quiz</Button> : <form className="grid gap-5" onSubmit={event => { event.preventDefault(); submit.mutate({ attempt: quiz.id, answers }, { onError: error => toast.error(error.message) }) }}><p className="text-sm text-muted">Attempt {quiz.attempt_no}{quiz.duration_seconds ? ` · ${Math.round(quiz.duration_seconds / 60)} minutes` : ''}</p>{quiz.questions.map(question => <Question key={question.id} question={question} value={answers[String(question.id)]} change={value => setAnswers(previous => ({ ...previous, [String(question.id)]: value }))} />)}<Button type="submit" loading={submit.isPending}>Submit answers</Button></form>}</div>
}

function Asset({ access, component, asset, position }: { access: string; component: string; asset: string; position: number }) {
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
  const update = (media: HTMLMediaElement, done = false) => { resume.current = media.currentTime; if (done || Date.now() - last.current >= 15_000) { last.current = Date.now(); save.mutate({ position_sec: Math.floor(media.currentTime), complete: done, response: null }, { onError: error => { if (done) toast.error(error.message) } }) } }
  return <div className="grid gap-3">{youtube ? <LmsYouTube access={access} component={component} videoId={youtubeId ?? ''} position={position} />
    : query.data.kind === 'video' ? <video className="aspect-video w-full rounded-xl bg-black" controls src={url} onLoadedMetadata={event => { event.currentTarget.currentTime = resume.current; update(event.currentTarget) }} onTimeUpdate={event => update(event.currentTarget)} onEnded={event => update(event.currentTarget, true)} />
      : query.data.kind === 'podcast' ? <audio className="w-full" controls src={url} onLoadedMetadata={event => { event.currentTarget.currentTime = resume.current; update(event.currentTarget) }} onTimeUpdate={event => update(event.currentTarget)} onEnded={event => update(event.currentTarget, true)} />
        : <iframe className="h-[65vh] min-h-80 w-full rounded-xl border border-border" title="Learning resource" src={['powerpoint', 'document'].includes(query.data.kind) ? `https://view.officeapps.live.com/op/embed.aspx?src=${encodeURIComponent(url)}` : url} />}
    <div className="flex flex-wrap gap-2"><Button variant="ghost" size="sm" onClick={() => void query.refetch()}><RefreshCw /> Refresh file</Button><Button asChild variant="ghost" size="sm"><a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink /> Open resource</a></Button></div>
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
  return <article className="grid min-w-0 gap-5"><header><Badge>{activity.kind}</Badge><h1 className="mt-3 text-2xl font-bold tracking-tight">{activity.title}</h1></header>{activity.assets.length > 1 ? <label className="grid gap-2 text-sm font-medium">Learning resource<NativeSelect value={asset?.id ?? ''} onChange={event => { setAssetId(event.target.value); void query.refetch() }}>{activity.assets.map((item, index) => <option key={item.id} value={item.id}>{item.kind === 'video' ? 'Video' : item.kind === 'podcast' ? 'Audio' : item.kind === 'powerpoint' ? 'Slides' : 'Reading file'} {index + 1}</option>)}</NativeSelect></label> : null}{asset ? <Asset key={asset.id} access={access} component={component} asset={asset.id} position={activity.position_sec} /> : null}{activity.body.trim() ? <div className="prose max-w-none break-words dark:prose-invert [&>div+div]:mt-5 [&_p+p]:mt-3 [&_h2]:mt-5 [&_h2]:font-semibold" dangerouslySetInnerHTML={{ __html: activity.body }} /> : null}{activity.kind === 'quiz' ? <Quiz access={access} component={component} /> : <><label className="grid gap-2 text-sm font-medium">Your notes or reflection<Textarea value={response} maxLength={20000} onChange={event => setResponse(event.target.value)} /></label><div className="flex flex-wrap gap-3"><Button variant="secondary" loading={save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: false }, { onSuccess: () => toast.success('Saved'), onError: error => toast.error(error.message) })}>Save notes</Button><Button disabled={activity.completed || save.isPending} onClick={() => save.mutate({ position_sec: null, response, complete: true }, { onSuccess: () => toast.success('Activity completed'), onError: error => toast.error(error.message) })}>{activity.completed ? <CheckCircle2 /> : null}{activity.completed ? 'Completed' : 'Complete activity'}</Button></div></>}</article>
}

export function LmsLearningPage() {
  const { accessId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const query = useLmsPlayer(accessId)
  const selected = params.get('activity') ?? query.data?.weeks.flatMap(week => week.components)[0]?.id ?? ''
  return <main className="relative isolate min-h-screen px-4 py-6 sm:px-8"><Backdrop variant="storyboard" /><div className="relative z-10 mx-auto max-w-7xl"><Button asChild variant="ghost"><Link to="/learn"><ArrowLeft /> My learning</Link></Button>{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="mt-6 h-96" /> : <div className="mt-6 grid items-start gap-6 lg:grid-cols-[280px_minmax(0,1fr)]"><aside className="grid max-h-[45dvh] gap-3 overflow-y-auto rounded-2xl border border-border bg-surface p-4 lg:sticky lg:top-6 lg:max-h-[calc(100dvh-9rem)]"><h2 className="mb-2 font-semibold">{query.data.title}</h2>{query.data.weeks.map(week => <details key={week.id} open className="border-t border-border pt-3"><summary className="cursor-pointer text-sm font-semibold">{week.title}</summary><nav aria-label={week.title} className="mt-2 grid gap-1">{week.components.map(item => <button type="button" key={item.id} aria-current={selected === item.id ? 'page' : undefined} className={`flex items-start gap-2 rounded-lg p-2 text-left text-sm transition-colors ${selected === item.id ? 'bg-primary-soft text-primary' : 'hover:bg-surface-2'}`} onClick={() => setParams({ activity: item.id })}>{item.completed ? <CheckCircle2 className="mt-0.5 size-4 shrink-0" /> : <BookOpen className="mt-0.5 size-4 shrink-0" />}<span>{item.title}</span></button>)}</nav></details>)}</aside><Card className="min-w-0 p-5 sm:p-7">{selected ? <Activity key={selected} access={accessId} component={selected} /> : <EmptyState icon={<BookOpen />} title="No activities available" body="Your access is saved. Contact the course administrator for the learning content." />}</Card></div>}</div></main>
}
