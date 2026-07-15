import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Provider, useDispatch, useSelector } from 'react-redux'
import { store, setField, setSaving, setNotice, setForm, reset } from './store'
import './styles.css'

const Field = ({ label, name, type = 'text', children }) => {
  const value = useSelector(s => s.interaction.form[name]); const dispatch = useDispatch()
  return <label className="field"><span>{label}</span>{children || <input type={type} value={value} onChange={e => dispatch(setField({ name, value: e.target.value }))} />}</label>
}

function Form() {
  const { form, saving, notice } = useSelector(s => s.interaction); const dispatch = useDispatch()
  const [summaryOpen, setSummaryOpen] = useState(false); const [summary, setSummary] = useState(''); const [summaryLoading, setSummaryLoading] = useState(false)
  const defaultSuggestions = ['Schedule a follow-up meeting in 2 weeks', 'Send a post-meeting summary or recap', 'Capture the next action for the HCP before closing the record']
  const [suggestions, setSuggestions] = useState(defaultSuggestions)
  const [suggestionMode, setSuggestionMode] = useState('default')
  const hasInteractionDetails = Boolean(form.hcp_name || form.topics || form.materials || form.samples || form.outcomes || form.follow_up)
  const [outcomeSource, setOutcomeSource] = useState('empty')
  const lastAiOutcomeContext = useRef('')
  const outcomeContext = JSON.stringify({ hcp_name: form.hcp_name, interaction_type: form.interaction_type, topics: form.topics, materials: form.materials, samples: form.samples, sentiment: form.sentiment, follow_up: form.follow_up })

  useEffect(() => {
    if (!/<think>/i.test(form.outcomes)) return
    const visibleOutcome = form.outcomes.replace(/<think>[\s\S]*?<\/think>/ig, '').replace(/<\/?think>/ig, '').trim()
    dispatch(setField({ name: 'outcomes', value: visibleOutcome }))
    setOutcomeSource('ai')
  }, [dispatch, form.outcomes])

  useEffect(() => {
    if (!hasInteractionDetails) { setSuggestions(defaultSuggestions); setSuggestionMode('default'); return }
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const response = await fetch('/api/follow-up-suggestions', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal,
          body: JSON.stringify(form),
        })
        if (!response.ok) throw Error()
        const data = await response.json()
        if (Array.isArray(data.suggestions) && data.suggestions.length) {
          setSuggestions(data.suggestions); setSuggestionMode(data.mode)
        }
      } catch (error) {
        if (error.name !== 'AbortError') { setSuggestions(defaultSuggestions); setSuggestionMode('default') }
      }
    }, 700)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [form, hasInteractionDetails])

  const addSuggestion = suggestion => {
    const next = form.follow_up.trim() ? `${form.follow_up.trim()}\n${suggestion}` : suggestion
    dispatch(setField({ name: 'follow_up', value: next }))
  }

  useEffect(() => {
    if (outcomeSource === 'user' || (!form.outcomes.trim() && !hasInteractionDetails) || (outcomeSource === 'ai' && lastAiOutcomeContext.current === outcomeContext)) return
    if (form.outcomes.trim() && outcomeSource !== 'ai') return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const response = await fetch('/api/outcome-draft', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal,
          body: JSON.stringify(form),
        })
        if (!response.ok) throw Error()
        const data = await response.json()
        if (data.outcome) {
          lastAiOutcomeContext.current = outcomeContext
          dispatch(setField({ name: 'outcomes', value: data.outcome }))
          setOutcomeSource('ai')
        }
      } catch (error) { /* Leave the field empty if AI drafting is unavailable. */ }
    }, 800)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [dispatch, form, hasInteractionDetails, outcomeContext, outcomeSource])
  const save = async () => {
    if (!form.hcp_name.trim()) return dispatch(setNotice('Please enter an HCP name.'))
    dispatch(setSaving(true)); dispatch(setNotice(''))
    try { const response = await fetch('/api/interactions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form) }); if (!response.ok) throw Error(); const saved = await response.json(); dispatch(setForm(saved)); dispatch(setNotice('Interaction logged successfully.')) }
    catch { dispatch(setNotice('Could not connect to the API. Start the FastAPI server and try again.')) }
    finally { dispatch(setSaving(false)) }
  }
  const summarize = async () => {
    if (!form.topics.trim()) { setSummary('Add the voice-note transcript or discussion points first.'); setSummaryOpen(true); return }
    setSummaryOpen(true); setSummaryLoading(true); setSummary('')
    try { const response = await fetch('/api/summarize', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({topics: form.topics}) }); const data = await response.json(); setSummary(data.summary || 'No summary was generated.') }
    catch { setSummary('The AI summary service is unavailable. Please start the backend and try again.') }
    finally { setSummaryLoading(false) }
  }
  return <main className="form-card">
    <h2>Interaction Details</h2>
    <div className="grid two"><Field label="HCP Name" name="hcp_name" /><Field label="Interaction Type" name="interaction_type"><select value={form.interaction_type} onChange={e => dispatch(setField({name: 'interaction_type', value: e.target.value}))}><option>Meeting</option><option>Call</option><option>Email</option></select></Field><Field label="Date" name="interaction_date" type="date" /><Field label="Time" name="interaction_time" type="time" /></div>
    <Field label="Attendees" name="attendees" />
    <Field label="Topics Discussed" name="topics"><div className="topic-input"><textarea placeholder="Enter key discussion points..." value={form.topics} onChange={e => dispatch(setField({name:'topics', value:e.target.value}))}/><button type="button" className="mic-button" title="Summarize voice note" onClick={summarize}>♩</button></div></Field>
    <button type="button" className="voice" onClick={summarize}>✧ Summarize from Voice Note <small>(Requires Consent)</small></button>
    <section><h3>Materials Shared / Samples Distributed</h3><div className="material"><b>Materials Shared</b><button>⌕ Search/Add</button><em>{form.materials || 'No materials added.'}</em></div><div className="material"><b>Samples Distributed</b><button>◇ Add Sample</button><em>{form.samples || 'No samples added.'}</em></div></section>
    <div className="sentiment"><span>Observed/Infered HCP Sentiment</span><div>{['Positive', 'Neutral', 'Negative'].map(item => <label key={item}><input type="radio" checked={form.sentiment === item} onChange={() => dispatch(setField({name:'sentiment', value:item}))}/>{item === 'Positive' ? '☺' : item === 'Neutral' ? '☻' : '☹'} {item}</label>)}</div></div>
    <Field label="Outcomes" name="outcomes"><textarea placeholder="Key outcomes or agreements..." value={form.outcomes} onChange={e => { setOutcomeSource(e.target.value.trim() ? 'user' : 'empty'); dispatch(setField({name:'outcomes', value:e.target.value})) }}/>{outcomeSource === 'ai' && <small className="ai-draft">AI draft based on the interaction — edit if needed.</small>}</Field>
    <Field label="Follow-up Actions" name="follow_up"><textarea placeholder="Enter next steps or tasks..." value={form.follow_up} onChange={e => dispatch(setField({name:'follow_up', value:e.target.value}))}/></Field>
    <div className="suggestions"><b>AI Suggested Follow-ups: {suggestionMode === 'analyzed' && <small>Tailored to this interaction</small>}</b>{suggestions.map(suggestion => <button type="button" key={suggestion} onClick={() => addSuggestion(suggestion)}>+ {suggestion}</button>)}</div>
    {notice && <p className="notice">{notice}</p>}<button className="save" disabled={saving} onClick={save}>{saving ? 'Saving…' : 'Log Interaction'}</button>
    {summaryOpen && <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Voice note summary"><div className="summary-modal"><button className="modal-close" onClick={() => setSummaryOpen(false)} aria-label="Close">×</button><h3>Voice Note Summary</h3><p>{summaryLoading ? 'Creating summary…' : summary}</p><button className="modal-done" onClick={() => setSummaryOpen(false)}>Done</button></div></div>}
  </main>
}

function Chat() {
  const dispatch = useDispatch()
  const interactionId = useSelector(s => s.interaction.form.id)
  const [messages, setMessages] = useState([{from:'assistant', text:'Log interaction details here (e.g. “Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure”) or ask for help.'}]); const [input, setInput] = useState(''); const [loading, setLoading] = useState(false)
  const send = async () => { if (!input.trim() || loading) return; const message = input; setInput(''); setMessages(x => [...x, {from:'user', text:message}]); setLoading(true); try { const r = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({message, interaction_id: interactionId || null})}); const data = await r.json(); if (data.interaction) dispatch(setForm(data.interaction)); setMessages(x => [...x, {from:'assistant', text:data.reply}]) } catch { setMessages(x => [...x, {from:'assistant', text:'The AI service is unavailable. Please start the backend.'}]) } finally {setLoading(false)} }
  return <aside className="chat"><header><strong>◎ AI Assistant</strong><small>Log interaction via chat</small></header><div className="messages">{messages.map((m,i)=><p key={i} className={m.from}>{m.text}</p>)}{loading&&<p className="assistant">Thinking…</p>}</div><div className="chat-input"><input value={input} placeholder="Describe interaction..." onChange={e=>setInput(e.target.value)} onKeyDown={e=>e.key==='Enter'&&send()}/><button onClick={send}>△ Log</button></div></aside>
}
function App(){ return <><header className="top"><h1>Log HCP Interaction</h1></header><div className="layout"><Form/><Chat/></div></> }
createRoot(document.getElementById('root')).render(<Provider store={store}><App/></Provider>)
