import { BookOpen, Building2, CheckCircle2, GraduationCap, Plus, RotateCcw, Search, UserRound, Users, XCircle } from 'lucide-react'
import { useState, type ChangeEvent, type FormEvent } from 'react'
import { toast } from '@/lib/toast'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader, StatCard } from '@/components/ui/misc'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { type ConsoleEnrolment, type EnrolmentFilters, useCreateEnrolment, useEnrolmentKpis, useEnrolmentDetail, useEnrolmentOptions, useEnrolmentPicker, type PickerOption, useEnrolments, useUpdateEnrolment } from '@/features/console/enrolments'
import { ConfirmDialog, DetailSheet, InfoRow, LoadMore, StatusPill, useParam } from '@/features/console/ui'
import { useDebounced } from '@/features/org/ui'
import { count, shortDate } from '@/lib/format'
import { Link } from '@/lib/router'

const STATUSES = { active: 'Active', completed: 'Completed', expired: 'Expired', revoked: 'Revoked' }
const SOURCES = { purchase: 'Purchased', free: 'Free course', subscription: 'Subscription', organization: 'Assigned by company', admin_grant: 'Granted by staff', instalment: 'Instalment purchase' }

function Kpis() {
  const query = useEnrolmentKpis()
  if (query.isLoading) return <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">{Array.from({ length: 6 }, (_, index) => <Skeleton key={index} className="h-[112px] rounded-xl" />)}</div>
  if (!query.data) return null
  const data = query.data
  return (
    <div className="stagger grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
      <StatCard label="Total enrolments" value={count(data.total)} icon={<GraduationCap />} />
      <StatCard label="Active" value={count(data.active)} icon={<BookOpen />} tone="success" />
      <StatCard label="Completed" value={count(data.completed)} icon={<CheckCircle2 />} tone="info" />
      <StatCard label="Personal" value={count(data.personal)} icon={<UserRound />} />
      <StatCard label="Company" value={count(data.company)} icon={<Building2 />} tone="warning" />
      <StatCard label="Cancelled / expired" value={count(data.cancelled)} icon={<XCircle />} tone={data.cancelled ? 'danger' : 'success'} />
    </div>
  )
}

function Picker({ kind, selected, onChange }: { kind: 'students' | 'courses'; selected: PickerOption[]; onChange: (items: PickerOption[]) => void }) {
  const [search, setSearch] = useState('')
  const query = useEnrolmentPicker(kind, useDebounced(search).trim())
  const rows = query.data?.pages.flatMap((page) => page.items) ?? []
  return <fieldset className="grid gap-2 rounded-xl border border-border p-3">
    <legend className="px-1 text-sm font-medium">{kind === 'students' ? 'Students' : 'Published courses'} ({selected.length} selected)</legend>
    <Input type="search" aria-label={`Search ${kind}`} placeholder={kind === 'students' ? 'Search full name or email' : 'Search course title'} value={search} onChange={(e) => setSearch(e.target.value)} />
    <div className="flex flex-wrap gap-1">{selected.map((item) => <Button key={item.id} type="button" variant="secondary" onClick={() => onChange(selected.filter((row) => row.id !== item.id))} aria-label={`Remove ${item.label}`}>{item.label} ?</Button>)}</div>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isLoading ? <Skeleton className="h-20" /> : <div className="max-h-44 overflow-y-auto">{rows.map((item) => <label key={item.id} className="flex cursor-pointer items-center gap-2 rounded p-2 hover:bg-surface"><input type="checkbox" checked={selected.some((row) => row.id === item.id)} onChange={(e) => onChange(e.target.checked ? [...selected, item] : selected.filter((row) => row.id !== item.id))} /><span className="min-w-0 text-sm">{item.label}<span className="block text-xs text-muted">{item.detail}</span></span></label>)}{!rows.length && <p className="text-sm text-muted">No matches.</p>}</div>}
    {query.hasNextPage && <Button type="button" variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Load more</Button>}
  </fieldset>
}

export function CreateEnrolment({ open, onOpenChange, student }: { open: boolean; onOpenChange: (open: boolean) => void; student?: PickerOption }) {
  const options = useEnrolmentOptions(open)
  const create = useCreateEnrolment()
  const [students, setStudents] = useState<PickerOption[]>(student ? [student] : [])
  const [courses, setCourses] = useState<PickerOption[]>([])
  const [scope, setScope] = useState<'personal' | 'company'>('personal')
  const [company, setCompany] = useState('')
  const [duration, setDuration] = useState<'default' | 'custom' | 'unlimited'>('default')
  const [days, setDays] = useState('30')
  const [reason, setReason] = useState('')
  const [confirming, setConfirming] = useState(false)
  const combinations = students.length * courses.length
  const close = () => { onOpenChange(false); setStudents(student ? [student] : []); setCourses([]); setScope('personal'); setCompany(''); setDuration('default'); setReason(''); setConfirming(false) }
  const submit = (event: FormEvent) => { event.preventDefault(); setConfirming(true) }
  return (
    <Dialog open={open} onOpenChange={(value) => { if (!create.isPending) { if (!value) close(); else onOpenChange(true) } }}>
      <DialogContent side="right" className="w-[min(620px,100vw)]" title="Add enrolments" description="Grant access to every selected student and course combination.">
        <form className="grid gap-4 p-4" onSubmit={submit}>
          {options.error && <ErrorState message={options.error.message} onRetry={() => void options.refetch()} />}
          <Picker kind="students" selected={students} onChange={setStudents} />
          <Picker kind="courses" selected={courses} onChange={setCourses} />
          <Field label="Enrolment type">{(field) => <NativeSelect {...field} value={scope} onChange={(event) => { setScope(event.target.value as 'personal' | 'company'); setCompany(''); setDuration('default') }}><option value="personal">Personal</option><option value="company">Company employee</option></NativeSelect>}</Field>
          {scope === 'company' ? <Field label="Company" hint="Every selected student must be an active member. Company entitlement rules apply.">{(field) => <NativeSelect {...field} value={company} onChange={(event) => setCompany(event.target.value)} required><option value="">Choose a company</option>{options.data?.companies.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</NativeSelect>}</Field> : <Field label="Access duration" hint="Only superusers can override the course default.">{(field) => <NativeSelect {...field} value={duration} onChange={(e) => setDuration(e.target.value as typeof duration)}><option value="default">Course default</option><option value="custom" disabled={!options.data?.can_override_duration}>Custom days</option><option value="unlimited" disabled={!options.data?.can_override_duration}>Unlimited access</option></NativeSelect>}</Field>}
          {duration === 'custom' && <Field label="Days from grant">{(field) => <Input {...field} type="number" min="1" max="36500" step="1" required value={days} onChange={(e) => setDays(e.target.value)} />}</Field>}
          <Field label="Reason for access grant" hint="Saved in the audit trail with your identity.">{(field) => <Input {...field} required minLength={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
          <p className="text-sm text-muted">{combinations} combinations. Existing enrolments are skipped, including expired or revoked records. Progress and certificates are preserved. No payment or commission is created.</p>
          <div className="flex justify-end gap-2"><Button type="button" variant="secondary" onClick={close} disabled={create.isPending}>Cancel</Button><Button type="submit" disabled={!combinations || combinations > 200 || students.length > 50 || courses.length > 20 || reason.trim().length < 3 || (scope === 'company' && !company)}>Review grants</Button></div>
          {combinations > 200 && <p role="alert">Choose at most 200 combinations (50 students and 20 courses maximum).</p>}
        </form>
        <ConfirmDialog open={confirming} onOpenChange={(value) => !create.isPending && setConfirming(value)} title={`Grant ${combinations} enrolments?`} body={`${students.map((s) => s.label + ' (' + s.detail + ')').join(', ')} ? ${courses.map((c) => c.label + (duration === 'default' ? ' (' + c.detail + ')' : '')).join(', ')}. Workspace: ${scope === 'company' ? options.data?.companies.find((c) => c.id === company)?.label : 'Personal'}. Duration: ${scope === 'company' ? 'Company entitlement rules' : duration === 'custom' ? days + ' days' : duration === 'default' ? 'Course default' : 'Unlimited'}. Reason: ${reason}. Existing records will be skipped.`} confirmLabel="Grant access" loading={create.isPending} onConfirm={() => create.mutate({ user_ids: students.map((s) => s.id), course_ids: courses.map((c) => c.id), company_id: scope === 'company' ? company : null, reason: reason.trim(), duration, days: duration === 'custom' ? Number(days) : null }, { onSuccess: (result) => { toast.success(`${result.created} added; ${result.skipped} existing enrolments skipped`); close() }, onError: (error) => { toast.error(error.message); setConfirming(false) } })} />
      </DialogContent>
    </Dialog>
  )
}

export function EnrolmentEditor({ item, onClose }: { item: ConsoleEnrolment; onClose: () => void }) {
  const update = useUpdateEnrolment()
  const [reason, setReason] = useState('')
  const [confirming, setConfirming] = useState(false)
  const action = item.status === 'revoked' ? 'restore' : 'revoke'
  const editable = item.source === 'admin_grant' && !item.company_id
  return (
    <div className="grid gap-6">
      <div>
        <InfoRow label="Student"><Link to={`/console/students?user=${item.user_id}`} className="font-medium text-primary hover:underline">{item.student}</Link></InfoRow>
        <InfoRow label="Email">{item.email}</InfoRow>
        <InfoRow label="Course"><Link to={`/console/courses?course=${item.course_id}`} className="font-medium text-primary hover:underline">{item.course}</Link></InfoRow>
        <InfoRow label="Workspace">{item.company ?? 'Personal learning'}</InfoRow>
        <InfoRow label="Source">{item.source_label}</InfoRow>
        <InfoRow label="Status"><StatusPill status={item.status} /></InfoRow>
        <InfoRow label="Access expires">{item.access_expires_at ? shortDate(item.access_expires_at) : 'No fixed expiry (source rules apply)'}</InfoRow>
        <InfoRow label="Progress">{item.progress_pct}%</InfoRow>
        <InfoRow label="Completed">{item.completed_at ? shortDate(item.completed_at) : 'Not completed'}</InfoRow>
        <InfoRow label="Enrolled">{shortDate(item.enrolled_at)}</InfoRow>
        <InfoRow label="Last activity">{item.last_accessed_at ? shortDate(item.last_accessed_at) : 'Not started'}</InfoRow>
      </div>
      <p className="text-sm text-muted">Progress and completion are derived from learning activity. Access changes preserve completion history and certificates. Restoring access keeps its original expiry.</p>
      {editable ? <div className="grid gap-4 rounded-xl border border-border p-4">
        <Field label="Reason for access change">{(field) => <Input {...field} minLength={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
        <Button variant={action === 'revoke' ? 'danger' : 'secondary'} disabled={reason.trim().length < 3 || update.isPending} onClick={() => setConfirming(true)}>{action === 'revoke' ? 'Revoke manual access' : 'Restore original access'}</Button>
      </div> : <p className="text-sm text-muted">Manage this access through its purchase, subscription or company workflow.</p>}
      <ConfirmDialog open={confirming} onOpenChange={(value) => !update.isPending && setConfirming(value)} title={action === 'revoke' ? 'Revoke manual access?' : 'Restore original access?'} body="Only standalone manual grants can be changed here. Additional entitlement history requires its canonical workflow. Progress, certificates and the original expiry stay unchanged." confirmLabel={action === 'revoke' ? 'Revoke access' : 'Restore access'} loading={update.isPending} onConfirm={() => update.mutate({ id: item.id, action, reason: reason.trim() }, { onSuccess: () => { toast.success('Access updated'); onClose() }, onError: (error) => { toast.error(error.message); setConfirming(false) } })} />
    </div>
  )
}

export function ConsoleEnrolmentsPage() {
  const [openId, setOpenId] = useParam('enrolment')
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState<EnrolmentFilters>({})
  const [creating, setCreating] = useState(false)
  const options = useEnrolmentOptions()
  const queryFilters = { ...filters, q: useDebounced(search).trim() || undefined }
  const query = useEnrolments(queryFilters)
  const rows = query.data?.pages.flatMap((page) => page.items) ?? []
  const detail = useEnrolmentDetail(openId)
  const current = detail.data ?? rows.find((item) => item.id === openId)
  const filtered = !!(queryFilters.q || filters.status || filters.scope || filters.source || filters.course || filters.company)
  const set = (key: keyof EnrolmentFilters) => (event: ChangeEvent<HTMLSelectElement>) => setFilters((currentFilters) => ({ ...currentFilters, [key]: event.target.value || undefined }))
  const reset = () => (setSearch(''), setFilters({}))

  return (
    <>
      <PageHeader title="Enrolment management" description="Manage personal and company course registrations, access and learner progress." actions={<Button onClick={() => setCreating(true)}><Plus /> Add enrolment</Button>} />
      <div className="grid gap-6">
        <Kpis />
        <Card className="min-w-0 overflow-hidden">
          <div className="grid gap-2 border-b border-border p-4 sm:grid-cols-2 xl:grid-cols-[minmax(13rem,1fr)_repeat(5,minmax(9rem,auto))_auto]">
            <Input icon={<Search />} type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search student, course or company" aria-label="Search enrolments" />
            <NativeSelect aria-label="Filter by status" value={filters.status ?? ''} onChange={set('status')}><option value="">All statuses</option>{Object.entries(STATUSES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>
            <NativeSelect aria-label="Filter by type" value={filters.scope ?? ''} onChange={set('scope')}><option value="">All types</option><option value="personal">Personal</option><option value="company">Company</option></NativeSelect>
            <NativeSelect aria-label="Filter by source" value={filters.source ?? ''} onChange={set('source')}><option value="">All sources</option>{Object.entries(SOURCES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>
            <NativeSelect aria-label="Filter by course" value={filters.course ?? ''} onChange={set('course')}><option value="">All courses</option>{options.data?.courses.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</NativeSelect>
            <NativeSelect aria-label="Filter by company" value={filters.company ?? ''} onChange={set('company')}><option value="">All companies</option>{options.data?.companies.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</NativeSelect>
            <Button variant="secondary" onClick={reset} disabled={!filtered}><RotateCcw /> Reset</Button>
          </div>
          {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isLoading ? <div className="grid gap-2 p-4">{Array.from({ length: 8 }, (_, index) => <Skeleton key={index} className="h-14" />)}</div> : !rows.length ? <EmptyState icon={<GraduationCap />} title={filtered ? 'No enrolments match' : 'No enrolments yet'} body={filtered ? 'Try changing or clearing the filters.' : 'Add a learner to a published course to get started.'} /> : (
            <>
              <div className="hidden overflow-x-auto md:block">
                <Table><thead><tr><Th>Student</Th><Th>Course</Th><Th>Type</Th><Th>Progress</Th><Th>Status</Th><Th>Enrolled</Th></tr></thead><tbody className="stagger">{rows.map((item) => <Tr key={item.id} className="cursor-pointer" onClick={() => setOpenId(item.id)}><Td><button type="button" className="block max-w-56 truncate text-left font-medium hover:text-primary" onClick={(event) => (event.stopPropagation(), setOpenId(item.id))}>{item.student}</button><span className="block max-w-56 truncate text-xs text-muted">{item.email}</span></Td><Td><span className="block max-w-64 truncate">{item.course}</span><span className="text-xs text-muted">{item.source_label}</span></Td><Td>{item.company ? <span className="inline-flex items-center gap-1.5 text-sm"><Building2 className="size-3.5 text-primary" /> {item.company}</span> : <span className="inline-flex items-center gap-1.5 text-sm"><UserRound className="size-3.5 text-muted" /> Personal</span>}</Td><Td className="min-w-32"><div className="flex items-center gap-2"><Progress value={item.progress_pct} className="w-20" label={`${item.student} progress`} /><span className="text-xs tabular">{Math.round(item.progress_pct)}%</span></div></Td><Td><StatusPill status={item.status} /></Td><Td className="text-xs text-muted tabular">{shortDate(item.enrolled_at)}</Td></Tr>)}</tbody></Table>
              </div>
              <ul className="stagger grid gap-2 p-3 md:hidden">{rows.map((item) => <li key={item.id}><button type="button" onClick={() => setOpenId(item.id)} className="w-full rounded-lg border border-border p-3 text-left"><span className="flex items-center justify-between gap-2"><span className="truncate font-medium">{item.student}</span><StatusPill status={item.status} /></span><span className="mt-1 block truncate text-xs text-muted">{item.course} · {item.company ?? 'Personal'}</span><span className="mt-2 flex items-center gap-2"><Progress value={item.progress_pct} className="flex-1" /><span className="text-xs tabular">{Math.round(item.progress_pct)}%</span></span></button></li>)}</ul>
              <LoadMore shown={rows.length} noun={rows.length === 1 ? 'enrolment' : 'enrolments'} hasMore={!!query.hasNextPage} loading={query.isFetchingNextPage} onMore={() => void query.fetchNextPage()} />
            </>
          )}
        </Card>
      </div>
      {creating && <CreateEnrolment open={creating} onOpenChange={setCreating} />}
      <DetailSheet open={!!openId} onOpenChange={(open) => !open && setOpenId('')} title={current?.student ?? 'Enrolment details'} description={current?.course}>{current ? <EnrolmentEditor key={`${current.id}-${current.status}-${current.progress_pct}`} item={current} onClose={() => setOpenId('')} /> : detail.error ? <ErrorState message={detail.error.message} onRetry={() => void detail.refetch()} /> : detail.isLoading ? <Skeleton className="h-72" /> : <EmptyState icon={<Users />} title="Enrolment not found" />}</DetailSheet>
    </>
  )
}
