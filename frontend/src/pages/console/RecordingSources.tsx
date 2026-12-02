import { AlertTriangle, BookOpen, CheckCircle2, ExternalLink, Video } from 'lucide-react'
import { Fragment, useEffect, useRef, useState } from 'react'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { CourseThumb } from '@/components/ui/course-thumb'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox } from '@/components/ui/switch'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { SearchBox, Toolbar } from '@/features/console/money-ui'
import { type RecordingReview, useRecordingSource, useRecordingSources, useReviewRecordingSource } from '@/features/console/recording-sources'
import { DetailSheet, LoadMore } from '@/features/console/ui'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { type Schema, useUrlSearch, useUrlState } from '@/lib/url-state'

function SourceReview({ id }: { id: string }) {
  const query = useRecordingSource(id)
  const save = useReviewRecordingSource(id)
  const [name, setName] = useState('')
  const [year, setYear] = useState('')
  const [confirm, setConfirm] = useState(false)
  const initialised = useRef(false)
  const source = query.data
  useEffect(() => {
    if (!source || initialised.current) return
    initialised.current = true
    setName(source.presenter_name)
    setYear(source.recording_year ? String(source.recording_year) : '')
    setConfirm(!!source.reviewed_at)
  }, [source])
  if (query.error && query.data === undefined) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!source) return <Skeleton className="h-80" />
  return (
    <div className="grid gap-5 animate-reveal">
      <div className="overflow-hidden rounded-xl border border-border bg-surface">
        <CourseThumb src={source.cover_url} title={source.title} />
        <div className="grid gap-3 p-4">
          <div className="flex flex-wrap items-center gap-2"><Badge tone="primary">Recorded course</Badge><Badge tone="outline">{source.course_status}</Badge>{source.recording_year ? <Badge tone="neutral">{source.recording_year} edition</Badge> : null}</div>
          <h2 className="text-lg leading-snug font-semibold">{source.title}</h2>
          <div className="flex items-center gap-2.5"><Avatar name={source.presenter_name || '?'} src={source.presenter_image_url} /><p className="text-sm text-muted">{source.presenter_name || 'Lecturer to be confirmed'}</p></div>
        </div>
      </div>
      <div className="rounded-lg bg-warning-soft p-4 text-sm text-warning"><strong>{source.ready.toLocaleString('en-GB')} ready files out of {source.files.toLocaleString('en-GB')}.</strong><p className="mt-1">Files may include several recordings of the same session. This does not confirm that the course is complete.</p></div>
      <form className="grid gap-4" onSubmit={event => {
        event.preventDefault()
        if (save.isPending) return
        save.mutate({ presenter_name: name.trim(), recording_year: year ? Number(year) : null, confirm }, {
          onSuccess: () => toast.success(confirm ? 'Recording details reviewed' : 'Saved for further review'),
          onError: error => toast.error(error.message),
        })
      }}>
        <Field label="Lecturer name" hint="The person teaching these recordings, separate from the account that imported them.">{props => <Input {...props} value={name} onChange={event => { setName(event.target.value); setConfirm(false) }} maxLength={160} required={confirm} />}</Field>
        <Field label="Recording year" hint={source.suggested_year ? `Source suggests ${source.suggested_year}${source.year_evidence === 'collection_label' ? ' in the collection name' : ' from the LMS module start'}. Confirm it or leave this empty.` : 'Leave empty when the recording year is unknown.'}>{props => <Input {...props} type="number" min={1900} max={2099} value={year} onChange={event => { setYear(event.target.value); setConfirm(false) }} placeholder="Not confirmed" />}</Field>
        <label className="flex cursor-pointer items-start gap-3 text-sm"><Checkbox checked={confirm} onCheckedChange={value => setConfirm(value === true)} className="mt-0.5 shrink-0" /><span>I checked the lecturer, recording year and listing image. This review does not publish the course.</span></label>
        <p className="text-xs text-muted">Changing to a different lecturer removes the previous portrait. Unpublish a listed course before changing its recording details.</p>
        <Button type="submit" loading={save.isPending} loadingText="Saving…">Save recording details</Button>
      </form>
      {source.notes.length ? <details className="rounded-lg border border-border p-4"><summary className="cursor-pointer text-sm font-medium">Notes from import ({source.notes.length})</summary><ul className="mt-3 grid list-disc gap-2 pl-5 text-sm text-muted">{source.notes.map(note => <li key={note}>{note}</li>)}</ul></details> : null}
      <details className="rounded-lg border border-border p-4"><summary className="cursor-pointer text-sm font-medium">Original collections ({source.references.length})</summary><ul className="mt-3 grid gap-3 text-xs text-muted">{source.references.map(ref => <li key={`${ref.library_id}:${ref.collection_id}`} className="min-w-0 break-words"><p className="font-medium text-text">{ref.name}</p><p>{ref.kind === 'materials' ? 'Materials library' : 'Recorded live sessions'} · {ref.library_id}</p></li>)}</ul></details>
      <div className="grid gap-2 border-t border-border pt-4">
        <p className="text-sm text-muted">Next, select the real lessons and set the price. Use the course's existing publication controls when it is ready.</p>
        <Button asChild><Link to={`/studio/courses/${source.course_id}`}><BookOpen /> Open course builder</Link></Button>
        <Button asChild variant="secondary"><Link to={`/console/courses?course=${source.course_id}`}><ExternalLink /> Pricing and publication</Link></Button>
      </div>
    </div>
  )
}

const REVIEW_FILTER = { review: { kind: 'choice', options: ['all', 'pending', 'reviewed'] as const, default: 'all' } } satisfies Schema

export function RecordingSources() {
  const [search, setSearch, searchUrl] = useUrlSearch('rq')
  const { value: reviewState, set: setReviewState } = useUrlState(REVIEW_FILTER)
  const review = reviewState.review as RecordingReview
  const setReview = (v: RecordingReview) => setReviewState({ review: v })
  const [selected, setSelected] = useState<string | null>(null)
  const query = useRecordingSources(searchUrl, review)
  const rows = query.data?.pages.flatMap(page => page.items) ?? []
  return (
    <div className="grid gap-4">
      <div className="flex items-start gap-3 rounded-xl border border-primary/20 bg-primary-soft/40 p-4"><Video className="mt-0.5 size-5 shrink-0 text-primary" /><div><h2 className="font-semibold">Real recordings, reviewed one edition at a time</h2><p className="mt-1 text-sm text-muted">Imported editions start as hidden drafts. Review the lecturer, year and image here, then prepare the lessons and price in the course builder. Recordings do not create upcoming live events.</p></div></div>
      <Card className="overflow-hidden">
        <Toolbar><div className="min-w-48 flex-1"><SearchBox value={search} onChange={setSearch} label="Search recording editions" placeholder="Search course or lecturer" /></div><NativeSelect aria-label="Recording review status" className="w-full sm:w-auto" value={review} onChange={event => setReview(event.target.value as RecordingReview)}><option value="all">All editions</option><option value="pending">Needs review</option><option value="reviewed">Details reviewed</option></NativeSelect></Toolbar>
        {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="grid gap-3 p-5">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-16" />)}</div> : !rows.length ? <EmptyState icon={<Video />} title="No recording editions found" body={search ? 'Try a different course or lecturer.' : 'Import the reviewed LMS inventory to prepare real course listings.'} /> : <>
          <Table><thead><Tr><Th>Course edition</Th><Th>Lecturer</Th><Th>Year</Th><Th>Files</Th><Th>Review</Th><Th><span className="sr-only">Actions</span></Th></Tr></thead><tbody>{rows.map((source, index) => <Fragment key={source.id}>{index === 0 || rows[index - 1].title.toLocaleLowerCase() !== source.title.toLocaleLowerCase() ? <Tr><Th colSpan={6} scope="rowgroup" className="bg-surface-2 font-semibold text-text">{source.title}</Th></Tr> : null}<Tr>
            <Td><button type="button" className="flex min-w-56 items-center gap-3 text-left font-medium hover:text-primary" onClick={() => setSelected(source.id)}><CourseThumb src={source.cover_url} title={source.title} className="h-12 w-20 shrink-0 rounded" /><span className="max-w-72">{source.title}<span className="mt-0.5 block text-xs font-normal text-muted">{source.course_status} · edition {source.id.slice(-6)}</span></span></button></Td>
            <Td><span className="text-sm">{source.presenter_name || 'Needs confirmation'}</span></Td><Td>{source.recording_year ?? <span className="text-xs text-muted">Not confirmed</span>}</Td><Td><span className="whitespace-nowrap tabular">{source.ready} / {source.files} ready</span></Td>
            <Td><Badge tone={source.reviewed_at ? 'success' : 'warning'}>{source.reviewed_at ? <CheckCircle2 /> : <AlertTriangle />}{source.reviewed_at ? 'Reviewed' : 'Needs review'}</Badge></Td><Td><Button variant="secondary" size="sm" onClick={() => setSelected(source.id)} aria-label={`Review ${source.title}`}>Review edition</Button></Td>
          </Tr></Fragment>)}</tbody></Table>
          <LoadMore shown={rows.length} noun="recording editions" hasMore={!!query.hasNextPage} loading={query.isFetchingNextPage} onMore={() => void query.fetchNextPage()} />
        </>}
      </Card>
      <DetailSheet open={!!selected} onOpenChange={open => { if (!open) setSelected(null) }} title="Review recording edition" description="Review the listing before deciding what appears on the site.">{selected ? <SourceReview key={selected} id={selected} /> : null}</DetailSheet>
    </div>
  )
}
