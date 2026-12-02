import { Coins, Plus, Save } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox } from '@/components/ui/switch'
import { type LmsTokenOffer, useLmsSelection, useLmsTokenOffers, useSaveLmsTokenOffer } from '@/features/console/lms-offers'
import { toast } from '@/lib/toast'

function OfferEditor({ source, offer, onSaved, onDirty }: { source: string; offer: LmsTokenOffer | null; onSaved: (offer: LmsTokenOffer) => void; onDirty: () => void }) {
  const query = useLmsSelection(source, true)
  const save = useSaveLmsTokenOffer(source)
  const [title, setTitle] = useState(offer?.title ?? '')
  const [price, setPrice] = useState(offer ? String(offer.token_price) : '')
  const [active, setActive] = useState(offer?.is_active ?? false)
  const [ids, setIds] = useState(new Set(offer?.component_ids ?? []))
  const [search, setSearch] = useState('')
  const toggle = (values: string[], checked: boolean) => { onDirty(); setIds(previous => { const next = new Set(previous); for (const id of values) { if (checked) next.add(id); else next.delete(id) } return next }) }
  const valid = title.trim() && Number.isInteger(Number(price)) && Number(price) > 0 && Number(price) <= 1_000_000_000 && ids.size
  const hidingSaved = !!offer && !active && offer.component_ids.length === ids.size && offer.component_ids.every(id => ids.has(id))
  return <Card className="grid min-w-0 gap-4 p-4"><h3 className="font-semibold">{offer ? 'Edit selected content offer' : 'New selected content offer'}</h3>
    <Field label="Offer title">{props => <Input {...props} value={title} maxLength={160} onChange={event => { onDirty(); setTitle(event.target.value) }} placeholder="For example, Stage A or a single lecture" />}</Field>
    <Field label="Price in tokens">{props => <Input {...props} value={price} type="number" min={1} max={1_000_000_000} step={1} onChange={event => { onDirty(); setPrice(event.target.value) }} />}</Field>
    <label className="flex items-center gap-3 text-sm"><Checkbox checked={active} onCheckedChange={value => { onDirty(); setActive(value === true) }} />Offer this selection to students</label>
    <p className="text-xs leading-relaxed text-muted">Choose the activities included in this price. Saved purchases keep their selection. Changing a sold selection creates a new offer. Hiding an offer stops new purchases.</p>
    <Field label="Find learning activities">{props => <Input {...props} value={search} onChange={event => setSearch(event.target.value)} placeholder="Search titles or LMS activity IDs" />}</Field>
    <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-medium">{ids.size} activities selected</p><Button size="sm" variant="ghost" onClick={() => toggle([...ids], false)}>Clear selection</Button></div>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-48" /> : <div className="max-h-80 space-y-3 overflow-y-auto rounded-xl border border-border p-3">{query.data.weeks.map(week => { const rows = week.activities.filter(row => `${row.title} ${row.id}`.toLowerCase().includes(search.trim().toLowerCase())); if (!rows.length) return null; return <details key={week.id} open className="border-b border-border pb-3 last:border-0"><summary className="cursor-pointer text-sm font-semibold">{week.title}</summary><label className="mt-3 flex items-start gap-3 text-xs"><Checkbox checked={week.activities.every(row => ids.has(row.id))} onCheckedChange={value => toggle(week.activities.map(row => row.id), value === true)} /><span>Select this week's {week.activities.length} activities</span></label><div className="mt-3 grid gap-2">{rows.map(row => <label key={row.id} data-source-activity={row.id} className="flex min-w-0 items-start gap-3 rounded-lg bg-surface-2 p-2 text-sm"><Checkbox checked={ids.has(row.id)} onCheckedChange={value => toggle([row.id], value === true)} /><span className="min-w-0 break-words">{row.title}<span className="mt-1 block text-xs text-muted">{row.kind}</span></span></label>)}</div></details> })}</div>}
    <Button disabled={!valid || !query.data && !hidingSaved} loading={save.isPending} onClick={() => save.mutate({ id: offer?.id, body: { expected_version: offer?.version ?? 0, title, token_price: Number(price), component_ids: [...ids], is_active: active } }, { onSuccess: row => { toast.success('Content offer saved'); onSaved(row) }, onError: error => toast.error(error.message) })}><Save />Save content offer</Button>
  </Card>
}

export function LmsOffers({ source }: { source: string }) {
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<LmsTokenOffer | null>(null)
  const [draft, setDraft] = useState(0)
  const [dirty, setDirty] = useState(false)
  const query = useLmsTokenOffers(source, open)
  const choose = (row: LmsTokenOffer | null) => { if (dirty && !window.confirm('Discard unsaved offer changes?')) return; setDirty(false); setEditing(row); if (!row) setDraft(value => value + 1) }
  return <><Button variant="secondary" onClick={() => setOpen(true)}><Coins />Price selected activities</Button><Dialog open={open} onOpenChange={value => { if (!value && dirty && !window.confirm('Discard unsaved offer changes?')) return; setOpen(value); setDirty(false) }}><DialogContent className="max-w-5xl" title="Selected activities and token prices" description="Create prices for a lecture, a week or a named stage using the current LMS activities."><div className="grid items-start gap-4 md:grid-cols-[260px_minmax(0,1fr)]"><div className="grid max-h-64 gap-2 overflow-y-auto md:max-h-[65vh]"><Button size="sm" variant="secondary" onClick={() => choose(null)}><Plus />New content offer</Button>{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isLoading ? <Skeleton className="h-36" /> : !query.data?.pages[0].items.length ? <EmptyState icon={<Coins />} title="No content offers" body="Choose activities and a token price to create an offer." /> : query.data.pages.flatMap(page => page.items).map(row => <button type="button" key={row.id} onClick={() => choose(row)} className={`rounded-xl border p-3 text-left text-sm ${editing?.id === row.id ? 'border-primary bg-primary-soft' : 'border-border hover:bg-surface-2'}`}><span className="block break-words font-medium">{row.title}</span><span className="my-2 block text-xs text-muted">{row.component_ids.length} activities · {row.token_price} tokens</span><Badge tone={row.is_active ? 'success' : 'neutral'}>{row.is_active ? 'Offered' : 'Hidden'}</Badge></button>)}{query.hasNextPage ? <Button size="sm" variant="ghost" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>More offers</Button> : null}</div><OfferEditor key={editing ? `${editing.id}:${editing.version}` : `new:${draft}`} source={source} offer={editing} onDirty={() => setDirty(true)} onSaved={row => { setDirty(false); setEditing(row) }} /></div></DialogContent></Dialog></>
}
