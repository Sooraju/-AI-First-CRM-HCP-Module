import { configureStore, createSlice } from '@reduxjs/toolkit'
const today = new Date().toISOString().slice(0, 10)
const empty = { hcp_name: '', interaction_type: 'Meeting', interaction_date: today, interaction_time: '19:36', attendees: '', topics: '', materials: '', samples: '', sentiment: 'Neutral', outcomes: '', follow_up: '' }
const interaction = createSlice({ name: 'interaction', initialState: { form: empty, saving: false, notice: '' }, reducers: {
  setField: (state, action) => { state.form[action.payload.name] = action.payload.value },
  setSaving: (state, action) => { state.saving = action.payload }, setNotice: (state, action) => { state.notice = action.payload }, setForm: (state, action) => { state.form = { ...state.form, ...action.payload } }, reset: state => { state.form = { ...empty, interaction_date: today } }
}})
export const { setField, setSaving, setNotice, setForm, reset } = interaction.actions
export const store = configureStore({ reducer: { interaction: interaction.reducer } })
