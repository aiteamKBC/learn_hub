import { ArrowRight, BookOpen, Building2, Layers3, Shield, Users } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { switchActor, useWorkspaceActors, useWorkspacePreview } from '@/components/dev/ActorSwitcher'
import { Button } from '@/components/ui/button'
import { Card, CardBody } from '@/components/ui/card'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { toast } from '@/lib/toast'

export function WorkspacesPage() {
  const preview = useWorkspacePreview()
  const actors = useWorkspaceActors()
  const [params] = useSearchParams()
  const [busy, setBusy] = useState<string | null>(null)
  if (preview.loading) return <div className="mx-auto max-w-5xl p-6"><Skeleton className="h-64" /></div>
  if (!preview.enabled || !preview.unlocked) return <div className="mx-auto max-w-xl px-4 py-20"><Card><CardBody><EmptyState icon={<Layers3 />} title="Workspace access needed" body="Open the private workspace link from your team to start. Your normal account access is unchanged." /></CardBody></Card></div>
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
