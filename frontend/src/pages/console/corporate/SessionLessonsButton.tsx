/**
 * Console > Live intakes > Sessions: link a session to the recorded lessons that cover it.
 * Someone who joins the intake after the session can watch those lessons instead, and
 * finishing them counts as attending the session for certificates.
 */
import { Film } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/dialog'
import { Checkbox } from '@/components/ui/switch'
import { useCnCohortLessons, useCnSetSessionLessons } from '@/features/corporate/console'
import { QueryBlock } from '@/features/corporate/ui'
import { toast } from '@/lib/toast'

type Props = { cohortId: string; sessionId: string; label: string; linked: string[] }

export function SessionLessonsButton({ cohortId, sessionId, label, linked }: Props) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)} aria-label={`Recorded lessons for ${label}`}>
        <Film /> {linked.length ? `${linked.length} lesson${linked.length === 1 ? '' : 's'}` : 'Link lessons'}
      </Button>
      {open ? (
        <DialogContent title={`Recorded lessons: ${label}`} description="Pick the lessons that cover this session. People who join the intake after it can watch them, and finishing them counts as attending." className="max-w-xl">
          <Picker cohortId={cohortId} sessionId={sessionId} linked={linked} onDone={() => setOpen(false)} />
        </DialogContent>
      ) : null}
    </Dialog>
  )
}

function Picker({ cohortId, sessionId, linked, onDone }: { cohortId: string; sessionId: string; linked: string[]; onDone: () => void }) {
  const q = useCnCohortLessons(cohortId)
  const save = useCnSetSessionLessons()
  const [picked, setPicked] = useState<string[]>(linked)
  const toggle = (key: string, on: boolean) => setPicked((all) => (on ? [...all, key] : all.filter((k) => k !== key)))
  const submit = () =>
    save.mutate(
      { id: sessionId, keys: picked },
      { onSuccess: () => (toast.success('Lessons saved.'), onDone()), onError: (e) => toast.error((e as Error).message) },
    )
  return (
    <div className="grid gap-4">
      <QueryBlock query={q} rows={4} empty={{ icon: <Film />, title: 'No recorded lessons', body: 'This course has no published lessons yet.' }}>
        {(rows) => (
          <ul className="stagger grid max-h-80 gap-1 overflow-y-auto pr-1">
            {rows.map((l, i) => {
              const id = `sl-${l.key}`
              const heading = i === 0 || rows[i - 1].section !== l.section
              return (
                <li key={l.key}>
                  {heading ? <p className="mt-2 mb-1 text-xs font-semibold text-muted uppercase">{l.section}</p> : null}
                  <label htmlFor={id} className="flex cursor-pointer items-center gap-3 rounded-lg px-2 py-1.5 text-sm hover:bg-surface-2">
                    <Checkbox id={id} checked={picked.includes(l.key)} onCheckedChange={(v) => toggle(l.key, v === true)} />
                    <span className="min-w-0 flex-1 truncate">{l.title}</span>
                    {l.duration_sec ? <span className="text-xs text-muted tabular">{Math.round(l.duration_sec / 60)} min</span> : null}
                  </label>
                </li>
              )
            })}
          </ul>
        )}
      </QueryBlock>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs text-muted" aria-live="polite">
          {picked.length} selected
        </span>
        <span className="flex gap-2">
          <DialogClose asChild>
            <Button type="button" variant="secondary">
              Cancel
            </Button>
          </DialogClose>
          <Button onClick={submit} loading={save.isPending} loadingText="Saving…">
            Save
          </Button>
        </span>
      </div>
    </div>
  )
}
