/** Temporary workspaces use real allowlisted identities and the normal permission checks. */
import { useQuery } from '@tanstack/react-query'
import { Layers3, LogOut } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { csrfToken } from '@/api/client'
import { Menu, MenuContent, MenuItem, MenuLabel, MenuRadioGroup, MenuRadioItem, MenuSeparator, MenuTrigger } from '@/components/ui/menu'
import { usePublicSettings } from '@/features/platform/api'
import { announceSignOut, announceWorkspaceChange } from '@/features/identity/auth'
import { cn } from '@/lib/cn'
import { safeNext } from '@/lib/next'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { setCurrentOrgId, setStaffOrgWorkspace } from '@/lib/workspace'

// Kept for the legacy account menu; actual workspace availability comes from the server.
export const DEV_SWITCH = import.meta.env.DEV
export type WorkspaceActor = { key: string; label: string; org_name: string | null; org_id: string | null; home: string; available: boolean }
type PreviewStatus = { enabled: boolean; unlocked: boolean; actor: string | null; direct_entry?: boolean }
const STATUS = ['workspace-preview', 'status'] as const
const ACTORS = ['workspace-preview', 'actors'] as const

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  if (init?.method && init.method !== 'GET') {
    const csrf = await fetch('/api/v1/identity/csrf', { credentials: 'include', cache: 'no-store' })
    if (!csrf.ok) throw new Error('Could not prepare workspace access. Refresh and try again.')
  }
  const response = await fetch(`/api/v1/dev/${path}`, {
    credentials: 'include', cache: 'no-store', ...init,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken(), ...init?.headers },
  })
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (path !== 'activate' && data?.error?.code === 'workspace_locked') window.location.replace('/workspaces?access=expired')
    throw new Error(data?.error?.message ?? 'Workspace access is unavailable. Open your private workspace link again.')
  }
  return data as T
}

export function useWorkspacePreview() {
  const { settings, isLoading } = usePublicSettings()
  const enabled = settings['workspace.preview_enabled']
  const status = useQuery({ queryKey: STATUS, queryFn: ({ signal }) => call<PreviewStatus>('status', { signal }), enabled, retry: false, retryOnMount: false, staleTime: 15_000, refetchOnWindowFocus: 'always', refetchInterval: 60_000 })
  return { enabled, unlocked: enabled && !status.isError && !!status.data?.unlocked, directEntry: enabled && status.data?.direct_entry === true, actor: status.data?.actor ?? null, loading: isLoading || (enabled && status.isLoading) }
}

/** Direct links choose a fixed demo role; the server still validates its permissions. */
export function workspaceForPath(pathname: string) {
  if (/^\/console(?:\/|$)/.test(pathname)) return 'admin'
  if (/^\/studio(?:\/|$)/.test(pathname)) return 'instructor'
  if (/^\/business(?:\/|$)/.test(pathname)) return 'employer'
  return 'b2c_learner'
}

export function useWorkspaceActors() {
  const preview = useWorkspacePreview()
  return useQuery({ queryKey: ACTORS, queryFn: () => call<WorkspaceActor[]>('actors'), enabled: preview.unlocked, retry: false, retryOnMount: false, staleTime: 30_000 })
}

/** Drop cached data and company context before opening a different identity's workspace. */
export async function switchActor(key: string, next?: string) {
  const actor = await call<WorkspaceActor>('switch', { method: 'POST', body: JSON.stringify({ actor: key }) })
  setStaffOrgWorkspace(null)
  setCurrentOrgId(actor.org_id)
  announceWorkspaceChange()
  const target = next ? safeNext(next) : actor.home
  const url = new URL(target, window.location.origin)
  const allowed = url.origin === window.location.origin && !/^\/(login|signup|workspaces)(\/|$)/.test(url.pathname)
  window.location.assign(allowed ? url.pathname + url.search + url.hash : actor.home)
}

/** The secret arrives in a URL fragment, never in server request logs or referrers. */
export async function activateWorkspace(access: string, next?: string | null) {
  let secret = access.trim()
  if (secret.includes('://') || secret.startsWith('/workspaces') || secret.startsWith('#')) {
    const url = new URL(secret, window.location.origin + '/workspaces')
    if (url.origin !== window.location.origin || url.pathname !== '/workspaces') throw new Error('Use the private workspace link for this site.')
    secret = new URLSearchParams(url.hash.slice(1)).get('workspace-access') ?? ''
  }
  if (!secret || secret.length > 512) throw new Error('Paste your private workspace link or access key.')
  await call<PreviewStatus>('activate', { method: 'POST', body: JSON.stringify({ secret }) })
  // Start a fresh page after the HttpOnly cookie is accepted. An in-flight locked
  // status response must not overwrite activation in another mounted header.
  window.location.replace('/workspaces' + (next ? `?next=${encodeURIComponent(safeNext(next))}` : ''))
}

export function useWorkspaceActivation() {
  const navigate = useNavigate()
  const { hash, search } = useLocation()
  useEffect(() => {
    const secret = new URLSearchParams(window.location.hash.slice(1)).get('workspace-access')
    if (!secret) return
    // Remove the grant from browser history before any asynchronous work.
    window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search)
    void activateWorkspace(secret, new URLSearchParams(search).get('next'))
      .catch((error: Error) => { toast.error(error.message); navigate('/workspaces', { replace: true }) })
  }, [hash, search, navigate])
}

export function ActorSwitcher({ className }: { className?: string }) {
  const preview = useWorkspacePreview()
  const actors = useWorkspaceActors()
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  if (!preview.enabled) return null
  const triggerClassName = cn('inline-flex h-9 max-w-64 items-center gap-2 rounded-full border border-primary/50 bg-primary-soft px-3 text-[13px] font-semibold text-primary-soft-text transition-colors hover:bg-primary/15', className)
  if (!preview.unlocked) return <Link to="/workspaces" className={triggerClassName} aria-label="Open workspaces"><Layers3 className="size-4 shrink-0" /><span>{DEV_SWITCH ? "Account" : "Workspace"}</span></Link>
  const current = actors.data?.find((actor) => actor.key === preview.actor)
  const select = (key: string) => {
    setBusy(true)
    void switchActor(key).catch((error: Error) => { toast.error(error.message); setBusy(false) })
  }
  return (
    <Menu>
      <MenuTrigger className={triggerClassName} aria-label={DEV_SWITCH ? "Switch demo account" : "Switch workspace"}>
        <Layers3 className="size-4 shrink-0" /><span>{DEV_SWITCH ? "Account" : "Workspace"}</span>
        {current ? <span className="hidden truncate border-l border-primary/30 pl-2 sm:inline">{current.label}</span> : null}
      </MenuTrigger>
      <MenuContent className="max-h-[calc(100dvh-32px)] w-64 overflow-y-auto">
        <MenuLabel>{DEV_SWITCH ? "Switch demo account" : "Choose your workspace"}</MenuLabel><MenuSeparator />
        {actors.isLoading ? <p className="px-3 py-2 text-sm text-muted">Loading workspaces…</p> : actors.isError ? <MenuItem onSelect={() => void actors.refetch()}>Could not load. Try again</MenuItem> : (
          <MenuRadioGroup value={preview.actor ?? ''} onValueChange={select}>
            {actors.data?.map((actor) => <MenuRadioItem key={actor.key} value={actor.key} disabled={!actor.available || busy}>
              <span className="grid"><span>{actor.label}</span><span className="truncate text-xs text-muted">{actor.available ? actor.org_name ?? (actor.key === 'admin' ? 'Platform management' : actor.key === 'instructor' ? 'Teaching workspace' : 'Personal learning') : 'Not set up yet'}</span></span>
            </MenuRadioItem>)}
          </MenuRadioGroup>
        )}
        <MenuSeparator />
        {!DEV_SWITCH ? <MenuItem onSelect={() => navigate('/workspaces')}><Layers3 /> All workspaces</MenuItem> : null}
        {!DEV_SWITCH ? <MenuItem disabled={busy} onSelect={() => {
          setBusy(true)
          void call('exit', { method: 'POST' }).then(() => { setStaffOrgWorkspace(null); setCurrentOrgId(null); announceSignOut(); window.location.assign('/') }).catch((error: Error) => { toast.error(error.message); setBusy(false) })
        }}><LogOut /> {preview.directEntry ? 'Leave workspace' : 'Exit workspace preview'}</MenuItem> : null}
      </MenuContent>
    </Menu>
  )
}
