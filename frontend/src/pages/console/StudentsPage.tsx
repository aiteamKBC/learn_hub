import { Activity, Award, BookOpen, BookPlus, CalendarDays, Download, MoreHorizontal, Pause, Pencil, Play, Search, Trash2, UserPlus, Users } from 'lucide-react'
import { useState } from 'react'
import { toast } from '@/lib/toast'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { Menu, MenuContent, MenuItem, MenuTrigger } from '@/components/ui/menu'
import { EmptyState, ErrorState, PageHeader, StatCard } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { day, SearchBox, Toolbar } from '@/features/console/money-ui'
import {
  fetchStudentsExport,
  type StudentDetail,
  type StudentFilters,
  type StudentRow,
  saveCsv,
  useCreateStudent,
  useDeleteAccount,
  useEditAccount,
  useReactivateAccount,
  useStudent,
  useStudentKpis,
  useStudents,
  useSuspendAccount,
} from '@/features/console/people'
import { PersonCell, ProgressCell, personStatus } from '@/features/console/people-ui'
import { ConfirmDialog, DetailSheet, InfoRow, KpiCard, LoadMore, StatusPill, useParam } from '@/features/console/ui'
import { useDebounced } from '@/features/org/ui'
import { Link } from '@/lib/router'
import { CreateEnrolment, EnrolmentEditor } from './EnrolmentsPage'
import { useEnrolmentDetail } from '@/features/console/enrolments'
import { StudentOrders, StudentSubscription, StudentWallet, StudentCertificates } from '@/features/console/student-details'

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
        body="Account access is blocked until reactivation, including existing sessions. Their learning history, purchases, certificates and company memberships stay. Independent access rights and billing are unchanged; access clocks continue running. A notification is sent."
        confirmLabel="Suspend account"
        reason="required"
        loading={suspend.isPending}
        onConfirm={(reason) => suspend.mutate({ id: pending!.id, reason }, { onSuccess: () => (toast.success('Account suspended'), onClose()), onError: fail })}
      />
      <ConfirmDialog
        open={pending?.kind === 'reactivate'}
        onOpenChange={(o) => !o && onClose()}
        title={`Reactivate ${pending?.name || 'this account'}?`}
        body="Sign-in is enabled again, subject to email verification. This does not renew expired access, restore revoked enrolments, change company membership or restart subscriptions."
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
            <strong className="text-danger">This can't be undone.</strong> Their name and email are removed for good and they can never sign in again. Learning, purchase and compliance records stay as anonymous history; issued certificates keep the printed name. Company membership records and independent access records remain. This does not cancel subscriptions or issue refunds; review billing separately first.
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
      <DialogContent title="Edit account" description="A changed email must be verified by its owner before sign-in.">
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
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
            <Button type="submit" loading={edit.isPending}>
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
  const [setup, setSetup] = useState<'invitation' | 'temporary_password'>('invitation')
  const [form, setForm] = useState({ full_name: '', email: '', temporary_password: '' })
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((current) => ({ ...current, [key]: e.target.value }))
  const close = () => {
    onOpenChange(false)
    setForm({ full_name: '', email: '', temporary_password: '' })
  }
  return (
    <Dialog open={open} onOpenChange={(next) => (next ? onOpenChange(true) : close())}>
      <DialogContent title="Add student" description="Send a secure password setup link, or provide a temporary password through a secure channel. Email ownership must still be verified.">
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            create.mutate(
              { full_name: form.full_name.trim(), email: form.email.trim(), setup, temporary_password: setup === 'temporary_password' ? form.temporary_password : '' },
              { onSuccess: () => (toast.success('Student added'), close()), onError: (error) => toast.error((error as Error).message) },
            )
          }}
        >
          <Field label="Full name">{(p) => <Input {...p} value={form.full_name} onChange={set('full_name')} required maxLength={200} autoComplete="off" />}</Field>
          <Field label="Email">{(p) => <Input {...p} type="email" value={form.email} onChange={set('email')} required maxLength={320} autoComplete="off" />}</Field>
          <Field label="Account setup">{(p) => <NativeSelect {...p} value={setup} onChange={(e) => setSetup(e.target.value as typeof setup)}><option value="invitation">Email secure setup link</option><option value="temporary_password">Temporary password</option></NativeSelect>}</Field>
          {setup === 'temporary_password' && <Field label="Temporary password" hint="Use a unique strong password. Share securely and ask the learner to change it. Email verification is still required.">
            {(p) => <Input {...p} type="password" value={form.temporary_password} onChange={set('temporary_password')} required minLength={8} maxLength={128} autoComplete="new-password" />}
          </Field>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={close}>Cancel</Button>
            <Button type="submit" loading={create.isPending}><UserPlus /> Add student</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

type StudentEnrolment = StudentDetail['enrolment_list'][number]

function EnrolmentDialog({ enrolment, open, onOpenChange }: { enrolment: StudentEnrolment | null; open: boolean; onOpenChange: (open: boolean) => void }) {
  const query = useEnrolmentDetail(open ? enrolment?.id ?? '' : '')
  return <Dialog open={open} onOpenChange={onOpenChange}><DialogContent title="Manage course access">{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.data ? <EnrolmentEditor key={query.data.id} item={query.data} onClose={() => onOpenChange(false)} /> : <Skeleton className="h-40" />}</DialogContent></Dialog>
}

function Kpis({ filters }: { filters: StudentFilters }) {
  const q = useStudentKpis(filters)
  const d = q.data
  if (q.error) return <ErrorState message={(q.error as Error).message} onRetry={() => void q.refetch()} />
  return (
    <section aria-label="Student figures" className={d ? 'stagger grid grid-cols-2 gap-4 xl:grid-cols-4' : 'grid grid-cols-2 gap-4 xl:grid-cols-4'}>
      {!d ? (
        Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-[118px]" />)
      ) : (
        <>
          <StatCard label="Total students" value={d.total} icon={<Users />} hint="learners matching the filters" />
          <StatCard label="Active students" value={d.active} icon={<BookOpen />} tone="success" hint="account enabled; verification may apply" />
          <StatCard label="Suspended" value={d.suspended} icon={<Pause />} tone="danger" hint="can't sign in" />
          <KpiCard label="New (last 30 days)" kpi={d.new_30d} icon={<UserPlus />} tone="info" />
        </>
      )}
    </section>
  )
}

// ---------------------------------------------------------------- detail panel
function StudentPanel({ id, onAction }: { id: string; onAction: (p: Pending) => void }) {
  const q = useStudent(id)
  const s = q.data
  const [granting, setGranting] = useState(false)
  const [enrolmentDialog, setEnrolmentDialog] = useState<{ open: boolean; item: StudentEnrolment | null }>({ open: false, item: null })
  if (q.error) return <ErrorState message={(q.error as Error).message} onRetry={() => void q.refetch()} />
  if (!s) return <Skeleton className="h-72" />
  const p = { id: s.id, name: s.name, email: s.email }
  return (
    <div className="animate-reveal grid gap-5">
      <div className="flex items-center gap-3">
        <PersonCell name={s.name} email={s.email} />
        <span className="ml-auto">
          <StatusPill status={s.status} label={personStatus(s.status)} />
        </span>
      </div>
      <Tabs defaultValue="overview">
        <TabsList aria-label="Student details">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="enrolments">Courses</TabsTrigger>
          <TabsTrigger value="orders">Orders</TabsTrigger>
          <TabsTrigger value="subscription">Subscription</TabsTrigger>
          <TabsTrigger value="wallet">Token Wallet</TabsTrigger>
          <TabsTrigger value="certificates">Certificates</TabsTrigger>
          <TabsTrigger value="activity">Activity</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <InfoRow label="Joined on">{day(s.joined)}</InfoRow>
          <InfoRow label="Last signed in">{s.last_login ? day(s.last_login) : 'Never'}</InfoRow>
          <InfoRow label="Total enrolments">{s.enrolments}</InfoRow>
          <InfoRow label="Completed">{s.completed}</InfoRow>
          <InfoRow label="Average progress">{s.avg_progress}%</InfoRow>
          <InfoRow label="Certificates earned">{s.certificates}</InfoRow>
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
            onAdd={() => setGranting(true)}
            onEdit={(item) => setEnrolmentDialog({ open: true, item })}
          />
        </TabsContent>
        <TabsContent value="orders"><StudentOrders id={id} /></TabsContent>
        <TabsContent value="subscription"><StudentSubscription id={id} /></TabsContent>
        <TabsContent value="wallet"><StudentWallet id={id} /></TabsContent>
        <TabsContent value="certificates"><StudentCertificates id={id} /></TabsContent>
        <TabsContent value="activity">
          <p className="mb-3 text-sm text-muted">Latest 30 recorded learning, order and sign-in events.</p>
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
      <CreateEnrolment student={{ id: s.id, label: s.name, detail: s.email }} open={granting} onOpenChange={setGranting} />
      <EnrolmentDialog enrolment={enrolmentDialog.item} open={enrolmentDialog.open} onOpenChange={(open) => setEnrolmentDialog((current) => ({ ...current, open }))} />

    </div>
  )
}

function EnrolmentList({ s, onAdd, onEdit }: { s: StudentDetail; onAdd: () => void; onEdit: (item: StudentEnrolment) => void }) {
  if (s.enrolment_list.length === 0) return <EmptyState icon={<BookOpen />} title="No enrolments yet" className="py-6" action={<Button size="sm" disabled={s.status !== 'active'} onClick={onAdd}><BookPlus /> Add course</Button>} />
  return (
    <div className="grid gap-3">
      <p className="text-xs text-muted">Latest {s.enrolment_list.length} course records (up to 200). Progress is recorded by learning activity.</p>
      <div className="flex justify-end"><Button size="sm" disabled={s.status !== 'active'} onClick={onAdd}><BookPlus /> Add course</Button></div>
      <ul className="stagger grid gap-2">
        {s.enrolment_list.map((e) => (
          <li key={e.id} className="rounded-lg border border-border p-3 text-sm">
          <div className="flex items-start justify-between gap-3">
            <Link to={`/console/courses?course=${e.course_id}`} className="min-w-0 truncate font-medium hover:text-primary">
              {e.course}
            </Link>
            <StatusPill status={e.status} />
          </div>
          <p className="mt-1 text-xs text-muted">
            Progress: {Math.round(e.progress_pct)}% / {e.source}
            {e.company ? ` · ${e.company}` : ''} · enrolled {day(e.enrolled_at)}
            {e.certificate_code ? (
              <>
                {' · '}
                <Award className="inline size-3.5" aria-hidden /> certificate
              </>
            ) : null}
          </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => onEdit(e)}><Pencil /> Manage access</Button>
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
  if (r.status === 'deleted' || r.is_staff) return null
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

export function ConsoleStudentsPage() {
  const [userId, setUserId] = useParam('user')
  const [qText, setQText] = useState('')
  const q = useDebounced(qText.trim())
  const [status, setStatus] = useState<StudentFilters['status']>('')
  const [enrolment, setEnrolment] = useState<StudentFilters['enrolment']>('')
  const [scope, setScope] = useState<StudentFilters['scope']>('')
  const filters: StudentFilters = { q, status, enrolment, scope }
  const list = useStudents(filters)
  const rows = list.data?.pages.flatMap((p) => p.items) ?? []
  const [pending, setPending] = useState<Pending>(null)
  const [adding, setAdding] = useState(false)
  const [exporting, setExporting] = useState(false)
  const filtered = !!(q || status || enrolment || scope)

  async function exportCsv() {
    setExporting(true)
    try {
      const all = await fetchStudentsExport(filters)
      if (all.length === 5000) toast.info('Export limited to 5,000 learners. Narrow the filters for a complete export.')
      saveCsv(
        'students.csv',
        ['Name', 'Email', 'Learner scopes', 'Status', 'Enrolments', 'Average progress %', 'Joined', 'Last signed in', 'Also an instructor'],
        all.map((r) => [r.name, r.email, r.scopes.join(' + '), personStatus(r.status), r.enrolments, r.avg_progress, r.joined.slice(0, 10), r.last_login?.slice(0, 10) ?? '', r.is_instructor ? 'Yes' : 'No']),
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
        <Kpis filters={filters} />
        <Card>
          <Toolbar>
            <SearchBox value={qText} onChange={setQText} label="Search students" placeholder="Search students by name or email" className="sm:max-w-xs" />
            <NativeSelect aria-label="Learner scope" value={scope} onChange={(e) => setScope(e.target.value as StudentFilters['scope'])} className="w-auto"><option value="">Personal + Company</option><option value="personal">Personal</option><option value="company">Company</option></NativeSelect>
            <NativeSelect aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value as StudentFilters['status'])} className="w-auto">
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
              <option value="deleted">Deleted</option>
            </NativeSelect>
            <NativeSelect aria-label="Filter by enrolments" value={enrolment} onChange={(e) => setEnrolment(e.target.value as StudentFilters['enrolment'])} className="w-auto">
              <option value="">All enrolments</option>
              <option value="any">Enrolled in something</option>
              <option value="active">Learning now</option>
              <option value="completed">Completed a course</option>
              <option value="none">Not enrolled</option>
            </NativeSelect>
            <div className="flex flex-wrap gap-2 sm:ml-auto">
              <Button onClick={() => setAdding(true)}><UserPlus /> Add student</Button>
              <Button variant="secondary" loading={exporting} onClick={() => void exportCsv()}>{exporting ? null : <Download />} Export</Button>
            </div>
          </Toolbar>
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
              body={filtered ? 'Try another name or clear the filters.' : 'Eligible personal and company learners appear here.'}
              action={
                filtered ? (
                  <Button variant="secondary" onClick={() => (setQText(''), setStatus(''), setEnrolment(''), setScope(''))}>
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
                        <PersonCell name={r.name} email={r.email} /><span className="block text-xs text-muted">{r.scopes.join(" + ")}{r.is_instructor ? " / Instructor" : ""}{r.is_staff ? " / Staff" : ""}</span>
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
                            <PersonCell name={r.name} email={r.email} /><span className="block text-xs text-muted">{r.scopes.join(" + ")}{r.is_instructor ? " / Instructor" : ""}{r.is_staff ? " / Staff" : ""}</span>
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
        {userId ? <StudentPanel key={userId} id={userId} onAction={setPending} /> : null}
      </DetailSheet>
      <AccountDialogs pending={pending} onClose={() => setPending(null)} />
      <AddStudentDialog open={adding} onOpenChange={setAdding} />
    </>
  )
}
