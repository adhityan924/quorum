import {render} from './network.js'

const $ = id => document.getElementById(id)
const number = n => String(n).padStart(2,'0')
const narrow = matchMedia('(max-width: 640px)')
let state, busy=false, target='A', mode='put', selected=1, page=0, resetVersion

function element(tag,text,cls){
  const el=document.createElement(tag)
  el.textContent=text
  if(cls)el.className=cls
  return el
}

function status(result){
  const el=$('reply')
  el.classList.toggle('error',result.status!==200)
  el.replaceChildren(element('b',result.op),element('p',result.detail))
  if(result.found)el.append(element('code',result.value))
}

function showNode(){
  const node=state.nodes.find(n=>n.name===target)
  render($('network'),state,target)
  $('clientTarget').textContent='Node '+target
  $('route').textContent=node.isolated?'Isolated':node.leader?'Local leader':'Follower'
  $('progress').textContent=`Applied ${node.commit} of ${node.log.length} entries`
  $('isolate').textContent=(node.isolated?'Reconnect ':'Isolate ')+target
  $('send').textContent=(mode==='get'?'Read via ':'Write to ')+target
  $('put').setAttribute('aria-pressed',mode==='put')
  $('get').setAttribute('aria-pressed',mode==='get')
  $('valueField').hidden=$('value').disabled=mode==='get'
}

function updateButtons(){
  for(const id of ['reset','heal','elect','isolate','send'])$(id).disabled=busy||!state
  if(!busy&&state)$('heal').disabled=state.nodes.every(n=>!n.isolated)
}

function inspect(){
  const box=$('entry')
  box.replaceChildren(element('b','Index '+number(selected)))
  for(const node of state.nodes){
    const e=node.log[selected-1]
    const value=!e?'Missing':!e.key?'Barrier':e.key+' = '+e.value
    const hint=e?' · T'+e.term+(selected>node.commit?' pending':''):''
    box.append(element('code',node.name+hint+'   '+value))
  }
}

function drawLog(){
  const count=narrow.matches?5:12
  const max=Math.max(...state.nodes.map(n=>n.log.length))
  const last=Math.floor((max-1)/count)
  page=Math.min(last,Math.max(0,page))
  const start=page*count+1,end=Math.min(start+count-1,max)
  if(selected<start||selected>end)selected=end
  $('range').textContent=number(start)+' – '+number(end)
  $('older').disabled=!page
  $('later').disabled=page===last
  const matrix=$('matrix')
  matrix.replaceChildren()
  for(const node of state.nodes){
    const row=element('div','','line')
    row.append(element('b','Node '+node.name))
    for(let index=start;index<start+count;index++){
      const entry=node.log[index-1]
      const kind=!entry?'empty':index>node.commit?'pending':entry.key?'ok':'barrier'
      const cell=element(entry?'button':'span',number(index),kind)
      if(entry){
        cell.dataset.index=index
        const desc=entry.key?entry.key+' = '+entry.value:'Barrier'
        cell.title=`Node ${node.name} · Entry ${index} · Term ${entry.term} · ${desc} · ${index>node.commit?'Pending':'Committed'}`
        cell.setAttribute('aria-label',cell.title)
        cell.setAttribute('aria-pressed',index===selected)
      }
      row.append(cell)
    }
    matrix.append(row)
  }
  inspect()
}

function draw(next,result){
  state=next
  $('phase').classList.toggle('warn',!state.leader)
  const online=state.nodes.filter(n=>!n.isolated)
  $('phase').textContent=state.leader?'Leader '+state.leader:online.length<2?'No majority':'Election needed'
  $('term').textContent=number(Math.max(...state.nodes.map(n=>n.term)))
  $('summary').textContent=`${online.length} of 3 connected · `+(state.leader?'Ready for reads and writes':online.length<2?'Reconnect nodes to restore a majority':'Elect a leader to resume requests')
  $('events').replaceChildren(...state.events.map(e=>{
    const row=element('li','',e.status===200?'normal':'alert')
    row.append(element('code','#'+number(e.step)),element('b',e.op),element('span',e.detail))
    return row
  }))
  showNode()
  status(result||state.events[0])
  selected=Math.max(...state.nodes.map(n=>n.log.length))
  page=Math.floor((selected-1)/(narrow.matches?5:12))
  drawLog()
  updateButtons()
  $('workspace').hidden=false
}

function fail(message){
  $('problem').textContent=message
  $('problem').hidden=false
}

async function refresh(){
  if(busy||document.hidden)return
  const version=state?.version
  try{
    const res=await fetch('/api/state',{headers:version?{'X-Quorum-Version':version}:{}})
    if(res.status===204){$('problem').hidden=true;return}
    if(!res.ok)throw Error()
    const next=await res.json()
    if(!busy&&version===state?.version){
      draw(next)
      $('problem').hidden=true
    }
  }catch{
    fail('Cannot reach the local store. Displayed state may be out of date. Retrying…')
  }
}

async function command(op,fields={}){
  if(busy||!state)return
  const focus=document.activeElement
  busy=true
  updateButtons()
  $('problem').hidden=true
  try{
    const res=await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({version:state.version,op,...fields})})
    const data=await res.json()
    if(data.error){status({op:'Invalid request',status:res.status,detail:data.error});return}
    if(op==='reset'&&res.ok)target='A'
    draw(data.state,data.result)
  }catch{
    fail('No reply received. Check the activity log before trying again.')
  }finally{
    busy=false
    updateButtons()
    if(document.activeElement===document.body&&focus?.isConnected)focus.focus({preventScroll:true})
  }
}

function choose(event){
  const el=event.target.closest('[data-index]')
  if(!el)return
  target=state.nodes[el.dataset.index].name
  showNode()
}
$('network').onclick=choose
$('network').onkeydown=e=>{
  if(['Enter',' '].includes(e.key)){e.preventDefault();choose(e)}
}
for(const op of ['put','get'])$(op).onclick=()=>{mode=op;showNode()}
$('request').onsubmit=e=>{
  e.preventDefault()
  const fields={node:target,key:$('key').value}
  if(mode==='put')fields.value=$('value').value
  command(mode,fields)
}
$('isolate').onclick=()=>{
  const node=state.nodes.find(n=>n.name===target)
  command(node.isolated?'join':'isolate',{node:target})
}
for(const op of ['elect','heal'])$(op).onclick=()=>command(op)
$('guide').onclick=()=>$('help').showModal()
$('reset').onclick=()=>{
  resetVersion=state.version
  $('confirm').returnValue=''
  $('confirm').showModal()
}
$('confirm').onclose=()=>{
  if($('confirm').returnValue==='reset')command('reset',{version:resetVersion})
}
$('matrix').onclick=e=>{
  if(!e.target.dataset.index)return
  selected=Number(e.target.dataset.index)
  for(const button of $('matrix').querySelectorAll('button'))button.setAttribute('aria-pressed',button===e.target||Number(button.dataset.index)===selected)
  inspect()
}
$('older').onclick=()=>{page--;drawLog()}
$('later').onclick=()=>{page++;drawLog()}
narrow.onchange=()=>{
  page=Math.floor((selected-1)/(narrow.matches?5:12))
  if(state)drawLog()
}
document.addEventListener('visibilitychange',refresh)
refresh()
setInterval(refresh,3000)
