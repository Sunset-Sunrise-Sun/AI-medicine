import { reactive } from 'vue'

const RESULT_KEY = 'ai-medicine-round5-result'

function readStoredResult() {
  try {
    const raw = window.sessionStorage.getItem(RESULT_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export const state = reactive({
  samples: null,
  samplesError: '',
  result: readStoredResult(),
  selectedEeg: 'EEG-01',
  selectedVoice: null,
  loading: false,
  error: '',
})

export function setSamples(samples) {
  state.samples = samples
  const eegList = samples?.eeg?.samples ?? []
  if (eegList.length && !eegList.some((item) => item.sample_id === state.selectedEeg)) {
    state.selectedEeg = eegList[0].sample_id
  }
  const voiceList = samples?.voice?.samples ?? []
  if (voiceList.length && !voiceList.some((item) => item.sample_id === state.selectedVoice)) {
    state.selectedVoice = voiceList[0].sample_id
  }
}

export function setResult(result) {
  state.result = result
  try {
    window.sessionStorage.setItem(RESULT_KEY, JSON.stringify(result))
  } catch {
    /* sessionStorage may be unavailable; the in-memory state still works */
  }
}

export function clearResult() {
  state.result = null
  try {
    window.sessionStorage.removeItem(RESULT_KEY)
  } catch {
    /* ignore */
  }
}

export function voiceReady() {
  return Boolean(state.samples?.voice?.ready)
}
