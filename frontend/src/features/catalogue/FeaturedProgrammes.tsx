import { ArrowRight } from 'lucide-react'

import { DuneBackdrop } from '@/components/art/section-backdrops'
import { SectionEyebrow } from '@/components/home/SectionEyebrow'
import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Link } from '@/lib/router'

import { useProgrammes } from './api'
import { ProgrammeCard } from './cards'

/** How many featured programmes the home page shows; "All programmes" opens the full list. */
const HOME_LIMIT = 3

export function FeaturedProgrammes() {
  const rows = useProgrammes('', true)
  const items = rows.data?.items.slice(0, HOME_LIMIT) ?? []
  if (!rows.isLoading && !rows.isError && !items.length) return null
  return (
    // A rounded dark panel inset on the page colour of its neighbours (Categories, Courses).
    <div id="programmes" className="scroll-mt-24 bg-[#f3eae5] px-3 py-3 dark:bg-surface-2 sm:px-6 sm:py-4">
    <section className="relative isolate overflow-hidden rounded-[28px] bg-[#1e252d] shadow-[0_24px_60px_-36px_rgba(30,37,45,0.6)]">
      <DuneBackdrop />
      <div className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16">
        <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
          <div>
            <SectionEyebrow className="text-white">Your learning routes</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-white">Programmes with a professional purpose.</h2>
            <p className="mt-3 text-sm leading-7 text-white/75">Explore a programme, or choose the individual courses that matter to you.</p>
          </div>
          {/* Hover: the outline takes the heading's colour, the button lifts a touch with a
              soft shadow, and the arrow nudges forward. Calm without motion. */}
          <Button
            asChild
            variant="secondary"
            className="group duration-200 hover:-translate-y-0.5 hover:border-text hover:bg-surface hover:text-text hover:shadow-[0_8px_20px_-8px_rgb(0_0_0/0.35)] focus-visible:border-text motion-reduce:hover:translate-y-0"
          >
            <Link to="/programmes">
              All programmes <ArrowRight className="text-primary transition-transform duration-200 ease-out group-hover:translate-x-1 group-focus-visible:translate-x-1 motion-reduce:transition-none motion-reduce:group-hover:translate-x-0" />
            </Link>
          </Button>
        </div>
        {rows.isLoading ? (
          <Skeleton className="h-80" />
        ) : rows.isError ? (
          <ErrorState message={rows.error.message} onRetry={() => void rows.refetch()} />
        ) : (
          // Programme titles (shared ProgrammeCard) take the home card-heading size here only.
          <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3 [&_h3]:text-[18px] [&_h3]:leading-[1.35] [&_h3]:tracking-[-0.01em]">
            {items.map((p) => (
              <ProgrammeCard key={p.id} programme={p} showImage={false} />
            ))}
          </div>
        )}
      </div>
    </section>
    </div>
  )
}
