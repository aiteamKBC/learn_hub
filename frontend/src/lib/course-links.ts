import { createContext, useContext } from 'react'

/** Where course pages open and whether pages render inside the sidebar layout.
 *  Outside it (the home page) courses open at /courses; inside it a signed-in learner
 *  browses at /learn/browse, a guest at /courses. */
type CourseLinks = { base: string; inWorkspace: boolean }

const CourseLinksContext = createContext<CourseLinks>({ base: '/courses', inWorkspace: false })

export const CourseLinksProvider = CourseLinksContext.Provider

export function useCourseBase() {
  return useContext(CourseLinksContext).base
}

/** True when the page renders inside the sidebar layout, which already supplies the
 *  artwork, background and page padding. */
export function useInWorkspace() {
  return useContext(CourseLinksContext).inWorkspace
}
