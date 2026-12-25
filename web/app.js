const $ = id => document.getElementById(id)
const labels = {single:'Single pipeline',round:'Round robin',work:'Least work'}
const name = r => r.fail ? 'Worker loss' : labels[r.policy]
const request = id => 'R'+String(id).padStart(2,'0')
const ms = value => value.toFixed(1)+' ms'
const size = bytes => (bytes/1024).toFixed(1)+' KiB'
const middle = event => (event.start+event.end)/2
const metric = (key,value,unit) => `<div><small>${key}</small><b>${value}</b><span>${unit}</span></div>`
const row = (key,value) => `<div>${key}<b>${value}</b></div>`
const eventsFor = name => run.events.filter(e=>e.worker===name)
let recordings=[], local, run, job, animation
let commits = []

function worker(id,x) {
  const layers = Array.from({length:6},(_,i)=>`<g transform="translate(0,${25-i*7})">
    <path d="M-54 0 0 24 54 0V5L0 29-54 5Z" fill="#101e32" stroke="currentColor" stroke-width=".7"/>
    <path d="M-54 0 0-24 54 0 0 24Z" fill="url(#chip${id[0]})" stroke="currentColor"/>
    <path d="M10 22 18 18M22 17 25 15" stroke="white" stroke-width="1.8"/>
  </g>`).join('')
  const pid = run.workers.find(w=>w.name===id).pid
  return `<g id="node${id}" transform="translate(${x},-5)">
    <title>${id} · Process ${pid} · Blocks ${id[1]==1?'1–6':'7–12'}</title>
    <g class="stack">${layers}
      <path d="M-39-10 0-27 39-10 0 7Z M-26-10 0-21 26-10 0 1Z" stroke="white" opacity=".7" fill="none"/>
      <path d="M-12-10 0-15 12-10 0-5Z" fill="#fff"/>
    </g>
    <text y="77">${id} · ${id[1]==1?'1–6':'7–12'}</text>
    <text y="95" class="note" id="state${id}"></text>
  </g>`
}

function lane(letter,y){
  const bend = 160-y
  return `<g class="${letter}" id="lane${letter}" transform="translate(0,${y})">
    <path id="track${letter}" class="rail" d="M84 ${bend}C146 ${bend} 133 0 195 0H560C626 0 615 ${bend} 676 ${bend}"/>
    <use href="#track${letter}" class="echo" y="-6"/>
    <use href="#track${letter}" class="echo" y="6"/>
    <path class="packet" pathLength="100" d="M84 ${bend}C146 ${bend} 133 0 195 0H560C626 0 615 ${bend} 676 ${bend}"/>
    <path d="M166-4 173 0 166 4M376-4 383 0 376 4M582-4 589 0 582 4" fill="none" stroke="currentColor" stroke-width="2.5"/>
    <text x="380" y="-15" class="id" id="mark${letter}"></text>
    <text x="380" y="22" class="note">Hidden states</text>
    ${worker(letter+'1',246)}${worker(letter+'2',514)}
  </g>`
}

function endpoint(x,label,paths){
  return `<g transform="translate(${x},160)">
    <rect x="-36" y="-36" width="72" height="72" rx="20" fill="#14263f" stroke="#415675"/>
    <rect x="-29" y="-29" width="58" height="58" rx="14" fill="#223856" stroke="#6680a1"/>
    <path d="${paths}" fill="none" stroke="#d6eaff" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/>
    <text y="63">${label}</text><text y="83" class="note" id="${label}"></text>
  </g>`
}

function topology(){
  $('key').innerHTML=run.workers.filter(w=>w.name[1]==1).map(w=>`<span>Pipeline ${w.name[0]}</span>`).join('')
  $('map').innerHTML=`<svg viewBox="0 0 760 345" role="img" aria-label="Request routing from coordinator through CPU workers to token output">
    <defs>
      <linearGradient id="chipA" x2="1" y2="1"><stop stop-color="#85caff"/><stop offset=".57" stop-color="#2f70ef"/><stop offset="1" stop-color="#123992"/></linearGradient>
      <linearGradient id="chipB" x2="1" y2="1"><stop stop-color="#ffda98"/><stop offset=".57" stop-color="#f48642"/><stop offset="1" stop-color="#8c3b1f"/></linearGradient>
    </defs>
    ${run.workers.length===2 ? lane('A',160):lane('A',75)+lane('B',237)}
    ${endpoint(73,'Router','M-14 0H-5C3 0 1-10 8-10H14M9-15 14-10 9-5M-5 0C3 0 1 10 8 10H14M9 5 14 10 9 15')}
    ${endpoint(687,'Tokens','M-15-5V5M-9-13V13M-3-7V7M3-15V15M9-5V5M15-9V9')}
  </svg>`
}

function tracks(){
  const scale = at => at*1000/run.ms
  const ticks = [0,.25,.5,.75,1].map(v=>`<span>${Math.round(v*run.ms)}</span>`).join('')
  const bars = run.workers.map(({name})=>{
    const events=eventsFor(name)
    const busy=events.reduce((n,e)=>n+e.end-e.start,0)
    const rects = events.map(e=>`<rect x="${scale(e.start)}" width="${scale(e.end-e.start)}" height="23"
      fill="${e.id===job.id?'#2454f7':name[0]==='A'?'#9fbffe':'#fcb783'}" stroke="white" stroke-width=".5">
      <title>${request(e.id)} · Token ${e.token} · ${ms(e.end-e.start)}</title></rect>`).join('')
    const fault = run.fault?.worker[0]===name[0] ? `<path d="M${scale(run.fault.at)} 0v23" stroke="#c43c29" stroke-width="4"/>`:''
    return `<div class="track"><b>${name}</b><svg data-worker="${name}" viewBox="0 0 1000 23" preserveAspectRatio="none" aria-hidden="true">
      ${rects}${fault}<path class="cursor" d="M0 0V23" stroke="#152033" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>
      <span title="Worker compute time">${Math.round(busy)} ms</span></div>`
  }).join('')
  $('tracks').innerHTML=`<div class="axis"><span>ms</span><div>${ticks}</div><span>Busy</span></div>${bars}`
}

function seek(t){
  $('time').value=t
  $('clock').textContent=ms(t)+' / '+ms(run.ms)
  document.querySelectorAll('.cursor').forEach(line=>line.setAttribute('transform',`translate(${1000*t/run.ms},0)`))
  const route = job.routes.filter(r=>r.at<=t).at(-1)
  const active = run.events.filter(e=>e.start<=t && e.end>t)
  for(const {name} of run.workers){
    const lane=name[0]
    const down=run.fault?.worker[0]===lane && t>=run.fault.at
    const selected=route?.lane===lane && !down && job.end>=t
    const event=active.find(e=>e.worker===name)
    $('lane'+lane).classList.toggle('dead',down)
    $('lane'+lane).classList.toggle('chosen',selected)
    $('mark'+lane).textContent=down?'Offline':selected?request(job.id):''
    $('node'+name).classList.toggle('busy',!!event)
    $('state'+name).textContent=down?'Stopped':event ? request(event.id)+' · Token '+event.token : 'Idle'
  }
  const queued=run.jobs.filter(j=>j.routes[0].at>t || (j.routes.length>1 && run.fault.at<=t && t<j.routes[1].at)).length
  $('Router').textContent=queued+' queued'
  $('Tokens').textContent=run.events.filter(e=>e.worker[1]==='2'&&e.end<=t).length+' computed'
  const last=commits.filter(e=>e.end<=t).at(-1)
  const stage=active.find(e=>e.id===job.id)
  const state=job.end<=t?'Complete':stage?`${stage.worker} computing token ${stage.token}`:!route?'Queued':route.lane===run.fault?.worker[0] && t>=run.fault.at?'Awaiting recovery':'Between stages'
  $('focus').textContent=request(job.id)+' · '+(last?.token||0)+' of '+job.tokens.length+' tokens'
  $('tokenStrip').style.setProperty('--complete',100*(last?.token||0)/Math.max(1,job.tokens.length)+'%')
  $('detail').textContent=state+' · '+ms(t)+' since submission'
  $('next').disabled=!commits.some(e=>e.end>t)
}

function tracePacket(){
  const packet=$('map').querySelector('.chosen .packet')
  if(!packet || matchMedia('(prefers-reduced-motion: reduce)').matches)return
  packet.getAnimations().forEach(a=>a.cancel())
  packet.animate({strokeDashoffset:[22,-101],opacity:[0,1,1,0]},
                 {duration:980,easing:'cubic-bezier(.23,.5,.45,1)'})
}

function select(jobId,time){
  stop()
  job=run.jobs.find(j=>j.id===jobId)
  commits = run.events.filter(e=>e.id===job.id&&e.worker[1]==='2')
  const strip=$('tokenStrip')
  const step=100/Math.max(1,job.tokens.length)
  const colors=commits.map(({worker,token})=>{
    const color=worker[0]==='A'?'#2758ea':'#d56b19'
    return `${color} ${(token-1)*step}%,${color} ${token*step}%`
  })
  strip.style.setProperty('--step',step+'%')
  strip.style.setProperty('--lanes',`linear-gradient(90deg,${colors.join(',')})`)
  strip.setAttribute('aria-label', 'Final token counts. '+job.routes.map(({lane,committed},i)=>
    `Pipeline ${lane}, ${(job.routes[i+1]?.committed??job.tokens.length)-committed}`).join('. '))
  $('request').value=job.id
  $('prompt').textContent=job.prompt
  $('output').textContent=job.text.trim()||'End of text'
  $('job').innerHTML=row('Pipeline',job.routes.map(r=>r.lane).join(' → '))+
    row('Input / output',job.input+' / '+job.tokens.length+' tokens')+
    row('First token',ms(job.first))+row('Total latency',ms(job.end))
  tracks()
  seek(time??middle(commits[Math.floor(commits.length/3)]))
  tracePacket()
}

function show(trace){
  run=trace
  $('workspace').hidden=false
  $('source').textContent=run===local?'Local run · '+labels[run.policy]:'Recorded'
  $('presets').replaceChildren()
  for(const r of [...recordings,...(local?[local]:[])]){
    const button=document.createElement('button')
    button.textContent=r===local?'My run':name(r)
    button.setAttribute('aria-pressed',r===run)
    button.onclick=()=>{
      show(r)
      $('presets').querySelector('[aria-pressed=true]').focus()
    }
    $('presets').append(button)
    if(r===run)button.scrollIntoView({block:'nearest',inline:'nearest'})
  }
  $('stats').innerHTML=metric('Throughput',run.tps.toFixed(1),'tok/s')+metric('p95 latency',Math.round(run.p95),'ms')+
    metric('Output tokens',run.jobs.reduce((n,j)=>n+j.tokens.length,0),'')+metric('CPU workers launched',run.workers.length,'')+
    metric('Transferred',Math.round(run.bytes/1024),'KiB')
  $('request').replaceChildren(...run.jobs.map(j=>new Option(request(j.id),j.id)))
  $('time').max=run.ms
  $('failure').hidden=!run.fault
  if(run.fault){
    const {worker,at}=run.fault
    $('failure').innerHTML=`<span>${worker} stopped at ${ms(at)}. ${run.jobs.filter(j=>j.routes.length>1).length} requests resumed on another pipeline.</span><button class="push">Jump to failure</button>`
    $('failure').querySelector('button').onclick=()=>select(run.jobs.find(j=>j.routes.length>1)?.id??1,at)
  }
  topology()
  select(run.jobs[0].id)
}

function stop(){
  cancelAnimationFrame(animation)
  animation=null
  $('play').setAttribute('aria-label','Play replay')
  $('play').innerHTML='<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M4 2 14 8 4 14Z"/></svg>'
}

$('play').onclick=()=>{
  if(animation)return stop()
  if(+$('time').value>=run.ms)seek(0)
  $('play').setAttribute('aria-label','Pause replay')
  $('play').innerHTML='<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path stroke="currentColor" stroke-width="4" d="M5 2V14M11 2V14"/></svg>'
  let prev=performance.now()
  function tick(now){
    const next=Math.min(run.ms,+$('time').value+Math.max(0,now-prev)*+$('speed').value)
    seek(next)
    prev=now
    if(next===run.ms)stop()
    else animation=requestAnimationFrame(tick)
  }
  animation=requestAnimationFrame(tick)
}
$('time').oninput=()=>{stop();seek(+$('time').value)}
$('request').onchange=e=>select(+e.target.value)
$('next').onclick=()=>{stop();seek(commits.find(e=>e.end>+$('time').value).end);tracePacket()}
$('tracks').onclick=e=>{
  const svg=e.target.closest('svg')
  if(!svg)return
  const {x,width}=svg.getBoundingClientRect()
  const t=(e.clientX-x)*run.ms/width
  const event=eventsFor(svg.dataset.worker).find(e=>e.start<=t && e.end>=t)
  select(event?.id??job.id,t)
}
$('export').onclick=()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}))
  a.download='mesh-'+(run===local?'local':run.fail?'failure':run.policy)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

const form=$('run')
const {policy,fail,prompt}=form.elements
$('open').onclick=()=>{
  stop()
  if(!$('launch').disabled){
    policy.value=run?.policy||'work'
    fail.checked=run?.fail||false
    policy.onchange()
    $('stream').replaceChildren()
    $('progress').textContent=''
  }
  form.parentElement.showModal()
}
$('close').onclick=()=>form.parentElement.close()
policy.onchange=()=>{
  fail.disabled=policy.value==='single'
  if(fail.disabled)fail.checked=false
}

async function receive(body){
  const response=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  if(!response.ok)throw Error((await response.json()).error)
  const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
  const outputs=new Map()
  let buffer=''
  while(true){
    const {done,value}=await reader.read()
    if(done)throw Error('The connection closed before results arrived. Retry this workload.')
    const lines=(buffer+value).split('\n')
    buffer=lines.pop()
    for(const line of lines){
      const event=JSON.parse(line)
      if(event.type==='error')throw Error(event.error)
      if(event.type==='result')return event.run
      if(event.type==='status')$('progress').textContent=event.message
      if(event.type==='token'){
        if(!outputs.has(event.id)){
          const div=document.createElement('div')
          $('stream').append(div)
          outputs.set(event.id,div)
        }
        outputs.get(event.id).textContent=`${request(event.id)} · ${event.lane} · ${event.count} tokens   ${event.text}`
      }
    }
  }
}

form.onsubmit=async e=>{
  e.preventDefault()
  const body={policy:policy.value,fail:fail.checked,prompt:prompt.value}
  $('progress').textContent='Submitting workload…'
  $('stream').replaceChildren()
  $('open-label').textContent='View progress'
  $('status').hidden=false
  $('status').textContent='Workload running locally. Open progress to see token streams.'
  for(const input of [policy,fail,prompt,$('launch')])input.disabled=true
  try{
    local=await receive(body)
    show(local)
    form.parentElement.close()
    $('status').hidden=true
    window.scrollTo(0,0)
  }catch(error){
    $('status').textContent=$('progress').textContent=error.message+' Previous traces are unchanged.'
  }finally{
    for(const input of [policy,fail,prompt,$('launch')])input.disabled=false
    policy.onchange()
    $('open-label').textContent='Run workload'
  }
}

async function load(){
  try{
    const response=await fetch('/runs.json')
    if(!response.ok)throw Error()
    recordings=await response.json()
    const max=Math.max(...recordings.map(r=>r.tps))
    $('runs').innerHTML=recordings.map((r,i)=>`<tr><td><button data-index="${i}">${name(r)}</button></td>
      <td><i style="width:${100*r.tps/max}px"></i>${r.tps.toFixed(1)}</td><td>${ms(r.p95)}</td>
      <td>${ms(r.startupMs)}</td><td>${size(r.bytes)}</td><td>${r.verified?'Matched':'Unchecked'}</td></tr>`).join('')
    $('runs').onclick=e=>{
      const button=e.target.closest('button')
      if(button){
        show(recordings[+button.dataset.index])
        $('presets').querySelector('[aria-pressed=true]').focus()
        window.scrollTo(0,0)
      }
    }
    show(recordings[2])
    $('status').hidden=true
  }catch{
    $('status').textContent='Recorded traces could not be opened. Check the local server or run a new workload.'
    const retry=document.createElement('button')
    retry.textContent='Retry'
    retry.onclick=load
    $('status').append(retry)
  }
}
load()
