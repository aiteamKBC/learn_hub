import { ImagePlus, Loader2 } from 'lucide-react'
import { useId } from 'react'

import { Input, Label } from '@/components/ui/input'
import { toast } from '@/lib/toast'

import { useCoverUpload } from './api'

export function CoverField({ value, onChange, previewUrl }: { value: string; onChange: (url: string) => void; previewUrl?: string }) {
  const upload = useCoverUpload()
  const id = useId()
  return <div className="grid gap-2"><Label htmlFor={id}>Cover image</Label>
    {value ? <img src={previewUrl || value} alt="Current cover preview" className="h-44 w-full rounded-xl border border-border bg-surface-2 object-contain" /> : null}
    <label className="relative flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-border-strong bg-surface-2 p-4 text-sm font-medium hover:border-primary">
      {upload.isPending ? <Loader2 className="size-4 animate-spin" /> : <ImagePlus className="size-4" />}{upload.isPending ? 'Uploading cover…' : 'Choose a public cover image'}
      <input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" disabled={upload.isPending} onChange={(event) => {
        const file = event.target.files?.[0]
        if (!file) return
        if (file.size > 2 * 1024 * 1024) { toast.error('Choose an image no larger than 2 MB'); return }
        upload.mutate(file, { onSuccess: (result) => onChange(result.url), onError: (error: Error) => toast.error(error.message) })
        event.target.value = ''
      }} />
    </label>
    <p className="text-xs text-muted">JPEG, PNG or WebP, up to 2 MB. This cover is used on public catalogue pages.</p>
    <Input id={id} aria-label="Cover image address" value={value} onChange={(e) => onChange(e.target.value)} placeholder="Or paste an HTTPS image address" maxLength={500} />
    {upload.isError ? <p role="alert" className="text-xs text-danger">{upload.error.message}</p> : null}
  </div>
}
