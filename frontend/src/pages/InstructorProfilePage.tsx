import { ArrowLeft, ExternalLink } from 'lucide-react'
import { useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useFacultyProfile } from '@/features/catalog/api'
import { Link } from '@/lib/router'

export function InstructorProfilePage() {
  const { slug = '' } = useParams()
  const query = useFacultyProfile(slug)
  const person = query.data
  return <main className="mx-auto w-full max-w-5xl px-4 py-10 sm:px-6 sm:py-16"><Button variant="secondary" asChild><Link to="/instructors"><ArrowLeft />Instructors</Link></Button>
    {query.error ? <div className="mt-8"><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /></div> : !person ? <Skeleton className="mt-8 h-96" /> : <article className="mt-8 grid items-start gap-8 rounded-2xl border border-border bg-surface p-5 sm:p-8 md:grid-cols-[15rem_minmax(0,1fr)]">
      {person.photo_url ? <img src={person.photo_url} alt={person.name} className="aspect-square w-full max-w-72 rounded-xl object-cover object-top" /> : null}
      <div className="min-w-0"><h1 className="break-words text-3xl font-bold">{person.name}</h1><p className="mt-3 text-lg font-medium text-primary">{person.headline}</p><p className="mt-6 max-w-[65ch] whitespace-pre-line text-lg leading-relaxed">{person.bio}</p>{person.expertise.length ? <section className="mt-7"><h2 className="text-lg font-semibold">Expertise</h2><ul className="mt-3 flex flex-wrap gap-2">{person.expertise.map(topic => <li key={topic} className="rounded-lg bg-surface-2 px-3 py-2">{topic}</li>)}</ul></section> : null}<div className="mt-7 flex flex-wrap gap-3">{person.linkedin_url ? <Button variant="secondary" asChild><a href={person.linkedin_url} target="_blank" rel="noopener noreferrer">LinkedIn<ExternalLink /></a></Button> : null}{person.website_url ? <Button variant="secondary" asChild><a href={person.website_url} target="_blank" rel="noopener noreferrer">Website<ExternalLink /></a></Button> : null}</div></div>
    </article>}
  </main>
}
