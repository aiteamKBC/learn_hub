import { useEffect, useRef, useState } from 'react'
import { ErrorState } from '@/components/ui/misc'
import { useLmsProgress } from '@/features/learning/lms'
import { toast } from '@/lib/toast'

interface YouTubePlayer { getCurrentTime(): number; getPlayerState(): number; seekTo(seconds: number, allowSeekAhead: boolean): void; destroy(): void }
interface YouTubeOptions { host: string; videoId: string; width: string; height: string; playerVars: Record<string, number | string>; events: { onReady: (event: { target: YouTubePlayer }) => void; onStateChange: (event: { data: number; target: YouTubePlayer }) => void; onError: () => void } }
interface YouTubeApi { Player: new (element: HTMLElement, options: YouTubeOptions) => YouTubePlayer }
declare global { interface Window { YT?: YouTubeApi; onYouTubeIframeAPIReady?: () => void } }
let loading: Promise<YouTubeApi> | undefined

function loadApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT)
  if (!loading) loading = new Promise<YouTubeApi>((resolve, reject) => {
    const previous = window.onYouTubeIframeAPIReady
    const timer = window.setTimeout(() => { loading = undefined; reject(new Error('The video player could not load.')) }, 20000)
    window.onYouTubeIframeAPIReady = () => { previous?.(); window.clearTimeout(timer); if (window.YT) resolve(window.YT) }
    const script = document.createElement('script')
    script.src = 'https://www.youtube.com/iframe_api'
    script.async = true
    script.onerror = () => { window.clearTimeout(timer); loading = undefined; reject(new Error('The video player could not load.')) }
    document.head.append(script)
  })
  return loading
}

export function LmsYouTube({ access, component, videoId, position }: { access: string; component: string; videoId: string; position: number }) {
  const root = useRef<HTMLDivElement>(null)
  const save = useLmsProgress(access, component)
  const saveRef = useRef(save.mutate)
  saveRef.current = save.mutate
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    let player: YouTubePlayer | undefined
    let interval: ReturnType<typeof setInterval> | undefined
    const send = (target: YouTubePlayer, complete = false) => saveRef.current({ position_sec: Math.floor(target.getCurrentTime()), complete, response: null }, { onError: failure => { if (complete) toast.error(failure.message) } })
    void loadApi().then(api => {
      if (!active || !root.current) return
      const mount = document.createElement('div')
      root.current.replaceChildren(mount)
      player = new api.Player(mount, { host: 'https://www.youtube-nocookie.com', videoId, width: '100%', height: '100%', playerVars: { origin: window.location.origin, playsinline: 1, start: position }, events: {
        onReady: event => { if (active) { if (position) event.target.seekTo(position, true); send(event.target) } },
        onStateChange: event => {
          if (!active) return
          if (interval) clearInterval(interval)
          if (event.data === 1) { send(event.target); interval = setInterval(() => { if (event.target.getPlayerState() === 1) send(event.target) }, 15000) }
          else if (event.data === 0) send(event.target, true)
          else if (event.data === 2) send(event.target)
        },
        onError: () => { if (active) setError('This video is temporarily unavailable.') },
      } })
    }).catch(failure => { if (active) setError((failure as Error).message) })
    return () => { active = false; if (interval) clearInterval(interval); player?.destroy() }
  }, [access, component, videoId, position, retry])
  return error ? <ErrorState message={error} onRetry={() => { setError(''); setRetry(value => value + 1) }} /> : <div ref={root} className="aspect-video min-h-52 w-full overflow-hidden rounded-xl bg-black [&_iframe]:h-full [&_iframe]:w-full" />
}
