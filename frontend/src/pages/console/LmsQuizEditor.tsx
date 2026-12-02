import { ArrowDown, ArrowUp } from 'lucide-react'
import { useState } from 'react'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'

type Question = components['schemas']['ConsoleReviewEditorQuestion']
type Answer = NonNullable<Question['answers']>[number]
const plain = (value: string) => value.replace(/<[^>]*>/g, ' ').replaceAll('&nbsp;', ' ').replace(/\s+/g, ' ').trim()
function pair(value: string) {
  try { const result = JSON.parse(value); return { left: result.label ?? result.left ?? '', right: result.match ?? result.right ?? '', imageUrl: result.imageUrl ?? '' } } catch { const [left = '', right = ''] = value.split(/\s*(?:->|=>|=)\s*/, 2); return { left: plain(left), right: plain(right), imageUrl: '' } }
}
export function LmsQuizEditor({ questions, change }: { questions: Question[]; change: (value: Question[]) => void }) {
  const [selected, setSelected] = useState('')
  const question = questions.find(item => item.id === selected) ?? questions[0]
  if (!question) return <p>No questions are supplied for this assessment.</p>
  const options = question.answers ?? []
  const update = (patch: Partial<Question>) => change(questions.map(item => item.id === question.id ? { ...item, ...patch } : item))
  const answer = (id: string, patch: Partial<Answer>) => update({ answers: options.map(item => item.id === id ? { ...item, ...patch } : item) })
  return <section className="grid gap-5 border-t border-border pt-5">
    <h3 className="text-lg font-semibold">Assessment questions</h3>
    <Field label="Question">{props => <NativeSelect {...props} value={question.id} onChange={event => setSelected(event.target.value)}>{questions.map((item, index) => <option key={item.id} value={item.id}>{index + 1}. {plain(item.text).slice(0, 100)}</option>)}</NativeSelect>}</Field>
    <p className="text-sm capitalize text-muted">{question.type.replaceAll('_', ' ')}</p>
    <RichText id={`question-${question.id}`} label="Question text" value={question.text} onChange={text => update({ text })} />
    <Field label="Points">{props => <Input {...props} type="number" min={1} max={1000} value={question.points} onChange={event => update({ points: Number(event.target.value) })} />}</Field>
    <div className="grid gap-4">{options.map((item, index) => {
      const matching = ['matching', 'image_matching'].includes(question.type)
      const values = matching ? pair(item.text) : null
      return <div key={item.id} className="grid gap-3 rounded-xl border border-border p-4">
        {values ? <><Field label={question.type === 'image_matching' ? 'Image label' : 'Left item'}>{props => <Input {...props} value={values.left} onChange={event => answer(item.id, { text: question.type === 'image_matching' ? JSON.stringify({ ...values, left: event.target.value }) : `${event.target.value} -> ${values.right}` })} />}</Field><Field label="Correct match">{props => <Input {...props} value={values.right} onChange={event => answer(item.id, { text: question.type === 'image_matching' ? JSON.stringify({ ...values, right: event.target.value }) : `${values.left} -> ${event.target.value}` })} />}</Field></> : <Field label={question.type === 'keywords' ? 'Accepted keyword' : question.type === 'fill_gap' ? 'Accepted answer' : `Option ${index + 1}`}>{props => <Textarea {...props} value={plain(item.text)} onChange={event => answer(item.id, { text: event.target.value })} />}</Field>}
        {['single_choice', 'multiple_choice', 'true_false'].includes(question.type) ? <label className="flex min-h-11 items-center gap-3"><input type={question.type === 'multiple_choice' ? 'checkbox' : 'radio'} name={`correct-${question.id}`} checked={item.is_correct} onChange={event => question.type === 'multiple_choice' ? answer(item.id, { is_correct: event.target.checked }) : update({ answers: options.map(option => ({ ...option, is_correct: option.id === item.id })) })} />Correct option</label> : null}
        {question.type === 'ordering' ? <div className="flex items-center gap-2"><span>Correct position: {index + 1}</span>{([-1, 1] as const).map(direction => <Button key={direction} type="button" size="icon-sm" variant="ghost" aria-label={`Move option ${direction === -1 ? 'up' : 'down'}`} disabled={index + direction < 0 || index + direction >= options.length} onClick={() => { const answers = [...options]; [answers[index], answers[index + direction]] = [answers[index + direction]!, answers[index]!]; update({ answers }) }}>{direction === -1 ? <ArrowUp /> : <ArrowDown />}</Button>)}</div> : null}
      </div>
    })}</div>
    <p className="text-sm text-muted">Changes are saved here only. Existing learner attempts retain the questions used when they started.</p>
  </section>
}
