import { useLocation } from 'react-router-dom'

import { useMe } from '@/features/identity/auth'
import { useNavigate } from '@/lib/router'
import { scrollToAnchor, smoothScrollTo } from '@/lib/smooth-scroll'

/** Home-page sections the top navigation jumps to. */
export type HomeSection = 'courses' | 'sales' | 'new' | 'instructors' | 'membership'

/**
 * One place for "go to a home-page section", shared by every header and menu so they all
 * behave the same. On the home page it jumps straight to the section (no drawn-out scroll);
 * from any other page it opens the home page, which then jumps to the section.
 */
export function useHomeSection() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { data: me } = useMe()
  const isHome = pathname === '/'

  const goSection = (id: HomeSection) => {
    // Company members don't get the membership section on the home page, so "Plans"
    // opens the plans page for them instead of pointing at a section that isn't there.
    if (id === 'membership' && !!me?.memberships.length) {
      navigate('/plans')
      return
    }
    if (isHome) {
      scrollToAnchor(id, true)
      window.history.replaceState(null, '', `/#${id}`)
    } else {
      navigate(`/#${id}`)
    }
  }

  /** The logo: back to the top of the home page (the hero). */
  const goTop = () => {
    if (isHome) {
      smoothScrollTo(0, 0, true)
      window.history.replaceState(null, '', '/')
    } else {
      navigate('/')
    }
  }

  /** Props for an `<a>` that goes to a section: a real href, handled in-app. */
  const sectionLink = (id: HomeSection) => ({
    href: `/#${id}`,
    onClick: (e: React.MouseEvent) => {
      e.preventDefault()
      goSection(id)
    },
  })

  return { isHome, goSection, goTop, sectionLink }
}
