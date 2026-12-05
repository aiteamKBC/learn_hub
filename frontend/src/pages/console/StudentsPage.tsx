import { Activity, Award, BookOpen, BookPlus, Building2, CalendarDays, Download, Moon, MoreHorizontal, Pause, Pencil, Play, PlayCircle, Radio, Search, SlidersHorizontal, Trash2, TrendingUp, UserPlus, UserRound, Users } from 'lucide-react'
import { useState } from 'react'
import { toast } from '@/lib/toast'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { Menu, MenuContent, MenuItem, MenuTrigger } from '@/components/ui/menu'
import { EmptyState, ErrorState, PageHeader, StatCard } from '@/components/ui/misc'
import { Progress } from '@/components/ui/progress'
import { type ActiveFilter, ActiveFilters, ChipGroup, type QuickView, QuickViews } from '@/components/ui/quick-views'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { day, SearchBox, Toolbar } from '@/features/console/money-ui'
import { shortDate } from '@/lib/format'
import {
  fetchStudentsExport,
  type StudentDetail,
  type StudentFilters,
  type StudentRow,
  saveCsv,
  useCreateStudent,
  useDeleteAccount,
  useEditAccount,
  useGrantStudentEnrolment,
  useReactivateAccount,
  useStudent,
  useStudentCourseOptions,
  useStudentKpis,
  useStudents,
  useStudentViews,
  useSuspendAccount,
  useUpdateStudentEnrolment,
} from '@/features/console/people'
import { PersonCell, ProgressCell, personStatus } from '@/features/console/people-ui'
import { ConfirmDialog, DetailSheet, InfoRow, KpiCard, LoadMore, StatusPill, useParam } from '@/features/console/ui'
import { LinkedInIcon } from '@/features/profile/linkedin'
import { Link } from '@/lib/router'
import { type Schema, useUrlSearch, useUrlState } from '@/lib/url-state'

// ---------------------------------------------------------------- account actions (shared by the row menu and the panel)
type Pending = { kind: 'suspend' | 'reactivate' | 'delete' | 'edit'; id: string; name: string; email: string } | null

function AccountDialogs({ pending, onClose }: { pending: Pending; onClose: () => void }) {
  const suspend = useSuspendAccount()
  const reactivate = useReactivateAccount()
  const del = useDeleteAccount()
  const fail = (e: Error) => toast.error(e.message)
  return (
    <>
      <ConfirmDialog
        open={pending?.kind === 'suspend'}
        onOpenChange={(o) => !o && onClose()}
        title={`Suspend ${pending?.name || 'this account'}?`}
        body="They are signed out everywhere and can't sign in until you reactivate the account. Their courses, orders and certificates stay. They are told by email."
        confirmLabel="Suspend account"
        reason="required"
        loading={suspend.isPending}
        onConfirm={(reason) => suspend.mutate({ id: pending!.id, reason }, { onSuccess: () => (toast.success('Account suspended'), onClose()), onError: fail })}
      />
      <ConfirmDialog
        open={pending?.kind === 'reactivate'}
        onOpenChange={(o) => !o && onClose()}
        title={`Reactivate ${pending?.name || 'this account'}?`}
        body="They can sign in again straight away."
        confirmLabel="Reactivate"
        tone="primary"
        loading={reactivate.isPending}
        onConfirm={() => reactivate.mutate(pending!.id, { onSuccess: () => (toast.success('Account reactivated'), onClose()), onError: fail })}
      />
      <ConfirmDialog
        open={pending?.kind === 'delete'}
        onOpenChange={(o) => !o && onClose()}
        title="Delete this account?"
        body={
          <>
            <strong className="text-danger">This can't be undone.</strong> Their name and email are removed for good and they can never sign in again. Learning, purchase and compliance records stay as anonymous history; issued certificates keep the printed name.
          </>
        }
        confirmLabel="Delete account"
        phrase="DELETE"
        loading={del.isPending}
        onConfirm={() => del.mutate(pending!.id, { onSuccess: () => (toast.success('Account deleted'), onClose()), onError: fail })}
      />
      <EditAccountDialog pending={pending?.kind === 'edit' ? pending : null} onClose={onClose} />
    </>
  )
}

function EditAccountDialog({ pending, onClose }: { pending: Pending; onClose: () => void }) {
  const edit = useEditAccount()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [key, setKey] = useState('')
  if (pending && key !== pending.id) {
    setKey(pending.id)
    setName(pending.name)
    setEmail(pending.email)
  }
  return (
    <Dialog open={!!pending} onOpenChange={(o) => !o && (onClose(), setKey(''))}>
      <DialogContent title="Edit account" description="A new email is used to sign in from now on.">
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (edit.isPending) return
            edit.mutate(
              { id: pending!.id, full_name: name.trim(), email: email.trim() },
              { onSuccess: () => (toast.success('Account saved'), onClose(), setKey('')), onError: (err) => toast.error((err as Error).message) },
            )
          }}
        >
          <Field label="Full name">{(p) => <Input {...p} value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} autoComplete="off" />}</Field>
          <Field label="Email">{(p) => <Input {...p} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required maxLength={320} autoComplete="off" />}</Field>
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" loading={edit.isPending} loadingText="Saving…">
              Save changes
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function AddStudentDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const create = useCreateStudent()
  const [form, setForm] = useState({ full_name: '', email: '', temporary_password: '' })
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((current) => ({ ...current, [key]: e.target.value }))
  const close = () => {
    onOpenChange(false)
    setForm({ full_name: '', email: '', temporary_password: '' })
  }
  return (
    <Dialog open={open} onOpenChange={(next) => (next ? onOpenChange(true) : close())}>
      <DialogContent title="Add student" description="Create a learner account and give them a temporary password.">
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (create.isPending) return
            create.mutate(
              { full_name: form.full_name.trim(), email: form.email.trim(), temporary_password: form.temporary_password },
              { onSuccess: () => (toast.success('Student added'), close()), onError: (error) => toast.error((error as Error).message) },
            )
          }}
        >
          <Field label="Full name">{(p) => <Input {...p} value={form.full_name} onChange={set('full_name')} required maxLength={200} autoComplete="off" />}</Field>
          <Field label="Email">{(p) => <Input {...p} type="email" value={form.email} onChange={set('email')} required maxLength={320} autoComplete="off" />}</Field>
          <Field label="Temporary password" hint="At least 8 characters. The student can change it later.">
            {(p) => <Input {...p} type="password" value={form.temporary_password} onChange={set('temporary_password')} required minLength={8} maxLength={128} autoComplete="new-password" />}
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
            <Button type="submit" loading={create.isPending} loadingText="Adding…"><UserPlus /> Add student</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

type StudentEnrolment = StudentDetail['enrolment_list'][number]

function EnrolmentDialog({ studentId, enrolment, open, onOpenChange }: { studentId: string; enrolment: StudentEnrolment | null; open: boolean; onOpenChange: (open: boolean) => void }) {
  const options = useStudentCourseOptions(open && !enrolment)
  const grant = useGrantStudentEnrolment()
  const update = useUpdateStudentEnrolment()
  const [courseId, setCourseId] = useState('')
  const [status, setStatus] = useState<'active' | 'completed' | 'expired' | 'revoked'>('active')
  const [progress, setProgress] = useState('0')
  const [key, setKey] = useState('')
  const nextKey = enrolment?.id ?? 'new'
  if (open && key !== nextKey) {
    setKey(nextKey)
    setCourseId('')
    setStatus((enrolment?.status as typeof status) ?? 'active')
    setProgress(String(enrolment?.progress_pct ?? 0))
  }
  const close = () => {
    onOpenChange(false)
    setKey('')
  }
  return (
    <Dialog open={open} onOpenChange={(next) => (next ? onOpenChange(true) : close())}>
      <DialogContent title={enrolment ? 'Edit enrolment' : 'Add enrolment'} description={enrolment ? 'Update course access and recorded progress.' : 'Grant this student direct access to a published course.'}>
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (grant.isPending || update.isPending) return
            if (!enrolment) {
              if (!courseId) return toast.error('Choose a course.')
              grant.mutate({ userId: studentId, courseId }, { onSuccess: () => (toast.success('Course access added'), close()), onError: (error) => toast.error((error as Error).message) })
              return
            }
            const value = Number(progress)
            if (!Number.isFinite(value) || value < 0 || value > 100) return toast.error('Progress must be between 0 and 100.')
            update.mutate({ userId: studentId, enrolmentId: enrolment.id, status, progress_pct: value }, { onSuccess: () => (toast.success('Enrolment updated'), close()), onError: (error) => toast.error((error as Error).message) })
          }}
        >
          {enrolment ? (
            <>
              <Field label="Course">{(p) => <Input {...p} value={enrolment.course} disabled />}</Field>
              <Field label="Access status">
                {(p) => (
                  <NativeSelect {...p} value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
                    <option value="active">Active</option>
                    <option value="completed">Completed</option>
                    <option value="expired">Expired</option>
                    <option value="revoked">Revoked</option>
                  </NativeSelect>
                )}
              </Field>
              <Field label="Progress (%)">{(p) => <Input {...p} type="number" min={0} max={100} step="0.01" value={progress} onChange={(e) => setProgress(e.target.value)} disabled={status === 'completed'} />}</Field>
            </>
          ) : (
            <Field label="Course">
              {(p) => (
                <NativeSelect {...p} value={courseId} onChange={(e) => setCourseId(e.target.value)} required>
                  <option value="">Choose a published course</option>
                  {(options.data ?? []).map((course) => <option key={course.id} value={course.id}>{course.title}</option>)}
                </NativeSelect>
              )}
            </Field>
          )}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
            <Button type="submit" loading={grant.isPending || update.isPending} loadingText={enrolment ? 'Saving…' : 'Adding…'}>{enrolment ? 'Save enrolment' : 'Add course access'}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// ---------------------------------------------------------------- KPIs
function Kpis() {
  const q = useStudentKpis()
  const d = q.data
  if (q.error && q.data === undefined) return <ErrorState message={(q.error as Error).message} onRetry={() => void q.refetch()} />
  return (
    <section aria-label="Student figures" className={d ? 'stagger grid grid-cols-2 gap-4 xl:grid-cols-4' : 'grid grid-cols-2 gap-4 xl:grid-cols-4'}>
      {!d ? (
        Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-[118px]" />)
      ) : (
        <>
          <StatCard label="Total students" value={d.total} icon={<Users />} hint="accounts, not counting staff" />
          <StatCard label="Active students" value={d.active} icon={<BookOpen />} tone="success" hint="can sign in" />
          <StatCard label="Suspended" value={d.suspended} icon={<Pause />} tone="danger" hint="can't sign in" />
          <KpiCard label="New (last 30 days)" kpi={d.new_30d} icon={<UserPlus />} tone="info" />
        </>
      )}
    </section>
  )
}

// ---------------------------------------------------------------- detail panel
const PAID_LABEL: Record<string, string> = { money: 'Paid', tokens: 'Tokens', company: 'Company', subscription: 'Unlimited plan', free: 'Free', gift: 'Given by staff' }
const PAID_TONE: Record<string, 'success' | 'warning' | 'info' | 'primary' | 'neutral'> = { money: 'success', tokens: 'warning', company: 'info', subscription: 'primary' }
const COACH_STATUS: Record<string, string> = { awaiting_coach: 'Waiting for a coach', active: 'Active', ended: 'Ended' }
function StudentPanel({ id, onAction }: { id: string; onAction: (p: Pending) => void }) {
  const q = useStudent(id)
  const s = q.data
  const updateEnrolment = useUpdateStudentEnrolment()
  const [enrolmentDialog, setEnrolmentDialog] = useState<{ open: boolean; item: StudentEnrolment | null }>({ open: false, item: null })
  const [removing, setRemoving] = useState<StudentEnrolment | null>(null)
  if (q.error && q.data === undefined) return <ErrorState message={(q.error as Error).message} onRetry={() => void q.refetch()} />
  if (!s) return <Skeleton className="h-72" />
  const p = { id: s.id, name: s.name, email: s.email }
  return (
    <div className="animate-reveal grid gap-5">
      <div className="flex items-center gap-3">
        <PersonCell name={s.name} email={s.email} />
        {s.linkedin_url ? (
          <a href={s.linkedin_url} target="_blank" rel="noopener noreferrer" aria-label={`${s.name}'s LinkedIn profile (opens in a new tab)`} className="rounded-md p-1.5 text-[#0A66C2] transition-colors hover:bg-surface-2 dark:text-[#70B5F9]">
            <LinkedInIcon className="size-5" />
          </a>
        ) : null}
        <span className="ml-auto">
          <StatusPill status={s.status} label={personStatus(s.status)} />
        </span>
      </div>
      <Tabs defaultValue="overview">
        <TabsList aria-label="Student details">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="enrolments">Enrolments</TabsTrigger>
          <TabsTrigger value="progress">Progress</TabsTrigger>
          <TabsTrigger value="coaching">Coaching</TabsTrigger>
          <TabsTrigger value="activity">Activity</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <InfoRow label="Joined on">{day(s.joined)}</InfoRow>
          <InfoRow label="Last signed in">{s.last_login ? day(s.last_login) : 'Never'}</InfoRow>
          <InfoRow label="Total enrolments">{s.enrolments}</InfoRow>
          <InfoRow label="Completed">{s.completed}</InfoRow>
          <InfoRow label="Average progress">{s.avg_progress}%</InfoRow>
          <InfoRow label="Certificates earned">{s.certificates}</InfoRow>
          <InfoRow label="Live / recorded">{s.learns.live} live · {s.learns.recorded} recorded</InfoRow>
          <InfoRow label="How they got their courses">
            {s.learns.paid_money} paid · {s.learns.paid_tokens} with tokens · {s.learns.from_company} from a company
          </InfoRow>
          <InfoRow label="Tokens">
            {s.learns.tokens_balance} left · {s.learns.tokens_spent} spent
          </InfoRow>
          <InfoRow label="LinkedIn">
            {s.linkedin_url ? (
              <a href={s.linkedin_url} target="_blank" rel="noopener noreferrer" className="break-all text-primary hover:underline">
                {s.linkedin_url.replace('https://www.', '')}
              </a>
            ) : (
              <span className="text-muted">Not added</span>
            )}
          </InfoRow>
          <InfoRow label="Orders">
            {s.orders ? (
              <Link to={`/console/sales?tab=orders&user=${s.id}`} className="text-primary hover:underline">
                {s.orders} · view orders
              </Link>
            ) : (
              0
            )}
          </InfoRow>
          {s.companies.length ? <InfoRow label="Companies">{s.companies.join(', ')}</InfoRow> : null}
          {s.is_instructor ? (
            <InfoRow label="Also teaches">
              <Link to={`/console/instructors?user=${s.id}`} className="text-primary hover:underline">
                Open instructor profile
              </Link>
            </InfoRow>
          ) : null}
        </TabsContent>
        <TabsContent value="enrolments">
          <EnrolmentList
            s={s}
            onAdd={() => setEnrolmentDialog({ open: true, item: null })}
            onEdit={(item) => setEnrolmentDialog({ open: true, item })}
            onRemove={setRemoving}
          />
        </TabsContent>
        <TabsContent value="progress">
          {s.enrolment_list.length === 0 ? (
            <EmptyState icon={<TrendingUp />} title="Nothing to show yet" body="Progress appears once they enrol in a course." className="py-6" />
          ) : (
            <ul className="stagger grid gap-4">
              {s.enrolment_list.map((e) => (
                <li key={e.id}>
                  <div className="mb-1.5 flex items-center justify-between gap-3 text-sm">
                    <span className="truncate font-medium">{e.course}</span>
                    <span className="text-xs text-muted tabular">{Math.round(e.progress_pct)}%</span>
                  </div>
                  <Progress value={e.progress_pct} tone={e.status === 'completed' ? 'success' : 'primary'} label={`${e.course}: ${Math.round(e.progress_pct)}%`} />
                </li>
              ))}
            </ul>
          )}
        </TabsContent>
        <TabsContent value="coaching">
          {s.coaching.length === 0 ? (
            <EmptyState icon={<UserRound />} title="No coaching" body="Coaching bought with a course, on its own or given by a company shows here." className="py-6" />
          ) : (
            <ul className="stagger grid gap-2">
              {s.coaching.map((c) => (
                <li key={c.plan_id} className="rounded-lg border border-border p-3 text-sm">
                  <div className="flex items-start justify-between gap-3">
                    <span className="min-w-0 truncate font-medium">{c.course}</span>
                    <StatusPill status={c.status === 'awaiting_coach' ? 'pending' : c.status} label={COACH_STATUS[c.status] ?? c.status} />
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {c.coach ? `Coach: ${c.coach}` : 'No coach yet'} · {c.sessions_total} {c.sessions_total === 1 ? 'session' : 'sessions'}
                    {c.company ? ` · ${c.company}` : ''}
                  </p>
                  {c.status === 'awaiting_coach' ? (
                    <Link to="/console/coaching" className="mt-2 inline-block text-xs font-medium text-primary hover:underline">
                      Assign a coach
                    </Link>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </TabsContent>
        <TabsContent value="activity">
          {s.activity.length === 0 ? (
            <EmptyState icon={<Activity />} title="No activity yet" className="py-6" />
          ) : (
            <ol className="stagger grid gap-3">
              {s.activity.map((a, i) => (
                <li key={i} className="flex items-start gap-3 text-sm">
                  <span className="mt-1.5 size-2 shrink-0 rounded-full bg-primary" aria-hidden />
                  <div className="min-w-0 flex-1">
                    {a.url ? (
                      <Link to={a.url} className="font-medium hover:text-primary">
                        {a.title}
                      </Link>
                    ) : (
                      <p className="font-medium">{a.title}</p>
                    )}
                    <p className="text-xs text-muted">{day(a.at)}</p>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </TabsContent>
      </Tabs>
      {s.status !== 'deleted' && !s.is_staff ? (
        <div className="flex flex-wrap gap-2 border-t border-border pt-4">
          <Button variant="secondary" size="sm" onClick={() => onAction({ kind: 'edit', ...p })}>
            <Pencil /> Edit account
          </Button>
          {s.status === 'active' ? (
            <Button variant="secondary" size="sm" onClick={() => onAction({ kind: 'suspend', ...p })}>
              <Pause /> Suspend
            </Button>
          ) : (
            <Button variant="secondary" size="sm" onClick={() => onAction({ kind: 'reactivate', ...p })}>
              <Play /> Reactivate
            </Button>
          )}
          <Button variant="danger" size="sm" disabled={!s.can_delete} title={s.can_delete ? undefined : 'Demo and staff accounts cannot be deleted'} onClick={() => onAction({ kind: 'delete', ...p })}>
            <Trash2 /> Delete
          </Button>
        </div>
      ) : null}
      <EnrolmentDialog studentId={s.id} enrolment={enrolmentDialog.item} open={enrolmentDialog.open} onOpenChange={(open) => setEnrolmentDialog((current) => ({ ...current, open }))} />
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={`Remove access to ${removing?.course ?? 'this course'}?`}
        body="The learning record is kept for audit purposes, but the student can no longer open the course."
        confirmLabel="Remove access"
        loading={updateEnrolment.isPending}
        onConfirm={() => updateEnrolment.mutate({ userId: s.id, enrolmentId: removing!.id, status: 'revoked', progress_pct: removing!.progress_pct }, { onSuccess: () => (toast.success('Course access removed'), setRemoving(null)), onError: (error) => toast.error((error as Error).message) })}
      />
    </div>
  )
}

function EnrolmentList({ s, onAdd, onEdit, onRemove }: { s: StudentDetail; onAdd: () => void; onEdit: (item: StudentEnrolment) => void; onRemove: (item: StudentEnrolment) => void }) {
  if (s.enrolment_list.length === 0) return <EmptyState icon={<BookOpen />} title="No enrolments yet" className="py-6" action={<Button size="sm" onClick={onAdd}><BookPlus /> Add course</Button>} />
  return (
    <div className="grid gap-3">
      <div className="flex justify-end"><Button size="sm" onClick={onAdd}><BookPlus /> Add course</Button></div>
      <ul className="stagger grid gap-2">
        {s.enrolment_list.map((e) => (
          <li key={e.id} className="rounded-lg border border-border p-3 text-sm">
          <div className="flex items-start justify-between gap-3">
            <Link to={`/console/courses?course=${e.course_id}`} className="min-w-0 truncate font-medium hover:text-primary">
              {e.course}
            </Link>
            <StatusPill status={e.status} />
          </div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            <Badge tone={e.delivery === 'live' ? 'danger' : 'neutral'}>{e.delivery === 'live' ? 'Live' : 'Recorded'}</Badge>
            <Badge tone={PAID_TONE[e.paid_with] ?? 'neutral'}>{PAID_LABEL[e.paid_with] ?? 'Other'}</Badge>
          </div>
          <p className="mt-1 text-xs text-muted">
            {e.source}
            {e.company ? ` · ${e.company}` : ''} · enrolled {day(e.enrolled_at)}
            {e.certificate_code ? (
              <>
                {' · '}
                <Award className="inline size-3.5" aria-hidden /> certificate
              </>
            ) : null}
          </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => onEdit(e)}><Pencil /> Edit</Button>
              {e.status !== 'revoked' ? <Button size="sm" variant="ghost" onClick={() => onRemove(e)}><Trash2 /> Remove access</Button> : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

// ---------------------------------------------------------------- page
function RowMenu({ r, onAction }: { r: StudentRow; onAction: (p: Pending) => void }) {
  const p = { id: r.id, name: r.name, email: r.email }
  if (r.status === 'deleted') return null
  return (
    <Menu>
      <MenuTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={`Actions for ${r.name || r.email}`} onClick={(e) => e.stopPropagation()}>
          <MoreHorizontal />
        </Button>
      </MenuTrigger>
      <MenuContent onClick={(e) => e.stopPropagation()}>
        <MenuItem onSelect={() => onAction({ kind: 'edit', ...p })}>
          <Pencil /> Edit account
        </MenuItem>
        {r.status === 'active' ? (
          <MenuItem onSelect={() => onAction({ kind: 'suspend', ...p })}>
            <Pause /> Suspend
          </MenuItem>
        ) : (
          <MenuItem onSelect={() => onAction({ kind: 'reactivate', ...p })}>
            <Play /> Reactivate
          </MenuItem>
        )}
        <MenuItem onSelect={() => onAction({ kind: 'delete', ...p })}>
          <Trash2 /> Delete account
        </MenuItem>
      </MenuContent>
    </Menu>
  )
}

const STUDENT_FILTERS = {
  q: { kind: 'text' },
  status: { kind: 'choice', options: ['', 'active', 'suspended', 'deleted'] as const, default: '' },
  enrolment: { kind: 'choice', options: ['', 'any', 'active', 'completed', 'none'] as const, default: '' },
  learns: { kind: 'choice', options: ['', 'live', 'recorded', 'company', 'needs_coach', 'inactive', 'tokens', 'coaching'] as const, default: '' },
  paid: { kind: 'choice', options: ['', 'card', 'tokens', 'company', 'subscription'] as const, default: '' },
  extra: { kind: 'choice', options: ['', 'coach', 'certificate'] as const, default: '' },
  live_from: { kind: 'text' },
  live_to: { kind: 'text' },
} satisfies Schema

const STATUS_OPTIONS = [{ value: 'active', label: 'Active' }, { value: 'suspended', label: 'Suspended' }, { value: 'deleted', label: 'Deleted' }] as const
const ENROLMENT_OPTIONS = [{ value: 'active', label: 'Learning now' }, { value: 'completed', label: 'Completed a course' }, { value: 'any', label: 'Enrolled in something' }, { value: 'none', label: 'Not enrolled' }] as const
const PAID_OPTIONS = [{ value: 'card', label: 'Card' }, { value: 'tokens', label: 'Tokens' }, { value: 'company', label: 'Company' }, { value: 'subscription', label: 'Unlimited plan' }] as const
const EXTRA_OPTIONS = [{ value: 'coach', label: 'Has a coach' }, { value: 'certificate', label: 'Has a certificate' }] as const
const VIEW_LABEL: Record<string, string> = { live: 'Live', recorded: 'Recorded', company: 'Companies', needs_coach: 'Needs a coach', inactive: 'Inactive 30 days', tokens: 'Unlocked with tokens', coaching: 'Has a coach' }
const labelOf = (opts: readonly { value: string; label: string }[], v: string) => opts.find((o) => o.value === v)?.label ?? v

/** Account, learning, payment and extra filters, grouped as chips. */
function FiltersDialog({ open, onOpenChange, f, setF, onClear }: { open: boolean; onOpenChange: (o: boolean) => void; f: Required<Pick<StudentFilters, 'status' | 'enrolment' | 'paid' | 'extra' | 'live_from' | 'live_to'>>; setF: (p: Partial<StudentFilters>) => void; onClear: () => void }) {
  const badRange = !!(f.live_from && f.live_to && f.live_from > f.live_to)
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Filter students" description="Combine as many as you like. The list updates straight away.">
        <div className="grid gap-5">
          <ChipGroup legend="Account" options={[...STATUS_OPTIONS]} value={f.status} onChange={(v) => setF({ status: v })} />
          <ChipGroup legend="Learning" options={[...ENROLMENT_OPTIONS]} value={f.enrolment} onChange={(v) => setF({ enrolment: v })} />
          <ChipGroup legend="Paid with" options={[...PAID_OPTIONS]} value={f.paid} onChange={(v) => setF({ paid: v })} />
          <ChipGroup legend="Extras" options={[...EXTRA_OPTIONS]} value={f.extra} onChange={(v) => setF({ extra: v })} />
          <fieldset>
            <legend className="mb-1 text-xs font-semibold tracking-wide text-muted uppercase">Live intake dates</legend>
            <p className="mb-2 text-xs text-muted">Students in a live intake that runs at any point between these dates.</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Start date">
                {(p) => <Input {...p} type="date" value={f.live_from} max={f.live_to || undefined} onChange={(e) => setF({ live_from: e.target.value })} />}
              </Field>
              <Field label="End date" error={badRange ? 'The end date must be on or after the start date.' : undefined}>
                {(p) => <Input {...p} type="date" value={f.live_to} min={f.live_from || undefined} onChange={(e) => setF({ live_to: e.target.value })} />}
              </Field>
            </div>
          </fieldset>
          <div className="flex justify-between gap-2 border-t border-border pt-4">
            <Button variant="ghost" onClick={onClear}>Clear filters</Button>
            <Button onClick={() => onOpenChange(false)}>Show students</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}

export function ConsoleStudentsPage() {
  const [userId, setUserId] = useParam('user', { panel: true })
  const [qText, setQText, qUrl] = useUrlSearch('q')
  const q = qUrl.trim()
  const { value: f, set: setF, reset } = useUrlState(STUDENT_FILTERS)
  const status = f.status as StudentFilters['status']
  const enrolment = f.enrolment as StudentFilters['enrolment']
  const setStatus = (v: StudentFilters['status']) => setF({ status: v ?? '' })
  const setEnrolment = (v: StudentFilters['enrolment']) => setF({ enrolment: v ?? '' })
  const learns = f.learns as StudentFilters['learns']
  const paid = f.paid as StudentFilters['paid']
  const extra = f.extra as StudentFilters['extra']
  const liveFrom = f.live_from
  const liveTo = f.live_to
  // a half-typed or back-to-front range is not sent: the panel shows the problem instead
  const rangeOk = !(liveFrom && liveTo && liveFrom > liveTo)
  const filters: StudentFilters = { q, status, enrolment, learns, paid, extra, live_from: rangeOk ? liveFrom : '', live_to: rangeOk ? liveTo : '' }
  const views = useStudentViews(q)
  const [filtersOpen, setFiltersOpen] = useState(false)
  const panelCount = [status, enrolment, paid, extra, liveFrom || liveTo].filter(Boolean).length
  const clearPanel = () => setF({ status: '', enrolment: '', paid: '', extra: '', live_from: '', live_to: '' })
  const active: ActiveFilter[] = [
    status ? { key: 'status', label: labelOf(STATUS_OPTIONS, status), onRemove: () => setStatus('') } : null,
    enrolment ? { key: 'enrolment', label: labelOf(ENROLMENT_OPTIONS, enrolment), onRemove: () => setEnrolment('') } : null,
    paid ? { key: 'paid', label: `Paid with ${labelOf(PAID_OPTIONS, paid).toLowerCase()}`, onRemove: () => setF({ paid: '' }) } : null,
    extra ? { key: 'extra', label: labelOf(EXTRA_OPTIONS, extra), onRemove: () => setF({ extra: '' }) } : null,
    liveFrom || liveTo
      ? { key: 'live-dates', label: `Live intake ${liveFrom ? shortDate(liveFrom) : 'any time'} – ${liveTo ? shortDate(liveTo) : 'any time'}`, onRemove: () => setF({ live_from: '', live_to: '' }) }
      : null,
  ].filter((x): x is ActiveFilter => !!x)
  const v = views.data
  const tabs: QuickView<NonNullable<StudentFilters['learns']>>[] = [
    { key: '', label: 'All', count: v?.all },
    { key: 'live', label: 'Live', count: v?.live, icon: <Radio /> },
    { key: 'recorded', label: 'Recorded', count: v?.recorded, icon: <PlayCircle /> },
    { key: 'company', label: 'Companies', count: v?.company, icon: <Building2 /> },
    { key: 'needs_coach', label: 'Needs a coach', count: v?.needs_coach, icon: <UserRound /> },
    { key: 'inactive', label: 'Inactive 30 days', count: v?.inactive, icon: <Moon /> },
  ]
  // an older link (?learns=tokens / coaching) keeps working and shows as its own tab
  if (learns && !tabs.some((t) => t.key === learns)) tabs.push({ key: learns, label: VIEW_LABEL[learns] ?? learns })
  const list = useStudents(filters)
  const rows = list.data?.pages.flatMap((p) => p.items) ?? []
  const [pending, setPending] = useState<Pending>(null)
  const [adding, setAdding] = useState(false)
  const [exporting, setExporting] = useState(false)
  const filtered = !!(q || status || enrolment || learns || paid || extra || liveFrom || liveTo)

  async function exportCsv() {
    setExporting(true)
    try {
      const all = await fetchStudentsExport(filters)
      saveCsv(
        'students.csv',
        ['Name', 'Email', 'Status', 'Enrolments', 'Average progress %', 'Joined', 'Last signed in', 'Also an instructor', 'LinkedIn'],
        all.map((r) => [r.name, r.email, personStatus(r.status), r.enrolments, r.avg_progress, r.joined.slice(0, 10), r.last_login?.slice(0, 10) ?? '', r.is_instructor ? 'Yes' : 'No', r.linkedin_url ?? '']),
      )
    } catch (e) {
      toast.error((e as Error).message)
    } finally {
      setExporting(false)
    }
  }

  return (
    <>
      <PageHeader title="Student management" description="Manage student accounts, see enrolments and progress, and control account status." />
      <div className="grid gap-6">
        <Kpis />
        <Card>
          <Toolbar>
            <SearchBox value={qText} onChange={setQText} label="Search students" placeholder="Search students by name or email" className="sm:max-w-xs" />
            <Button variant="secondary" onClick={() => setFiltersOpen(true)} aria-haspopup="dialog">
              <SlidersHorizontal /> Filters
              {panelCount ? <span className="rounded-full bg-primary px-1.5 text-xs text-primary-fg tabular">{panelCount}</span> : null}
            </Button>
            <div className="flex flex-wrap gap-2 sm:ml-auto">
              <Button onClick={() => setAdding(true)}><UserPlus /> Add student</Button>
              <Button variant="secondary" loading={exporting} loadingText="Exporting…" onClick={() => void exportCsv()}>{exporting ? null : <Download />} Export</Button>
            </div>
          </Toolbar>
          <div className="grid grid-cols-1 gap-3 border-b border-border px-4 pb-3">
            <QuickViews label="Quick views" views={tabs} value={learns ?? ''} onChange={(k) => setF({ learns: k })} />
            <ActiveFilters filters={active} onClear={clearPanel} />
          </div>
          <FiltersDialog open={filtersOpen} onOpenChange={setFiltersOpen} f={{ status: status ?? '', enrolment: enrolment ?? '', paid: paid ?? '', extra: extra ?? '', live_from: liveFrom, live_to: liveTo }} setF={setF} onClear={clearPanel} />
          {list.error ? (
            <ErrorState message={(list.error as Error).message} onRetry={() => void list.refetch()} />
          ) : list.isLoading ? (
            <div className="grid gap-3 p-4">
              {Array.from({ length: 6 }, (_, i) => (
                <Skeleton key={i} className="h-12" />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <EmptyState
              icon={filtered ? <Search /> : <Users />}
              title={filtered ? 'Nobody matches' : 'No students yet'}
              body={filtered ? 'Try another name or clear the filters.' : 'People who sign up appear here.'}
              action={
                filtered ? (
                  <Button variant="secondary" onClick={reset}>
                    Clear filters
                  </Button>
                ) : <Button onClick={() => setAdding(true)}><UserPlus /> Add student</Button>
              }
            />
          ) : (
            <div className="animate-reveal">
              <ul className="stagger grid gap-3 p-3 md:hidden">
                {rows.map((r) => (
                  <li key={r.id}>
                    <button type="button" onClick={() => setUserId(r.id)} className="w-full rounded-lg border border-border bg-surface p-3.5 text-left shadow-sm transition-colors hover:border-border-strong">
                      <div className="flex items-start justify-between gap-3">
                        <PersonCell name={r.name} email={r.email} />
                        <StatusPill status={r.status} label={personStatus(r.status)} />
                      </div>
                      <div className="mt-3 flex items-center justify-between gap-3 text-xs text-muted">
                        <span>
                          {r.enrolments} enrolments · joined {day(r.joined)}
                        </span>
                        <ProgressCell value={r.avg_progress} />
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
              <div className="hidden md:block">
                <Table>
                  <thead>
                    <tr>
                      <Th>Student</Th>
                      <Th className="text-right">Enrolments</Th>
                      <Th>Progress (avg)</Th>
                      <Th className="hidden lg:table-cell">Joined on</Th>
                      <Th>Status</Th>
                      <Th className="text-right">
                        <span className="sr-only">Actions</span>
                      </Th>
                    </tr>
                  </thead>
                  <tbody className="stagger">
                    {rows.map((r) => (
                      <Tr key={r.id} className="cursor-pointer" onClick={() => setUserId(r.id)}>
                        <Td>
                          <button type="button" className="text-left" onClick={(e) => (e.stopPropagation(), setUserId(r.id))}>
                            <PersonCell name={r.name} email={r.email} />
                          </button>
                        </Td>
                        <Td className="text-right tabular">{r.enrolments}</Td>
                        <Td>
                          <ProgressCell value={r.avg_progress} />
                        </Td>
                        <Td className="hidden text-muted lg:table-cell">
                          <span className="inline-flex items-center gap-1.5">
                            <CalendarDays className="size-3.5" aria-hidden />
                            {day(r.joined)}
                          </span>
                        </Td>
                        <Td>
                          <StatusPill status={r.status} label={personStatus(r.status)} />
                        </Td>
                        <Td className="text-right">
                          <RowMenu r={r} onAction={setPending} />
                        </Td>
                      </Tr>
                    ))}
                  </tbody>
                </Table>
              </div>
              <LoadMore shown={rows.length} noun={rows.length === 1 ? 'student' : 'students'} hasMore={!!list.hasNextPage} loading={list.isFetchingNextPage} onMore={() => void list.fetchNextPage()} />
            </div>
          )}
        </Card>
      </div>
      <DetailSheet open={!!userId} onOpenChange={(o) => !o && setUserId('')} title="Student details">
        {userId ? <StudentPanel id={userId} onAction={setPending} /> : null}
      </DetailSheet>
      <AccountDialogs pending={pending} onClose={() => setPending(null)} />
      <AddStudentDialog open={adding} onOpenChange={setAdding} />
    </>
  )
}
