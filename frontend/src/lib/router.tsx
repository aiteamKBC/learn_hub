/**
 * App-wide router helpers. Keep navigation on React Router's stable path instead of
 * forcing the browser View Transitions API: some Chromium builds can crash their
 * renderer while snapshotting our media-heavy pages (STATUS_BREAKPOINT).
 * Links prefetch their page's code on hover, focus or touch (see `lib/prefetch`).
 */
import { forwardRef, useCallback, useRef } from 'react'
import {
  Link as RRLink,
  type LinkProps,
  NavLink as RRNavLink,
  type NavigateOptions,
  type NavLinkProps,
  type To,
  useLocation,
  useNavigate as useRRNavigate,
} from 'react-router-dom'

import { prefetch } from './prefetch'

type Warm = Pick<LinkProps, 'onMouseEnter' | 'onFocus' | 'onTouchStart'> & { to: To; reloadDocument?: boolean }

function warm<P extends Warm>(props: P): P {
  if (props.reloadDocument) return props
  const go = () => prefetch(props.to)
  return {
    ...props,
    onMouseEnter: (e: React.MouseEvent<HTMLAnchorElement>) => (go(), props.onMouseEnter?.(e)),
    onFocus: (e: React.FocusEvent<HTMLAnchorElement>) => (go(), props.onFocus?.(e)),
    onTouchStart: (e: React.TouchEvent<HTMLAnchorElement>) => (go(), props.onTouchStart?.(e)),
  }
}

/**
 * Where a visit came from inside the app ({ from: "/path?query" }), set on every in-app
 * link and navigate(). `BackLink` uses it to go back to exactly that list (same filters,
 * same scroll) instead of guessing from the browser's history, which may hold other sites.
 */
export type FromState = { from?: string; fromIdx?: number }

/** Only paths inside this app are trusted as "where you came from". */
export const isAppPath = (p: unknown): p is string => typeof p === 'string' && /^\/(?![/\\])/.test(p)

function withFrom(state: unknown, from: string) {
  if (state !== undefined && (state === null || typeof state !== 'object')) return state
  // the router numbers history entries (history.state.idx): BackLink uses it to step back exactly
  const fromIdx = (window.history.state as { idx?: number } | null)?.idx
  return { from, fromIdx, ...(state as object | undefined) }
}

export const Link = forwardRef<HTMLAnchorElement, LinkProps>(function Link(props, ref) {
  const { pathname, search } = useLocation()
  return <RRLink ref={ref} {...warm(props)} state={props.reloadDocument ? props.state : withFrom(props.state, pathname + search)} />
})

export const NavLink = forwardRef<HTMLAnchorElement, NavLinkProps>(function NavLink(props, ref) {
  const { pathname, search } = useLocation()
  return <RRNavLink ref={ref} {...warm(props)} state={props.reloadDocument ? props.state : withFrom(props.state, pathname + search)} />
})

// eslint-disable-next-line react/only-export-components
export function useNavigate() {
  const navigate = useRRNavigate()
  const { pathname, search } = useLocation()
  // a ref, so the function stays the same between pages (effects that list it don't re-run)
  const here = useRef('')
  here.current = pathname + search
  return useCallback(
    (to: To | number, options?: NavigateOptions) =>
      typeof to === 'number' ? navigate(to) : navigate(to, { ...options, state: withFrom(options?.state, here.current) }),
    [navigate],
  )
}
