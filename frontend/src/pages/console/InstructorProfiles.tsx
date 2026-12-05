import { BookPlus, CheckCircle2, ImagePlus, Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useUnsavedChanges } from '@/pages/studio/builder/unsaved'
import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useInstructorCourseOptions } from '@/features/console/people'
import { useAssignTeacher, useSaveTeacher, useTeacherPhoto, useTeacherProfile, useTeacherProfiles, type Placement, type Teacher, type TeacherWrite } from '@/features/console/instructor-profiles'
import { useDebounced } from '@/features/org/ui'
import { Link } from '@/lib/router'

const empty: TeacherWrite = { name: '', email: '', headline: '', bio: '', photo_url: '', website_url: '', linkedin_url: '', expertise: [], show_on_home: false, show_in_directory: false, home_order: 0, expected_version: '' }
function initial(person?: Teacher): TeacherWrite {
  return person ? { ...empty, name: person.name, email: person.email, headline: person.headline, bio: person.bio, photo_url: person.photo_url, website_url: person.website_url, linkedin_url: person.linkedin_url, expertise: person.expertise, show_on_home: person.show_on_home, show_in_directory: person.show_in_directory, home_order: person.home_order, expected_version: person.version } : { ...empty }
}

function Assignments({ person }: { person: Teacher }) {
  const options = useInstructorCourseOptions()
  const assign = useAssignTeacher()
  const [course, setCourse] = useState('')
  const [courseSearch, setCourseSearch] = useState('')
  const [notice, setNotice] = useState('')
  const available = options.data?.filter(item => !person.assignments.some(link => link.id === item.id) && item.title.toLocaleLowerCase().includes(courseSearch.toLocaleLowerCase())) ?? []
  return <div className="grid gap-5"><p className="text-muted">Course assignments are separate from the home page and instructor directory.</p>
    <form className="grid gap-3 rounded-xl border border-border p-4" onSubmit={event => { event.preventDefault(); assign.mutate({ id: person.id, course_id: course, is_visible: true }, { onSuccess: () => { setCourse(''); setNotice('Course assigned. The instructor is visible on its course page.') } }) }}>
      <Field label="Find a course">{props => <Input {...props} value={courseSearch} onChange={event => { setCourseSearch(event.target.value); setCourse('') }} placeholder="Search course titles" />}</Field>
      <Field label="Assign a course">{props => <NativeSelect {...props} value={course} onChange={event => setCourse(event.target.value)}><option value="">Choose a course</option>{available.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field>
      <p className="text-sm text-muted">The instructor's photo and profile appear on the course. Editing permissions and revenue shares are managed separately.</p>
      {person.missing.length ? <p className="text-warning">Complete these details first: {person.missing.join(', ')}.</p> : null}
      {options.error ? <ErrorState message={options.error.message} onRetry={() => void options.refetch()} /> : null}
      <Button type="submit" className="justify-self-start" disabled={!course || person.missing.length > 0 || !person.account_active || person.status !== 'approved'} loading={assign.isPending}><BookPlus />Assign course</Button>
    </form>
    {assign.error ? <p role="alert" className="text-danger">{assign.error.message}</p> : null}{notice ? <p role="status">{notice}</p> : null}
    <h3 className="text-lg font-semibold">Assigned courses ({person.courses})</h3>
    {!person.assignments.length ? <p className="text-muted">This instructor has no assigned courses.</p> : <ul className="grid gap-3">{person.assignments.map(item => <li key={item.id} className="grid gap-3 rounded-xl border border-border p-4"><p className="font-semibold">{item.title}</p><label className="flex items-center justify-between gap-4">Show on this course<Switch aria-label={`Show on ${item.title}`} checked={item.is_visible} disabled={assign.isPending} onCheckedChange={is_visible => assign.mutate({ id: person.id, course_id: item.id, is_visible }, { onSuccess: () => setNotice('Course visibility saved.') })} /></label><Link to={`/console/courses?course=${item.id}`} className="text-primary underline">Manage course</Link></li>)}</ul>}
  </div>
}

function ProfileForm({ person, onCreated, onClose, onDirty }: { person?: Teacher; onCreated: (id: string) => void; onClose: () => void; onDirty: (dirty: boolean) => void }) {
  const [form, setForm] = useState(() => initial(person))
  const [saved, setSaved] = useState(() => JSON.stringify(initial(person)))
  const [tab, setTab] = useState('profile')
  const [notice, setNotice] = useState('')
  const [expertiseText, setExpertiseText] = useState(person?.expertise.join(', ') ?? '')
  const save = useSaveTeacher()
  const upload = useTeacherPhoto()
  const patch = (values: Partial<TeacherWrite>) => { setNotice(''); setForm(previous => ({ ...previous, ...values })) }
  const dirty = JSON.stringify(form) !== saved
  const missing = [['Name', form.name], ['Headline', form.headline], ['Biography', form.bio], ['Photo', form.photo_url]].filter(([, value]) => !String(value ?? '').trim()).map(([label]) => label)
  useUnsavedChanges(dirty)
  useEffect(() => onDirty(dirty && !save.isPending), [dirty, onDirty, save.isPending])
  const publicIncomplete = (form.show_on_home || form.show_in_directory) && missing.length > 0
  const close = onClose
  return <div className="grid gap-5 text-base leading-relaxed [&_button:not([role=switch])]:min-h-11 [&_input]:text-base [&_textarea]:text-base">
    {person && (!person.account_active || person.status !== 'approved') ? <p className="rounded-xl bg-warning-soft p-4">This account is {person.status}. Public display requires an active, approved instructor.</p> : null}
    <Tabs value={tab} onValueChange={value => { if (value === 'courses' && dirty) { setNotice('Save your profile changes before assigning courses.'); return }; setTab(value) }}>
      <label className="mb-4 grid gap-2 font-medium sm:hidden">Section<NativeSelect aria-label="Instructor profile section" value={tab} onChange={event => { if (event.target.value === 'courses' && dirty) { setNotice('Save your profile changes before assigning courses.'); return }; setTab(event.target.value) }}><option value="profile">Profile</option><option value="display">Public display</option><option value="courses" disabled={!person}>Courses</option></NativeSelect></label>
      <TabsList aria-label="Instructor profile sections" indicator={false} className="hidden grid-cols-3 sm:grid"><TabsTrigger value="profile">Profile</TabsTrigger><TabsTrigger value="display">Public display</TabsTrigger><TabsTrigger value="courses" disabled={!person}>Courses</TabsTrigger></TabsList>
      <form onSubmit={event => { event.preventDefault(); save.mutate({ id: person?.id ?? '', body: form }, { onSuccess: current => { const next = initial(current); setForm(next); setSaved(JSON.stringify(next)); setNotice('Profile saved.'); if (!person) onCreated(current.id) } }) }}>
        <TabsContent value="profile" className="grid gap-5">
          <div className="flex flex-wrap items-center gap-4"><Avatar name={form.name || 'Instructor'} src={form.photo_url} size="lg" className="size-16" /><div className="grid gap-2"><label className="relative inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-border px-4 py-2 font-medium"><ImagePlus />{upload.isPending ? 'Uploading photo…' : 'Upload photo'}<input type="file" aria-label="Instructor photo" className="sr-only" accept="image/jpeg,image/png,image/webp" disabled={upload.isPending} onChange={event => { const file = event.target.files?.[0]; if (file) upload.mutate(file, { onSuccess: result => patch({ photo_url: result.url }) }); event.target.value = '' }} /></label><p className="text-sm text-muted">JPEG, PNG or WebP, up to 2 MB.</p></div></div>
          {upload.error ? <p role="alert" className="text-danger">{upload.error.message}</p> : null}
          <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer">Use a photo link or remove the photo</summary><div className="mt-3 grid gap-3"><Field label="Photo address">{props => <Input {...props} value={form.photo_url} maxLength={200} onChange={event => patch({ photo_url: event.target.value })} />}</Field><Button type="button" variant="secondary" onClick={() => patch({ photo_url: '' })}>Remove photo</Button></div></details>
          <Field label="Full name">{props => <Input {...props} value={form.name} onChange={event => patch({ name: event.target.value })} maxLength={200} required />}</Field>
          <Field label="Professional headline">{props => <Input {...props} value={form.headline} onChange={event => patch({ headline: event.target.value })} maxLength={160} placeholder="For example: Research methods lecturer" />}</Field>
          <Field label="Biography">{props => <Textarea {...props} value={form.bio} onChange={event => patch({ bio: event.target.value })} maxLength={5000} rows={7} />}</Field>
          <Field label="Expertise" hint="Separate topics with commas.">{props => <Input {...props} value={expertiseText} onChange={event => { setExpertiseText(event.target.value); patch({ expertise: event.target.value.split(',').map(topic => topic.trim()).filter(Boolean).slice(0, 20) }) }} />}</Field>
          <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer">Contact and links (optional)</summary><div className="mt-4 grid gap-4"><Field label="Email" hint={person ? 'Account details are managed in Accounts & permissions.' : 'No invitation or email is sent when you save a profile.'}>{props => <Input {...props} type="email" value={form.email} readOnly={!!person} onChange={event => patch({ email: event.target.value })} />}</Field><Field label="LinkedIn">{props => <Input {...props} type="url" value={form.linkedin_url} maxLength={500} onChange={event => patch({ linkedin_url: event.target.value })} placeholder="https://" />}</Field><Field label="Website">{props => <Input {...props} type="url" value={form.website_url} maxLength={500} onChange={event => patch({ website_url: event.target.value })} placeholder="https://" />}</Field></div></details>
        </TabsContent>
        <TabsContent value="display" className="grid gap-5">
          <p className="text-muted">Choose where this profile appears. Assigning courses does not change these choices.</p>
          <label className="flex items-center justify-between gap-5 rounded-xl border border-border p-4"><span className="font-semibold">Show on the home page</span><Switch aria-label="Show on the home page" checked={form.show_on_home} onCheckedChange={show_on_home => patch({ show_on_home })} /></label>
          <label className="flex items-center justify-between gap-5 rounded-xl border border-border p-4"><span className="font-semibold">Show in the instructor directory</span><Switch aria-label="Show in the instructor directory" checked={form.show_in_directory} onCheckedChange={show_in_directory => patch({ show_in_directory })} /></label>
          <Field label="Display order" hint="Lower numbers appear first.">{props => <Input {...props} type="number" min={0} max={9999} value={form.home_order} onChange={event => patch({ home_order: Number(event.target.value) })} />}</Field>
          <div className="rounded-xl bg-surface-2 p-4"><h3 className="font-semibold">Profile readiness</h3><p className="mt-2">{missing.length ? `Still needed: ${missing.join(', ')}. You can save the profile with public display turned off.` : 'Name, headline, biography and photo are ready.'}</p></div>
        </TabsContent>
        {tab !== 'courses' ? <div className="mt-6 flex flex-wrap justify-between gap-3 border-t border-border pt-5"><Button type="button" variant="secondary" onClick={close}>Close</Button><Button type="submit" disabled={!form.name.trim() || (!dirty && !!person) || publicIncomplete || upload.isPending} loading={save.isPending}>Save profile</Button></div> : null}
        {publicIncomplete ? <p className="mt-4 text-warning">Add {missing.join(', ')} or turn off public display before saving.</p> : null}
        {save.error ? <p role="alert" className="mt-4 text-danger">{save.error.message}</p> : null}
      </form>
      <TabsContent value="courses">{person ? <Assignments person={person} /> : null}</TabsContent>
    </Tabs>
    {notice ? <p role="status" className="rounded-xl bg-surface-2 p-4">{notice}</p> : null}
  </div>
}

function ProfileEditor({ id, onCreated, onClose, onDirty }: { id: string; onCreated: (id: string) => void; onClose: () => void; onDirty: (dirty: boolean) => void }) {
  const query = useTeacherProfile(id)
  if (id && query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (id && !query.data) return <Skeleton className="h-96" />
  return <div className="p-4 sm:p-6"><ProfileForm key={id || 'new'} person={query.data} onCreated={onCreated} onClose={onClose} onDirty={onDirty} /></div>
}

export function InstructorProfiles() {
  const [search, setSearch] = useState('')
  const q = useDebounced(search.trim())
  const [placement, setPlacement] = useState<Placement>('')
  const profiles = useTeacherProfiles(q, placement)
  const [editor, setEditor] = useState<string | null>(null)
  const [editorDirty, setEditorDirty] = useState(false)
  const closeEditor = () => { if (!editorDirty || window.confirm('Discard your unsaved profile changes?')) { setEditor(null); setEditorDirty(false) } }
  const rows = profiles.data?.pages.flatMap(page => page.items) ?? []
  return <div className="grid min-w-0 gap-6 [&_button:not([role=switch])]:min-h-11"><PageHeader title="Instructor profiles" description="Manage photos, public profiles and course assignments in one place." />
    <div className="flex flex-wrap items-end gap-4"><label className="grid min-w-0 flex-1 gap-2 font-medium">Find an instructor<Input icon={<Search />} value={search} onChange={event => setSearch(event.target.value)} placeholder="Search name or headline" /></label><label className="grid gap-2 font-medium">Show<NativeSelect aria-label="Filter instructor profiles" value={placement} onChange={event => setPlacement(event.target.value as Placement)}><option value="">All profiles</option><option value="home">On home page</option><option value="directory">In instructor directory</option><option value="needs_details">Needs details</option></NativeSelect></label><Button onClick={() => setEditor('')}><Plus />Add instructor profile</Button></div>
    {profiles.error ? <ErrorState message={profiles.error.message} onRetry={() => void profiles.refetch()} /> : profiles.isLoading ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, index) => <Skeleton key={index} className="h-56" />)}</div> : !rows.length ? <EmptyState icon={<Search />} title="No instructor profiles found" body="Add a profile or change the search and filter." /> : <><p className="text-muted">{profiles.data?.pages[0].total} instructor profiles</p><ul className="grid min-w-0 gap-4 sm:grid-cols-2 xl:grid-cols-3">{rows.map(person => <li key={person.id} className="min-w-0"><Card className="flex h-full flex-col gap-4 p-5"><div className="flex items-start gap-3"><Avatar name={person.name} src={person.photo_url} size="lg" className="size-16" /><div className="min-w-0"><h2 className="break-words text-lg font-semibold">{person.name}</h2><p className="mt-1 break-words text-sm text-muted">{person.headline || 'Headline not added yet'}</p></div></div><div className="flex flex-wrap gap-2"><Badge tone={person.missing.length ? 'warning' : 'success'}>{person.missing.length ? 'Needs details' : <><CheckCircle2 className="size-3.5" />Profile ready</>}</Badge>{person.show_on_home ? <Badge>Home selected</Badge> : null}{person.show_in_directory ? <Badge>Directory selected</Badge> : null}<Badge>{person.courses} courses</Badge></div>{!person.account_active || person.status !== 'approved' ? <p className="text-sm text-warning">Public display paused: {person.status}</p> : null}{person.missing.length ? <p className="text-sm text-muted">Missing: {person.missing.join(', ')}</p> : null}<Button className="mt-auto" variant="secondary" aria-label={`Edit profile for ${person.name}`} onClick={() => setEditor(person.id)}>Manage profile</Button></Card></li>)}</ul>{profiles.hasNextPage ? <Button variant="secondary" loading={profiles.isFetchingNextPage} onClick={() => void profiles.fetchNextPage()}>More instructors</Button> : null}</>}
    <Dialog open={editor !== null} onOpenChange={open => !open && closeEditor()}><DialogContent title={editor ? 'Manage instructor profile' : 'Add instructor profile'} side="right" className="w-[min(42rem,100vw)] sm:max-w-2xl">{editor !== null ? <ProfileEditor id={editor} onCreated={setEditor} onClose={closeEditor} onDirty={setEditorDirty} /> : null}</DialogContent></Dialog>
  </div>
}
