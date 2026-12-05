import { Link } from '@/lib/router'
import { ArrowUpRight } from 'lucide-react'
import { useState } from 'react'

import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/cn'

import type { FacultyMember } from './api'

/** "Professor Amgad Badewi" -> "AB": shown while a photo is missing. */
function initials(name: string) {
  return name
    .replace(/^(Dr|Prof|Professor|Mr|Mrs|Ms)\.?\s+/i, '')
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()
}

/** One instructor: photo, name, role line, bio and a LinkedIn link. */
export function FacultyCard({ person, className }: { person: FacultyMember; className?: string }) {
  const [broken, setBroken] = useState(false)
  const photo = person.photo_url && !broken
  return (
    <article
      className={cn(
        'group flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm',
        'transition-[transform,box-shadow] duration-300 ease-out hover:-translate-y-1 hover:shadow-lg motion-reduce:transform-none motion-reduce:transition-none',
        className,
      )}
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-surface-2">
        {photo ? (
          <img
            src={person.photo_url}
            alt={person.name}
            loading="lazy"
            decoding="async"
            onError={() => setBroken(true)}
            className="h-full w-full object-cover object-[50%_25%] transition-transform duration-500 ease-out group-hover:scale-[1.03] motion-reduce:transform-none"
          />
        ) : (
          <div className="flex h-full items-center justify-center bg-primary-soft text-5xl font-semibold text-primary-soft-text" role="img" aria-label={person.name}>
            {initials(person.name)}
          </div>
        )}
        <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-primary" />
      </div>
      <div className="flex flex-1 flex-col p-5 sm:p-6">
        <h3 className="text-xl font-bold tracking-tight text-text sm:text-[22px]"><Link to={`/instructors/${person.slug}`} className="hover:text-primary focus-visible:outline-2 focus-visible:outline-primary">{person.name}</Link></h3>
        {person.headline && <p className="mt-1.5 text-[13px] font-semibold text-primary">{person.headline}</p>}
        {person.bio && <p className="mt-4 text-[14.5px] leading-relaxed text-muted">{person.bio}</p>}
        {person.linkedin_url && (
          <div className="mt-auto pt-5">
            <a
              href={person.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`${person.name} on LinkedIn (opens in a new tab)`}
              className="inline-flex items-center gap-1.5 rounded-full border border-border px-4 py-2 text-[13px] font-semibold text-text transition-colors duration-200 hover:border-primary hover:bg-primary hover:text-on-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              LinkedIn <ArrowUpRight className="size-3.5" aria-hidden />
            </a>
          </div>
        )}
      </div>
    </article>
  )
}

export function FacultyCardSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn('overflow-hidden rounded-2xl border border-border bg-surface', className)}>
      <Skeleton className="aspect-[4/3] w-full rounded-none" />
      <div className="space-y-3 p-6">
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-9 w-28 rounded-full" />
      </div>
    </div>
  )
}
