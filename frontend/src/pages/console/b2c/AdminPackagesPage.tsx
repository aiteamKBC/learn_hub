import { Package, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useDeferredValue, useEffect, useMemo, useState } from 'react'
import { toast } from '@/lib/toast'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox } from '@/components/ui/switch'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import {
  type PackageBody,
  useAdminPackages,
  useCreatePackage,
  useDeletePackage,
  usePriceTiers,
  useEligiblePackageCourses,
  useUpdatePackage,
} from '@/features/b2c/console'
import { Link } from '@/lib/router'

type Pkg = NonNullable<ReturnType<typeof useAdminPackages>['data']>[number]

/** Console > Packages. One set of courses for everyone, with two optional prices:
 * learners buy every course for themselves at the personal price (on /packages), and
 * companies buy seats at the seat price, choosing a course for each employee.
 * Deactivating keeps buyers' access. */
export function AdminPackagesPage() {
  const list = useAdminPackages()
  const del = useDeletePackage()
  const reactivate = useUpdatePackage()
  const [edit, setEdit] = useState<Pkg | null>(null)
  const [open, setOpen] = useState(false)

  const start = (p: Pkg | null) => { setEdit(p); setOpen(true) }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Course packages"
        description="Group courses into one offer. Learners pay the personal price for all of them. Companies pay the seat price for each employee and pick a course for each."
      />
      <Card>
        <CardHeader
          title="Packages"
          action={<Button size="sm" onClick={() => start(null)}><Plus /> New package</Button>}
        />
        {list.isLoading ? (
          <Skeleton className="m-4 h-48 rounded-lg" />
        ) : list.error ? (
          <ErrorState message="We couldn't load packages." onRetry={() => void list.refetch()} />
        ) : !list.data?.length ? (
          <EmptyState className="m-4" icon={<Package />} title="No packages yet" body="Create a bundle of courses to sell for one price." />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <thead>
                <Tr>
                  <Th>Name</Th>
                  <Th>Original total</Th>
                  <Th>Personal price</Th>
                  <Th>Saving</Th>
                  <Th>Seat price</Th>
                  <Th>Courses</Th>
                  <Th>Status</Th>
                  <Th />
                </Tr>
              </thead>
              <tbody>
                {list.data.map((p) => {
                  const save = p.price_gbp_minor == null ? 0 : p.courses_cash_total_minor - p.price_gbp_minor
                  const savePct = p.courses_cash_total_minor > 0 ? Math.round((save / p.courses_cash_total_minor) * 100) : 0
                  return (
                    <Tr key={p.id}>
                      <Td className="font-medium">{p.name}</Td>
                      <Td className="tabular-nums">£{(p.courses_cash_total_minor / 100).toFixed(2)}</Td>
                      <Td className="tabular-nums">{p.price_gbp_minor == null ? <span className="text-muted">Companies only</span> : `£${(p.price_gbp_minor / 100).toFixed(2)}`}</Td>
                      <Td className="tabular-nums">
                        {save > 0 ? <Badge tone="success">£{(save / 100).toFixed(2)} · {savePct}%</Badge> : <span className="text-muted">—</span>}
                      </Td>
                      <Td className="tabular-nums">{p.seat_price_minor == null ? <span className="text-muted">Learners only</span> : `£${(p.seat_price_minor / 100).toFixed(2)}`}</Td>
                      <Td className="tabular-nums">{p.course_count}</Td>
                      <Td><Badge tone={p.is_active ? 'success' : 'neutral'}>{p.is_active ? 'Active' : 'Inactive'}</Badge></Td>
                      <Td className="text-right">
                        <div className="flex justify-end gap-2">
                          <Button size="sm" variant="secondary" onClick={() => start(p)}><Pencil /> Edit</Button>
                          {p.is_active ? (
                            <Button size="sm" variant="ghost" loading={del.isPending} loadingText="Deactivating…" onClick={() => del.mutate(p.id, { onSuccess: () => toast.success('Package deactivated.'), onError: (e) => toast.error((e as Error).message) })}>
                              <Trash2 /> Deactivate
                            </Button>
                          ) : (
                            <Button size="sm" variant="ghost" loading={reactivate.isPending} loadingText="Reactivating…" onClick={() => reactivate.mutate({ packageId: p.id, body: { is_active: true } }, { onSuccess: () => toast.success('Package reactivated.'), onError: (e) => toast.error((e as Error).message) })}>
                              Reactivate
                            </Button>
                          )}
                        </div>
                      </Td>
                    </Tr>
                  )
                })}
              </tbody>
            </Table>
          </div>
        )}
      </Card>
      <PackageDialog open={open} onOpenChange={setOpen} pkg={edit} />
    </div>
  )
}

function PackageDialog({ open, onOpenChange, pkg }: { open: boolean; onOpenChange: (v: boolean) => void; pkg: Pkg | null }) {
  // Remount on target change so the form resets to the package being edited.
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl" title={pkg ? 'Edit package' : 'New package'}>
        {open ? <PackageForm key={pkg?.id ?? 'new'} pkg={pkg} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  )
}

function PackageForm({ pkg, onDone }: { pkg: Pkg | null; onDone: () => void }) {
  const tiers = usePriceTiers('GBP')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const deferredSearch = useDeferredValue(search)
  const courses = useEligiblePackageCourses(deferredSearch, page)
  const create = useCreatePackage()
  const update = useUpdatePackage()

  const [name, setName] = useState(pkg?.name ?? '')
  const [description, setDescription] = useState(pkg?.description ?? '')
  const [tierId, setTierId] = useState(pkg?.price_tier_id ?? '')
  const [seat, setSeat] = useState(pkg?.seat_price_minor != null ? String(pkg.seat_price_minor / 100) : '')
  const seatMinor = seat.trim() ? Math.round(Number(seat) * 100) : null
  const seatOk = seatMinor === null || (Number.isFinite(seatMinor) && seatMinor >= 1)
  const [picked, setPicked] = useState<Set<string>>(new Set(pkg?.courses.map((c) => c.id) ?? []))
  type Course = Pkg['courses'][number]
  const [selected, setSelected] = useState<Map<string, Course>>(new Map(pkg?.courses.map((course) => [course.id, course]) ?? []))
  useEffect(() => { setPage(1) }, [deferredSearch])

  // Keep already-picked courses visible even when they are not in the current search page.
  const toggle = (course: Course) => {
    setPicked((previous) => { const next = new Set(previous); if (next.has(course.id)) next.delete(course.id); else next.add(course.id); return next })
    setSelected((previous) => { const next = new Map(previous); if (next.has(course.id)) next.delete(course.id); else next.set(course.id, course); return next })
  }
  const total = useMemo(() => [...selected.values()].reduce((sum, course) => sum + course.price_gbp_minor, 0), [selected])
  const tier = tiers.data?.find((item) => item.id === tierId)
  const price = tier?.gbp_minor ?? 0
  const savings = total - price
  const percent = total > 0 ? Math.round((savings / total) * 100) : 0

  const valid = name.trim().length >= 2 && (!!tier || !!seatMinor) && seatOk && picked.size >= 2 && [...selected.values()].every((course) => course.price_gbp_minor > 0) && (!tier || price <= total)
  const saving = create.isPending || update.isPending

  const submit = () => {
    if (saving) return
    if (!valid) return toast.error('Give it a name, at least one price and at least two courses.')
    const course_ids = [...picked]
    const prices = {
      price_tier_id: tierId || null,
      seat_price_minor: seatMinor,
    }
    const done = { onSuccess: () => { toast.success(pkg ? 'Package updated.' : 'Package created.'); onDone() }, onError: (e: unknown) => toast.error((e as Error).message) }
    if (pkg) {
      const body = {
        name: name.trim(),
        description: description.trim(),
        ...prices,
        clear_personal_price: !tierId,
        clear_seat_price: seatMinor === null,
        course_ids,
      }
      update.mutate({ packageId: pkg.id, body }, done)
    } else {
      create.mutate({ name: name.trim(), description: description.trim(), ...prices, course_ids } as PackageBody, done)
    }
  }

  return (
    <div className="space-y-4">
      <Field label="Name">
        {(p) => <Input {...p} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Care Essentials bundle" />}
      </Field>
      <Field label="Description" hint="Shown on the package card.">
        {(p) => <Textarea {...p} value={description} onChange={(e) => setDescription(e.target.value)} rows={2} placeholder="What's in it and who it's for." />}
      </Field>
      <Field label="Personal price" hint="What a learner pays for every course in it. Leave empty to sell to companies only.">
        {(p) => (
          <NativeSelect {...p} value={tierId} onChange={(e) => setTierId(e.target.value)}>
            <option value="">Not sold to learners</option>
            {tiers.data?.map((t) => <option key={t.id} value={t.id}>£{(t.gbp_minor / 100).toFixed(2)} — {t.name}</option>)}
          </NativeSelect>
        )}
      </Field>
      <Field
        label="Company seat price (£)"
        hint="What a company pays per employee; it picks one course from the package for each seat. Leave empty to sell to learners only."
        error={seatOk ? undefined : 'Enter a price above zero.'}
      >
        {(p) => (
          <Input {...p} inputMode="decimal" className="max-w-44" value={seat} onChange={(e) => setSeat(e.target.value)} placeholder="Not sold to companies" />
        )}
      </Field>
      <p className="text-xs text-muted">Need another selling price? Add a Price Tier in <Link to="/console/pricing" className="text-primary underline">Pricing</Link>.</p>

      <div>
        <p className="mb-2 text-sm font-medium">Courses in this package <span className="text-muted">({picked.size} selected, at least 2)</span></p>
        <div className="relative mb-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search courses to add…" className="pl-9" aria-label="Search courses" />
        </div>
        <div className="max-h-56 overflow-y-auto rounded-lg border border-border">
          {courses.isLoading ? (
            <Skeleton className="m-3 h-32 rounded-md" />
          ) : (
            <ul className="divide-y divide-border">
              {courses.data?.items.map((c) => (
                <li key={c.id}>
                  <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-surface-2">
                    <Checkbox checked={picked.has(c.id)} onCheckedChange={() => toggle(c)} />
                    <span className="min-w-0 flex-1"><span className="block truncate font-medium">{c.title}</span><span className="text-xs text-muted">{c.category || 'Uncategorised'} · {c.lecture_count} lessons · {Math.round(c.duration_sec / 60)} min</span></span>
                    <span className="tabular-nums">£{(c.price_gbp_minor / 100).toFixed(2)}</span>
                  </label>
                </li>
              ))}
              {/* already-picked courses not in the current search results */}
              {[...selected.values()].filter((course) => !courses.data?.items.some((c) => c.id === course.id)).map((course) => (
                <li key={course.id}>
                  <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-surface-2">
                    <Checkbox checked onCheckedChange={() => toggle(course)} />
                    <span className="flex-1">{course.title}</span><span>£{(course.price_gbp_minor / 100).toFixed(2)}</span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-muted"><span>{courses.data?.total ?? 0} eligible courses · page {courses.data?.page ?? page} of {courses.data?.pages ?? 1}</span><div className="flex gap-2"><Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button><Button size="sm" variant="ghost" disabled={page >= (courses.data?.pages ?? 1)} onClick={() => setPage(page + 1)}>Next</Button></div></div>
      </div>

      <div className="rounded-lg border border-border bg-surface-2 p-4 text-sm">
        <p className="font-semibold">Price summary</p>
        {[...selected.values()].map((course) => <div key={course.id} className="mt-2 flex justify-between gap-3"><span className="truncate">{course.title}</span><span>£{(course.price_gbp_minor / 100).toFixed(2)}</span></div>)}
        <div className="mt-3 flex justify-between border-t border-border pt-2"><span>Individual total</span><strong>£{(total / 100).toFixed(2)}</strong></div>
        <div className="flex justify-between"><span>Personal price</span><strong>{tier ? `£${(price / 100).toFixed(2)}` : "Not sold to learners"}</strong></div>
        {tier ? <div className="flex justify-between text-success"><span>Savings</span><strong>£{(Math.max(0, savings) / 100).toFixed(2)} · {Math.max(0, percent)}%</strong></div> : null}
        {tier && price > total ? <p className="mt-2 text-danger">Package price exceeds the individual total.</p> : null}
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <DialogClose asChild><Button variant="secondary">Cancel</Button></DialogClose>
        <Button disabled={!valid} loading={saving} loadingText={pkg ? 'Saving…' : 'Creating…'} onClick={submit}>{pkg ? 'Save changes' : 'Create package'}</Button>
      </div>
    </div>
  )
}
