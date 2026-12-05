/** LinkedIn helpers: the brand mark (lucide has no brand icons) and the official
 * "add a certification to your profile" link, which needs no API key. */
import type { SVGProps } from 'react'

export function LinkedInIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden width="1em" height="1em" {...props}>
      <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28ZM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13ZM7.12 20.45H3.56V9h3.56v11.45ZM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0Z" />
    </svg>
  )
}

/** Opens LinkedIn's own "Add licence or certification" form, filled in. */
export function addCertificateToLinkedIn(c: { course_title: string; issued_at: string; verification_code: string }, issuer: string) {
  const issued = new Date(c.issued_at)
  const q = new URLSearchParams({
    startTask: 'CERTIFICATION_NAME',
    name: c.course_title,
    organizationName: issuer,
    issueYear: String(issued.getFullYear()),
    issueMonth: String(issued.getMonth() + 1),
    certUrl: `${location.origin}/verify/${c.verification_code}`,
    certId: c.verification_code,
  })
  return `https://www.linkedin.com/profile/add?${q}`
}
