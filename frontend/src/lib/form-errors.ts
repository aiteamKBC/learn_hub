import { ApiError } from '@/api/client'

/**
 * Field messages from a refused save, keyed by field name. Reads the server's 422
 * ("invalid": a list of {loc, msg}) and a ServiceError whose details are {field: message}.
 */
export function fieldErrors(err: unknown): Record<string, string> {
  if (!(err instanceof ApiError)) return {}
  const out: Record<string, string> = {}
  const d = err.details
  if (Array.isArray(d)) {
    for (const x of d as { loc?: unknown[]; msg?: string }[]) {
      const name = x.loc?.[x.loc.length - 1]
      if (typeof name === 'string' && x.msg && !out[name]) out[name] = x.msg.replace(/^Value error, /, '')
    }
  } else if (d && typeof d === 'object') {
    for (const [k, v] of Object.entries(d)) if (typeof v === 'string') out[k] = v
  }
  return out
}
