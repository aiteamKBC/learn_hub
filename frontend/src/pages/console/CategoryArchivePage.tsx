import { Archive, ArrowLeft, RotateCcw, Trash2 } from 'lucide-react'
import { useState } from 'react'

import { categoryDescription } from '@/components/catalog/CategoryCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { type ArchivedCategory, useCategoryArchive, useDeleteArchivedCategory, useRestoreCategory } from '@/features/console/courses'
import { ConfirmDialog } from '@/features/console/ui'
import { shortDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

export function CategoryArchivePage() {
  const archive = useCategoryArchive()
  const restore = useRestoreCategory()
  const remove = useDeleteArchivedCategory()
  const [deleting, setDeleting] = useState<ArchivedCategory | null>(null)
  const busy = restore.isPending || remove.isPending
  const restoreCategory = (id: string) => restore.mutate(id, {
    onSuccess: () => toast.success('Category restored'), onError: (error: Error) => toast.error(error.message),
  })
  return <>
    <PageHeader title="Category archive" description="Restore archived categories or delete empty ones. Courses and their learner access stay unchanged." actions={<Button asChild variant="secondary"><Link to="/console/courses?tab=categories"><ArrowLeft /> Back to categories</Link></Button>} />
    <p className="mb-5 text-sm text-muted">Restoring keeps the previous visibility setting and places the category at the end of its group. Restore a parent category before its subcategories.</p>
    {archive.isLoading ? <Skeleton className="h-64" /> : archive.isError ? <ErrorState message={archive.error.message} onRetry={() => void archive.refetch()} /> : !archive.data?.length ? (
      <Card><EmptyState icon={<Archive />} title="No archived categories" body="Use Archive next to a category in Course management to move it here." action={<Button asChild><Link to="/console/courses?tab=categories">Open categories</Link></Button>} /></Card>
    ) : <Card className="animate-reveal overflow-hidden"><div className="overflow-x-auto"><Table>
      <thead><tr><Th>Category</Th><Th>Archived</Th><Th>Courses</Th><Th className="text-right">Actions</Th></tr></thead>
      <tbody className="stagger">{archive.data.map((category) => <Tr key={category.id}>
        <Td><p className="font-medium">{category.name}</p>{categoryDescription(category) ? <p className="mt-1 max-w-sm text-sm text-muted">{categoryDescription(category)}</p> : null}{category.parent_name ? <p className="mt-1 text-xs text-muted">Inside {category.parent_name}</p> : null}{!category.is_active ? <Badge className="mt-2">Previously hidden</Badge> : null}</Td>
        <Td className="whitespace-nowrap text-sm text-muted">{shortDate(category.archived_at)}</Td>
        <Td className="tabular">{category.course_count}</Td>
        <Td><div className="flex flex-wrap justify-end gap-2"><Button size="sm" variant="secondary" disabled={busy || !category.can_restore} title={category.restore_blocked_reason || undefined} loading={restore.isPending && restore.variables === category.id} onClick={() => restoreCategory(category.id)}><RotateCcw /> Restore</Button><Button size="sm" variant="ghost" className="text-danger" disabled={busy || !category.can_delete} title={category.delete_blocked_reason || undefined} onClick={() => setDeleting(category)}><Trash2 /> Delete</Button></div>{category.delete_blocked_reason ? <p className="mt-2 max-w-xs text-right text-xs text-muted">{category.delete_blocked_reason}</p> : null}{category.restore_blocked_reason ? <p className="mt-2 max-w-xs text-right text-xs text-muted">{category.restore_blocked_reason}</p> : null}</Td>
      </Tr>)}</tbody>
    </Table></div></Card>}
    <ConfirmDialog open={!!deleting} onOpenChange={(open) => !open && setDeleting(null)} title={`Delete ${deleting?.name ?? 'category'}?`} body="This removes the empty category from the archive. Categories with linked courses or subcategories cannot be deleted." confirmLabel="Delete category" phrase="DELETE" loading={remove.isPending} onConfirm={() => {
      if (!deleting) return
      remove.mutate(deleting.id, { onSuccess: () => { toast.success('Category deleted'); setDeleting(null) }, onError: (error: Error) => toast.error(error.message) })
    }} />
  </>
}
