import { Pause, Play, RotateCcw, RotateCw, Volume2, VolumeX } from 'lucide-react'
import { type ComponentProps, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'

const clock = (value: number) => `${Math.floor(value / 60).toString().padStart(2, '0')}:${Math.floor(value % 60).toString().padStart(2, '0')}`
const bars = Array.from({ length: 76 }, (_, i) => 24 + Math.abs(Math.sin(i * 1.83) * Math.cos(i * 0.37)) * 76)

export function CourseAudio({ heading = 'Listen and learn', refreshSource, ...props }: ComponentProps<'audio'> & { heading?: string; refreshSource?: () => void }) {
  const audio = useRef<HTMLAudioElement>(null)
  const retried = useRef(false)
  const position = useRef(0)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [length, setLength] = useState(0)
  const [speed, setSpeed] = useState(1)
  const [volume, setVolume] = useState(1)
  const [muted, setMuted] = useState(false)
  const [error, setError] = useState('')
  const seek = (seconds: number) => { const media = audio.current; if (media && Number.isFinite(media.duration)) { media.currentTime = Math.max(0, Math.min(media.duration, seconds)); setTime(media.currentTime) } }
  const play = () => { const media = audio.current; if (!media) return; if (!media.paused) media.pause(); else { setError(''); void media.play().catch(() => setError('Audio could not start. Refresh the audio and try again.')) } }
  return <section className="course-audio-player" aria-label={`Audio player: ${heading}`}>
    <audio {...props} ref={audio} preload={props.preload ?? 'metadata'} className="sr-only" onLoadedMetadata={event => { if (position.current) event.currentTarget.currentTime = position.current; props.onLoadedMetadata?.(event); setLength(Number.isFinite(event.currentTarget.duration) ? event.currentTarget.duration : 0); setTime(event.currentTarget.currentTime); setError('') }} onTimeUpdate={event => { if (!event.currentTarget.readyState) return; position.current = event.currentTarget.currentTime; setTime(position.current); props.onTimeUpdate?.(event) }} onPlay={event => { setPlaying(true); props.onPlay?.(event) }} onPause={event => { setPlaying(false); props.onPause?.(event) }} onEnded={event => { setPlaying(false); props.onEnded?.(event) }} onRateChange={event => { setSpeed(event.currentTarget.playbackRate); props.onRateChange?.(event) }} onVolumeChange={event => { setVolume(event.currentTarget.volume); setMuted(event.currentTarget.muted); props.onVolumeChange?.(event) }} onError={event => { setError('Audio is unavailable. Refresh the audio to try again.'); props.onError?.(event); if (!retried.current && refreshSource) { retried.current = true; refreshSource() } }} />
    <div className="course-audio-artwork"><p className="course-audio-eyebrow">Podcast</p><h3>{heading}</h3>
      <div className="course-audio-wave"><div aria-hidden="true">{bars.map((height, i) => <span key={i} className={length > 0 && i / bars.length <= time / length ? 'is-played' : undefined} style={{ height: `${height}%` }} />)}</div><input aria-label="Playback position" aria-valuetext={clock(time)} type="range" min={0} max={length || 100} step={0.1} value={time} disabled={!length} onChange={event => seek(Number(event.target.value))} /></div>
      <div className="course-audio-times"><output>{clock(time)}</output><span>{length ? clock(length) : 'Length loads on play'}</span></div>
    </div>
    <div className="course-audio-controls"><div className="course-audio-transport"><Button variant="secondary" aria-label="Back 15 seconds" onClick={() => seek(time - 15)}><RotateCcw /><span>15s</span></Button><Button className="course-audio-play" aria-label={playing ? 'Pause' : 'Play'} onClick={play}>{playing ? <Pause /> : <Play />}</Button><Button variant="secondary" aria-label="Forward 15 seconds" onClick={() => seek(time + 15)}><span>15s</span><RotateCw /></Button></div>
      <div className="course-audio-options"><div role="group" aria-label="Playback speed"><span>Speed</span>{[0.75, 1, 1.25, 1.5, 2].map(rate => <button type="button" key={rate} aria-label={rate === 1 ? 'Normal speed' : `${rate} times speed`} aria-pressed={speed === rate} onClick={() => { if (audio.current) audio.current.playbackRate = rate }}>{rate}×</button>)}</div><div className="course-audio-volume"><Button variant="ghost" size="icon-sm" aria-label={muted ? 'Unmute' : 'Mute'} aria-pressed={muted} onClick={() => { if (audio.current) audio.current.muted = !audio.current.muted }}>{muted ? <VolumeX /> : <Volume2 />}</Button><input aria-label="Volume" aria-valuetext={`${Math.round((muted ? 0 : volume) * 100)}%`} type="range" min={0} max={1} step={0.01} value={muted ? 0 : volume} onChange={event => { if (audio.current) { audio.current.volume = Number(event.target.value); audio.current.muted = false } }} /></div></div>
    </div>
    {error ? <div className="course-audio-error"><p role="alert">{error}</p>{refreshSource ? <Button variant="secondary" onClick={refreshSource}>Refresh audio</Button> : null}</div> : null}
  </section>
}
