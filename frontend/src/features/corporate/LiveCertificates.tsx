import { Award, ExternalLink } from 'lucide-react'
import { useMemo } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { shortDate } from '@/lib/format'
import { Link } from '@/lib/router'

import { type LiveCertificate, liveCertificateLabel, useCompanyLiveCertificates } from './api'

/** Company view: each employee's live certificates, grouped by course then person.
 * Hidden until the first one is issued (after the first paid period's sessions end). */
export function CompanyLiveCertificates() {
  const q = useCompanyLiveCertificates()
  const groups = useMemo(() => {
    const out = new Map<string, Map<string, LiveCertificate[]>>()
    for (const c of q.data ?? []) {
      const course = out.get(c.course_title) ?? new Map<string, LiveCertificate[]>()
      const who = `${c.recipient_name}|${c.employee_email ?? ''}`
      course.set(who, [...(course.get(who) ?? []), c])
      out.set(c.course_title, course)
    }
    return out
  }, [q.data])
  if (!q.data?.length) return null
  return (
    <Card className="animate-reveal">
      <CardHeader title={<span className="flex items-center gap-2"><Award className="size-4 text-primary" aria-hidden /> Live certificates</span>} />
      <p className="px-4 text-sm text-muted sm:px-5">One for each part an employee attended enough of, then a certificate of completion.</p>
      <div className="grid gap-5 p-4 sm:p-5">
        {[...groups].map(([course, people]) => (
          <div key={course}>
            <h3 className="mb-2 text-sm font-semibold">{course}</h3>
            <ul className="stagger grid gap-2">
              {[...people].map(([who, certs]) => {
                const [name, email] = who.split('|')
                const final = certs.find((c) => c.kind === 'final')
                const parts = certs.filter((c) => c.kind === 'part').sort((a, b) => a.part_no - b.part_no)
                return (
                  <li key={who} className="flex flex-wrap items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm">
                    <span className="min-w-0 flex-1">
                      <span className="font-medium">{name}</span>
                      {email ? <span className="block truncate text-xs text-muted">{email}</span> : null}
                    </span>
                    {parts.map((c) => (
                      <Link key={c.id} to={`/verify/${c.verification_code}`} title={`${liveCertificateLabel(c)} · ${shortDate(c.issued_at)}`} aria-label={`${name}: ${liveCertificateLabel(c)}`}>
                        <Badge tone="primary">Part {c.part_no}</Badge>
                      </Link>
                    ))}
                    {final ? (
                      <Button size="sm" variant="soft" asChild>
                        <Link to={`/verify/${final.verification_code}`}>
                          Completed <ExternalLink />
                        </Link>
                      </Button>
                    ) : (
                      <Badge tone="neutral">In progress</Badge>
                    )}
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </div>
    </Card>
  )
}
