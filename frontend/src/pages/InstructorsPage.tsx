import { GraduationCap } from 'lucide-react'

import { Backdrop } from '@/components/art/backdrops'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { useFaculty } from '@/features/catalog/api'
import { FacultyCard, FacultyCardSkeleton } from '@/features/catalog/FacultyCard'

/** Public list of every KBC instructor: photo, role, bio and LinkedIn. */
export function InstructorsPage() {
  const faculty = useFaculty()
  return (
    <div className="relative isolate">
      <Backdrop variant="constellation" height={520} />
      <div className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:py-20">
        <header className="mx-auto max-w-2xl animate-reveal text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-4 py-1.5 font-mono text-[11px] font-medium tracking-[0.22em] text-text uppercase">
            <span className="size-1.5 rounded-full bg-primary" aria-hidden /> Instructors
          </span>
          <h1 className="mt-4 text-[clamp(30px,5vw,48px)] leading-[1.05] font-bold tracking-tight text-text">
            Learn from <span className="text-primary">experienced practitioners.</span>
          </h1>
          <p className="mx-auto mt-4 max-w-lg text-muted">Our tutors bring years of work in the field into every session. Read about each one and connect on LinkedIn.</p>
        </header>

        <div className="mt-12">
          {faculty.isLoading ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true" aria-label="Loading instructors">
              {Array.from({ length: 6 }, (_, i) => (
                <FacultyCardSkeleton key={i} />
              ))}
            </div>
          ) : faculty.isError ? (
            <ErrorState message="We couldn't load the instructors." onRetry={() => faculty.refetch()} />
          ) : !faculty.data?.length ? (
            <EmptyState icon={<GraduationCap className="size-6" />} title="No instructors yet" body="Our tutors will appear here soon." />
          ) : (
            <ul className="stagger grid animate-reveal gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {faculty.data.map((person) => (
                <li key={person.id}>
                  <FacultyCard person={person} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
