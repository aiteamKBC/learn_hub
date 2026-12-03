import * as RSelect from '@radix-ui/react-select'
import { Check, ChevronDown, ChevronUp } from 'lucide-react'
import { type ChangeEvent, Children, forwardRef, type InputHTMLAttributes, isValidElement, type LabelHTMLAttributes, type MutableRefObject, type ReactNode, type Ref, type SelectHTMLAttributes, type TextareaHTMLAttributes, useCallback, useId, useRef } from 'react'

import { cn } from '@/lib/cn'

import { DatePicker, type DateMode } from './date-picker'

// One curve language across the app: single-line controls (inputs + selects) are fully
// rounded, so the radius scales with the control's height and every field matches the
// droplists. Multi-line controls (Textarea) override this to a softer corner below.
const field =
  'w-full rounded-full border border-border bg-surface px-3 text-sm text-text shadow-sm transition-colors placeholder:text-subtle hover:border-border-strong focus-visible:border-primary focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-primary/20 disabled:cursor-not-allowed disabled:opacity-60 aria-invalid:border-danger aria-invalid:focus-visible:ring-danger/20'

// Merge our own ref with whatever ref the caller forwarded, so we can both expose the
// element outward and drive it ourselves (for the number stepper below).
function useMergedRef(forwarded: Ref<HTMLInputElement>) {
  const local = useRef<HTMLInputElement | null>(null)
  const set = useCallback(
    (node: HTMLInputElement | null) => {
      local.current = node
      if (typeof forwarded === 'function') forwarded(node)
      else if (forwarded) (forwarded as MutableRefObject<HTMLInputElement | null>).current = node
    },
    [forwarded],
  )
  return [local, set] as const
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { icon?: ReactNode }>(
  function Input({ className, icon, ...props }, ref) {
    const searchLabel = String(props['aria-label'] ?? props.placeholder ?? '')
    const isSearch = props.type === 'search' || /^search\b/i.test(searchLabel)
    const isNumber = props.type === 'number'
    // date / time / datetime-local get our own branded picker (same value strings in and
    // out), so dates read the same in light and dark mode everywhere, with no call-site change.
    const pickerMode: DateMode | null =
      props.type === 'date' ? 'date' : props.type === 'time' ? 'time' : props.type === 'datetime-local' ? 'datetime' : null
    const [elRef, setRef] = useMergedRef(ref)

    if (pickerMode) {
      return (
        <DatePicker
          mode={pickerMode}
          value={typeof props.value === 'string' ? props.value : undefined}
          onChange={props.onChange}
          disabled={props.disabled}
          required={props.required}
          id={props.id}
          min={typeof props.min === 'string' ? props.min : undefined}
          max={typeof props.max === 'string' ? props.max : undefined}
          placeholder={props.placeholder}
          className={className}
          aria-describedby={props['aria-describedby']}
          aria-invalid={props['aria-invalid'] === true}
        />
      )
    }

    // Step the native value, then fire a real input event so controlled (React state) fields
    // update exactly as if the user had typed. stepUp/stepDown respect min/max/step.
    const step = (dir: 1 | -1) => {
      const el = elRef.current
      if (!el || el.disabled || el.readOnly) return
      if (dir === 1) el.stepUp()
      else el.stepDown()
      el.dispatchEvent(new Event('input', { bubbles: true }))
      el.focus()
    }

    if (isNumber) {
      return (
        <div className="relative">
          {icon ? (
            <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-subtle [&_svg]:size-4">{icon}</span>
          ) : null}
          <input ref={setRef} className={cn(field, 'h-10 pr-9', icon && 'pl-9', className)} {...props} />
          {/* Stepper: the two arrows sit as one tight pair, vertically centred in the field
              (up arrow's base meets the down arrow's base), so they read as a single control
              rather than one floating at the top and one at the bottom. Keyboard users step
              with the arrow keys on the input itself, so these stay out of the tab order. */}
          <div className="absolute inset-y-0 right-1.5 flex flex-col items-center justify-center">
            <button
              type="button"
              tabIndex={-1}
              aria-hidden
              disabled={props.disabled}
              onClick={() => step(1)}
              className="flex h-[13px] w-6 items-end justify-center rounded-t text-primary transition-colors hover:bg-primary-soft disabled:opacity-40"
            >
              <ChevronUp className="size-3.5" strokeWidth={2.5} />
            </button>
            <button
              type="button"
              tabIndex={-1}
              aria-hidden
              disabled={props.disabled}
              onClick={() => step(-1)}
              className="flex h-[13px] w-6 items-start justify-center rounded-b text-primary transition-colors hover:bg-primary-soft disabled:opacity-40"
            >
              <ChevronDown className="size-3.5" strokeWidth={2.5} />
            </button>
          </div>
        </div>
      )
    }

    if (!icon) return <input ref={setRef} className={cn(field, 'h-10', isSearch && 'rounded-full', className)} {...props} />
    return (
      <div className="relative">
        <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-subtle [&_svg]:size-4">
          {icon}
        </span>
        <input ref={setRef} className={cn(field, 'h-10 pl-9', isSearch && 'rounded-full', className)} {...props} />
      </div>
    )
  },
)

// React 19 passes `ref` as an ordinary prop, so the spread below forwards it.
export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement> & { ref?: Ref<HTMLTextAreaElement> }) {
  // Multi-line: a softer rounded corner, not the single-line pill (a tall pill looks wrong).
  return <textarea className={cn(field, 'min-h-24 rounded-2xl py-2.5', className)} {...props} />
}

// Radix forbids an empty-string item value, so "" (our "No unit" / "Any" options) maps to a
// private sentinel and maps back on change — callers keep seeing "" exactly as before.
const SELECT_NONE = '__none__'
const toItemValue = (v: unknown) => (v === '' || v == null ? SELECT_NONE : String(v))
const fromItemValue = (v: string) => (v === SELECT_NONE ? '' : v)

type SelectOption = { value: string; label: ReactNode; disabled?: boolean }
function collectOptions(children: ReactNode): SelectOption[] {
  const out: SelectOption[] = []
  Children.forEach(children, (child) => {
    if (!isValidElement(child)) return
    if (child.type === 'optgroup') {
      out.push(...collectOptions((child.props as { children?: ReactNode }).children))
      return
    }
    if (child.type !== 'option') return
    const p = child.props as { value?: string | number; children?: ReactNode; disabled?: boolean }
    out.push({ value: toItemValue(p.value === undefined ? p.children : p.value), label: p.children, disabled: p.disabled })
  })
  return out
}

/** Select with the same API as a native <select> (value/defaultValue, onChange with
 * e.target.value, <option> children), but the list that opens is our own themed listbox,
 * so every dropdown across the app matches the scheme in light and dark mode, is keyboard
 * reachable and animates like the other menus. Drop-in: no call site has to change. */
export function NativeSelect({
  className,
  children,
  value,
  defaultValue,
  onChange,
  disabled,
  required,
  name,
  id,
  title,
  autoFocus,
  'aria-label': ariaLabel,
  'aria-describedby': describedBy,
  'aria-invalid': invalid,
}: SelectHTMLAttributes<HTMLSelectElement>) {
  const options = collectOptions(children)
  const controlled = value !== undefined
  // uncontrolled with no default selects the first option, exactly as a native <select> does
  const rootDefault = defaultValue !== undefined ? toItemValue(defaultValue) : controlled ? undefined : options[0]?.value
  const emit = (v: string) => onChange?.({ target: { value: fromItemValue(v) } } as unknown as ChangeEvent<HTMLSelectElement>)

  return (
    <RSelect.Root value={controlled ? toItemValue(value) : undefined} defaultValue={rootDefault} onValueChange={emit} disabled={disabled} required={required} name={name}>
      <RSelect.Trigger
        id={id}
        title={title}
        autoFocus={autoFocus}
        aria-label={ariaLabel}
        aria-describedby={describedBy}
        aria-invalid={invalid}
        className={cn(field, 'flex h-10 items-center justify-between gap-2 overflow-hidden rounded-full text-left [&>svg]:transition-transform data-[placeholder]:text-subtle data-[state=open]:[&>svg]:rotate-180', className)}
      >
        <RSelect.Value placeholder="Select…" />
        <RSelect.Icon asChild>
          <ChevronDown className="size-4 shrink-0 text-primary" />
        </RSelect.Icon>
      </RSelect.Trigger>
      <RSelect.Portal>
        <RSelect.Content
          position="popper"
          sideOffset={6}
          className="z-50 max-h-[min(22rem,var(--radix-select-content-available-height))] min-w-[var(--radix-select-trigger-width)] origin-[var(--radix-select-content-transform-origin)] overflow-hidden rounded-2xl border border-border bg-surface p-1.5 shadow-lg data-[state=closed]:animate-menu-out data-[state=open]:animate-menu-in"
        >
          <RSelect.ScrollUpButton className="flex h-6 cursor-default items-center justify-center text-primary">
            <ChevronUp className="size-4" />
          </RSelect.ScrollUpButton>
          <RSelect.Viewport>
            {options.map((o) => (
              <RSelect.Item
                key={o.value}
                value={o.value}
                disabled={o.disabled}
                className="relative flex cursor-default items-center rounded-md py-2 pr-8 pl-2.5 text-sm text-text outline-none select-none data-[disabled]:pointer-events-none data-[disabled]:opacity-50 data-[highlighted]:bg-surface-2 data-[state=checked]:font-medium data-[state=checked]:text-primary"
              >
                <RSelect.ItemText>{o.label}</RSelect.ItemText>
                <RSelect.ItemIndicator className="absolute right-2.5 inline-flex items-center text-primary">
                  <Check className="size-4" />
                </RSelect.ItemIndicator>
              </RSelect.Item>
            ))}
          </RSelect.Viewport>
          <RSelect.ScrollDownButton className="flex h-6 cursor-default items-center justify-center text-primary">
            <ChevronDown className="size-4" />
          </RSelect.ScrollDownButton>
        </RSelect.Content>
      </RSelect.Portal>
    </RSelect.Root>
  )
}

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn('text-sm font-medium text-text', className)} {...props} />
}

/**
 * A row of Fields whose labels, controls and hint/error lines line up exactly across the
 * columns. A CSS subgrid shares the three rows (label / control / hint) between the
 * columns, so a hint or error under one field can never push its neighbour's control out
 * of line — both controls keep the same top, height and bottom. Stacks on phones.
 * Each child Field must be given `subgrid`.
 */
export function FieldRow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('grid gap-4 sm:grid-cols-2 sm:gap-x-4 sm:gap-y-1.5 sm:[grid-template-rows:auto_auto_auto]', className)}>
      {children}
    </div>
  )
}

/** Label + control + hint/error, wired with ids for screen readers. Pass `subgrid` when
 * the field sits inside a FieldRow, so it spans the shared label/control/hint rows. */
export function Field({
  label,
  hint,
  error,
  children,
  subgrid,
}: {
  label: string
  hint?: string
  error?: string
  subgrid?: boolean
  children: (props: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }) => ReactNode
}) {
  const id = useId()
  const describedBy = error || hint ? `${id}-desc` : undefined
  return (
    <div className={cn('grid gap-1.5', subgrid && 'sm:row-span-3 sm:grid-rows-subgrid')}>
      <Label htmlFor={id}>{label}</Label>
      {children({ id, 'aria-describedby': describedBy, 'aria-invalid': error ? true : undefined })}
      {error ? (
        <p id={describedBy} className="text-[13px] text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={describedBy} className="text-[13px] text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  )
}
