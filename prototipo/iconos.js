const labels=['Evento','Organización','Empresa']
const person=(x,y)=>'<g transform="translate('+x+' '+y+')"><path fill="#aaa" d="M-9 10Q-9 1 0 1T9 10L0 15Z"/><path fill="black" d="M0 15V8L8 6V11Z"/><circle cy="-4" r="6" fill="white"/><path fill="black" d="M-4 0Q3 0 5-7Q8 2-4 0Z"/></g>'
const shapes=[
'<g transform="rotate(-23)"><path fill="black" d="M-20-12H19L23-6V1Q16 4 23 8V16H-16L-20 10Z"/><path fill="white" d="M-20-12H19V-4Q12 0 19 4V11H-20V4Q-13 0-20-4Z"/><path d="M9-12V11" stroke-dasharray="3 2"/><path fill="black" stroke="none" d="M-4-10L-12 2H-6L-8 9L3-4H-3L0-10Z"/></g>',
person(-11,-6)+person(11,-6)+person(0,4),
'<path fill="white" d="M-16-13L1-21L17-13V12L0 21L-16 13Z"/><path fill="black" d="M0-5L17-13V12L0 21Z"/><path fill="#ddd" d="M-16-13L0-5V21L-16 13Z"/><path d="M-12-6L-4-2M-12 0L-4 4M-12 6L-4 10"/><path stroke="white" d="M4-1L13-6M4 5L13 0M4 11L13 6"/>'
]
function art(i){return '<g stroke="black" stroke-linejoin="round" stroke-width="2.3"><ellipse cy="23" rx="15" ry="3" fill="black" opacity=".3" stroke="none"/><g class="object">'+shapes[i]+'</g></g>'}
function icon(i){return '<svg class="icon" aria-hidden="true" viewBox="-30 -30 60 60">'+art(i)+'</svg>'}
