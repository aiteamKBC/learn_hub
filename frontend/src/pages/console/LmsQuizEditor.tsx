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
export function LmsQuizEditor({ questions, change, images }: { questions: Question[]; change: (value: Question[]) => void; images: { id: string; uri: string; filename: string }[] }) {
  const [selected, setSelected] = useState('')
  const [kind, setKind] = useState('single_choice')
  const newAnswer = (text = '', correct = false): Answer => ({ id: 'LOCAL-A-' + crypto.randomUUID(), text, is_correct: correct })
  const addQuestion = () => { const id = 'LOCAL-Q-' + crypto.randomUUID(); change([...questions, { id, type: kind, text: '', points: 1, image_url: '', answers: kind === 'true_false' ? [newAnswer('True', true), newAnswer('False')] : [newAnswer('', true), newAnswer()] }]); setSelected(id) }
  const create = <div className="grid gap-3 sm:grid-cols-[1fr_auto]"><NativeSelect aria-label="New question type" value={kind} onChange={event => setKind(event.target.value)}>{['single_choice', 'multiple_choice', 'true_false', 'fill_gap', 'matching', 'image_matching', 'ordering', 'keywords'].map(value => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</NativeSelect><Button type="button" variant="secondary" onClick={addQuestion}>Add question</Button></div>
  const question = questions.find(item => item.id === selected) ?? questions[0]
  if (!question) return <section className="grid gap-4"><p>Add the first question to this assessment.</p>{create}</section>
  const options = question.answers ?? []
  const update = (patch: Partial<Question>) => change(questions.map(item => item.id === question.id ? { ...item, ...patch } : item))
  const answer = (id: string, patch: Partial<Answer>) => update({ answers: options.map(item => item.id === id ? { ...item, ...patch } : item) })
  return <section className="grid gap-5 border-t border-border pt-5">
    <h3 className="text-lg font-semibold">Assessment questions</h3>{create}
    <Field label="Question">{props => <NativeSelect {...props} value={question.id} onChange={event => setSelected(event.target.value)}>{questions.map((item, index) => <option key={item.id} value={item.id}>{index + 1}. {plain(item.text).slice(0, 100)}</option>)}</NativeSelect>}</Field>
    <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm capitalize text-muted">{question.type.replaceAll('_', ' ')}</p><Button type="button" variant="ghost" disabled={questions.length < 2} onClick={() => { change(questions.filter(item => item.id !== question.id)); setSelected('') }}>Delete question</Button></div>
    <RichText id={`question-${question.id}`} label="Question text" value={question.text} onChange={text => update({ text })} />
    <Field label="Question image">{props => <NativeSelect {...props} value={question.image_url ?? ''} onChange={event => update({ image_url: event.target.value })}><option value="">No image</option>{question.image_url && !images.some(image => image.uri === question.image_url) ? <option value={question.image_url}>Current source image</option> : null}{images.filter(image => image.uri).map(image => <option key={image.id} value={image.uri}>{image.filename || 'Uploaded image'}</option>)}</NativeSelect>}</Field>
    <Field label="Points">{props => <Input {...props} type="number" min={1} max={1000} value={question.points} onChange={event => update({ points: Number(event.target.value) })} />}</Field>
    <div className="grid gap-4">{options.map((item, index) => {
      const matching = ['matching', 'image_matching'].includes(question.type)
      const values = matching ? pair(item.text) : null
      return <div key={item.id} className="grid gap-3 rounded-xl border border-border p-4">
        {values ? <>{question.type === 'image_matching' ? <Field label="Pair image">{props => <NativeSelect {...props} value={values.imageUrl} onChange={event => answer(item.id, { text: JSON.stringify({ ...values, imageUrl: event.target.value }) })}><option value="">Choose an uploaded image</option>{values.imageUrl && !images.some(image => image.uri === values.imageUrl) ? <option value={values.imageUrl}>Current source image</option> : null}{images.filter(image => image.uri).map(image => <option key={image.id} value={image.uri}>{image.filename || 'Uploaded image'}</option>)}</NativeSelect>}</Field> : null}<Field label={question.type === 'image_matching' ? 'Image label' : 'Left item'}>{props => <Input {...props} value={values.left} onChange={event => answer(item.id, { text: question.type === 'image_matching' ? JSON.stringify({ ...values, left: event.target.value }) : `${event.target.value} -> ${values.right}` })} />}</Field><Field label="Correct match">{props => <Input {...props} value={values.right} onChange={event => answer(item.id, { text: question.type === 'image_matching' ? JSON.stringify({ ...values, right: event.target.value }) : `${values.left} -> ${event.target.value}` })} />}</Field></> : <Field label={question.type === 'keywords' ? 'Accepted keyword' : question.type === 'fill_gap' ? 'Accepted answer' : `Option ${index + 1}`}>{props => <Textarea {...props} value={plain(item.text)} onChange={event => answer(item.id, { text: event.target.value })} />}</Field>}
        {['single_choice', 'multiple_choice', 'true_false'].includes(question.type) ? <label className="flex min-h-11 items-center gap-3"><input type={question.type === 'multiple_choice' ? 'checkbox' : 'radio'} name={`correct-${question.id}`} checked={item.is_correct} onChange={event => question.type === 'multiple_choice' ? answer(item.id, { is_correct: event.target.checked }) : update({ answers: options.map(option => ({ ...option, is_correct: option.id === item.id })) })} />Correct option</label> : null}
        {question.type === 'ordering' ? <div className="flex items-center gap-2"><span>Correct position: {index + 1}</span>{([-1, 1] as const).map(direction => <Button key={direction} type="button" size="icon-sm" variant="ghost" aria-label={`Move option ${direction === -1 ? 'up' : 'down'}`} disabled={index + direction < 0 || index + direction >= options.length} onClick={() => { const answers = [...options]; [answers[index], answers[index + direction]] = [answers[index + direction]!, answers[index]!]; update({ answers }) }}>{direction === -1 ? <ArrowUp /> : <ArrowDown />}</Button>)}</div> : null}
        <Button type="button" variant="ghost" disabled={options.length <= (['fill_gap', 'keywords'].includes(question.type) ? 1 : 2) || question.type === 'true_false'} onClick={() => update({ answers: options.filter(option => option.id !== item.id) })}>Delete option</Button>
      </div>
    })}</div><Button type="button" className="justify-self-start" variant="secondary" disabled={question.type === 'true_false'} onClick={() => update({ answers: [...options, newAnswer()] })}>Add option</Button>
    <p className="text-sm text-muted">Upload images under Activity files before editing the quiz. Edited assessments use the LearnHub native grader. Changes are saved here only. Existing learner attempts retain the questions used when they started.</p>
  </section>
}
