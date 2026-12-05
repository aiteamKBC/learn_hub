import { LearningDetails } from '@/components/learning/LearningTools'
import { BookOpen, ExternalLink, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type ReviewWorkspace, useReviewActivity, useReviewAsset, useReviewQuiz, useReviewDocument } from '@/features/console/lms-review'
import { duration } from '@/lib/format'
import { toast } from '@/lib/toast'
import { Question } from '@/pages/learn/LmsLearningPage'
import { NativeSelect } from '@/components/ui/input'
import { LmsDeliveryPreview } from './LmsDeliveryPreview'
import { DemoActivity, DemoBunnyFrame, DemoQuiz } from './LmsLearnerDemo'
import { LmsResponseDemo } from './LmsResponseDemo'
import { useDemoPlayback } from '@/features/console/lms-demo-playback'
import { ActivityHeading, CourseAudio } from '@/components/learning/CourseWorkspace'

function OfficePreview({ source, component, asset }: { source: string; component: string; asset: string }) {
  const query = useReviewDocument(source, component, asset)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <div className="grid gap-3"><p className="text-sm text-muted" role="status">Preparing document preview…</p><Skeleton className="h-80" /></div>
  return <iframe src={query.data.url} title="Learning document preview" className="h-[65vh] min-h-80 w-full rounded-xl border border-border" />
}

function PreviewAsset({ source, component, asset, title, kind }: { source: string; component: string; asset: string; title: string; kind?: string }) {
  if (kind === 'document' || kind === 'powerpoint') return <OfficePreview source={source} component={component} asset={asset} />
  return <ResolvedPreviewAsset source={source} component={component} asset={asset} title={title} />
}

function ResolvedPreviewAsset({ source, component, asset, title }: { source: string; component: string; asset: string; title: string }) {
  const query = useReviewAsset(source, component, asset)
  const playback = useDemoPlayback()
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-72" />
  const { url, kind } = query.data
  const parsed = new URL(url, window.location.origin)
  const youtube = ['youtube.com', 'www.youtube.com', 'youtu.be'].includes(parsed.hostname)
  const driveId = parsed.pathname.match(/\/file\/d\/([^/]+)/)?.[1] ?? parsed.searchParams.get('id')
  const embedded = youtube ? `https://www.youtube-nocookie.com/embed/${encodeURIComponent(parsed.hostname === 'youtu.be' ? parsed.pathname.slice(1) : parsed.searchParams.get('v') ?? parsed.pathname.split('/').at(-1) ?? '')}`
    : kind === 'drive_embed' && driveId ? `https://drive.google.com/file/d/${encodeURIComponent(driveId)}/preview`
      : kind === 'spotify_embed' ? `https://open.spotify.com/embed/${parsed.pathname.replace(/^\/embed\//, '').replace(/^\//, '')}`
        : kind === 'soundcloud_embed' || kind === 'bunny_embed' ? url
          : kind === 'vimeo_embed' ? `https://player.vimeo.com/video/${encodeURIComponent(parsed.pathname.split('/').filter(Boolean).at(-1) ?? '')}${parsed.search}`
            : null
  return <div className="grid min-w-0 gap-3">{['powerpoint', 'document'].includes(kind) ? <OfficePreview source={source} component={component} asset={asset} /> : kind === 'bunny_embed' ? <DemoBunnyFrame url={url} title="Learning material preview" className="h-[60vh] min-h-72 w-full rounded-xl border border-border bg-surface" /> : embedded ? <iframe src={embedded} title="Learning material preview" className="h-[60vh] min-h-72 w-full rounded-xl border border-border bg-surface" allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowFullScreen />
    : kind === 'video' ? <video src={url} controls preload="none" className="aspect-video w-full rounded-xl bg-black" onPlay={playback?.start} onPause={playback?.pause} onEnded={playback?.pause} />
      : kind === 'podcast' ? <CourseAudio heading={title} refreshSource={() => void query.refetch()} src={url} preload="metadata" onPlay={playback?.start} onPause={playback?.pause} onEnded={playback?.pause} />
        : kind === 'image' ? <img src={url} alt="Activity material" className="max-h-[65vh] max-w-full rounded-xl object-contain" /> : kind === 'external_link' ? <p className="rounded-xl bg-surface-2 p-5">Open this resource to view it on its provider’s website.</p>
          : <iframe src={url} title="Document preview" className="h-[65vh] min-h-80 w-full rounded-xl border border-border" />}
    <LearningDetails title="File options"><div className="flex flex-wrap gap-2"><Button asChild variant="secondary"><a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink /> Open material</a></Button><Button variant="ghost" onClick={() => void query.refetch()}><RefreshCw /> Refresh file</Button></div></LearningDetails>
  </div>
}

export function LmsComponentPreview({ source, component, activity, learnerPreview = false, hideHeader = false }: { source: string; component: string; activity?: ReviewWorkspace['activities'][number]; learnerPreview?: boolean; hideHeader?: boolean }) {
  const query = useReviewActivity(source, component)
  const grade = useReviewQuiz(source, component)
  const [selectedAsset, setSelectedAsset] = useState('')
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <div role="status" className="grid gap-3"><p className="text-sm text-muted">Loading activity…</p><Skeleton className="h-96" /></div>
  const item = query.data
  const assetId = item.assets.find(asset => asset.id === selectedAsset)?.id ?? item.assets[0]?.id ?? ''
  if (learnerPreview && (item.hidden || item.removed)) return <EmptyState icon={<BookOpen />} title="This activity is hidden from learners" />
  const content = <>
    {item.assets.length > 1 ? <label className="grid gap-2 font-medium">Learning resource<NativeSelect aria-label="Learning resource" value={assetId} onChange={event => setSelectedAsset(event.target.value)}>{item.assets.map((asset, index) => <option key={asset.id} value={asset.id}>{asset.kind.replaceAll('_', ' ')} {index + 1}</option>)}</NativeSelect></label> : null}
    {assetId ? <PreviewAsset key={assetId} source={source} component={component} asset={assetId} kind={item.assets.find(asset => asset.id === assetId)?.kind} title={item.title} /> : null}
    {item.has_delivery ? <LmsDeliveryPreview source={source} component={component} learnerPreview={learnerPreview} /> : null}
    {item.body ? ['video', 'podcast', 'audio', 'live_session', 'recording_placeholder'].includes(item.kind) && (assetId || item.has_delivery) ? <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Learning notes and transcript</summary><div className="course-reading prose mt-4 max-w-none break-words text-base leading-relaxed [&_table]:w-full [&_table]:border-collapse [&_td]:border [&_td]:border-border [&_td]:p-3 [&_th]:p-3 dark:prose-invert [&_img]:max-w-full" dangerouslySetInnerHTML={{ __html: item.body }} /></details> : <div className="course-reading prose max-w-none break-words text-base leading-relaxed [&_table]:w-full [&_table]:border-collapse [&_td]:border [&_td]:border-border [&_td]:p-3 [&_th]:p-3 dark:prose-invert [&_img]:max-w-full" dangerouslySetInnerHTML={{ __html: item.body }} /> : null}
    {item.quiz && learnerPreview && item.quiz_fingerprint ? <DemoQuiz key={item.quiz_fingerprint} source={source} component={component} quiz={item.quiz} fingerprint={item.quiz_fingerprint} /> : item.quiz ? <form className="grid gap-6 [&_label]:text-base [&_textarea]:text-base" onSubmit={event => { event.preventDefault(); if (item.quiz_fingerprint) grade.mutate({ fingerprint: item.quiz_fingerprint, answers: { ...Object.fromEntries(item.quiz!.questions.filter(question => question.type === 'ordering').map(question => [String(question.id), question.answers.map(answer => answer.id)])), ...answers } }, { onError: error => toast.error(error.message) }) }}>
      <p className="rounded-xl bg-surface-2 p-4">{item.quiz.questions.length} questions{item.quiz.duration_seconds ? ` · ${duration(item.quiz.duration_seconds)} time limit` : ' · No time limit'}. You can try this quiz here. No learner attempt is saved.</p>
      {item.quiz.questions.map((question, index) => <LearningDetails key={question.id} title={`Question ${index + 1}`}><Question preview question={question} value={answers[String(question.id)]} change={value => { grade.reset(); setAnswers(previous => ({ ...previous, [String(question.id)]: value })) }} access="" component={component} /></LearningDetails>)}
      {grade.data ? <p role="status" className="rounded-xl bg-primary-soft p-5 font-semibold">Preview result: {grade.data.grade_pct}% · {grade.data.passed ? 'Passed' : 'Not passed'}</p> : null}
      <Button type="submit" loading={grade.isPending}>Check preview answers</Button>
    </form> : null}
    {item.response && learnerPreview ? <LmsResponseDemo key={item.response.fingerprint} source={source} component={component} definition={item.response} /> : null}
    {item.requirements.length ? <section className="rounded-xl border border-border p-5"><h3 className="mb-3 font-semibold">Activity requirements</h3><ul className="list-inside list-disc space-y-2">{item.requirements.map(requirement => <li key={requirement}>{requirement}</li>)}</ul></section> : null}
    {!item.body && !item.assets.length && !item.quiz && !item.has_delivery ? <EmptyState icon={<BookOpen />} title="No material supplied for this activity" body="The LMS has not supplied a file, text or assessment for this activity." /> : null}
  </>
  return <article className="lms-preview-content grid min-w-0 gap-6 text-base leading-relaxed">{!hideHeader ? <ActivityHeading title={activity?.title ?? item.title} kind={item.kind} duration={item.duration_seconds ? duration(item.duration_seconds) : undefined} /> : null}{learnerPreview && !item.quiz ? <DemoActivity>{content}</DemoActivity> : content}</article>
}
