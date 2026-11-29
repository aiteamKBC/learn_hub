import { Award, QrCode, ShieldCheck } from 'lucide-react'

import { cn } from '@/lib/cn'

import type { CertLayout } from './certificates'

export type PreviewData = {
  layout: CertLayout
  signatory_name: string
  signatory_title: string
  signature_preview_url?: string
  artwork_preview_url?: string
  show_qr_code: boolean
  platform?: string
}

// Warm "paper" palette, fixed so every certificate reads the same across the app. The
// template's accent colour tints the highlights (medal, frame line, seal); the primary
// colour is no longer used for the base look, so the design stays warm whatever is saved.
const PAPER = '#FDF7EE'
const FRAME = '#E7C08D'
const HEADING = '#8A5A34'
const MUTED = '#6B5B52'
const INK = '#2A2320'

/**
 * The certificate drawn in the browser from the same layout the PDF renderer reads
 * (wording, what is shown, the accent colour), with sample learner details. A4 landscape
 * proportions; it scales with its container so it fits a phone. Kept visually in step with
 * apps/learning/certificate_pdf.py so the preview matches the downloaded PDF.
 */
export function CertificatePreview({ data, className }: { data: PreviewData; className?: string }) {
  const { layout: l } = data
  const artwork = data.artwork_preview_url
  return (
    <div
      role="img"
      aria-label={`Certificate preview: ${l.heading} for Sara Mahmoud, Advanced React Development`}
      className={cn('@container relative aspect-[297/210] w-full overflow-hidden rounded-md shadow-sm ring-1 ring-black/5', className)}
      style={{ ['--a' as string]: l.accent, background: artwork ? undefined : PAPER, ...(artwork ? { backgroundImage: `url("${artwork}")`, backgroundSize: '100% 100%' } : {}) }}
    >
      {!artwork ? (
        <>
          {/* soft tan rings bleeding off the corners */}
          <span aria-hidden className="absolute -top-[13%] -left-[9%] size-[30cqw] rounded-full border-[2.4cqw] border-[#E7C08D]/25" />
          <span aria-hidden className="absolute -right-[8%] -bottom-[15%] size-[34cqw] rounded-full border-[2.8cqw] border-[#E7C08D]/25" />
          {/* warm double frame */}
          <span aria-hidden className="absolute inset-[3.5%] rounded-[2.4cqw]" style={{ border: '0.5cqw solid', borderColor: FRAME }} />
          <span aria-hidden className="absolute inset-[5%] rounded-[1.8cqw] border" style={{ borderColor: 'color-mix(in srgb, var(--a) 55%, transparent)' }} />
        </>
      ) : null}

      <div className="absolute inset-x-[11%] top-[7.5%] flex flex-col items-center text-center">
        {l.show_platform ? <p className="text-[2.5cqw] font-extrabold tracking-[0.22em] text-[var(--a)] uppercase">{data.platform ?? 'LearnHub'}</p> : null}
        <Award aria-hidden className="mt-[1.4cqw] size-[7.5cqw] text-[var(--a)]" strokeWidth={1.7} />
        <p className="mt-[1cqw] text-[2.3cqw] font-semibold tracking-[0.24em] uppercase" style={{ color: HEADING }}>{l.heading}</p>
        <p className="mt-[1.6cqw] text-[1.85cqw]" style={{ color: MUTED }}>{l.intro}</p>
        <p className="mt-[0.9cqw] font-serif text-[5cqw] leading-tight font-bold" style={{ color: INK }}>Sara Mahmoud</p>
        <p className="mt-[1.1cqw] text-[1.85cqw]" style={{ color: MUTED }}>{l.completion}</p>
        <p className="mt-[0.7cqw] line-clamp-2 text-[3.2cqw] leading-tight font-bold" style={{ color: INK }}>Advanced React Development</p>
        <p className="mt-[1.1cqw] text-[1.55cqw]" style={{ color: MUTED }}>
          Issued 31 October 2026{l.show_cpd ? ' · 6 CPD hours' : ''}
          {l.show_instructor ? ' · Instructor: Omar Khaled' : ''}
        </p>
      </div>

      {data.signatory_name ? (
        <div className="absolute bottom-[11%] left-[12%] w-[25%] text-left">
          {data.signature_preview_url ? (
            <img src={data.signature_preview_url} alt="" className="mb-[0.5cqw] h-[6cqw] w-auto object-contain" />
          ) : (
            <p className="mb-[0.5cqw] truncate font-serif text-[3cqw] text-[var(--a)] italic">{data.signatory_name}</p>
          )}
          <span className="block h-px" style={{ background: '#B8A38E' }} />
          <p className="mt-[0.8cqw] truncate text-[1.8cqw] font-bold" style={{ color: INK }}>{data.signatory_name}</p>
          <p className="truncate text-[1.6cqw]" style={{ color: MUTED }}>{data.signatory_title}</p>
        </div>
      ) : null}

      {l.show_seal ? (
        <span
          aria-hidden
          className="absolute bottom-[11%] left-1/2 flex size-[9cqw] -translate-x-1/2 items-center justify-center rounded-full text-[var(--a)]"
          style={{ border: '0.4cqw solid color-mix(in srgb, var(--a) 45%, transparent)', background: 'color-mix(in srgb, var(--a) 10%, transparent)' }}
        >
          <ShieldCheck className="size-[5cqw]" strokeWidth={1.8} />
        </span>
      ) : null}

      {data.show_qr_code ? <QrCode aria-hidden className="absolute right-[10%] bottom-[10.5%] size-[8cqw]" strokeWidth={1.25} style={{ color: INK }} /> : null}
    </div>
  )
}
