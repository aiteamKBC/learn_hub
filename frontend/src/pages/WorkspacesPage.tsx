import { ArrowRight, BookOpen, Building2, Layers3, Shield, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'

import { activateWorkspace, switchActor, useWorkspaceActors, useWorkspacePreview } from '@/components/dev/ActorSwitcher'
import { Button } from '@/components/ui/button'
import { Card, CardBody } from '@/components/ui/card'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Field, Input } from '@/components/ui/input'
import { toast } from '@/lib/toast'

function WorkspaceAccess({ next, expired }: { next: string | null; expired: boolean }) {
  const [access, setAccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try { await activateWorkspace(access, next) } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not enable workspaces. Try again.')
      setBusy(false)
    } finally { setAccess('') }
  }
  return <div className="mx-auto max-w-xl px-4 py-12"><Card><CardBody className="p-6 sm:p-8">
    <Layers3 className="size-8 text-primary" />
    <h1 className="mt-4 text-2xl font-semibold">Enable workspaces in this browser</h1>
    <p className="mt-3 text-sm text-muted">{expired ? 'Your workspace access has expired. ' : ''}Open your private workspace link in this browser, or paste it below. You can then switch between all nine roles without an email or password.</p>
    <p className="mt-3 text-sm text-muted">Access is separate in Chrome, Edge and private windows, and lasts eight hours. Refreshing this page does not activate it.</p>
    <form className="mt-6 grid gap-4" onSubmit={(event) => void submit(event)}>
      <Field label="Private workspace link or access key" error={error || undefined}>{(props) => <Input {...props} type="password" autoComplete="off" spellCheck={false} value={access} onChange={(event) => setAccess(event.target.value)} required maxLength={2048} />}</Field>
      <Button type="submit" loading={busy} disabled={!access.trim()}>Enable workspaces <ArrowRight /></Button>
    </form>
  </CardBody></Card></div>
}

export function WorkspacesPage() {
  const preview = useWorkspacePreview()
  const actors = useWorkspaceActors()
  const [params] = useSearchParams()
  const [busy, setBusy] = useState<string | null>(null)
  if (preview.loading) return <div className="mx-auto max-w-5xl p-6"><Skeleton className="h-64" /></div>
  if (!preview.enabled) return <div className="mx-auto max-w-xl px-4 py-20"><Card><CardBody><EmptyState icon={<Layers3 />} title="Workspaces are unavailable" body="Workspace preview is not enabled on this site." /></CardBody></Card></div>
  if (!preview.unlocked) return <WorkspaceAccess next={params.get('next')} expired={params.get('access') === 'expired'} />
  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <p className="flex items-center gap-2 text-sm font-semibold text-primary"><Layers3 className="size-4" /> Workspace preview</p>
      <h1 className="mt-3 text-3xl font-semibold tracking-tight">Choose a workspace</h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">Open the area you want to work on. Use Workspace in the top bar to switch roles at any time.</p>
      {actors.isError ? <ErrorState message={actors.error.message} onRetry={() => void actors.refetch()} /> : (
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {actors.isLoading ? Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-48" />) : actors.data?.map((actor) => {
            const Icon = actor.key === 'admin' ? Shield : actor.key.includes('learner') ? BookOpen : actor.key === 'instructor' ? Users : Building2
            return <Card key={actor.key} className="flex flex-col"><CardBody className="flex h-full flex-col gap-3">
              <Icon className="size-6 text-primary" /><h2 className="text-lg font-semibold">{actor.label}</h2>
              <p className="text-sm text-muted">{actor.org_name ?? (actor.key === 'instructor' ? 'Courses, students and teaching' : actor.key === 'admin' ? 'Platform management' : 'Personal learning')}</p>
              <Button className="mt-auto w-full" disabled={!actor.available || !!busy} loading={busy === actor.key} onClick={() => {
                setBusy(actor.key)
                void switchActor(actor.key, params.get('next') ?? undefined).catch((error: Error) => { toast.error(error.message); setBusy(null) })
              }}>{actor.available ? <>Open workspace <ArrowRight /></> : 'Not set up yet'}</Button>
            </CardBody></Card>
          })}
        </div>
      )}
    </main>
  )
}
