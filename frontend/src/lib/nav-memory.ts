/**
 * Where each visit was scrolled to, so Back/Forward (and a reload) land in the same place.
 *
 * One entry per history entry (React Router's `location.key`, which differs for every
 * visit, so two visits to the same list with different filters never share a position)
 * and per scroll area ('window' or an inner panel's name). Kept in sessionStorage: only
 * this tab, gone when it closes. Only numbers are stored, never API data (that stays in
 * the query cache). Cleared when someone signs out, another person signs in, or the
 * company changes, so nothing carries over from the previous context.
 */
const STORE = 'nav-scroll'
const MAX = 200 // keep the newest positions only

let memory: Record<string, number> | null = null

function load(): Record<string, number> {
  if (memory) return memory
  try {
    memory = JSON.parse(sessionStorage.getItem(STORE) ?? '{}') as Record<string, number>
  } catch {
    memory = {}
  }
  return memory
}

let flush = 0
function persist() {
  cancelAnimationFrame(flush)
  flush = requestAnimationFrame(() => {
    try {
      const all = Object.entries(load())
      if (all.length > MAX) memory = Object.fromEntries(all.slice(-MAX))
      sessionStorage.setItem(STORE, JSON.stringify(memory))
    } catch {
      /* private mode or full: positions still work for this page view */
    }
  })
}

export function saveScroll(entry: string, area: string, y: number) {
  const m = load()
  const k = `${entry}|${area}`
  delete m[k] // re-insert so the newest stay at the end
  m[k] = Math.max(0, Math.round(y))
  persist()
}

export function readScroll(entry: string, area: string): number | undefined {
  return load()[`${entry}|${area}`]
}

/** Forget every saved position (sign-out, a different person, a different company). */
export function clearNavMemory() {
  memory = {}
  try {
    sessionStorage.removeItem(STORE)
  } catch {
    /* ignore */
  }
}

/**
 * Whose positions these are. Called with the signed-in person's id (null when signed out)
 * each time it is known; a different person, even after a reload, starts with none.
 */
export function setNavOwner(id: string | null) {
  try {
    const owner = sessionStorage.getItem('nav-owner') ?? ''
    if (owner === (id ?? '')) return
    if (owner || id === null) clearNavMemory()
    sessionStorage.setItem('nav-owner', id ?? '')
  } catch {
    /* private mode: nothing is kept anyway */
  }
}
