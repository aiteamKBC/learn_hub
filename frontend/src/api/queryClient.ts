import { QueryCache, QueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { clearNavMemory, setNavOwner } from '@/lib/nav-memory'

import { ApiError } from './client'

/**
 * The app's one data cache (in memory only; nothing is written to the browser's storage).
 *
 * Freshness for every screen: data is shown at once for 60 s without asking the server
 * again (going back to a page is instant); after that it is still shown and refreshed in
 * the background. Results nobody is using are dropped after 5 minutes. Screens that need
 * something else set their own (e.g. live lists that poll, reference data kept longer).
 * Writes never come from the cache: after a save, its mutation invalidates the keys it
 * changed, and price, places and payment are always confirmed by the server.
 */
export const queryClient = new QueryClient({
  // A refresh that fails while older data is on screen: the screen keeps it, and one small
  // passive note says so (a first load that fails shows its own error with "Try again").
  // Screens with their own banner opt out with meta: { ownRefreshError: true }.
  queryCache: new QueryCache({
    onError: (err, query) => {
      if (query.state.data === undefined || query.meta?.ownRefreshError) return
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) return // sign-in and access have their own handling
      toast.warning('Couldn’t refresh. You are seeing the last saved version.', { id: 'refresh-failed', duration: 5000 })
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      // never retry what the server refused on purpose (401/403/404/422)
      retry: (failures, err) => !(err instanceof ApiError && err.status < 500) && failures < 2,
    },
  },
})

/**
 * Someone else signed in on this tab (e.g. the session ran out and a different person
 * logged in, without "Sign out"): forget everything cached for the previous person, and
 * stop their requests still on the way, so no screen can show their data. Signing out
 * and switching company already clear or reset the cache (identity/auth, workspace).
 */
const KEEP = new Set(['me', 'auth-config'])
let lastUserId: string | null | undefined
queryClient.getQueryCache().subscribe((event) => {
  if (event.type !== 'updated' || event.query.queryKey[0] !== 'me' || event.action.type !== 'success') return
  const id = (event.query.state.data as { id?: string } | null | undefined)?.id ?? null
  const before = lastUserId
  lastUserId = id
  setNavOwner(id) // also across reloads: saved scroll positions belong to one person
  if (before && before !== id) {
    const others = { predicate: (q: { queryKey: readonly unknown[] }) => !KEEP.has(String(q.queryKey[0])) }
    void queryClient.cancelQueries(others)
    queryClient.removeQueries(others)
    clearNavMemory() // and the previous person's saved scroll positions
  }
})
