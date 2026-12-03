import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input, NativeSelect } from '@/components/ui/input'
import { useReviewEditor, useReviewFiles, useReviewUpload } from '@/features/console/lms-review'
import { toast } from '@/lib/toast'

export function LmsMaterialsEditor({ source, component, version, disabled }: { source: string; component: string; version: number; disabled: boolean }) {
  const [open, setOpen] = useState(false)
  const [replace, setReplace] = useState('')
  const query = useReviewEditor(source, component, open)
  const upload = useReviewUpload(source, component)
  const files = useReviewFiles(source, component)
  const busy = disabled || upload.isPending || files.isPending
  return <details className="rounded-xl border border-border p-4" onToggle={event => setOpen(event.currentTarget.open)}><summary className="cursor-pointer font-medium">Activity files · add or replace here</summary><div className="mt-4 grid gap-4">
    <p className="text-sm text-muted">Files you upload stay private in LearnHub. The LMS originals remain at their source.</p>
    {query.error ? <p role="alert">{query.error.message}</p> : null}
    {query.data?.assets.map(asset => <div key={asset.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-2 p-3"><span>{asset.filename || asset.kind.replaceAll('_', ' ')} · {asset.origin === 'local' ? 'LearnHub upload' : 'LMS source'}</span><Button type="button" variant="ghost" disabled={busy} onClick={() => files.mutate({ expected_version: version, asset_id: asset.id, operation: 'remove' }, { onError: error => toast.error(error.message), onSuccess: () => toast.success('Resource removed from this draft') })}>Remove here</Button></div>)}
    <label className="grid gap-2 font-medium">Upload action<NativeSelect aria-label="Upload action" disabled={busy} value={replace} onChange={event => setReplace(event.target.value)}><option value="">Add another resource</option>{query.data?.assets.map((asset, index) => <option key={asset.id} value={asset.id}>Replace {asset.filename || `${asset.kind} ${index + 1}`}</option>)}</NativeSelect></label>
    <label className="grid gap-2 font-medium">Choose material · up to 50 MB<Input aria-label="Upload activity material" type="file" disabled={busy || !query.data} accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.mp4,.mp3,.wav" onChange={event => { const file = event.target.files?.[0]; if (file) upload.mutate({ file, version, replace }, { onSuccess: () => { setReplace(''); toast.success('Private material saved to draft') }, onError: error => toast.error(error.message) }); event.target.value = '' }} /></label>
    {upload.isPending ? <p role="status">Uploading and validating material…</p> : null}
    <Button type="button" className="justify-self-start" variant="ghost" disabled={busy} onClick={() => files.mutate({ expected_version: version, asset_id: '', operation: 'restore_source' }, { onSuccess: () => { setReplace(''); toast.success('Original activity resources restored in draft') }, onError: error => toast.error(error.message) })}>Restore original resources</Button>
  </div></details>
}
