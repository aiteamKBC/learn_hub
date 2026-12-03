import { Users } from 'lucide-react'
import { useState } from 'react'

import { Backdrop } from '@/components/art/backdrops'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type Coach, useCoaches } from '@/features/catalog/api'

/** One coach: the portrait filling the top of the card, then the name and role. */
function CoachCard({ coach }: { coach: Coach }) {
  const [broken, setBroken] = useState(false)
  return (
    <article className="group flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition-[transform,box-shadow] duration-300 ease-out hover:-translate-y-1 hover:shadow-lg motion-reduce:transform-none motion-reduce:transition-none">
      <div className="relative flex aspect-[4/3] w-full items-end justify-center overflow-hidden bg-primary-soft/60 px-6 pt-6 dark:bg-surface-2">
        {broken ? (
          <div className="flex h-full items-center justify-center text-5xl font-bold text-primary-soft-text" role="img" aria-label={coach.name}>
            {coach.name.split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase()}
          </div>
        ) : (
          <img
            src={coach.photo_url}
            alt={coach.name}
            loading="lazy"
            decoding="async"
            width={600}
            height={800}
            onError={() => setBroken(true)}
            className="h-full w-auto max-w-full origin-bottom object-contain object-bottom transition-transform duration-500 ease-out group-hover:scale-[1.03] motion-reduce:transform-none"
          />
        )}
        <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-primary" />
      </div>
      <div className="flex flex-1 flex-col border-t border-border p-5">
        <h3 className="text-lg font-bold tracking-tight text-text">{coach.name}</h3>
        <p className="mt-1 text-[13px] font-semibold text-primary">{coach.role}</p>
      </div>
    </article>
  )
}

function CoachSkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-surface">
      <Skeleton className="aspect-[4/3] w-full rounded-none" />
      <div className="space-y-2 p-5">
        <Skeleton className="h-5 w-2/3" />
        <Skeleton className="h-4 w-1/3" />
      </div>
    </div>
  )
}

/** Public list of the KBC skills coaches who support learners alongside the instructors. */
export function CoInstructorsPage() {
  const coaches = useCoaches()
  return (
    <div className="relative isolate">
      <Backdrop variant="orbit" height={520} />
      <div className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:py-20">
        <header className="mx-auto max-w-2xl animate-reveal text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-4 py-1.5 font-mono text-[11px] font-medium tracking-[0.22em] text-text uppercase">
            <span className="size-1.5 rounded-full bg-primary" aria-hidden /> Co-instructors
          </span>
          <h1 className="mt-4 text-[clamp(30px,5vw,48px)] leading-[1.05] font-bold tracking-tight text-text">
            Your coaches, <span className="text-primary">every step of the way.</span>
          </h1>
          <p className="mx-auto mt-4 max-w-lg text-muted">Our skills coaches work with you between sessions. They help you plan, keep on track and finish your programme.</p>
        </header>

        <div className="mt-12">
          {coaches.isLoading ? (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-busy="true" aria-label="Loading coaches">
              {Array.from({ length: 8 }, (_, i) => (
                <CoachSkeleton key={i} />
              ))}
            </div>
          ) : coaches.isError ? (
            <ErrorState message="We couldn't load the coaches." onRetry={() => coaches.refetch()} />
          ) : !coaches.data?.length ? (
            <EmptyState icon={<Users className="size-6" />} title="No coaches yet" body="Our coaches will appear here soon." />
          ) : (
            <ul className="stagger grid animate-reveal gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {coaches.data.map((coach) => (
                <li key={coach.id}>
                  <CoachCard coach={coach} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
