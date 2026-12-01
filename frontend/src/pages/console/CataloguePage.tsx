import { ArrowDown, ArrowLeft, ArrowUp, BookOpen, ExternalLink, GraduationCap, Plus, Search, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, Label, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox, Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { type CatalogueEntry, type EntryWrite, type ProgrammeModuleWrite, type ProgrammeWrite, useCatalogueEntries, useConsoleProgramme, useConsoleProgrammes, useSaveEntry, useSaveProgramme } from '@/features/catalogue/api'
import { CoverField } from '@/features/catalogue/CoverField'
import { useConsoleCategories } from '@/features/console/courses'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'

const lines = (value: string) => value.split('\n').map((s) => s.trim()).filter(Boolean)

function CourseEditor({ entry, open, onClose }: { entry?: CatalogueEntry; open: boolean; onClose: () => void }) {
  const save = useSaveEntry()
  const categories = useConsoleCategories()
  const blank = () => ({ title: '', subtitle: '', description: '', thumbnail_url: '', category_id: '', provider: 'Kent Business College', academic_level: '', study_duration: '', study_format: '', outcomes: '', target_audience: '', is_public: false })
  const [form, setForm] = useState(() => entry ? { ...entry, category_id: entry.category_id ?? '', outcomes: entry.outcomes.join('\n'), target_audience: entry.target_audience.join('\n') } : blank())
  const [outline, setOutline] = useState<{ title: string; description: string }[]>(() => entry?.outline ?? [])
  const set = (key: keyof ReturnType<typeof blank>, value: string | boolean) => setForm((old) => ({ ...old, [key]: value }))
  const submit = () => {
    const body: EntryWrite = { ...form, title: form.title.trim(), subtitle: form.subtitle.trim(), category_id: form.category_id || null, outcomes: lines(form.outcomes), target_audience: lines(form.target_audience), outline }
    save.mutate({ id: entry?.id, body }, { onSuccess: () => { toast.success('Course information saved'); onClose() }, onError: (error: Error) => toast.error(error.message) })
  }
  return <Dialog open={open} onOpenChange={(value) => !value && onClose()}><DialogContent title={entry ? 'Edit course information' : 'Add a course or module'} className="max-w-3xl">
    <form className="grid gap-5" onSubmit={(e) => { e.preventDefault(); submit() }}>
      <p className="text-sm leading-6 text-muted">Each module is an independent course. Programme links are managed in Programmes. Showing its information does not enable enrolment or payments.</p>
      <Field label="Course name">{(p) => <Input {...p} required minLength={3} maxLength={160} value={form.title} onChange={(e) => set('title', e.target.value)} />}</Field>
      <Field label="Card caption">{(p) => <Textarea {...p} maxLength={240} rows={2} value={form.subtitle} onChange={(e) => set('subtitle', e.target.value)} />}</Field>
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Category">{(p) => <NativeSelect {...p} required value={form.category_id} onChange={(e) => set('category_id', e.target.value)}><option value="">Choose a category</option>{categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</NativeSelect>}</Field><Field label="Course provider">{(p) => <Input {...p} value={form.provider} maxLength={160} onChange={(e) => set('provider', e.target.value)} />}</Field></div>
      <CoverField value={form.thumbnail_url} onChange={(value) => set('thumbnail_url', value)} />
      <div><Label htmlFor="course-information-overview" className="mb-2 block">Full description</Label><RichText id="course-information-overview" label="Course description" value={form.description} onChange={(value) => set('description', value)} /></div>
      <div className="grid gap-4 sm:grid-cols-3">{(['academic_level', 'study_duration', 'study_format'] as const).map((key) => <Field key={key} label={key === 'academic_level' ? 'Academic level' : key === 'study_duration' ? 'Study duration' : 'Study format'}>{(p) => <Input {...p} value={form[key]} maxLength={160} onChange={(e) => set(key, e.target.value)} />}</Field>)}</div>
      <Field label="Learning outcomes" hint="One outcome per line.">{(p) => <Textarea {...p} rows={4} value={form.outcomes} onChange={(e) => set('outcomes', e.target.value)} />}</Field>
      <Field label="Who it’s for" hint="One paragraph per line.">{(p) => <Textarea {...p} rows={3} value={form.target_audience} onChange={(e) => set('target_audience', e.target.value)} />}</Field>
      <div><div className="mb-3 flex items-center justify-between gap-3"><h3 className="font-semibold">Course outline</h3><Button type="button" size="sm" variant="secondary" onClick={() => setOutline((old) => [...old, { title: '', description: '' }])}><Plus /> Add topic</Button></div><div className="grid gap-3">{outline.map((part, i) => <Card key={i} className="grid gap-3 p-4"><div className="flex items-center gap-2"><Input aria-label={`Topic ${i + 1} title`} required maxLength={160} value={part.title} onChange={(e) => setOutline((old) => old.map((row, n) => n === i ? { ...row, title: e.target.value } : row))} /><Button type="button" size="icon-sm" variant="ghost" aria-label={`Remove topic ${i + 1}`} onClick={() => setOutline((old) => old.filter((_, n) => n !== i))}><Trash2 /></Button></div><Textarea aria-label={`Topic ${i + 1} description`} rows={3} maxLength={2000} value={part.description} onChange={(e) => setOutline((old) => old.map((row, n) => n === i ? { ...row, description: e.target.value } : row))} /></Card>)}</div></div>
      <label className="flex items-center justify-between gap-4 rounded-xl border border-border p-4"><span><span className="block text-sm font-semibold">Show course information</span><span className="mt-1 block text-xs text-muted">Visible for browsing. Teaching access stays under the existing publication controls.</span></span><Switch checked={form.is_public} onCheckedChange={(value) => set('is_public', value)} /></label>
      {entry?.source_url ? <p className="break-all text-xs text-muted">Original source: <a href={entry.source_url} target="_blank" rel="noreferrer" className="text-primary underline">{entry.source_url}</a></p> : null}
      {entry ? <Button asChild type="button" variant="secondary"><Link to={`/studio/courses/${entry.course_id}`}>Open course content editor <ExternalLink /></Link></Button> : null}
      <div className="flex flex-wrap justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={save.isPending}>Save course information</Button></div>
    </form>
  </DialogContent></Dialog>
}

function ProgrammeEditor({ id, open, onClose, courses, data }: { id: string; open: boolean; onClose: () => void; courses: CatalogueEntry[]; data?: NonNullable<ReturnType<typeof useConsoleProgramme>['data']> }) {
  const categories = useConsoleCategories()
  const save = useSaveProgramme()
  const blank = () => ({ title: '', caption: '', category_id: '', overview: '', image_url: '', provider: 'Kent Business College', academic_level: '', qualification: '', study_duration: '', study_format: '', curriculum_note: '', featured: false, sort_order: 0, status: 'draft' as 'draft' | 'published' | 'archived' })
  const [form, setForm] = useState(() => data ? { ...blank(), ...data, overview: data.description, status: data.status as 'draft' | 'published' | 'archived' } : blank())
  const [modules, setModules] = useState<ProgrammeModuleWrite[]>(() => data?.modules.map((m) => ({ course_id: m.course_id, display_title: m.display_title, caption: m.caption, pathways: m.pathways, required: m.required })) ?? [])
  const [pathways, setPathways] = useState<{ name: string; description: string }[]>(() => data?.pathways ?? [])
  const [courseId, setCourseId] = useState('')
  const set = (key: keyof ReturnType<typeof blank>, value: string | boolean | number) => setForm((old) => ({ ...old, [key]: value }))
  const changeModule = (index: number, values: Partial<ProgrammeModuleWrite>) => setModules((old) => old.map((m, i) => i === index ? { ...m, ...values } : m))
  const move = (index: number, delta: number) => setModules((old) => { const next = [...old]; [next[index], next[index + delta]] = [next[index + delta]!, next[index]!]; return next })
  const submit = () => {
    const body: ProgrammeWrite = { ...form, title: form.title.trim(), pathways, modules }
    save.mutate({ id: id || undefined, body }, { onSuccess: () => { toast.success('Programme saved'); onClose() }, onError: (error: Error) => toast.error(error.message) })
  }
  return <Dialog open={open} onOpenChange={(value) => !value && onClose()}><DialogContent title={id ? 'Edit programme' : 'Add programme'} className="max-w-4xl">
    <form className="grid gap-5" onSubmit={(e) => { e.preventDefault(); submit() }}>
      <Field label="Programme name">{(p) => <Input {...p} required minLength={3} maxLength={160} value={form.title} onChange={(e) => set('title', e.target.value)} />}</Field>
      <Field label="Card caption">{(p) => <Textarea {...p} rows={2} maxLength={240} value={form.caption} onChange={(e) => set('caption', e.target.value)} />}</Field>
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Category">{(p) => <NativeSelect {...p} required value={form.category_id} onChange={(e) => set('category_id', e.target.value)}><option value="">Choose a category</option>{categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</NativeSelect>}</Field><Field label="Programme provider">{(p) => <Input {...p} value={form.provider} maxLength={160} onChange={(e) => set('provider', e.target.value)} />}</Field></div>
      <CoverField value={form.image_url} onChange={(value) => set('image_url', value)} />
      <div><Label htmlFor="programme-overview" className="mb-2 block">Full description</Label><RichText id="programme-overview" label="Programme description" value={form.overview} onChange={(value) => set('overview', value)} /></div>
      <div className="grid gap-4 sm:grid-cols-2">{(['academic_level', 'qualification', 'study_duration', 'study_format'] as const).map((key) => <Field key={key} label={{ academic_level: 'Academic level', qualification: 'Qualification or recognition', study_duration: 'Study duration', study_format: 'Study format' }[key]}>{(p) => <Input {...p} value={form[key]} maxLength={key === 'qualification' ? 240 : 160} onChange={(e) => set(key, e.target.value)} />}</Field>)}</div>
      <div><Label htmlFor="programme-curriculum-note" className="mb-2 block">Curriculum and choice guidance</Label><RichText id="programme-curriculum-note" label="Curriculum guidance" value={form.curriculum_note} onChange={(value) => set('curriculum_note', value)} minHeight={100} /></div>
      <div><div className="mb-3 flex items-center justify-between gap-3"><h3 className="font-semibold">Pathways</h3><Button type="button" size="sm" variant="secondary" onClick={() => setPathways((old) => [...old, { name: '', description: '' }])}><Plus /> Add pathway</Button></div><div className="grid gap-3">{pathways.map((route, i) => <Card key={i} className="grid gap-2 p-4"><div className="flex gap-2"><Input aria-label={`Pathway ${i + 1} name`} required maxLength={120} value={route.name} onChange={(e) => { const next = e.target.value; setPathways((old) => old.map((row, n) => n === i ? { ...row, name: next } : row)); setModules((old) => old.map((m) => ({ ...m, pathways: (m.pathways ?? []).map((name) => name === route.name ? next : name) }))) }} /><Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove pathway ${route.name}`} onClick={() => { setPathways((old) => old.filter((_, n) => n !== i)); setModules((old) => old.map((m) => ({ ...m, pathways: (m.pathways ?? []).filter((name) => name !== route.name) }))) }}><Trash2 /></Button></div><Textarea aria-label={`Pathway ${i + 1} description`} rows={2} maxLength={1500} value={route.description} onChange={(e) => setPathways((old) => old.map((row, n) => n === i ? { ...row, description: e.target.value } : row))} /></Card>)}</div></div>
      <div><h3 className="mb-3 font-semibold">Courses in this programme</h3><div className="mb-4 flex flex-wrap gap-2"><NativeSelect aria-label="Choose course to add" className="min-w-0 flex-1" value={courseId} onChange={(e) => setCourseId(e.target.value)}><option value="">Choose an existing course</option>{courses.filter((c) => !modules.some((m) => m.course_id === c.course_id)).map((c) => <option key={c.id} value={c.course_id}>{c.title}</option>)}</NativeSelect><Button type="button" variant="secondary" disabled={!courseId} onClick={() => { setModules((old) => [...old, { course_id: courseId, display_title: '', caption: '', pathways: [], required: true }]); setCourseId('') }}><Plus /> Add course</Button></div><p className="mb-4 text-xs text-muted">Create new modules as independent courses in the Courses & modules tab, then link them here.</p>
        <div className="grid gap-3">{modules.map((m, i) => <Card key={m.course_id} className="grid gap-3 p-4"><div className="flex items-center gap-2"><span className="min-w-0 flex-1 text-sm font-semibold">{i + 1}. {courses.find((c) => c.course_id === m.course_id)?.title ?? data?.modules.find((row) => row.course_id === m.course_id)?.title ?? 'Course'}</span><Button type="button" variant="ghost" size="icon-sm" aria-label={`Move course ${i + 1} up`} disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp /></Button><Button type="button" variant="ghost" size="icon-sm" aria-label={`Move course ${i + 1} down`} disabled={i === modules.length - 1} onClick={() => move(i, 1)}><ArrowDown /></Button><Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove course ${i + 1} from programme`} onClick={() => setModules((old) => old.filter((_, n) => n !== i))}><Trash2 /></Button></div><Input aria-label={`Course ${i + 1} programme display name`} placeholder="Name inside this programme (optional)" maxLength={160} value={m.display_title ?? ''} onChange={(e) => changeModule(i, { display_title: e.target.value })} /><Textarea aria-label={`Course ${i + 1} programme caption`} placeholder="Programme-specific caption (optional)" rows={2} maxLength={600} value={m.caption ?? ''} onChange={(e) => changeModule(i, { caption: e.target.value })} /><div className="flex flex-wrap gap-4">{pathways.filter((p) => p.name.trim()).map((p) => <label key={p.name} className="flex items-center gap-2 text-xs"><Checkbox checked={(m.pathways ?? []).includes(p.name)} onCheckedChange={(checked) => changeModule(i, { pathways: checked ? [...(m.pathways ?? []), p.name] : (m.pathways ?? []).filter((name) => name !== p.name) })} />{p.name}</label>)}<label className="flex items-center gap-2 text-xs"><Checkbox checked={m.required ?? true} onCheckedChange={(checked) => changeModule(i, { required: !!checked })} />Required course</label></div></Card>)}</div>
      </div>
      <div className="grid gap-4 sm:grid-cols-3"><Field label="Publication">{(p) => <NativeSelect {...p} value={form.status} onChange={(e) => set('status', e.target.value)}><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></NativeSelect>}</Field><Field label="Display order">{(p) => <Input {...p} type="number" min={0} max={10000} value={form.sort_order} onChange={(e) => set('sort_order', Number(e.target.value))} />}</Field><label className="flex items-center justify-between gap-3 text-sm"><span>Feature on home</span><Switch checked={form.featured} onCheckedChange={(value) => set('featured', value)} /></label></div>
      {data?.source_url ? <p className="break-all text-xs text-muted">Original source: <a href={data.source_url} target="_blank" rel="noreferrer" className="text-primary underline">{data.source_url}</a></p> : null}
      <div className="flex flex-wrap justify-end gap-2"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={save.isPending}>Save programme</Button></div>
    </form>
  </DialogContent></Dialog>
}

export function CataloguePage() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'courses' ? 'courses' : 'programmes'
  const programmes = useConsoleProgrammes()
  const entries = useCatalogueEntries()
  const [query, setQuery] = useState('')
  const [courseOpen, setCourseOpen] = useState(false)
  const [editingCourse, setEditingCourse] = useState<CatalogueEntry>()
  const [programmeOpen, setProgrammeOpen] = useState(false)
  const [programmeId, setProgrammeId] = useState('')
  const programmeDetail = useConsoleProgramme(programmeOpen ? programmeId : '')
  const programmeRows = programmes.data?.items.filter((p) => `${p.title} ${p.category}`.toLowerCase().includes(query.toLowerCase())) ?? []
  const courseRows = entries.data?.items.filter((c) => `${c.title} ${c.subtitle} ${c.category}`.toLowerCase().includes(query.toLowerCase())) ?? []
  return <>
    <PageHeader title="Programmes & course information" description="Manage learning areas, programmes and independent modules. Your edits appear in the home and catalogue pages." actions={<><Button asChild variant="secondary"><Link to="/console/courses?tab=categories"><ArrowLeft /> Categories</Link></Button><Button onClick={() => { if (tab === 'courses') { setEditingCourse(undefined); setCourseOpen(true) } else { setProgrammeId(''); setProgrammeOpen(true) } }}><Plus />{tab === 'courses' ? 'Add course or module' : 'Add programme'}</Button></>} />
    <Tabs value={tab} onValueChange={(value) => { setParams({ tab: value }); setQuery('') }}><TabsList className="mb-5"><TabsTrigger value="programmes"><GraduationCap /> Programmes</TabsTrigger><TabsTrigger value="courses"><BookOpen /> Courses & modules</TabsTrigger></TabsList>
      <div className="relative mb-5 max-w-md"><Search className="absolute top-3 left-3 size-4 text-muted" /><Input className="pl-9" aria-label="Search catalogue management" placeholder="Search by name or category" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
      <TabsContent value="programmes">{programmes.isLoading ? <Skeleton className="h-72" /> : programmes.isError ? <ErrorState message={programmes.error.message} onRetry={() => void programmes.refetch()} /> : !programmeRows.length ? <Card><EmptyState icon={<GraduationCap />} title="No programmes found" body="Add a programme and choose its courses." /></Card> : <div className="stagger grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{programmeRows.map((p) => <Card key={p.id} className="overflow-hidden">{p.image_url ? <img src={p.image_url} alt="" loading="lazy" className="aspect-video w-full object-cover" /> : null}<div className="grid gap-3 p-5"><div className="flex flex-wrap gap-2"><Badge tone={p.status === 'published' ? 'success' : 'neutral'}>{p.status}</Badge>{p.featured ? <Badge tone="primary">Featured</Badge> : null}</div><h2 className="text-lg font-semibold">{p.title}</h2><p className="text-xs text-muted">{p.category} · {p.course_count} courses</p><p className="text-sm leading-6 text-muted">{p.caption}</p><div className="flex flex-wrap gap-2"><Button size="sm" onClick={() => { setProgrammeId(p.id); setProgrammeOpen(true) }}>Edit programme</Button>{p.status === 'published' ? <Button asChild size="sm" variant="secondary"><Link to={`/programmes/${p.slug}`}>View page <ExternalLink /></Link></Button> : null}</div></div></Card>)}</div>}</TabsContent>
      <TabsContent value="courses">{entries.isLoading ? <Skeleton className="h-72" /> : entries.isError ? <ErrorState message={entries.error.message} onRetry={() => void entries.refetch()} /> : !courseRows.length ? <Card><EmptyState icon={<BookOpen />} title="No course information found" body="Add a course or module, then link it to a programme." /></Card> : <div className="stagger grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{courseRows.map((c) => <Card key={c.id} className="overflow-hidden">{c.thumbnail_url ? <img src={c.thumbnail_url} alt="" loading="lazy" className="aspect-video w-full object-cover" /> : null}<div className="grid gap-3 p-5"><Badge tone={c.is_public ? 'success' : 'neutral'}>{c.is_public ? 'Information shown' : 'Hidden'}</Badge><h2 className="text-lg font-semibold">{c.title}</h2><p className="text-xs text-muted">{c.category}</p><p className="text-sm leading-6 text-muted">{c.subtitle}</p><div className="flex flex-wrap gap-2"><Button size="sm" onClick={() => { setEditingCourse(c); setCourseOpen(true) }}>Edit course</Button>{c.is_public ? <Button asChild size="sm" variant="secondary"><Link to={`/courses/${c.slug}`}>View page <ExternalLink /></Link></Button> : null}</div></div></Card>)}</div>}</TabsContent>
    </Tabs>
    {courseOpen ? <CourseEditor entry={editingCourse} open onClose={() => setCourseOpen(false)} /> : null}
    {programmeOpen && (!programmeId || programmeDetail.data) ? <ProgrammeEditor id={programmeId} open onClose={() => setProgrammeOpen(false)} courses={entries.data?.items ?? []} data={programmeDetail.data} /> : null}
    {programmeOpen && programmeId && !programmeDetail.data ? <Dialog open onOpenChange={(value) => !value && setProgrammeOpen(false)}><DialogContent title="Edit programme">{programmeDetail.isError ? <ErrorState message={programmeDetail.error.message} onRetry={() => void programmeDetail.refetch()} /> : <Skeleton className="h-80" />}</DialogContent></Dialog> : null}
  </>
}
