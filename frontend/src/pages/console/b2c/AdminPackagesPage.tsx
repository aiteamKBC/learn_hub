import { Package, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useDeferredValue, useMemo, useState } from 'react'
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
  usePackagePreview,
  type PackagePreviewBody,
  useEligiblePackageCourses,
  useUpdatePackage,
} from '@/features/b2c/console'
import { useCurrencies } from '@/features/console/pricing'
import { toMajor, toMinor } from '@/features/console/money-ui'
import { useDebounced } from '@/features/org/ui'
import { money } from '@/lib/format'

type Pkg = NonNullable<ReturnType<typeof useAdminPackages>['data']>[number]

/** Console > Packages. Staff create and manage the B2C course bundles sold on /packages:
 * a set of courses for one direct cash price. Deactivating keeps buyers' access. */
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
        description="Set a fixed price or percentage discount. Totals below compare current GBP prices without regional overrides."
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
                  <Th>Package price</Th>
                  <Th>Savings</Th>
                  <Th>Courses</Th>
                  <Th>Status</Th>
                  <Th />
                </Tr>
              </thead>
              <tbody>
                {list.data.map((p) => {
                  const save = p.pricing?.savings_minor ?? 0
                  const savePct = (p.pricing?.savings_bps ?? 0) / 100
                  return (
                    <Tr key={p.id}>
                      <Td className="font-medium">{p.name}{p.pricing_warning || p.pricing?.warning ? <p className="mt-1 text-xs text-warning">{p.pricing_warning ?? p.pricing?.warning}</p> : null}</Td>
                      <Td className="tabular-nums">{p.pricing ? money(p.courses_cash_total_minor, 'GBP', 2) : 'Unavailable'}</Td>
                      <Td className="tabular-nums">{p.price_gbp_minor != null ? money(p.price_gbp_minor, 'GBP', 2) : 'Unavailable'}<p className="text-xs text-muted">{p.pricing_mode === 'percentage' ? `${(p.discount_bps ?? 0) / 100}% discount / dynamic price` : 'Fixed price'}</p></Td>
                      <Td className="tabular-nums">
                        {save > 0 ? <Badge tone="success">£{(save / 100).toFixed(2)} · {savePct}%</Badge> : <span className="text-muted">—</span>}
                      </Td>
                      <Td className="tabular-nums">{p.course_count}</Td>
                      <Td><Badge tone={p.is_active ? 'success' : 'neutral'}>{p.is_active ? 'Active' : 'Inactive'}</Badge></Td>
                      <Td className="text-right">
                        <div className="flex justify-end gap-2">
                          <Button size="sm" variant="secondary" onClick={() => start(p)}><Pencil /> Edit</Button>
                          {p.is_active ? (
                            <Button size="sm" variant="ghost" loading={del.isPending} onClick={() => del.mutate(p.id, { onSuccess: () => toast.success('Package deactivated.'), onError: (e) => toast.error((e as Error).message) })}>
                              <Trash2 /> Deactivate
                            </Button>
                          ) : (
                            <Button size="sm" variant="ghost" loading={reactivate.isPending} onClick={() => reactivate.mutate({ packageId: p.id, body: { is_active: true } }, { onSuccess: () => toast.success('Package reactivated.'), onError: (e) => toast.error((e as Error).message) })}>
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
  const currencies = useCurrencies()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const deferredSearch = useDeferredValue(search)
  const courses = useEligiblePackageCourses(deferredSearch, page)
  const create = useCreatePackage()
  const update = useUpdatePackage()

  const [name, setName] = useState(pkg?.name ?? '')
  const [description, setDescription] = useState(pkg?.description ?? '')
  const [base, setBase] = useState(pkg?.price_gbp_minor != null ? toMajor(pkg.price_gbp_minor) : '')
  const [mode, setMode] = useState<'fixed' | 'percentage'>(pkg?.pricing_mode ?? 'fixed')
  const [discount, setDiscount] = useState(pkg?.discount_bps != null ? toMajor(pkg.discount_bps) : '')
  const [code, setCode] = useState('GBP')
  const [country, setCountry] = useState('')
  const [custom, setCustom] = useState<Record<string, string>>({})
  const [reset, setReset] = useState<string[]>([])
  const [picked, setPicked] = useState<Set<string>>(new Set(pkg?.courses.map((c) => c.id) ?? []))
  type Course = Pkg['courses'][number]
  const [selected, setSelected] = useState<Map<string, Course>>(new Map(pkg?.courses.map((course) => [course.id, course]) ?? []))

  // Keep already-picked courses visible even when they are not in the current search page.
  const toggle = (course: Course) => {
    setPicked((previous) => { const next = new Set(previous); if (next.has(course.id)) next.delete(course.id); else next.add(course.id); return next })
    setSelected((previous) => { const next = new Map(previous); if (next.has(course.id)) next.delete(course.id); else next.set(course.id, course); return next })
  }
  const active = (currencies.data ?? []).filter((c) => c.is_active)
  const baseMinor = toMinor(base)
  const changes: Record<string, number | null> = Object.fromEntries(reset.map((c) => [c, null]))
  let customValid = true
  for (const [currency, value] of Object.entries(custom)) {
    const amount = toMinor(value, active.find((c) => c.code === currency)?.exponent ?? 2)
    if (amount === null || amount <= 0 || amount > 10**9) customValid = false
    changes[currency] = amount
  }
  const discountBps = toMinor(discount)
  const fixedValid = baseMinor !== null && baseMinor > 0 && baseMinor <= 10**7 && customValid
  const percentageValid = discountBps !== null && discountBps >= 1 && discountBps <= 9999
  const priceInput = mode === 'fixed'
    ? { pricing_mode: mode, gbp_minor: baseMinor, currency_prices: changes }
    : { pricing_mode: mode, discount_bps: discountBps }
  const body: PackagePreviewBody = { package_id: pkg?.id, course_ids: [...picked], ...priceInput, currency: code, country }
  const deferredJson = useDebounced(JSON.stringify(body), 300)
  const deferred = useMemo(() => JSON.parse(deferredJson) as PackagePreviewBody, [deferredJson])
  const preview = usePackagePreview(deferred, picked.size > 0 && (mode === 'fixed' ? ((base === '' || fixedValid) && customValid) : percentageValid) && /^(?:[A-Z]{2})?$/.test(country))
  const current = deferredJson === JSON.stringify(body) && !preview.isPlaceholderData
  const quote = preview.data
  const valid = name.trim().length >= 2 && (mode === 'fixed' ? fixedValid : percentageValid) && picked.size > 0 && current && !!quote && !preview.error && !preview.isFetching
  const saving = create.isPending || update.isPending
  const override = code !== 'GBP' && (custom[code] !== undefined || (!reset.includes(code) && pkg?.currency_prices?.[code] != null))
  const exponent = active.find((c) => c.code === code)?.exponent ?? 2

  const submit = () => {
    if (!valid) return toast.error('Give it a name, a price and at least one course.')
    const course_ids = [...picked]
    const done = { onSuccess: () => { toast.success(pkg ? 'Package updated.' : 'Package created.'); onDone() }, onError: (e: unknown) => toast.error((e as Error).message) }
    if (pkg) {
      update.mutate({ packageId: pkg.id, body: { name: name.trim(), description: description.trim(), ...priceInput, course_ids } }, done)
    } else {
      create.mutate({ name: name.trim(), description: description.trim(), ...priceInput, course_ids } as PackageBody, done)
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
      <div>
        <p className="mb-2 text-sm font-medium">Courses in this package <span className="text-muted">({picked.size} selected)</span></p>
        <div className="relative mb-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} placeholder="Search courses to add…" className="pl-9" aria-label="Search courses" />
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

      <div className="border-t border-border pt-4 space-y-4">
        <Field label="Pricing mode">{(p) => <NativeSelect {...p} value={mode} onChange={(e) => setMode(e.target.value as 'fixed' | 'percentage')}><option value="fixed">Fixed price</option><option value="percentage">Percentage discount</option></NativeSelect>}</Field>
        {mode === 'fixed' ? <Field label="Package price (GBP)" hint="Fixed price. Currency conversion is automatic unless you set a custom price.">{(p) => <Input {...p} inputMode="decimal" value={base} onChange={(e) => setBase(e.target.value)} placeholder="75.00" />}</Field> : <Field label="Discount (%)" hint="0.01% to 99.99%. Calculated from current individual purchase prices in each currency, including public offers.">{(p) => <Input {...p} inputMode="decimal" value={discount} onChange={(e) => setDiscount(e.target.value)} placeholder="20.00" />}</Field>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Preview currency">{(p) => <NativeSelect {...p} value={code} onChange={(e) => setCode(e.target.value)}>{active.map((c) => <option key={c.code} value={c.code}>{c.code} - {c.name}</option>)}</NativeSelect>}</Field>
          <Field label="Comparison country" hint="Optional two-letter code, e.g. EG. Blank uses prices without regional overrides.">{(p) => <Input {...p} value={country} maxLength={2} onChange={(e) => setCountry(e.target.value.toUpperCase())} placeholder="EG" />}</Field>
        </div>
        {mode === 'fixed' && code !== 'GBP' ? <div className="rounded-lg border border-border p-3 space-y-2">
          <label className="flex items-center gap-2 text-sm"><Checkbox checked={!!override} onCheckedChange={(on) => {
            if (on) { setReset((prev) => prev.filter((c) => c !== code)); setCustom((prev) => ({ ...prev, [code]: toMajor(quote?.amount_minor ?? pkg?.currency_prices?.[code] ?? 0, exponent) })) }
            else { setCustom((prev) => { const next = { ...prev }; delete next[code]; return next }); setReset((prev) => [...new Set([...prev, code])]) }
          }} />Set a custom {code} price</label>
          {override ? <Field label={`Fixed price in ${code}`} hint="Stays fixed when the GBP price or exchange rate changes.">{(p) => <Input {...p} inputMode="decimal" value={custom[code] ?? toMajor(pkg?.currency_prices?.[code] ?? 0, exponent)} onChange={(e) => setCustom((prev) => ({ ...prev, [code]: e.target.value }))} />}</Field> : <p className="text-xs text-muted">Converted automatically from GBP.</p>}
        </div> : null}
      </div>
      {currencies.error ? <ErrorState message={(currencies.error as Error).message} onRetry={() => void currencies.refetch()} /> : null}
      {preview.error ? <ErrorState message={(preview.error as Error).message} onRetry={() => void preview.refetch()} /> : null}
      <div className="rounded-lg border border-border bg-surface-2 p-4 text-sm space-y-2" aria-busy={preview.isFetching || !current}>
        <p className="font-semibold">Price summary</p>
        <p className="text-xs text-muted">Current individual purchase prices in {code}{country ? ` for ${country}` : ' without regional pricing'}, including eligible public offers. Personal coupons and subscription access are excluded.</p>
        {[...selected.values()].map((course) => <div key={course.id} className="flex justify-between gap-3"><span className="truncate">{course.title}</span><span>{quote?.individual[course.id] != null && current ? money(quote.individual[course.id]!, code, quote.exponent) : '?'}</span></div>)}
        <div className="flex justify-between border-t border-border pt-2"><span>Individual total</span><strong>{quote && current ? money(quote.full_minor, code, quote.exponent) : '?'}</strong></div>
        <div className="flex justify-between"><span>Package price</span><strong>{quote?.amount_minor != null && current ? money(quote.amount_minor, code, quote.exponent) : '?'}</strong></div>
        {quote?.savings_minor != null && current ? <div className={`flex justify-between ${quote.savings_minor > 0 ? 'text-success' : 'text-muted'}`}><span>Savings</span><strong>{money(quote.savings_minor, code, quote.exponent)}{` / ${(quote.savings_bps ?? 0) / 100}%`}</strong></div> : null}
        {quote?.warning && current ? <p role="status" className="text-warning">{quote.warning}</p> : null}
        {!picked.size ? <p className="text-muted">Choose courses to see their combined total.</p> : null}
        <p className="text-xs text-muted">New checkouts use the current package quote. Existing reservations and purchases keep their original prices.</p>
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <DialogClose asChild><Button variant="secondary">Cancel</Button></DialogClose>
        <Button disabled={!valid} loading={saving} onClick={submit}>{pkg ? 'Save changes' : 'Create package'}</Button>
      </div>
    </div>
  )
}
