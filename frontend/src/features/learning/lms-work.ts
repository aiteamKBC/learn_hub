import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

type WireAnswers = components['schemas']['LmsWorkAnswers']
export type WorkMonthly = Omit<Required<components['schemas']['LmsMonthlyAnswers']>, 'claims'> & { claims: Required<components['schemas']['LmsWorkClaim']>[] }
export type WorkAnswers = Omit<WireAnswers, 'monthlyAssignment'> & { monthlyAssignment: WorkMonthly }
export type WorkDocument = Omit<components['schemas']['LmsWorkDocumentOut'], 'answers'> & { answers: WorkAnswers }
export type WorkPage = Omit<components['schemas']['LmsWorkPageOut'], 'documents'> & { documents: WorkDocument[] }
export type WorkFile = components['schemas']['LmsWorkFileOut']

function normaliseDocument(value: components['schemas']['LmsWorkDocumentOut']): WorkDocument {
  const monthly = value.answers.monthlyAssignment
  return { ...value, answers: { ...value.answers, monthlyAssignment: {
    month: '', understood: '', gainedSkills: '', lmsReflection: '', integratedReflection: '', careerImpact: '', jobImpact: '', employerImpact: '', actionPlan: '', epaPreparedness: '',
    plannedReviewed: false, newKnowledge: false, newSkills: false, sharingConsent: false, employerBenefit: false, presentationReviewed: false, meetingKey: '', presentationToken: '',
    ...monthly, timeEntries: monthly?.timeEntries ?? [], evidence: monthly?.evidence ?? [], claims: (monthly?.claims ?? []).map(claim => ({ ...claim, evidenceIds: claim.evidenceIds ?? [] })), slides: monthly?.slides ?? [],
    answerFile: monthly?.answerFile ?? { id: '', name: '' }, uploadedPresentation: monthly?.uploadedPresentation ?? { id: '', name: '' },
  } } }
}

export function useLmsWork(access: string, component: string) {
  return useQuery({ queryKey: ['lms-work', access, component], queryFn: async (): Promise<WorkPage> => { const page = await unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}/work', { params: { path: { access_id: access, component_id: component } } })); return { ...page, documents: page.documents.map(normaliseDocument) } } })
}

export function useLmsWorkSave(access: string, component: string, topic: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsWorkSaveIn']) => unwrap(api.PATCH('/api/v1/learning/lms/{access_id}/components/{component_id}/work/{topic_id}', { params: { path: { access_id: access, component_id: component, topic_id: topic } }, body })).then(normaliseDocument),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['lms-work', access, component] }) })
}

export function useLmsWorkSubmit(access: string, component: string, topic: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (version: number) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/work/{topic_id}/submit', { params: { path: { access_id: access, component_id: component, topic_id: topic } }, body: { expected_version: version } })).then(normaliseDocument),
    onSuccess: () => { for (const key of [['lms-work', access, component], ['lms-player', access], ['my-courses']]) void client.invalidateQueries({ queryKey: key }) } })
}

export function useLmsWorkExport(access: string, component: string, topic: string) {
  return useMutation({ mutationFn: (version: number) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/work/{topic_id}/presentation', { params: { path: { access_id: access, component_id: component, topic_id: topic } }, body: { expected_version: version } })) })
}

export function useLmsWorkUpload(access: string, component: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: async ({ file, purpose }: { file: File; purpose: components['schemas']['LmsWorkUploadIn']['purpose'] }) => {
    const ticket = await unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/work-files', { params: { path: { access_id: access, component_id: component } }, body: { filename: file.name, size_bytes: file.size, purpose } }))
    const body = new FormData()
    body.set('file', file)
    return unwrap(api.POST('/api/v1/learning/lms/{access_id}/work-files/{file_id}/content', {
      params: { path: { access_id: access, file_id: ticket.file.id } },
      body: body as unknown as { file: string }, bodySerializer: value => value as unknown as FormData,
    }))
  }, onSettled: () => void client.invalidateQueries({ queryKey: ['lms-work', access, component] }) })
}

export function useLmsWorkConfirm(access: string, component: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (file: string) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/work-files/{file_id}/confirm', { params: { path: { access_id: access, file_id: file } } })),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['lms-work', access, component] }) })
}

export async function openLmsWorkFile(access: string, file: string) {
  const opened = window.open('about:blank', '_blank')
  if (!opened) throw new Error('Allow the file window, then try opening it again.')
  if (opened) opened.opener = null
  try { const grant = await unwrap(api.GET('/api/v1/learning/lms/{access_id}/work-files/{file_id}/download', { params: { path: { access_id: access, file_id: file } } })); if (opened) opened.location.href = grant.url }
  catch (error) { opened?.close(); throw error }
}

export function useLmsCoachingSlots(access: string, month: string, enabled: boolean) {
  return useInfiniteQuery({ queryKey: ['lms-coaching-slots', access, month], enabled: enabled && /^\d{4}-\d{2}$/.test(month), initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/coaching/slots', { params: { path: { access_id: access }, query: { month, cursor: pageParam } } })), getNextPageParam: data => data.next_cursor ?? undefined })
}

export function useLmsCoachingBookings(access: string) {
  return useQuery({ queryKey: ['lms-coaching-bookings', access], queryFn: () => unwrap(api.GET('/api/v1/learning/lms/{access_id}/coaching/bookings', { params: { path: { access_id: access } } })) })
}

export function useLmsCoachingBook(access: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsCoachingBookIn']) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/coaching/bookings', { params: { path: { access_id: access } }, body })),
    onSuccess: () => { for (const key of [['lms-coaching-bookings', access], ['lms-coaching-slots', access]]) void client.invalidateQueries({ queryKey: key }) } })
}

export function useLmsCoachingCancel(access: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (booking: string) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/coaching/bookings/{booking_id}/cancel', { params: { path: { access_id: access, booking_id: booking } } })),
    onSuccess: () => { for (const key of [['lms-coaching-bookings', access], ['lms-coaching-slots', access]]) void client.invalidateQueries({ queryKey: key }) } })
}
