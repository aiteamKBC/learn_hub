import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { useConsoleCategories, useCreateCategory } from '@/features/console/courses'
import { useConsoleProgramme, useConsoleProgrammes, useSaveProgramme } from '@/features/catalogue/api'
import type { ReviewData } from '@/features/console/lms-review'

type Presentation = ReviewData['presentation']
export function CoursePlacementFields({ value, change }: { value: Presentation; change: (patch: Partial<Presentation>) => void }) {
  const categories = useConsoleCategories(), programmes = useConsoleProgrammes(), selected = useConsoleProgramme(value.programme_id ?? '')
  const category = useCreateCategory(), programme = useSaveProgramme(), client = useQueryClient()
  const [kind, setKind] = useState<'category' | 'programme' | null>(null), [name, setName] = useState(''), [categoryId, setCategoryId] = useState('')
  const [failure, setFailure] = useState<string | null>(null)
  const busy = category.isPending || programme.isPending
  const open = (next: 'category' | 'programme') => { setName(''); setFailure(null); setCategoryId(value.category_id ?? ''); category.reset(); programme.reset(); setKind(next) }
  const create = async () => {
    if (kind === 'category') {
      const result = await category.mutateAsync({ name: name.trim() })
      await client.invalidateQueries({ queryKey: ['console', 'categories'] })
      change({ category_id: result.id })
    } else {
      const result = await programme.mutateAsync({ body: { title: name.trim(), category_id: categoryId, status: 'draft' } })
      await client.invalidateQueries({ queryKey: ['console', 'programmes'] })
      change({ programme_id: result.id })
    }
    setKind(null)
  }
  const rows = programmes.data?.items ?? []
  return <div className="grid gap-5 sm:grid-cols-2">
    <div className="grid content-start gap-2"><Field label="Category on our platform">{props => <NativeSelect {...props} value={value.category_id ?? ''} onChange={event => change({ category_id: event.target.value || null })}><option value="">Choose a category</option>{categories.data?.filter(item => item.is_active).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</NativeSelect>}</Field><Button className="justify-self-start" variant="ghost" onClick={() => open('category')}><Plus />Add a new category</Button></div>
    <div className="grid content-start gap-2"><Field label="Programme on our platform">{props => <NativeSelect {...props} value={value.programme_id ?? ''} onChange={event => change({ programme_id: event.target.value || null })}><option value="">Standalone course</option>{selected.data && !rows.some(row => row.id === selected.data.id) ? <option value={selected.data.id}>{selected.data.title}</option> : null}{rows.map(item => <option key={item.id} value={item.id}>{item.title}{item.status === 'draft' ? ' (draft)' : ''}</option>)}</NativeSelect>}</Field><Button className="justify-self-start" variant="ghost" onClick={() => open('programme')}><Plus />Add a new programme</Button></div>
    {categories.error || programmes.error ? <ErrorState message={(categories.error || programmes.error)!.message} /> : null}
    <Dialog open={kind !== null} onOpenChange={next => { if (!next && !busy) setKind(null) }}><DialogContent title={kind === 'category' ? 'Add a new category' : 'Add a new programme'} description={kind === 'category' ? 'Create a shared catalogue category and select it for this draft.' : 'Create a draft programme and select it for this course. Review its content before publishing the programme.'}>
      <form className="grid gap-5" onSubmit={event => { event.preventDefault(); setFailure(null); void create().catch(error => setFailure(error instanceof Error ? error.message : 'Could not save this item. Please try again.')) }}>
        <Field label={kind === 'category' ? 'Category name' : 'Programme name'}>{props => <Input {...props} autoFocus required minLength={kind === 'category' ? 2 : 3} maxLength={kind === 'category' ? 120 : 160} value={name} onChange={event => setName(event.target.value)} />}</Field>
        {kind === 'programme' ? <Field label="Programme category">{props => <NativeSelect {...props} required value={categoryId} onChange={event => setCategoryId(event.target.value)}><option value="">Choose a category</option>{categories.data?.filter(item => item.is_active).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</NativeSelect>}</Field> : null}
        {category.error || programme.error ? <ErrorState message={(category.error || programme.error)!.message} /> : null}
        {failure && !category.error && !programme.error ? <ErrorState message={failure} /> : null}
        <p className="text-sm text-muted">The new item is saved immediately. Save your course draft to keep this selection. Existing names cannot be duplicated.</p>
        <div className="flex flex-wrap justify-end gap-3"><Button type="button" disabled={busy} variant="ghost" onClick={() => setKind(null)}>Cancel</Button><Button type="submit" loading={busy} disabled={name.trim().length < (kind === 'category' ? 2 : 3) || kind === 'programme' && !categoryId}>Create and select</Button></div>
      </form>
    </DialogContent></Dialog>
  </div>
}
