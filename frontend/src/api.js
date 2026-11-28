// Thin API client. Uses relative /api paths so the same code works behind the
// Vite dev proxy and behind FastAPI serving the built frontend.

const API_BASE = '/api'

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!response.ok) {
    if (response.status === 422) {
      throw new Error('请求参数不完整，请重新选择样本。')
    }
    throw new Error('分析服务暂时不可用，请稍后重试。')
  }
  return response.json()
}

export function getHealth() {
  return request('/health')
}

export function getSamples() {
  return request('/samples')
}

export function analyze(payload) {
  return request('/analyze', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
