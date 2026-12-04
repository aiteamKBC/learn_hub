import { type ReactNode, useEffect, useRef } from 'react'
import { NativeSelect } from '@/components/ui/input'

/** Secondary tools stay in place, without competing with the current activity. */
export function LearningDetails({ title, children, className = '' }: { title: string; children: ReactNode; className?: string }) {
  return <details className={`learning-details ${className}`}><summary>{title}</summary><div className="learning-details-body">{children}</div></details>
}

/** The existing form owns the step and all answers; this only changes navigation. */
export function LearningSteps({ steps, current, onChange, label }: { steps: readonly string[]; current: number; onChange: (step: number) => void; label: string }) {
  const heading = useRef<HTMLParagraphElement>(null)
  const previous = useRef(current)
  useEffect(() => {
    if (previous.current !== current) heading.current?.focus()
    previous.current = current
  }, [current])
  return <nav aria-label={label} className="learning-steps">
    <p ref={heading} tabIndex={-1}><span>Step {current + 1} of {steps.length}</span><strong>{steps[current]}</strong></p>
    <LearningDetails title="Go to another step"><label className="grid gap-2">Choose a step<NativeSelect aria-label={label} value={current} onChange={event => onChange(Number(event.target.value))}>{steps.map((step, index) => <option key={step} value={index}>{index + 1}. {step}</option>)}</NativeSelect></label></LearningDetails>
  </nav>
}
