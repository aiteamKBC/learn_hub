import { Users } from 'lucide-react'
import { useState } from 'react'

import { Backdrop } from '@/components/art/backdrops'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type Coach, useCoaches } from '@/features/catalog/api'

/** "Med Maher" -> "MM": shown while a photo is missing. */
function initials(name: string) {
  return name.split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase()
}

/** One coach, styled like the instructor cards: the portrait fills the top of the card
 * (the cut-out photos sit on a soft brand glow), then the name, role and a short line. */
function CoachCard({ coach }: { coach: Coach }) {
  const [broken, setBroken] = useState(false)
  const photo = coach.photo_url && !broken
  return (
    <article className="group flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition-[transform,box-shadow] duration-300 ease-out hover:-translate-y-1 hover:shadow-lg motion-reduce:transform-none motion-reduce:transition-none">
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-[radial-gradient(120%_90%_at_50%_100%,color-mix(in_oklab,var(--color-primary)_28%,transparent),transparent_70%),linear-gradient(180deg,var(--color-surface-2),color-mix(in_oklab,var(--color-primary)_10%,var(--color-surface)))]">
        {photo ? (
          <img
            src={coach.photo_url}
            alt={coach.name}
            loading="lazy"
            decoding="async"
            onError={() => setBroken(true)}
            className="absolute inset-x-0 bottom-0 mx-auto h-[94%] w-auto max-w-none origin-bottom object-contain drop-shadow-[0_12px_18px_rgb(0_0_0/0.18)] transition-transform duration-500 ease-out group-hover:scale-[1.04] motion-reduce:transform-none"
          />
        ) : (
          <div className="flex h-full items-center justify-center bg-primary-soft text-5xl font-semibold text-primary-soft-text" role="img" aria-label={coach.name}>
            {initials(coach.name)}
          </div>
        )}
        <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-primary" />
      </div>
      <div className="flex flex-1 flex-col p-5 sm:p-6">
        <h3 className="text-xl font-bold tracking-tight text-text sm:text-[22px]">{coach.name}</h3>
        <p className="mt-1.5 text-[13px] font-semibold text-primary">{coach.role}</p>
        <p className="mt-4 text-[14.5px] leading-relaxed text-muted">Works with you between sessions to plan your study, keep on track and finish your programme.</p>
      </div>
    </article>
  )
}

function CoachSkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-surface">
      <Skeleton className="aspect-[4/3] w-full rounded-none" />
      <div className="space-y-3 p-6">
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-12 w-full" />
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
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading coaches">
              {Array.from({ length: 6 }, (_, i) => (
                <CoachSkeleton key={i} />
              ))}
            </div>
          ) : coaches.isError ? (
            <ErrorState message="We couldn't load the coaches." onRetry={() => coaches.refetch()} />
          ) : !coaches.data?.length ? (
            <EmptyState icon={<Users className="size-6" />} title="No coaches yet" body="Our coaches will appear here soon." />
          ) : (
            <ul className="stagger grid animate-reveal gap-6 sm:grid-cols-2 lg:grid-cols-3">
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
