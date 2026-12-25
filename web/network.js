const points = [[450,116],[158,304],[742,304]]
const edges = [[0,1],[1,2],[2,0]]
const names = {leader:'Leader',follower:'Follower',cut:'Isolated',standby:'No quorum'}

function hardware(){
  const ticks=Array.from({length:128},(_,i)=>
    `<path d="M0 -${i%8?84:81}V-90" transform="rotate(${i*360/128})" stroke="currentColor" stroke-width="${i%8?1:2}"/>`).join('')
  return `<defs>
    <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="12" cy="12" r="1.2" fill="#92a4b3" opacity=".65"/></pattern>
    <g id="ticks">${ticks}</g>
  </defs>`
}

function server(node,i){
  const [x,y]=points[i]
  return `<g class="server" transform="translate(${x} ${y})" role="button" tabindex="0" data-index="${i}">
    <rect x="-108" y="-100" width="216" height="232" fill="transparent"/>
    <circle r="99" fill="#f5f9fa"/>
    <circle class="ring" r="98" stroke="currentColor" fill="none" stroke-width="2"/>
    <use href="#ticks"/>
    <circle r="73" stroke="#d4dfe4" stroke-width="9" fill="white"/>
    <circle class="commit" r="73" pathLength="128" stroke="currentColor" stroke-width="9" fill="none" transform="rotate(-90)"/>
    <g class="stack">
      <circle r="60" fill="currentColor"/>
      <path d="M-38 -38a54 54 0 0 1 76 0 M38 38a54 54 0 0 1-76 0" fill="none" stroke="white" opacity=".5" stroke-width="1.4"/>
      <text class="letter" y="2">${node.name}</text>
      <text class="index" y="29"></text>
    </g>
    <text class="role" y="124"></text><text class="meta" y="145"></text>
  </g>`
}

function link([a,b]){
  const x=points[a],y=points[b]
  const path=`M${x.join(' ')} L${y.join(' ')}`
  const mid=[(x[0]+y[0])/2,(x[1]+y[1])/2]
  return `<g class="link" aria-hidden="true">
    <path class="beam" d="${path}"/><path class="wire" d="${path}"/>
    <path class="packets" d="${path}" pathLength="100"/>
    <g class="break" transform="translate(${mid.join(' ')})">
      <circle r="14" fill="#ffefe6" stroke="#bf4c13"/>
      <path d="M-5 -5L5 5M-5 5L5 -5" stroke="#bf4c13" stroke-width="3"/>
    </g>
  </g>`
}

export function render(svg,state,target){
  if (!svg.childElementCount){
    svg.innerHTML = hardware() + '<rect width="900" height="456" fill="url(#grid)"/>' +
      edges.map(link).join('') + state.nodes.map(server).join('')
  }
  svg.querySelectorAll('.server').forEach((el,i)=>{
    const node=state.nodes[i]
    const kind=node.isolated?'cut':node.leader?(state.leader?'leader':'standby'):'follower'
    const role=names[kind]
    el.setAttribute('aria-pressed',node.name===target)
    el.setAttribute('aria-label',`Node ${node.name}, ${role}, term ${node.term}, committed ${node.commit}`)
    el.dataset.kind=kind
    const ring=el.querySelector('.commit')
    ring.setAttribute('stroke-dasharray',node.commit+' 128')
    const changed=el.dataset.commit!==String(node.commit)
    el.dataset.commit=node.commit
    el.querySelector('.index').textContent=String(node.commit).padStart(3,'0')
    if(changed&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
      el.querySelector('use').animate([{transform:'rotate(-45deg)',opacity:.25},{transform:'rotate(0deg)',opacity:1}],
        {duration:650,easing:'cubic-bezier(.18,.7,.18,1)',delay:i*65})
    }
    el.querySelector('.role').textContent=role
    el.querySelector('.meta').textContent=`Term ${node.term}`
  })
  svg.querySelectorAll('.link').forEach((el,i)=>{
    const [a,b]=edges[i].map(j=>state.nodes[j])
    el.classList.toggle('down',a.isolated||b.isolated)
    el.classList.toggle('active',!!state.leader&&(a.leader||b.leader))
    el.classList.toggle('reverse',b.leader)
  })
}
