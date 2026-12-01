import { ArrowUpRight, Briefcase, Code2, HeartPulse, Megaphone, Palette, Server, ShieldCheck, Sparkles, type LucideIcon } from 'lucide-react'

import type { components } from '@/api/schema'
import { Link } from '@/lib/router'

export const CATEGORY_ICONS: Record<string, LucideIcon> = { code: Code2, briefcase: Briefcase, palette: Palette, server: Server, 'shield-check': ShieldCheck, 'heart-pulse': HeartPulse, megaphone: Megaphone }
type Category = Pick<components['schemas']['CategoryOut'], 'name' | 'slug' | 'icon' | 'description'> & Partial<Pick<components['schemas']['CategoryOut'], 'image_url' | 'in_catalogue'>>

// Existing cards retain their copy until an admin edits them. A saved empty string
// deliberately hides the description, so every part remains under admin control.
const ORIGINAL_NOTES: Record<string, string> = {
  development: 'Build and ship real software', business: 'Skills that move the needle',
  design: 'Craft that users notice', 'it-software': 'Systems that stay up',
  'health-safety': 'Keep your workplace safe', 'care-compliance': 'Training that keeps you compliant',
  marketing: 'Reach the right people',
}
export const categoryDescription = (category: Pick<Category, 'slug' | 'description'>) => category.description ?? ORIGINAL_NOTES[category.slug] ?? 'Explore this track'

/** The homepage card and its admin preview share exactly the same content. */
export function CategoryCard({ c, preview = false }: { c: Category; preview?: boolean }) {
  const Icon = CATEGORY_ICONS[c.icon] ?? Sparkles
  const description = categoryDescription(c)
  const className = 'group relative flex flex-col rounded-2xl border border-border bg-gradient-to-br from-surface to-primary-soft/40 p-6 shadow-sm transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md motion-reduce:transition-none motion-reduce:hover:translate-y-0' + (preview ? '' : ' h-full')
  const content = <>
    {c.image_url ? <img src={c.image_url} alt="" loading="lazy" className="-mx-6 -mt-6 mb-1 aspect-[16/10] w-[calc(100%+3rem)] max-w-none rounded-t-2xl object-cover" /> : <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text"><Icon className="size-5" /></span>}
    <h3 className="mt-6 break-words text-lg font-semibold tracking-tight text-text">{c.name}</h3>
    <div className="mt-1.5 flex items-end justify-between gap-2">
      {description ? <p className="break-words text-sm text-muted">{description}</p> : null}
      <ArrowUpRight className="ml-auto size-4 shrink-0 text-subtle transition-all group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary" />
    </div>
  </>
  return preview ? <div className={className}>{content}</div> : <Link to={c.in_catalogue ? `/categories/${c.slug}` : `/courses?category=${encodeURIComponent(c.slug)}`} className={className}>{content}</Link>
}
