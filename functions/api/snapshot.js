// v0.1 viewers reject unknown fields. Keep the same live batch and decision.
import { onRequestGet as latest } from './v2/snapshot.js'

export async function onRequestGet() {
  const response = await latest()
  if (!response.ok) return response
  try {
    const data = await response.json()
    for (const issue of data.issues.items) {
      delete issue.work_type
      delete issue.template_key
      delete issue.events
    }
    return Response.json(data, { headers: response.headers })
  } catch {
    return Response.json({ error: 'Daily snapshot unavailable' },
      { status: 503, headers: { 'Cache-Control': 'no-store' } })
  }
}
