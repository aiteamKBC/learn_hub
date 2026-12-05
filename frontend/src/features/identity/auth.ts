/** Sign-in through django-allauth's headless API (browser client: session cookie + CSRF).
 * https://docs.allauth.org/en/latest/headless/openapi-specification/ */
import { useEffect } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { clearNavMemory } from '@/lib/nav-memory'

import { ApiError, api, csrfToken, unwrap } from '@/api/client'
import { authAlert } from '@/lib/auth-alert'
import { forgetInvite } from '@/lib/next'

const BASE = '/_allauth/browser/v1'
const AUTH_CHANNEL = 'learnhub-auth'
const SIGNED_OUT_EVENT = 'signed-out'
const WORKSPACE_CHANGED_EVENT = 'workspace-changed'
const AUTH_STORAGE_KEY = 'learnhub:auth-event'
// Distinguishes tabs for cache refresh messages; this is not an access credential.
const AUTH_TAB_ID = `${Date.now()}:${Math.random()}`

type AllauthResponse = {
  status: number
  data?: Record<string, unknown> & { flows?: { id: string; is_pending?: boolean }[] }
  meta?: { is_authenticated?: boolean }
  errors?: { message: string; code: string; param?: string }[]
}

let csrfRequest: Promise<void> | null = null

/** Authentication writes can be submitted before the app-level CSRF bootstrap finishes,
 * especially on a phone immediately after opening the page. Ensure the cookie exists and
 * share one in-flight request between simultaneous callers. */
async function ensureCsrf(force = false) {
  if (!force && csrfToken()) return
  if (!csrfRequest) {
    csrfRequest = fetch('/api/v1/identity/csrf', { credentials: 'include', cache: 'no-store' })
      .then((res) => {
        if (!res.ok) throw new Error('Could not prepare secure sign-in. Please try again.')
      })
      .finally(() => {
        csrfRequest = null
      })
  }
  await csrfRequest
}

async function call(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<AllauthResponse> {
  const write = method !== 'GET'
  if (write) await ensureCsrf()
  const send = () =>
    fetch(BASE + path, {
      method,
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken(), ...headers },
      body: body ? JSON.stringify(body) : undefined,
    })
  let res = await send()
  // A stale page can retain an old CSRF cookie after the backend session changes. Refresh
  // it once and repeat the same request instead of making a correct password look invalid.
  if (write && res.status === 403) {
    await ensureCsrf(true)
    res = await send()
  }
                                                                                                                                                                                                                                                          const json = (await res.json().catch(() => ({ status: res.status }))) as AllauthResponse
  return { ...json, status: res.status }
}

export type Me = Awaited<ReturnType<typeof fetchMe>>
const fetchMe = () => unwrap(api.GET('/api/v1/identity/me'))

/** The signed-in person (with their company memberships), or null for visitors. */
export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await fetchMe()
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null
        throw e
      }
    },
    staleTime: 5 * 60_000,
  })
}

/** Keep every open tab honest when one tab signs out. Cookies are shared, but React
 * Query's in-memory user cache is not, so the other tabs must clear theirs too. */
export function useAuthSessionSync() {
  const qc = useQueryClient()

  useEffect(() => {
    let redirecting = false
    const reloadSession = (path: string) => {
      if (redirecting) return
      redirecting = true
      forgetInvite()
      qc.clear()
      clearNavMemory()
      window.location.assign(path)
    }
    const channel = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel(AUTH_CHANNEL)
    const onMessage = (event: MessageEvent<string | { type: string; source: string }>) => {
      if (event.data === SIGNED_OUT_EVENT) reloadSession('/')
      if (typeof event.data === 'object' && event.data?.type === WORKSPACE_CHANGED_EVENT && event.data.source !== AUTH_TAB_ID) reloadSession('/workspaces')
    }
    const onStorage = (event: StorageEvent) => {
      if (event.key === AUTH_STORAGE_KEY && event.newValue === SIGNED_OUT_EVENT) reloadSession('/')
      if (event.key === AUTH_STORAGE_KEY && event.newValue === WORKSPACE_CHANGED_EVENT) reloadSession('/workspaces')
    }
    channel?.addEventListener('message', onMessage)
    window.addEventListener('storage', onStorage)
    return () => {
      channel?.removeEventListener('message', onMessage)
      channel?.close()
      window.removeEventListener('storage', onStorage)
    }
  }, [qc])
}

export function announceSignOut() {
  if (typeof BroadcastChannel !== 'undefined') {
    const channel = new BroadcastChannel(AUTH_CHANNEL)
    channel.postMessage(SIGNED_OUT_EVENT)
    channel.close()
  }
  // Covers browsers where BroadcastChannel is unavailable.
  try {
    localStorage.setItem(AUTH_STORAGE_KEY, SIGNED_OUT_EVENT)
    localStorage.removeItem(AUTH_STORAGE_KEY)
  } catch {
    // Storage can be disabled; BroadcastChannel above is still enough in modern browsers.
  }
}

/** Other tabs share the session cookie and must drop the previous role's cached data. */
export function announceWorkspaceChange() {
  if (typeof BroadcastChannel !== 'undefined') {
    const channel = new BroadcastChannel(AUTH_CHANNEL)
    channel.postMessage({ type: WORKSPACE_CHANGED_EVENT, source: AUTH_TAB_ID })
    channel.close()
  }
  try {
    localStorage.setItem(AUTH_STORAGE_KEY, WORKSPACE_CHANGED_EVENT)
    localStorage.removeItem(AUTH_STORAGE_KEY)
  } catch {
    // BroadcastChannel still covers browsers with unavailable storage.
  }
}

export function useAuthConfig() {
  return useQuery({
    queryKey: ['auth-config'],
    queryFn: async () => (await call('GET', '/config')).data as { socialaccount?: { providers: { id: string; name: string }[] } },
    staleTime: Infinity,
  })
}

export class AuthError extends Error {
  fields: Record<string, string>
  pendingVerification: boolean
  constructor(message: string, fields: Record<string, string> = {}, pendingVerification = false) {
    super(message)
    this.fields = fields
    this.pendingVerification = pendingVerification
  }
}

function raise(r: AllauthResponse): never {
  const fields: Record<string, string> = {}
  for (const e of r.errors ?? []) if (e.param) fields[e.param] = e.message
  const pending = r.status === 401 && !!r.data?.flows?.some((f) => f.id === 'verify_email' && f.is_pending)
  throw new AuthError(
    pending
      ? 'Your email is not confirmed yet. Open the latest LearnHub confirmation email, then return to your invitation. A password reset is only needed if you have forgotten your password.'
      : (r.errors?.[0]?.message ?? 'Something went wrong. Please try again.'),
    fields,
    pending,
  )
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    // On success we resolve with the fresh account so the caller can send each role to its
    // own dashboard (admin → console, instructor → studio, company manager → business).
    mutationFn: async (v: { email: string; password: string }): Promise<Me | 'mfa'> => {
      const r = await call('POST', '/auth/login', { ...v, email: v.email.trim() })
      // 2-step sign-in: the password was right, now the code from the authenticator app
      if (r.status === 401 && r.data?.flows?.some((f) => f.id === 'mfa_authenticate' && f.is_pending)) return 'mfa'
      if (r.status !== 200) raise(r)
      return await fetchMe()
    },
    onSuccess: (r) => {
      if (r === 'mfa') return
      welcome(r)
      // Keep the shared ['me'] cache honest; the caller has already navigated by now.
      void qc.refetchQueries({ queryKey: ['me'], type: 'all' })
    },
    onError: (error) => authAlert({ kind: 'error', title: 'Could not sign you in', text: error instanceof Error ? error.message : 'Check your email and password, then try again.' }),
  })
}

/** Where a signed-in person should land: each role opens its own workspace. */
export function landingForMe(me: Me | null | undefined): string {
  if (!me) return '/learn'
  if (me.is_staff) return '/console'
  if (me.is_instructor) return '/studio'
  if ((me.memberships ?? []).some((m) => ['owner', 'admin', 'manager'].includes(m.role))) return '/business'
  return '/learn'
}

/** The "you're in" popup after any sign-in (password, or the 2-step code). */
function welcome(me?: { full_name?: string | null } | null) {
  const first = me?.full_name?.trim().split(/\s+/)[0]
  authAlert({ kind: 'success', title: first ? `Welcome back, ${first}` : 'Welcome back', text: 'You are signed in.', autoClose: 1800 })
}

/** Second step of sign-in: a 6-digit code from the app, or one of the recovery codes. */
export function useMfaAuthenticate() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (code: string): Promise<Me> => {
      const r = await call('POST', '/auth/2fa/authenticate', { code })
      if (r.status !== 200) raise(r)
      return await fetchMe()
    },
    onSuccess: (r) => {
      welcome(r)
      void qc.refetchQueries({ queryKey: ['me'], type: 'all' })
    },
    onError: (error) => authAlert({ kind: 'error', title: 'That code did not work', text: error instanceof Error ? error.message : 'Check the code and try again.' }),
  })
}

// ---------------------------------------------------------------- 2-step sign-in (account)
export type Totp = { type: 'totp'; created_at: number; last_used_at: number | null }

/** The person's authenticators: whether 2-step sign-in is on, and recovery codes left. */
export function useAuthenticators(enabled = true) {
  return useQuery({
    queryKey: ['mfa', 'authenticators'],
    queryFn: async () => {
      const r = await call('GET', '/account/authenticators')
      if (r.status !== 200) raise(r)
      const list = (r.data as unknown as { type: string; unused_code_count?: number; total_code_count?: number }[]) ?? []
      return { totp: list.some((a) => a.type === 'totp'), recoveryLeft: list.find((a) => a.type === 'recovery_codes')?.unused_code_count ?? null }
    },
    enabled,
  })
}

/** A new secret to add to the authenticator app (only while 2-step sign-in is off). */
export async function startTotp(): Promise<{ secret: string; totp_url: string }> {
  const r = await call('GET', '/account/authenticators/totp')
  const meta = (r as unknown as { meta?: { secret?: string; totp_url?: string } }).meta
  if (r.status === 404 && meta?.secret) return { secret: meta.secret, totp_url: meta.totp_url ?? '' }
  raise(r)
}

/** allauth asks for the password again before security changes. */
export async function reauthenticate(password: string) {
  const r = await call('POST', '/auth/reauthenticate', { password })
  if (r.status !== 200) raise(r)
}

function needsReauth(r: AllauthResponse) {
  return r.status === 401 && !!r.data?.flows?.some((f) => f.id === 'reauthenticate')
}
export class ReauthNeeded extends Error {}

export function useActivateTotp() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (code: string) => {
      const r = await call('POST', '/account/authenticators/totp', { code })
      if (needsReauth(r)) throw new ReauthNeeded('Enter your password to continue.')
      if (r.status !== 200) raise(r)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mfa'] }),
  })
}

export function useDeactivateTotp() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const r = await call('DELETE', '/account/authenticators/totp')
      if (needsReauth(r)) throw new ReauthNeeded('Enter your password to continue.')
      if (r.status !== 200) raise(r)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mfa'] }),
  })
}

/** Recovery codes: shown once after they are made; making new ones replaces the old. */
export async function recoveryCodes(regenerate = false): Promise<string[]> {
  const r = regenerate ? await call('POST', '/account/authenticators/recovery-codes') : await call('GET', '/account/authenticators/recovery-codes')
  if (needsReauth(r)) throw new ReauthNeeded('Enter your password to continue.')
  if (r.status !== 200) raise(r)
  return ((r.data as { unused_codes?: string[] } | undefined)?.unused_codes ?? []) as string[]
}

export function useSignup() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (v: { email: string; password: string; linkedin_url?: string }) => {
      const r = await call('POST', '/auth/signup', v)
      if (r.status === 200) return 'signed-in'
      if (r.status === 401 && r.data?.flows?.some((f) => f.id === 'verify_email')) return 'verify-email'
      raise(r)
    },
    // when sign-up signs the person straight in (no email confirmation required), refetch
    // "me" so the header swaps "Get started" for their profile avatar at once
    onSuccess: (r) => (r === 'signed-in' ? qc.refetchQueries({ queryKey: ['me'], type: 'all' }) : undefined),
  })
}

/** Forgot password: email a reset link. Answers the same whether or not the address has
 * an account (no account probing), so the page always says "check your inbox". */
export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: async (email: string) => {
      const r = await call('POST', '/auth/password/request', { email })
      if (r.status !== 200) raise(r)
    },
  })
}

/** Is the reset link still good? (expired, used or changed links are refused) */
export function useResetKey(key: string) {
  return useQuery({
    queryKey: ['password-reset-key', key],
    queryFn: async () => (await call('GET', '/auth/password/reset', undefined, { 'X-Password-Reset-Key': key })).status === 200,
    retry: false,
    staleTime: Infinity,
  })
}

/** Set the new password from the emailed link. allauth answers 401 when the password was
 * changed but the person still has to log in (we don't sign in from a reset link). */
export function useResetPassword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (v: { key: string; password: string }): Promise<'signed-in' | 'log-in'> => {
      const r = await call('POST', '/auth/password/reset', v)
      if (r.status === 200) return 'signed-in'
      if (r.status === 401) return 'log-in'
      raise(r)
    },
    onSuccess: (r) => (r === 'signed-in' ? qc.refetchQueries({ queryKey: ['me'], type: 'all' }) : undefined),
  })
}

export function useVerifyEmail() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (key: string) => {
      const r = await call('POST', '/auth/email/verify', { key })
      if (r.status !== 200 && r.status !== 401) raise(r)
      return r.status === 200
    },
    // refetch even when no screen is showing the user yet (the sign-in page), so the
    // next page already knows who is signed in
    onSuccess: () => qc.refetchQueries({ queryKey: ['me'], type: 'all' }),
  })
}

export function useLogout() {
  const qc = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: () => call('DELETE', '/auth/session'),
    onSettled: (_r, error) => {
      // an invitation waiting in this browser belongs to whoever was signed in
      forgetInvite()
      announceSignOut()
      // Was a full page reload, which re-downloaded the whole app (seconds in dev). Now:
      // drop every user-scoped query, state plainly that nobody is signed in (so no screen
      // can keep showing the old session), and go home inside the app.
      qc.clear()
      clearNavMemory()
      qc.setQueryData(['me'], null)
      navigate('/', { replace: true })
      if (error) authAlert({ kind: 'error', title: 'Could not sign you out', text: 'Please try again.' })
      else authAlert({ kind: 'signed-out', title: 'You are signed out', text: 'See you again soon.', autoClose: 1800 })
    },
  })
}

/** Google / Microsoft: allauth expects a real form POST so the browser follows the redirect. */
export function providerRedirect(provider: string, next = '/') {
  const form = document.createElement('form')
  form.method = 'POST'
  form.action = `${BASE}/auth/provider/redirect`
  const fields = { provider, process: 'login', callback_url: `${location.origin}/account/provider/callback?next=${encodeURIComponent(next)}`, csrfmiddlewaretoken: csrfToken() }
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement('input')
    input.type = 'hidden'
    input.name = name
    input.value = value
    form.appendChild(input)
  }
  document.body.appendChild(form)
  form.submit()
}

/** Whether the account has a password yet (people who joined with Google or Microsoft may not). */
export function useHasPassword() {
  return useQuery({
    queryKey: ['has-password'],
    queryFn: async () => {
      const r = await call('GET', '/auth/session')
      return (r.data?.user as { has_usable_password?: boolean } | undefined)?.has_usable_password ?? true
    },
    staleTime: 5 * 60_000,
  })
}

export function useChangePassword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (v: { current_password?: string; new_password: string }) => {
      const r = await call('POST', '/account/password/change', v)
      if (r.status !== 200) raise(r)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['has-password'] }),
  })
}

export function useUpdateMe() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { full_name?: string | null; timezone?: string | null; preferred_currency?: string | null; phone?: string | null; country?: string | null; linkedin_url?: string | null }) =>
      unwrap(api.PATCH('/api/v1/identity/me', { body })),
    onSuccess: (me) => qc.setQueryData(['me'], me),
  })
}
