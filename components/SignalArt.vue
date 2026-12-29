<template>
  <svg class="signal-art" viewBox="0 0 620 148" fill="none" aria-hidden="true">
    <defs>
      <pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse">
        <circle cx="1" cy="1" r=".85" fill="#9990e8" opacity=".5"/>
      </pattern>
      <linearGradient id="fade"><stop stop-color="white" stop-opacity="0"/><stop offset=".3" stop-color="white"/><stop offset=".86" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>
      <mask id="edge"><rect width="620" height="148" fill="url(#fade)"/></mask>
      <linearGradient id="ink"><stop stop-color="#7d8ffb"/><stop offset=".62" stop-color="#5745e6"/><stop offset="1" stop-color="#7f88ed"/></linearGradient>
    </defs>
    <g mask="url(#edge)">
      <rect width="620" height="148" fill="url(#dots)"/>
      <path v-for="i in 16" :key="i"
        :d="'M0 92 Q88 '+(52+2*i)+' 150 82 T249 84 C275 80 283 '+(45+i*3)+' 303 '+(66+i*1.6)+' S333 '+(154-i*4)+' 364 '+(25+i*3)+' C390 '+(i*4)+' 411 '+(156-i*4)+' 461 '+(81+i)+' S550 112 645 70'"
        stroke="url(#ink)" stroke-width="1.05" :opacity=".68 - i*.031"/>
      <circle cx="365" cy="25" r="14" fill="#6356eb" opacity=".1"/>
      <circle cx="365" cy="25" r="6" fill="#6553eb" stroke="white" stroke-width="2.5"/>
    </g>
  </svg>
</template>
