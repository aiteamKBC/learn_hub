import { ArrowRight } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Link } from '@/lib/router'

import { useProgrammes } from './api'
import { ProgrammeCard } from './cards'

export function FeaturedProgrammes() {
  const rows = useProgrammes('', true)
  if (!rows.isLoading && !rows.isError && !rows.data?.items.length) return null
  return <section id="programmes" className="scroll-mt-24 bg-surface-2"><div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16"><div className="mb-7 flex flex-wrap items-end justify-between gap-4"><div><p className="mb-3 text-xs font-semibold tracking-[.18em] text-primary uppercase">Your learning routes</p><h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">Programmes with a professional purpose.</h2><p className="mt-3 text-sm leading-7 text-muted">Explore a programme, or choose the individual courses that matter to you.</p></div><Button asChild variant="secondary"><Link to="/programmes">All programmes <ArrowRight /></Link></Button></div>{rows.isLoading ? <Skeleton className="h-80" /> : rows.isError ? <ErrorState message={rows.error.message} onRetry={() => void rows.refetch()} /> : <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{rows.data?.items.map((p) => <ProgrammeCard key={p.id} programme={p} />)}</div>}</div></section>
}
