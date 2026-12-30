// Cloudflare Pages only handles the fixed, public data URL. No visitor headers or credentials leave the site.
const source = 'https://raw.githubusercontent.com/NeverBeforr/first-issue-radar/pulse-data/snapshot.json'

export async function onRequestGet() {
  try {
    const upstream = await fetch(source, {
      cf: { cacheTtl: 0 },
      // workerd accepts manual in this compatibility version. The non-2xx guard rejects redirects.
      redirect: 'manual',
      signal: AbortSignal.timeout(6000)
    })
    if (!upstream.ok) throw new Error('Unavailable')
    return new Response(upstream.body, {
      headers: {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff'
      }
    })
  } catch {
    return Response.json({ error: 'Daily snapshot unavailable' },
      { status: 503, headers: { 'Cache-Control': 'no-store' } })
  }
}
