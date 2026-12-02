/**
 * Selective page prefetch. Every page is a lazy chunk, so the first click on a link used
 * to wait for that chunk before anything changed. Links now ask for the chunk when the
 * pointer rests on them or they get keyboard focus, so it is usually ready by the click.
 * Only the code of the page behind that one link loads: no data, no videos, no other pages.
 */
import { Children, type ComponentType, isValidElement, lazy as reactLazy, type ReactNode } from 'react'
import { matchRoutes, type RouteObject, type To } from 'react-router-dom'

type Preloadable = { preload?: () => void }

/** Same as React's `lazy`, plus `preload()` that starts the download early (once). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function lazy<T extends ComponentType<any>>(load: () => Promise<{ default: T }>) {
  let started: Promise<{ default: T }> | null = null
  const once = () => (started ??= load().catch((e) => ((started = null), Promise.reject(e))))
  const C = reactLazy(once) as ReturnType<typeof reactLazy<T>> & Preloadable
  C.preload = () => void once().catch(() => undefined)
  return C
}

let routes: RouteObject[] = []
const done = new Set<string>()

export function setPrefetchRoutes(r: RouteObject[]) {
  routes = r
}

/** Find lazy pages inside a route element (they sit under Suspense and guards). */
function preloadIn(node: ReactNode, depth = 0) {
  if (depth > 6 || !isValidElement(node)) return
  const type = node.type as Preloadable
  if (typeof type === 'object' || typeof type === 'function') type.preload?.()
  Children.forEach((node.props as { children?: ReactNode }).children, (c) => preloadIn(c, depth + 1))
}

export function prefetch(to: To) {
  const path = typeof to === 'string' ? to : to.pathname
  if (!path || !path.startsWith('/')) return
  const pathname = path.split(/[?#]/)[0]
  if (done.has(pathname)) return
  done.add(pathname)
  for (const m of matchRoutes(routes, pathname) ?? []) preloadIn(m.route.element)
}
