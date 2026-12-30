<template>
  <svg class="signal-art" viewBox="0 0 620 148" fill="none" aria-hidden="true">
    <defs>
      <pattern id="grid" width="14" height="14" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="0.9" fill="currentColor" opacity=".3" />
      </pattern>
      <linearGradient id="fade"><stop stop-color="white" stop-opacity="0"/><stop offset=".34" stop-color="white"/><stop offset=".9" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>
      <mask id="edge"><rect width="620" height="148" fill="url(#fade)"/></mask>
      <linearGradient id="beam" x2="1" y2="0">
        <stop stop-color="currentColor" stop-opacity="0"/><stop offset="1" stop-color="currentColor" stop-opacity=".25"/>
      </linearGradient>
    </defs>
    <g mask="url(#edge)" style="color:var(--brand)">
      <rect width="620" height="148" fill="url(#grid)"/>
      <g stroke="currentColor" opacity=".27">
        <circle v-for="n in 6" :key="n" cx="372" cy="85" :r="n*32"/>
        <path d="M0 85h620M372 0v148M226 0l256 148M263 148 519 0" stroke-dasharray="3 5"/>
      </g>
      <path d="M372 85 410 -70 547 -16Z" fill="url(#beam)"/>
      <path d="M372 85 550 -18" stroke="currentColor" stroke-width="1.6"/>
      <circle cx="372" cy="85" r="4" fill="currentColor"/>
      <g v-for="([x,y],i) in [[289,42],[223,113],[440,115],[483,21]]" :key="i" :fill="i===3 ? '#10b981' : 'currentColor'">
        <circle :cx="x" :cy="y" r="12" opacity=".14"/>
        <circle :cx="x" :cy="y" r="5" stroke="white" stroke-width="1.5"/>
      </g>
    </g>
  </svg>
</template>
