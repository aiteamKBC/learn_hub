import { BookOpen, ExternalLink, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type ReviewWorkspace, useReviewActivity, useReviewAsset, useReviewQuiz } from '@/features/console/lms-review'
import { duration } from '@/lib/format'
import { toast } from '@/lib/toast'
import { Question } from '@/pages/learn/LmsLearningPage'

function PreviewAsset({ source, component, asset }: { source: string; component: string; asset: string }) {
  const query = useReviewAsset(source, component, asset)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-72" />
  const { url, kind } = query.data
  const parsed = new URL(url)
  const youtube = ['youtube.com', 'www.youtube.com', 'youtu.be'].includes(parsed.hostname)
  const driveId = parsed.pathname.match(/\/file\/d\/([^/]+)/)?.[1] ?? parsed.searchParams.get('id')
  const embedded = youtube ? `https://www.youtube-nocookie.com/embed/${encodeURIComponent(parsed.hostname === 'youtu.be' ? parsed.pathname.slice(1) : parsed.searchParams.get('v') ?? parsed.pathname.split('/').at(-1) ?? '')}`
    : kind === 'drive_embed' && driveId ? `https://drive.google.com/file/d/${encodeURIComponent(driveId)}/preview`
      : kind === 'spotify_embed' ? `https://open.spotify.com/embed/${parsed.pathname.replace(/^\/embed\//, '').replace(/^\//, '')}`
        : kind === 'soundcloud_embed' || kind === 'bunny_embed' ? url
          : kind === 'vimeo_embed' ? `https://player.vimeo.com/video/${encodeURIComponent(parsed.pathname.split('/').filter(Boolean).at(-1) ?? '')}${parsed.search}`
            : ['powerpoint', 'document'].includes(kind) ? `https://view.officeapps.live.com/op/embed.aspx?src=${encodeURIComponent(url)}` : null
  return <div className="grid min-w-0 gap-3">{embedded ? <iframe src={embedded} title="Learning material preview" className="h-[60vh] min-h-72 w-full rounded-xl border border-border bg-surface" allow="fullscreen; encrypted-media; picture-in-picture" allowFullScreen />
    : kind === 'video' ? <video src={url} controls preload="metadata" className="aspect-video w-full rounded-xl bg-black" />
      : kind === 'podcast' ? <audio src={url} controls preload="metadata" className="w-full" />
        : kind === 'external_link' ? <p className="rounded-xl bg-surface-2 p-5">Open this resource to view it on its provider’s website.</p>
          : <iframe src={url} title="Document preview" className="h-[65vh] min-h-80 w-full rounded-xl border border-border" />}
    <div className="flex flex-wrap gap-2"><Button asChild variant="secondary"><a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink /> Open material</a></Button><Button variant="ghost" onClick={() => void query.refetch()}><RefreshCw /> Refresh file</Button></div>
  </div>
}

export function LmsComponentPreview({ source, component, activity }: { source: string; component: string; activity?: ReviewWorkspace['activities'][number] }) {
  const query = useReviewActivity(source, component)
  const grade = useReviewQuiz(source, component)
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-96" />
  const item = query.data
  return <article className="grid min-w-0 gap-6 text-base leading-relaxed">
    <header><p className="mb-2 text-sm font-medium capitalize text-primary">{item.kind.replaceAll('_', ' ')}{item.duration_seconds ? ` · ${duration(item.duration_seconds)}` : ''}</p><h2 className="text-2xl font-semibold leading-snug">{activity?.title ?? item.title}</h2></header>
    {item.body ? <div className="prose max-w-none break-words text-base leading-relaxed dark:prose-invert [&_img]:max-w-full" dangerouslySetInnerHTML={{ __html: item.body }} /> : null}
    {item.assets.map(asset => <PreviewAsset key={asset.id} source={source} component={component} asset={asset.id} />)}
    {item.quiz ? <form className="grid gap-6 [&_label]:text-base [&_textarea]:text-base" onSubmit={event => { event.preventDefault(); if (item.quiz_fingerprint) grade.mutate({ fingerprint: item.quiz_fingerprint, answers: { ...Object.fromEntries(item.quiz!.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)])), ...answers } }, { onError: error => toast.error(error.message) }) }}>
      <p className="rounded-xl bg-surface-2 p-4">{item.quiz.questions.length} questions{item.quiz.duration_seconds ? ` · ${duration(item.quiz.duration_seconds)} time limit` : ' · No time limit'}. You can try this quiz here. No learner attempt is saved.</p>
      {item.quiz.questions.map(question => <Question preview key={question.id} question={question} value={answers[String(question.id)]} change={value => { grade.reset(); setAnswers(previous => ({ ...previous, [String(question.id)]: value })) }} access="" component={component} />)}
      {grade.data ? <p role="status" className="rounded-xl bg-primary-soft p-5 font-semibold">Preview result: {grade.data.grade_pct}% · {grade.data.passed ? 'Passed' : 'Not passed'}</p> : null}
      <Button type="submit" loading={grade.isPending}>Check preview answers</Button>
    </form> : null}
    {item.requirements.length ? <section className="rounded-xl border border-border p-5"><h3 className="mb-3 font-semibold">Activity requirements</h3><ul className="list-inside list-disc space-y-2">{item.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ul></section> : null}
    {!item.body && !item.assets.length && !item.quiz ? <EmptyState icon={<BookOpen />} title="No material supplied for this activity" body={['live_session', 'recording_placeholder'].includes(item.kind) ? 'Open the delivery schedule to review its live session and available recordings.' : 'The LMS has not supplied a file, text or assessment for this activity.'} /> : null}
  </article>
}
