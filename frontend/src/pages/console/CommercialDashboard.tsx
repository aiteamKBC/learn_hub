import { BookOpen, Receipt, ShoppingCart, UsersRound } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { AreaChart } from '@/features/console/charts'
import { missingCommercialKpis, reportKpiDisplay } from '@/features/console/report-kpis'
import { useManagementOverview } from '@/features/console/dashboard'
import { type ConsoleReport, type ReportFilters, reportCsvPath, useConsoleReport, useReportFilterChoices } from '@/features/console/reports'
import { DateRangeSelect, ExportButton, gbp, type RangeQuery, StatusPill } from '@/features/console/ui'
import { money } from '@/lib/format'
import { Link } from '@/lib/router'

function Figure({ label, value, note }: { label: string; value: ReactNode; note: string }) {
  return <Card className="p-4"><p className="text-xs text-muted">{label}</p><p className="mt-2 text-2xl font-semibold tabular">{value}</p><p className="mt-2 text-xs text-subtle">{note}</p></Card>
}

function Operations() {
  const query = useManagementOverview()
  if (query.error) return <ErrorState message={(query.error as Error).message} onRetry={() => void query.refetch()} />
  const d = query.data
  if (!d) return <Skeleton className="h-48" />
  return <>
    <div><h2 className="font-semibold">Platform now</h2><p className="text-xs text-muted">Current platform totals across tenants. Date and financial filters below do not apply.</p></div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      <Figure label="Students" value={d.students} note="Canonical learner accounts, excluding anonymized accounts" />
      <Figure label="Instructors" value={d.instructors} note="Currently approved" />
      <Figure label="Courses" value={d.courses} note="All ownership scopes and states, excluding deleted" />
      <Figure label="Enrolments" value={d.enrolments} note="Excludes revoked and superseded records" />
      <Figure label="Active personal subscriptions" value={d.personal_subscriptions} note="Active billing status, unexpired period; not an access guarantee" />
      <Figure label="Certificates" value={d.certificates} note="Issued, excluding revoked; may include expired certificates" />
    </div>
    <Card><CardHeader title="Needs attention" description="Current queues, independent of the selected reporting period" /><CardBody className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">{d.attention.map((item) => <Link key={item.key} to={item.url} className="rounded-lg border border-border p-3 hover:bg-surface-2"><p className="text-2xl font-semibold tabular">{item.count}</p><p className="text-xs text-primary">{item.title}</p></Link>)}</CardBody></Card>
  </>
}

function RecentOrders({ report }: { report: ConsoleReport }) {
  return (
    <Card>
      <CardHeader title="Recent orders" action={<Button asChild size="sm" variant="secondary"><Link to="/console/sales?tab=orders"><ShoppingCart /> View all orders</Link></Button>} />
      {report.recent_sales.length ? <Table className="mt-3"><thead><tr><Th>Order</Th><Th>Date</Th><Th>Customer</Th><Th>Product</Th><Th className="text-right">Collected</Th><Th>Status</Th></tr></thead><tbody>{report.recent_sales.map((sale) => <Tr key={`${sale.kind}-${sale.id}`}><Td><Link to={sale.url} className="font-medium text-primary hover:underline">{sale.reference}</Link></Td><Td className="whitespace-nowrap text-muted">{new Date(sale.at).toLocaleDateString('en-GB')}</Td><Td className="max-w-48 truncate">{sale.customer || '—'}</Td><Td className="max-w-72 truncate">{sale.product}</Td><Td className="text-right font-medium tabular">{money(sale.amount_minor, sale.currency, sale.exponent)}</Td><Td><StatusPill status={sale.status} /></Td></Tr>)}</tbody></Table> : <CardBody><EmptyState icon={<Receipt />} title="No recent orders" className="py-8" /></CardBody>}
    </Card>
  )
}

export function CommercialDashboard({ range, onRangeChange }: { range: RangeQuery; onRangeChange: (range: RangeQuery) => void }) {
  const [category, setCategory] = useState('')
  const [instructor, setInstructor] = useState('')
  const [scope, setScope] = useState('all')
  const choices = useReportFilterChoices()
  const filters: ReportFilters = { ...range, category: category || undefined, instructor: instructor || undefined, scope }
  const query = useConsoleReport(filters)
  const report = query.data
  const missingKpis = report ? missingCommercialKpis(report) : []
  return <section aria-label="Platform management overview" className="grid gap-5">
    <div className="flex flex-wrap gap-2">
      <Button asChild variant="secondary"><Link to="/console/courses"><BookOpen /> Manage courses</Link></Button>
      <Button asChild variant="secondary"><Link to="/console/students"><UsersRound /> Manage students</Link></Button>
      <Button asChild variant="secondary"><Link to="/console/enrolments"><Receipt /> Manage enrolments</Link></Button>
      <Button asChild variant="secondary"><Link to="/console/packages"><ShoppingCart /> Manage packages</Link></Button>
    </div>
    <Operations />
    <div><h2 className="font-semibold">Period activity</h2><p className="text-xs text-muted">Financial figures, charts and CSV use the same Reports service and filters. Collected revenue is after actual discounts and before successful refunds; net collected subtracts refunds once.</p></div>
    <Card className="flex flex-wrap items-center gap-3 p-3">
      <DateRangeSelect value={range} onChange={onRangeChange} />
      <NativeSelect aria-label="Financial scope" value={scope} onChange={(e) => setScope(e.target.value)} className="sm:w-44"><option value="all">All transactions</option><option value="personal">Personal</option><option value="company">Company</option></NativeSelect>
      <NativeSelect aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)} className="sm:w-48"><option value="">All categories</option>{choices.data?.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</NativeSelect>
      <NativeSelect aria-label="Instructor" value={instructor} onChange={(e) => setInstructor(e.target.value)} className="sm:w-48"><option value="">All instructors</option>{choices.data?.instructors.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</NativeSelect>
      <Button variant="secondary" onClick={() => { setCategory(''); setInstructor(''); setScope('all'); onRangeChange({ range: '30d' }) }}>Reset</Button>
      {report && missingKpis.length === 0 && !query.isFetching && !query.error ? <ExportButton path={reportCsvPath(filters, ['sales', 'students', 'courses', 'subscriptions'], report.range.end)} filename="platform-report.csv" label="Export report CSV" /> : null}
    </Card>
    {choices.error ? <ErrorState message={(choices.error as Error).message} onRetry={() => void choices.refetch()} /> : null}
    {query.error ? <ErrorState message={(query.error as Error).message} onRetry={() => void query.refetch()} /> : !report ? <Skeleton className="h-64" /> : <>
      <p className="text-xs text-muted">{report.range.start} to {report.range.end} (end exclusive). {report.filtered ? 'Course allocations and learning only; subscription figures unavailable with category or instructor filters.' : 'Includes supported order, subscription and instalment receipts.'}</p>
      {missingKpis.length ? <Card><CardBody><p role="status" className="text-sm text-muted">Some KPIs are unavailable because the running backend returned an older or incomplete report. Update or restart the backend with the latest code, then retry. Report export is disabled until all required metrics are available.</p><Button variant="secondary" size="sm" className="mt-2" onClick={() => void query.refetch()}>Retry report</Button></CardBody></Card> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Figure label="Net collected" value={reportKpiDisplay(report, 'net_collected_gbp_minor', gbp)} note="Collected minus successful refunds" />
        <Figure label="Paid orders" value={reportKpiDisplay(report, 'orders')} note="Orders paid in the period, including subsequently refunded orders" />
        <Figure label="Unique purchasers" value={reportKpiDisplay(report, 'purchasers')} note="Distinct paid-order customers in the period" />
        <Figure label="Collected revenue" value={reportKpiDisplay(report, 'revenue_gbp_minor', gbp)} note="Before refunds; known historical GBP amounts" />
        <Figure label="Gross order list value" value={reportKpiDisplay(report, 'gross_list_gbp_minor', gbp)} note="Orders only, before discounts" />
        <Figure label="Actual order discounts" value={reportKpiDisplay(report, 'discounts_gbp_minor', gbp)} note="Stored checkout discounts, orders only" />
        <Figure label="Successful refunds" value={reportKpiDisplay(report, 'refunds_gbp_minor', gbp)} note="Refund activity in the period" />
        <Figure label="New enrolments" value={reportKpiDisplay(report, 'enrolments')} note="Enrolment records created in the period" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardHeader title="Collected revenue by day" description="Before refunds, identical to Reports and CSV" /><CardBody><AreaChart points={report.revenue_series} format={gbp} label="Collected revenue before refunds" /><p className="mt-2 text-xs text-muted">Period collected total: {reportKpiDisplay(report, 'revenue_gbp_minor', gbp)}</p></CardBody></Card>
        <Card><CardHeader title="Collected revenue by product" description="Receipt families; order totals include allocated course and package sales" /><CardBody>{report.sales_by_product.map((row) => <div key={row.key} className="flex justify-between gap-3 py-2 text-sm"><span>{row.label}</span><strong className="tabular">{gbp(row.value)}</strong></div>)}</CardBody></Card>
      </div>
      <Card><CardHeader title="Funnel analytics unavailable" description="No authoritative tracked session funnel is connected. Visitors, events and conversion rates are unavailable." /></Card>
      <RecentOrders report={report} />
      <Card><CardHeader title="Reporting coverage" /><CardBody><ul className="list-disc space-y-2 pl-4 text-xs text-muted">{report.notices.map((note) => <li key={note}>{note}</li>)}</ul></CardBody></Card>
    </>}
  </section>
}
