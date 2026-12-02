import { usePublicSettings } from '@/features/platform/api'
import { cn } from '@/lib/cn'
// a 320px WebP (21 KB) of the 1364px PNG source (1 MB): sharp at 3x for the 36px-high logo
import brandLogo from '@/assets/brand/opt/logo-320.webp'

/** The brand mark (the bird) on its own, for collapsed/compact spots. */
export function LogoMark({ className }: { className?: string }) {
  return <img src={brandLogo} alt="" width={320} height={228} decoding="async" className={cn('h-8 w-auto object-contain', className)} aria-hidden />
}

/** The platform's logo: the uploaded one (console > Settings), or the brand bird. No wordmark. */
export function Logo({ className, inverted: _inverted }: { className?: string; inverted?: boolean }) {
  const { settings } = usePublicSettings()
  const name = settings['general.platform_name'] || 'LearnHub'
  const src = settings['general.logo_url']
  if (src) return <img src={src} alt={name} height={32} decoding="async" className={cn('h-8 w-auto max-w-[160px] object-contain', className)} />
  return <img src={brandLogo} alt={name} width={320} height={228} decoding="async" className={cn('h-9 w-auto object-contain', className)} />
}
