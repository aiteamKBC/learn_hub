import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

const fetchProgrammes = (category = '', featured = false) => unwrap(api.GET('/api/v1/catalog/programmes', { params: { query: { category, featured, limit: 60 } } }))
export type ProgrammeCardData = Awaited<ReturnType<typeof fetchProgrammes>>['items'][number]
export const useProgrammes = (category = '', featured = false) => useQuery({ queryKey: ['catalogue', 'programmes', category, featured], queryFn: () => fetchProgrammes(category, featured) })
export const useProgramme = (slug: string) => useQuery({ queryKey: ['catalogue', 'programme', slug], queryFn: () => unwrap(api.GET('/api/v1/catalog/programmes/{slug}', { params: { path: { slug } } })) })
export const useCategoryPage = (slug: string) => useQuery({ queryKey: ['catalogue', 'category', slug], queryFn: () => unwrap(api.GET('/api/v1/catalog/categories/{slug}', { params: { path: { slug } } })) })

const fetchEntries = () => unwrap(api.GET('/api/v1/console/catalogue-entries', { params: { query: { limit: 100 } } }))
export type CatalogueEntry = Awaited<ReturnType<typeof fetchEntries>>['items'][number]
export type EntryWrite = components['schemas']['ConsoleCatalogueEntryWrite']
export type ProgrammeWrite = components['schemas']['ConsoleProgrammeWrite']
export type ProgrammeModuleWrite = components['schemas']['ConsoleProgrammeModuleIn']
export const useCatalogueEntries = () => useQuery({ queryKey: ['console', 'catalogue-entries'], queryFn: fetchEntries })
async function fetchConsoleProgrammes(signal: AbortSignal) {
  const first = await unwrap(api.GET('/api/v1/console/programmes', { signal, params: { query: { limit: 100 } } }))
  const items = [...first.items], seen = new Set<string>()
  let cursor = first.next_cursor
  while (cursor) {
    if (seen.has(cursor)) throw new Error('The programme list changed. Please reload it.')
    seen.add(cursor)
    const page = await unwrap(api.GET('/api/v1/console/programmes', { signal, params: { query: { limit: 100, cursor } } }))
    items.push(...page.items); cursor = page.next_cursor
  }
  return { items, next_cursor: null }
}
export const useConsoleProgrammes = () => useQuery({ queryKey: ['console', 'programmes'], queryFn: ({ signal }) => fetchConsoleProgrammes(signal) })
export const useConsoleProgramme = (id: string) => useQuery({ queryKey: ['console', 'programme', id], enabled: !!id, queryFn: () => unwrap(api.GET('/api/v1/console/programmes/{programme_id}', { params: { path: { programme_id: id } } })) })

function useChanged() {
  const qc = useQueryClient()
  return () => {
    for (const key of [['catalogue'], ['categories'], ['courses'], ['course'], ['catalog-stats'], ['console', 'programmes'], ['console', 'programme'], ['console', 'catalogue-entries'], ['console', 'courses'], ['console', 'categories']]) void qc.invalidateQueries({ queryKey: key })
  }
}

export function useSaveEntry() {
  const changed = useChanged()
  return useMutation({ mutationFn: async ({ id, body }: { id?: string; body: EntryWrite }) => {
    if (id) await unwrap(api.PATCH('/api/v1/console/catalogue-entries/{entry_id}', { params: { path: { entry_id: id } }, body }))
    else await unwrap(api.POST('/api/v1/console/catalogue-entries', { body }))
  }, onSuccess: changed })
}

export function useSaveProgramme() {
  const changed = useChanged()
  return useMutation({ mutationFn: async ({ id, body }: { id?: string; body: ProgrammeWrite }) => {
    if (id) { await unwrap(api.PATCH('/api/v1/console/programmes/{programme_id}', { params: { path: { programme_id: id } }, body })); return { id } }
    return unwrap(api.POST('/api/v1/console/programmes', { body }))
  }, onSuccess: changed })
}

export function useCoverUpload() {
  return useMutation({ mutationFn: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    form.append('alt', 'Public catalogue cover')
    return unwrap(api.POST('/api/v1/console/catalogue-images', {
      body: form as unknown as { file: string; alt?: string }, bodySerializer: (body) => body as unknown as FormData,
    }))
  } })
}
