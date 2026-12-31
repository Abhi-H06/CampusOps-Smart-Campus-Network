/* CampusOps 3.0 | separate real PC telemetry and virtual campus data */
(() => {
'use strict';
const app = document.getElementById('app');
const safeStorage = {get(k){try{return window.localStorage.getItem(k);}catch(_){return null;}},set(k,v){try{window.localStorage.setItem(k,v);}catch(_){}}};
const state = { page:'overview', data:null, live:null, liveError:'', liveWindow:'15m', error:'', loading:false, refreshAt:null, sidebar:false, modal:false,
  drawer:null, search:'', status:'all', zone:'all', type:'all', sort:'name', sortDir:1,
  incidentTab:'open', severity:'all', range:'all', series:'traffic', auto:true,
  monitor:null, monitorError:'', monitorTab:'active', ruleEditor:false, notifications:safeStorage.get('campusops-desktop-notify')==='yes',
  infra:null, infraError:'', infraSelected:null, infraModal:false,
  auth:null, authError:'', ml:null, mlError:'', mlBenchmark:null, security:null, users:null, ops:null, pwdModal:false,
  theme:safeStorage.get('campusops-theme') || 'light' };
document.documentElement.dataset.theme = state.theme;

const paths = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  network:'<rect x="9" y="2.5" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="5.5" rx="1"/><rect x="16" y="16" width="6" height="5.5" rx="1"/><path d="M12 8.5v3M5 16v-4.5h14V16"/>',
  layers:'<path d="m12 2 9 5-9 5-9-5 9-5Zm-9 10 9 5 9-5M3 17l9 5 9-5"/>',
  server:'<rect x="3" y="3" width="18" height="7" rx="1.5"/><rect x="3" y="14" width="18" height="7" rx="1.5"/><path d="M7 6.5h.01M7 17.5h.01M11 6.5h7M11 17.5h7"/>',
  alert:'<path d="M11.13 3.12 2.45 18.15A2 2 0 0 0 4.18 21h15.64a2 2 0 0 0 1.73-2.85L12.87 3.12a1 1 0 0 0-1.74 0Z"/><path d="M12 9v4M12 17h.01"/>',
  chart:'<path d="M3 3v18h18M7 15l4-4 4 3 5-7"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .33 1.88l.06.06-1.9 1.9-.06-.06A1.7 1.7 0 0 0 16 18.5a1.7 1.7 0 0 0-1 1.55V21h-3v-.95a1.7 1.7 0 0 0-1.05-1.55 1.7 1.7 0 0 0-1.86.32l-.07.06-1.9-1.9.06-.07A1.7 1.7 0 0 0 7.5 15 1.7 1.7 0 0 0 5.95 14H5v-3h.95A1.7 1.7 0 0 0 7.5 10a1.7 1.7 0 0 0-.32-1.86l-.06-.07 1.9-1.9.07.06A1.7 1.7 0 0 0 11 6.5 1.7 1.7 0 0 0 12 4.95V4h3v.95A1.7 1.7 0 0 0 16 6.5a1.7 1.7 0 0 0 1.86-.32l.07-.06 1.9 1.9-.06.07A1.7 1.7 0 0 0 19.5 10a1.7 1.7 0 0 0 1.55 1H22v3h-.95A1.7 1.7 0 0 0 19.4 15Z"/>',
  chevron:'<path d="m9 18 6-6-6-6"/>', down:'<path d="m6 9 6 6 6-6"/>', arrow:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
  refresh:'<path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.5 9a7 7 0 0 1 12.2-2L20 12M4 12l2.3 5A7 7 0 0 0 18.5 15"/>',
  plus:'<path d="M12 5v14M5 12h14"/>', download:'<path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  search:'<circle cx="10.8" cy="10.8" r="7"/><path d="m16 16 5 5"/>',
  check:'<path d="m5 12 4 4L19 6"/>', close:'<path d="M18 6 6 18M6 6l12 12"/>',
  pause:'<path d="M9 5v14M15 5v14"/>', play:'<path d="m7 4 13 8-13 8z"/>',
  wifi:'<path d="M2 9a16 16 0 0 1 20 0M5.5 12.8a11 11 0 0 1 13 0M9 16.6a5.2 5.2 0 0 1 6 0M12 20h.01"/>',
  router:'<rect x="2" y="8" width="20" height="11" rx="2"/><path d="M7 13h.01M11 13h.01M15 13h4M6 8 8 3m10 5-2-5"/>',
  switch:'<rect x="2" y="7" width="20" height="10" rx="2"/><path d="M6 11h2m4 0h2m4 0h2M6 14h2m4 0h2m4 0h2"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
  shield:'<path d="M12 2 4.5 5v6c0 5 3.3 9.2 7.5 11 4.2-1.8 7.5-6 7.5-11V5L12 2Z"/><path d="m9 12 2 2 4-4"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.5 1.5m11.2 11.2 1.5 1.5M2 12h2m16 0h2M4.9 19.1l1.5-1.5M17.6 6.4l1.5-1.5"/>',
  moon:'<path d="M20.3 14.4A8.5 8.5 0 0 1 9.6 3.7a8.5 8.5 0 1 0 10.7 10.7Z"/>',
  filter:'<path d="M4 7h16M7 12h10M10 17h4"/>',
  menu:'<path d="M4 7h16M4 12h16M4 17h16"/>',
  activity:'<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  external:'<path d="M13 4h7v7M20 4l-9 9M20 13v7H4V4h7"/>',
  info:'<circle cx="12" cy="12" r="10"/><path d="M12 10v7M12 7h.01"/>',
  file:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
  bolt:'<path d="m13 2-9 12h7l-1 8 10-12h-7V2Z"/>',
  monitor:'<rect x="2" y="3" width="20" height="15" rx="2"/><path d="M8 22h8M12 18v4"/>'
};
const ic=(name,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths[name] || paths.info}</svg>`;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(n,d=0)=>Number(n||0).toLocaleString('en-IN',{minimumFractionDigits:d,maximumFractionDigits:d});
const unitTraffic=n=>n>=1000?`${num(n/1000,2)} <small>Gbps</small>`:`${num(n,0)} <small>Mbps</small>`;
const pct=(a,b)=>b>0?Math.min(100,Math.max(0,a/b*100)):0;
const fmtTime=iso=>iso?new Date(iso).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'}):'–';
const fmtDate=iso=>iso?new Date(iso).toLocaleDateString('en-IN',{day:'2-digit',month:'short',year:'numeric'}):'–';
const ago=iso=>{if(!iso)return '—';const sec=Math.max(0,(Date.now()-new Date(iso).getTime())/1000);return sec<60?'just now':sec<3600?`${Math.floor(sec/60)} min ago`:sec<86400?`${Math.floor(sec/3600)} hr ago`:fmtDate(iso);};
const byId=id=>state.data?.devices.find(d=>d.id===id);
const activeAlerts=()=>state.data?.alerts.filter(a=>!a.resolved_at)||[];
const severity=a=>a==='critical'?'critical':a==='warning'?'warning':'normal';
const health=d=>d.health==='down'?'down':d.health==='warning'?'warning':'healthy';
const statusLabel=d=>d.status==='offline'?'Offline':d.health==='warning'?'Degraded':'Healthy';
const chip=(name,klass='')=>`<span class="pill ${klass}"><span class="pill-dot"></span>${esc(name)}</span>`;
const healthChip=d=>chip(statusLabel(d),health(d));
const severityChip=a=>chip(a.severity==='critical'?'Critical':a.severity==='warning'?'Warning':'Info',severity(a.severity));
const modeButton=(action,label,klass='',iconName)=>`<button type="button" class="btn ${klass}" data-action="${action}">${iconName?ic(iconName,15):''}<span>${label}</span></button>`;
const section=(title,sub='',extras='')=>`<div class="panel-head"><div class="panel-heading"><h2>${title}</h2>${sub?`<p>${sub}</p>`:''}</div>${extras?`<div class="panel-tools">${extras}</div>`:''}</div>`;
const pageHead=(title,subtitle,right='')=>`<div class="page-heading"><div><div class="page-kicker">NETWORK OPERATIONS <span>/</span> ${esc(title.toUpperCase())}</div><h1>${title}</h1><p>${subtitle}</p></div><div class="page-actions">${right}</div></div>`;
const navs=[['overview','Overview','grid'],['live','Local telemetry','monitor'],['monitor','Detection & alerts','activity'],['ml','ML anomaly analytics','chart'],['infrastructure','Infrastructure','router'],['topology','Network topology','network'],['devices','Device inventory','server'],['incidents','Incident center','alert'],['analytics','Traffic analytics','chart'],['security','Security & access','shield'],['settings','Configuration','settings'],['operations','Operations & recovery','server']];
const navItem=([id,name,symbol])=>id==='operations'&&state.auth?.user?.role!=='admin'?'':`<button type="button" class="nav-link ${state.page===id?'is-active':''}" data-action="nav" data-page="${id}">${ic(symbol,17)}<span>${name}</span>${id==='incidents'&&activeAlerts().length?`<span class="nav-count">${activeAlerts().length}</span>`:''}</button>`;
const menu=()=>`<aside class="sidebar ${state.sidebar?'open':''}"><div class="brand"><div class="brand-symbol">${ic('network',24)}</div><div><strong>CAMPUS<span>OPS</span></strong><small>NETWORK OPERATIONS</small></div></div><div class="environment-selector">${ic('layers',15)} <div><b>Campus environment</b><small>Local sandbox</small></div>${ic('down',13)}</div><div class="nav-scroll"><div class="nav-caption">MONITOR</div>${navs.slice(0,9).map(navItem).join('')}<div class="nav-caption nav-caption-later">MANAGE</div>${navs.slice(9).map(navItem).join('')}</div><div class="sidebar-foot"><div class="side-monitor"><div class="side-monitor-top"><span class="s-dot"></span><b>Local services</b><span>ONLINE</span></div><p>Real PC counters and a separate campus training simulation.</p></div><div class="identity"><div class="avatar">${esc((state.auth?.user?.display_name||'CO').slice(0,2).toUpperCase())}</div><div><strong>${esc(state.auth?.user?.display_name||'Operator')}</strong><small>${esc((state.auth?.user?.role||'viewer').toUpperCase())} · Local</small></div><button class="side-logout" type="button" data-action="auth-logout" aria-label="Sign out" title="Sign out">${ic('external',14)}</button></div></div></aside>`;
const shell=(body)=>{let s=state.data.summary;let pageName=navs.find(n=>n[0]===state.page)?.[1]||'Overview';return `<div class="app-shell">${menu()}<div class="work-area"><header class="topbar"><div class="topbar-left"><button type="button" class="icon-btn mobile-nav" data-action="mobile" aria-label="Open navigation">${ic('menu',20)}</button><span class="top-home">Workspace</span>${ic('chevron',13)}<strong>${esc(pageName)}</strong></div><div class="topbar-right"><span class="top-date">${new Date().toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}</span><span class="sync-state"><span class="s-dot"></span> Updated ${fmtTime(state.data.generated_at)}</span><button class="icon-btn" title="Search devices" data-action="search-open">${ic('search',17)}</button><button class="icon-btn" title="${state.theme==='light'?'Dark':'Light'} appearance" data-action="theme">${ic(state.theme==='light'?'moon':'sun',17)}</button><button class="icon-btn" title="Refresh now" data-action="refresh">${ic('refresh',17)}</button></div></header><div class="workspace">${state.page==='operations'?`<div class="simulation-notice real-notice"><div>${ic('shield',15)}<strong>Local deployment and encrypted recovery</strong><span>Maintenance commands run locally in a terminal. No database backups are downloaded through the browser.</span></div><span>ADMIN ONLY</span></div>`:state.page==='security'?`<div class="simulation-notice real-notice"><div>${ic('shield',15)}<strong>Local security audit</strong><span>Sign-in events, operator actions, measured anomalies and device diagnostics.</span></div><span>AUTHENTICATED</span></div>`:state.page==='ml'?`<div class="simulation-notice real-notice"><div>${ic('activity',15)}<strong>Real PC / machine learning</strong><span>Unsupervised score; not verified intrusion detection.</span></div><span>LOCAL ML</span></div>`:state.page==='infrastructure'?`<div class="simulation-notice real-notice"><div>${ic('shield',15)}<strong>Authorized infrastructure checks</strong><span>Only manually approved private IPv4 targets. Results are live reachability probes, never simulated.</span></div><span>REAL TARGET CHECKS</span></div>`:['live','monitor'].includes(state.page)?`<div class="simulation-notice real-notice"><div>${ic('shield',15)}<strong>Verified source: this computer</strong><span>Actual network-interface byte and packet counters. No router access, scanning, speed tests or packet capture.</span></div><span>REAL LOCAL DATA</span></div>`:`<div class="simulation-notice"><div>${ic('info',15)}<strong>Simulation environment</strong><span>Campus metrics, devices and incidents are synthetic. Local PC counters are shown separately.</span></div><span>DEMO DATA</span></div>`}${state.error?`<div class="error-banner">${ic('alert')} ${esc(state.error)}</div>`:''}${body}<footer class="footer"><span>CampusOps <strong>7.0</strong> · Network operations prototype</span><span>Local FastAPI · real PC detection + approved device checks + virtual campus · ${s.total_devices} virtual assets</span></footer></div></div></div>${state.sidebar?'<button class="sidebar-scrim" data-action="mobile"></button>':''}${state.modal?simulationModal():''}${state.drawer?deviceDrawer():''}${state.ruleEditor?monitorRulesModal():''}${state.infraModal?infraAddModal():''}<div id="toast-area" class="toast-area" role="status"></div>`;};

function sparkline(values,color='var(--blue)'){
  if(!values?.length)return'';
  const w=108,h=30,lo=Math.min(...values),hi=Math.max(...values),span=hi-lo||1;
  let pts=values.map((v,i)=>`${(i/(values.length-1))*w},${h-2-((v-lo)/span)*(h-5)}`).join(' ');
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
function metric(label,value,detail,iconName,values=[],color='var(--blue)',indicator=''){
  return `<div class="metric-item"><div class="metric-header"><span>${label}</span><span class="metric-ic">${ic(iconName,17)}</span></div><div class="metric-value">${value}</div><div class="metric-bottom"><span class="${indicator}">${detail}</span>${values.length?sparkline(values,color):''}</div></div>`;
}
function chartSvg(seriesKey='traffic',compact=false){
  const all=state.data.history||[];
  const cutoff={all:0,'30m':30,'1h':60,'2h':120}[state.range]||0;
  let data=cutoff?all.filter(r=>new Date(r.created_at)>Date.now()-cutoff*60000):all;
  if(data.length<2)data=all.slice(-20);
  const key=seriesKey==='latency'?'avg_latency_ms':seriesKey==='clients'?'clients':'traffic_mbps';
  const vals=data.map(r=>Number(r[key]||0));
  const w=850,h=compact?204:260,left=55,right=22,top=15,bottom=39,innerW=w-left-right,innerH=h-top-bottom;
  const max=Math.max(...vals,1),min=Math.min(...vals,0); let low=seriesKey==='latency'?Math.max(0,Math.floor(min*.75/10)*10):0;
  let high=Math.max(max*1.13,low+10);
  if(seriesKey==='latency') high=Math.ceil(high/20)*20;
  else high=Math.ceil(high/200)*200;
  const X=i=>left+(i/Math.max(1,vals.length-1))*innerW;
  const Y=v=>top+innerH-((v-low)/(high-low))*innerH;
  const pts=vals.map((v,i)=>[X(i),Y(v)]);
  const line=pts.map(([x,y],i)=>`${i?'L':'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const area=`${line} L${X(vals.length-1)},${top+innerH} L${X(0)},${top+innerH} Z`;
  const title=seriesKey==='latency'?'Latency (ms)':seriesKey==='clients'?'Connected clients':'Throughput (Mbps)';
  const grid=Array.from({length:5},(_,i)=>{let v=low+(high-low)/4*i,y=Y(v);return `<line x1="${left}" y1="${y}" x2="${w-right}" y2="${y}" class="chart-grid"/><text x="${left-12}" y="${y+4}" text-anchor="end" class="chart-axis">${num(v,v<10?1:0)}</text>`;}).join('');
  const labels=[0,.25,.5,.75,1].map(t=>{const index=Math.round(t*(data.length-1));return `<text class="chart-axis" x="${X(index)}" y="${h-9}" text-anchor="middle">${fmtTime(data[index]?.created_at)}</text>`;}).join('');
  return `<div class="chart-wrap"><div class="chart-unit">${title}</div><svg class="graph" viewBox="0 0 ${w} ${h}" role="img" aria-label="${title} history graph with ${data.length} samples"><defs><linearGradient id="area-${seriesKey}-${compact?'s':'l'}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#3b77af" stop-opacity=".17"/><stop offset="1" stop-color="#3b77af" stop-opacity=".01"/></linearGradient></defs>${grid}${labels}<path d="${area}" fill="url(#area-${seriesKey}-${compact?'s':'l'})"/><path d="${line}" stroke="var(--blue)" stroke-width="2.4" fill="none" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/><circle cx="${pts.at(-1)?.[0]}" cy="${pts.at(-1)?.[1]}" r="4" fill="var(--blue)" stroke="var(--card)" stroke-width="2"/><line x1="${left}" y1="${top+innerH}" x2="${w-right}" y2="${top+innerH}" class="chart-baseline"/></svg><div class="graph-legend"><span><i></i>${title}</span><span>${data.length} collected samples · ${state.range==='all'?'available history':state.range}</span></div></div>`;
}
function rangeTabs(){return `<div class="mini-tabs">${[['30m','30 min'],['1h','1 hour'],['all','All']].map(([val,label])=>`<button data-action="range" data-value="${val}" class="${state.range===val?'active':''}">${label}</button>`).join('')}</div>`;}
function utilBar(dev){const pctVal=dev.util_pct??pct(dev.throughput_mbps,dev.capacity_mbps);return `<div class="util-inline"><div class="bar"><span class="${pctVal>=85?'hot':pctVal>=70?'warm':''}" style="width:${Math.min(100,pctVal)}%"></span></div><b>${num(pctVal,0)}%</b></div>`;}
function deviceTypeIcon(type){return ic(type==='Router'?'router':type==='Switch'?'switch':type==='Access Point'?'wifi':'server',16);}
function alertPreview(a){const d=byId(a.device_id);return `<div class="incident-preview"><div class="incident-row-top"><span class="severity-text ${severity(a.severity)}"><span class="s-dot"></span>${esc(a.severity.toUpperCase())}</span><span>${ago(a.created_at)}</span></div><strong>${esc(a.title)}</strong><div class="incident-where">${esc(a.device_name)} <span>·</span> ${esc(a.zone)}</div><div class="incident-actions"><button data-action="inspect-device" data-id="${esc(a.device_id)}">Inspect device ${ic('arrow',12)}</button>${!a.acknowledged?`<button data-action="ack" data-id="${a.id}">Acknowledge</button>`:`<span class="ack-tag">Acknowledged</span>`}</div></div>`;}
function zoneHealthRow(z){const p=pct(z.traffic_mbps,z.capacity_mbps);const offline=z.devices-z.online;return `<div class="zone-item"><div class="zone-top"><span><span class="zone-marker ${offline?'bad':''}"></span><b>${esc(z.name)}</b></span><span>${z.online}/${z.devices} online</span></div><div class="zone-bottom"><div class="bar"><span class="${p>=85?'hot':p>=70?'warm':''}" style="width:${p}%"></span></div><span>${num(p,0)}% usage</span></div></div>`;}
function overview(){const {summary:s,history:h,devices:d,zones:z,events:ev}=state.data; const open=activeAlerts();const attention=d.filter(x=>x.health!=='healthy').sort((a,b)=>a.status===b.status?b.util_pct-a.util_pct:a.status==='offline'?-1:1);return `
  ${pageHead('Network overview','Campus infrastructure health, traffic and operational alerts.',`${modeButton('export-devices','Export inventory','btn-outline','download')}${modeButton('sim-open','Simulate an event','btn-primary','plus')}`)}
  ${liveOverviewStrip()}
  ${state.monitor?.summary?.active?`<button class="mon-overview-alert" data-action="nav" data-page="monitor">${ic('alert',16)} <b>${state.monitor.summary.active} active real-PC monitor alert(s)</b><span>Open local detection center</span>${ic('arrow',14)}</button>`:''}
  <div class="kpi-surface kpi-five">
    ${metric('Device availability',`${num(s.uptime_percent,1)}<small>%</small>`,`${s.online_devices} of ${s.total_devices} devices online`,'shield',h.map(x=>x.online_percent).slice(-18),'var(--green)',s.offline_devices?'text-danger':'text-success')}
    ${metric('Aggregate throughput',unitTraffic(s.traffic_mbps),'Total traffic across virtual devices','activity',h.map(x=>x.traffic_mbps).slice(-18))}
    ${metric('Wi-Fi clients',num(s.connected_clients),'Connected in this sample','wifi',h.map(x=>x.clients).slice(-18))}
    ${metric('Mean device latency',`${num(s.avg_latency_ms,1)}<small>ms</small>`,'Average of reachable nodes','clock',h.map(x=>x.avg_latency_ms).slice(-18))}
    ${metric('Active incidents',`${s.active_alerts}` ,`${s.critical_alerts} critical requiring review`,'alert',[], 'var(--red)',s.critical_alerts?'text-danger':'')}
  </div>
  <div class="content-grid overview-grid">
    <section class="panel wide-panel">${section('Network traffic','Aggregate throughput across simulated network nodes',rangeTabs())}${chartSvg('traffic',true)}<div class="panel-foot-note">${ic('activity',14)} Data updates while this dashboard is open. Historical data is stored locally.</div></section>
    <section class="panel incident-panel">${section('Incident queue',`${open.length} unresolved · ${open.filter(a=>a.severity==='critical').length} critical`,`<button class="text-link" data-action="nav" data-page="incidents">Incident center ${ic('arrow',14)}</button>`)}<div class="incident-list">${open.length?open.slice(0,3).map(alertPreview).join(''):`<div class="empty-state compact">${ic('shield',24)}<strong>No open incidents</strong><span>All simulated issues are resolved.</span></div>`}</div>${open.length>3?`<button class="panel-bottom-link" data-action="nav" data-page="incidents">View ${open.length-3} more incidents ${ic('arrow',13)}</button>`:''}</section>
    <section class="panel topology-overview">${section('Campus network map','Device-level connectivity and upstream dependencies',`<button class="text-link" data-action="nav" data-page="topology">Full topology ${ic('arrow',14)}</button>`)}${topologyGraphic(true)}<div class="legend-row"><span><i class="legend-dot good"></i> Healthy</span><span><i class="legend-dot warn"></i> Degraded</span><span><i class="legend-dot bad"></i> Offline</span><span class="legend-right">Click any device to inspect</span></div></section>
    <section class="panel site-panel">${section('Site health','Availability and load by campus zone')}<div class="zones">${z.map(zoneHealthRow).join('')}</div></section>
    <section class="panel full-panel events-panel">${section('Latest activity','Recorded actions and network events',`<button class="text-link" data-action="nav" data-page="incidents">View incident history ${ic('arrow',14)}</button>`)}${eventRows(ev.slice(0,4))}</section>
  </div>`;}

// The local telemetry screen is intentionally isolated from simulator readings.
const fmtBytes=n=>{if(n===null||n===undefined)return 'Unknown';let v=Number(n),i=0;const u=['B','KB','MB','GB','TB'];while(v>=1024&&i<u.length-1){v/=1024;i++;}return `${num(v,i<2?0:2)} ${u[i]}`;};
const fmtRate=v=>{if(v===null||v===undefined)return '—';const n=Number(v);return n>=1?`${num(n,2)} Mbps`:n>=.001?`${num(n*1000,1)} Kbps`:`${num(n*1000000,0)} bps`;};
const liveRangeTabs=()=>`<div class="mini-tabs">${[['5m','5 min'],['15m','15 min'],['1h','1 hour'],['6h','6 hours']].map(([v,t])=>`<button data-action="local-range" data-value="${v}" class="${state.liveWindow===v?'active':''}">${t}</button>`).join('')}</div>`;
function liveOverviewStrip(){
  const l=state.live,c=l?.current,ok=c?.rate_ready;
  const down=ok?fmtRate(c.download_mbps):'Collecting…';
  const up=ok?fmtRate(c.upload_mbps):'Collecting…';
  return `<button class="live-bridge" type="button" data-action="nav" data-page="live"><span class="live-bridge-label"><span class="real-mark">${ic('activity',15)} REAL PC</span><span><b>Local interface telemetry</b><small>${c?esc(c.name):'Awaiting network adapter'} · Source: your own computer</small></span></span><span class="live-bridge-rates"><b>↓ ${down}</b><b>↑ ${up}</b></span><span class="live-bridge-link">Open monitor ${ic('arrow',15)}</span></button>`;
}
function liveChart(rows){
  if(!rows || rows.length<2) return `<div class="live-chart-empty">${ic('activity',27)}<strong>Building the real traffic timeline</strong><span>The first measurement sets a baseline. Leave the dashboard running and use your internet connection to generate more samples. Nothing is fabricated.</span></div>`;
  const w=1000,h=300,left=64,right=20,top=15,bottom=42,iw=w-left-right,ih=h-top-bottom;
  const max=Math.max(.02,...rows.flatMap(r=>[Number(r.download_mbps)||0,Number(r.upload_mbps)||0]));
  const cap=max*1.18;
  const xx=i=>left+(rows.length===1?0:i/(rows.length-1)*iw);
  const yy=v=>top+ih-(Number(v)||0)/cap*ih;
  const pathFor=key=>rows.map((r,i)=>`${i===0?'M':'L'}${xx(i).toFixed(2)} ${yy(r[key]).toFixed(2)}`).join(' ');
  const guides=[0,.25,.5,.75,1].map(k=>`<line x1="${left}" y1="${top+ih*(1-k)}" x2="${w-right}" y2="${top+ih*(1-k)}" stroke="var(--border-soft)" stroke-dasharray="3 4"/><text x="${left-12}" y="${top+ih*(1-k)+4}" text-anchor="end" fill="var(--muted)" font-size="12">${num(cap*k,cap<1?2:1)}</text>`).join('');
  const first=rows[0],last=rows[rows.length-1],half=rows[Math.floor(rows.length/2)];
  const timeLabels=[[left,first],[left+iw/2,half],[left+iw,last]].map(([x,r])=>`<text x="${x}" y="${h-11}" text-anchor="middle" fill="var(--muted)" font-size="12">${esc(fmtTime(r.recorded_at))}</text>`).join('');
  return `<div class="live-plot"><div class="live-chart-caption"><span>Mbps · Actual adapter traffic</span><span>${rows.length} plotted readings · ${esc(state.liveWindow)}</span></div><svg class="live-plot-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Measured download and upload Mbps history">${guides}<path d="${pathFor('download_mbps')}" class="line-download" fill="none"/><path d="${pathFor('upload_mbps')}" class="line-upload" fill="none"/>${timeLabels}</svg><div class="live-chart-legend"><span><i class="line-key down"></i>Download</span><span><i class="line-key up"></i>Upload</span><small>Measured from received/sent byte deltas divided by actual sample time.</small></div></div>`;
}
function livePage(){
  const l=state.live;
  const header=pageHead('Local device telemetry','Actual network-adapter counters from this computer, measured over time.',`${modeButton('export-local','Export real CSV','btn-outline','download')}${modeButton('refresh','Refresh now','btn-primary','refresh')}`);
  if(!l)return `${header}<section class="panel live-loading">${ic('activity',28)}<h2>Connecting to Windows network telemetry</h2><p>${esc(state.liveError||'Waiting for collector response...')}</p><button class="btn" data-action="refresh">Try again</button></section>`;
  const c=l.current,rate=c?.rate_ready;
  const notReady='–';
  const download=rate?fmtRate(c.download_mbps):notReady;
  const upload=rate?fmtRate(c.upload_mbps):notReady;
  const link=c?.speed_mbps?`${num(c.speed_mbps)} Mbps`:'Not reported';
  const aList=l.adapters||[];
  const options=[`<option value="auto" ${l.selection==='auto'?'selected':''}>Automatic selection (recommended)</option>`].concat(aList.map(a=>`<option value="${esc(a.name)}" ${l.selection===a.name?'selected':''}>${esc(a.name)}${a.is_up?'':' (down)'}</option>`)).join('');
  return `${header}
    <div class="real-source-line"><span class="real-mark">${ic('check',14)} LOCAL HARDWARE COUNTERS</span><span><strong>Data scope:</strong> This computer only</span><span><strong>Collector:</strong> ${l.collector_running?'Running':'Not active'}</span><span><strong>Sample:</strong> ${l.sampled_at?fmtTime(l.sampled_at):'Waiting...'}</span></div>
    ${l.error?`<div class="live-warning">${ic('alert',16)} ${esc(l.error)}</div>`:''}
    <div class="live-selector panel"><div><label for="live-adapter">Active network interface</label><select id="live-adapter" data-field="live-adapter">${options}</select></div><div class="live-connection">${c?`<span class="status-indicator ${c.is_up?'up':'down'}"></span><b>${c.is_up?'Link reported UP':'Link reported DOWN'}</b><small> ${esc(c.ipv4||'IPv4 not provided')} · ${l.selection==='auto'?'auto-selected':'manually selected'}</small>`:'<b>No eligible interface selected</b>'}</div><div class="live-selector-right"><span>Read-only counters</span><small>2-second backend polling</small></div></div>
    <div class="live-kpi-grid">
      <div class="live-kpi"><span class="live-kpi-title">Download traffic ${ic('arrow',14)}</span><strong class="live-primary">${download}</strong><small>Measured bytes received per second</small></div>
      <div class="live-kpi"><span class="live-kpi-title">Upload traffic ${ic('arrow',14)}</span><strong class="live-primary">${upload}</strong><small>Measured bytes sent per second</small></div>
      <div class="live-kpi"><span class="live-kpi-title">Interface link speed ${ic('activity',14)}</span><strong>${link}</strong><small>Reported adapter speed, not an internet speed test</small></div>
      <div class="live-kpi"><span class="live-kpi-title">Link utilization ${ic('layers',14)}</span><strong>${rate&&c.link_utilization_pct!==null?num(c.link_utilization_pct,2)+'%':'N/A'}</strong><small>${c?.speed_mbps?'Approximate Rx + Tx / reported link speed':'Unavailable because link speed is unknown'}</small></div>
    </div>
    <div class="content-grid live-layout">
      <section class="panel live-chart-panel">${section('Measured transfer rates','Received and sent traffic for the selected local network interface',liveRangeTabs())}${liveChart(l.history||[])}<div class="panel-foot-note">${ic('info',14)} Counters are collected on this computer. Idle connections may show near-zero rates. Historical samples are saved in a separate SQLite database.</div></section>
      <section class="panel live-counter-panel">${section('Interface diagnostics','Read-only values reported by the OS')}<div class="live-diagnostic">
        <div><span>IPv4 address</span><b class="mono">${esc(c?.ipv4||'Unavailable')}</b></div>
        <div><span>Received since OS counters began</span><b>${c?fmtBytes(c.bytes_received):notReady}</b></div>
        <div><span>Sent since OS counters began</span><b>${c?fmtBytes(c.bytes_sent):notReady}</b></div>
        <div><span>Receive packets / s</span><b>${rate?num(c.download_pps,1):notReady}</b></div>
        <div><span>Transmit packets / s</span><b>${rate?num(c.upload_pps,1):notReady}</b></div>
        <div><span>Reported input errors</span><b>${c?num(c.errors_in):notReady}</b></div>
        <div><span>Reported output errors</span><b>${c?num(c.errors_out):notReady}</b></div>
        <div><span>Interface MTU</span><b>${c?.mtu||'Unknown'}</b></div>
        <div><span>Rate measurement</span><b>${rate?'Ready':'Warming up / link down'}</b></div>
      </div></section>
      <section class="panel full-panel live-adapter-panel">${section('Network interfaces detected',`${aList.length} adapters reported by this computer`,`<span class="local-source-stamp">SOURCE: OS INTERFACE COUNTERS</span>`)}
        <div class="table-scroll"><table class="data-table local-table"><thead><tr><th>ADAPTER</th><th>LINK</th><th>IP ADDRESS</th><th>REPORTED SPEED</th><th>DOWNLOAD</th><th>UPLOAD</th><th>ERR IN/OUT</th></tr></thead><tbody>
        ${aList.length?aList.map(a=>`<tr class="${a.selected?'local-selected':''}"><td><button class="local-adapter-name" data-action="select-local" data-value="${esc(a.name)}"><b>${esc(a.name)}</b><small>${a.selected?'Selected adapter':a.is_virtual?'Virtual adapter':'Local interface'}</small></button></td><td><span class="link-tag ${a.is_up?'up':'down'}"><i></i>${a.is_up?'Up':'Down'}</span></td><td class="mono">${esc(a.ipv4||'—')}</td><td>${a.speed_mbps?num(a.speed_mbps)+' Mbps':'Unknown'}</td><td class="tabular">${a.rate_ready?fmtRate(a.download_mbps):'—'}</td><td class="tabular">${a.rate_ready?fmtRate(a.upload_mbps):'—'}</td><td>${num(a.errors_in)} / ${num(a.errors_out)}</td></tr>`).join(''):`<tr><td colspan="7"><div class="empty-state">No adapter counters available on this computer.</div></td></tr>`}
        </tbody></table></div></section>
      <section class="panel full-panel live-guidance">${section('Measurement notes','Interpret the real readings correctly')}<div class="live-explain-grid"><div><b>Measured, not simulated</b><p>Incoming and outgoing bytes are read from operating-system network-interface counters. The virtual campus dashboard is not mixed into these readings.</p></div><div><b>Not an internet speed test</b><p>Rate is observed traffic usage, not maximum available bandwidth. Link speed may be unavailable on some network drivers.</p></div><div><b>Privacy and permissions</b><p>No sniffing, active scans, device discovery or capture of websites, passwords or packet contents. Campus devices require separate IT approval.</p></div></div></section>
    </div>`;
}

// Phase 4: operations-grade alert workflow for THIS PC's OS counters only.
const monitorRuleRows = [
  ['traffic_spike','Traffic spike','spike_enabled','Baseline-relative anomaly · rolling median + MAD'],
  ['high_utilization','High link utilization','high_util_enabled','3 consecutive readings above threshold · driver speed required'],
  ['link_down','Adapter disconnected','link_down_enabled','Selected interface reports link down'],
  ['interface_errors','Interface errors','error_enabled','OS error counters rise between samples'],
];
const monitorStatusName = s => ({learning:'LEARNING',ready:'READY',paused:'PAUSED',no_adapter:'NO ADAPTER',link_down:'LINK DOWN'}[s]||'STARTING');
const monitorAlertRows = (records) => records.length ? records.map(a=>`
  <tr class="mon-alert-tr ${a.status==='open'?'mon-unread':''}">
    <td><span class="mon-event-sev ${esc(a.severity)}"><i></i>${esc(a.severity.toUpperCase())}</span></td>
    <td><div class="mon-event-title">${esc(a.title)}</div><div class="mon-event-desc">${esc(a.detail)}</div>
      <div class="mon-evidence">${esc(a.source==='test'?'TEST SIGNAL · NOT REAL TRAFFIC':'LOCAL OS COUNTERS')} · ${esc(a.adapter)} · ${esc(a.rule_id.replaceAll('_',' '))}</div></td>
    <td><span class="mon-status ${esc(a.status)}">${esc(a.status)}</span></td>
    <td><span class="mon-time">${esc(fmtDate(a.created_at))}<br>${esc(fmtTime(a.created_at))}</span></td>
    <td class="mon-row-actions">${a.status==='open'?`<button class="btn btn-small" data-action="monitor-ack" data-id="${a.id}">Acknowledge</button>`:''}
      ${a.status!=='resolved'?`<button class="btn btn-small btn-outline" data-action="monitor-resolve" data-id="${a.id}">Resolve</button>`:'<span class="mon-dash">—</span>'}</td>
  </tr>`).join('') : `<tr><td colspan="5"><div class="mon-empty">${ic('shield',22)}<b>No matching alerts</b><span>Real alerts are recorded only when measured conditions cross your configured rules. Use “Test alert” to check the workflow.</span></div></td></tr>`;
function monitorPage(){
  const m=state.monitor,l=state.live;
  const header=pageHead('Detection & alerts','Local adapter anomaly monitoring, rule configuration, incident response and audit history.',`${modeButton('monitor-export','Export alert log','btn-outline','download')}${modeButton('monitor-test','Test alert','btn-outline','bolt')}`);
  if(!m)return `${header}<section class="panel mon-wait">${ic('activity',26)}<h2>Connecting to local detection engine</h2><p>${esc(state.monitorError||'Waiting for local signal...')}</p></section>`;
  const b=m.baseline,s=m.summary,r=m.rules;
  const status=monitorStatusName(b.phase);
  const current=l?.current;
  const activeRecords=m.alerts.filter(a=>a.status!=='resolved');
  const rows=state.monitorTab==='active'?activeRecords:state.monitorTab==='history'?m.alerts.filter(a=>a.status==='resolved'):m.alerts;
  const configured=monitorRuleRows.filter(x=>r[x[2]]).length;
  const notifySupported='Notification' in window;
  const notificationsActive=notifySupported && window.Notification.permission==='granted' && state.notifications;
  const monitored=b.monitor_adapter||'No adapter selected';
  const observed=b.observed_mbps===null?'Waiting for samples':fmtRate(b.observed_mbps);
  const median=b.baseline_median_mbps===null?'Learning…':fmtRate(b.baseline_median_mbps);
  const progress=Math.min(100,Math.round(b.samples_learned/b.samples_required*100));
  const phaseInfo=b.phase==='ready'?'Adaptive baseline established from local measurements':b.phase==='learning'?`Learning normal traffic · ${b.samples_learned} of ${b.samples_required} samples`:b.phase==='paused'?'Rule processing is paused':b.phase==='link_down'?'Selected adapter reported disconnected':'Select an active adapter in Local telemetry';
  return `${header}
    <div class="mon-scope"><div><span class="real-mark">${ic('shield',15)} REAL PC DETECTION</span><b>Selected adapter: ${esc(monitored)}</b><span>No campus scanning, packet inspection or remote monitoring. The simulator remains separate.</span></div><div class="mon-scope-action"><span>COLLECTOR <strong>${m.error?'CHECK':'ONLINE'}</strong></span><span>${esc(m.detector)}</span></div></div>
    ${m.error?`<div class="live-warning">${ic('info',15)} ${esc(m.error)}</div>`:''}
    <div class="mon-kpis">
      <div class="mon-kpi"><span>Detector state</span><strong class="mon-phase ${esc(b.phase)}">${status}</strong><small>${esc(phaseInfo)}</small></div>
      <div class="mon-kpi"><span>Observed throughput</span><strong>${observed}</strong><small>Download + upload · real local interface</small></div>
      <div class="mon-kpi"><span>Rolling traffic baseline</span><strong>${median}</strong><small>${b.phase==='ready'?`Robust deviation: ${num(b.robust_deviation,2)} standard-scale units`:`${b.samples_learned}/${b.samples_required} baseline samples`}</small></div>
      <div class="mon-kpi"><span>Active local alerts</span><strong class="${s.active?'mon-hot':''}">${s.active}</strong><small>${s.unacknowledged} awaiting acknowledgment · ${s.last_24h} in 24h</small></div>
    </div>
    <div class="mon-main">
      <section class="panel mon-signal-panel">${section('Measured traffic signal','Rolling measurements from the selected local adapter',`<span class="mon-label">${ic('activity',14)} LIVE MEASUREMENT</span>`)}
        ${liveChart(l?.history||[])}
        <div class="mon-signal-footer"><span>${ic('clock',14)} Polling every ~2 seconds · UI refresh every 5 seconds</span><span>${b.phase==='learning'?`Baseline warm-up <b>${progress}%</b>`:`${b.phase==='ready'?'Detector active · 2-sample spike confirmation':'No anomaly inference until ready'}`}</span></div>
      </section>
      <section class="panel mon-rule-panel">${section('Detection policy',`${configured} of 4 rules enabled`,`<button class="btn btn-small" data-action="monitor-edit">${ic('settings',14)} Edit rules</button>`)}
        <div class="mon-rule-list">${monitorRuleRows.map(([id,title,field,detail])=>`<div class="mon-rule-row"><div class="mon-rule-mark ${r.enabled&&r[field]?'on':'off'}">${ic(r.enabled&&r[field]?'check':'pause',14)}</div><div><b>${title}</b><small>${detail}</small></div><span class="mon-rule-state">${r.enabled&&r[field]?'ON':'OFF'}</span></div>`).join('')}</div>
        <div class="mon-rule-foot"><div><b>Cooldown</b> ${num(r.cooldown_seconds)} seconds</div><div><b>Utilization threshold</b> ${num(r.high_util_pct)}%</div></div>
        <div class="mon-rule-note">${ic('info',15)} Statistical deviation is not a security attack verdict or a trained AI classifier. High use may be legitimate downloads.</div>
      </section>
    </div>
    <section class="panel mon-incidents">${section('Local alert queue','Persistent real-monitor events and deliberately labeled test signals',`<div class="mon-toolbar"><button class="btn btn-small" data-action="monitor-notifications">${ic('alert',14)} ${notificationsActive?'Desktop alerts ON':'Enable desktop alerts'}</button></div>`)}
      <div class="mon-tabs"><div class="mini-tabs">${[['active','Active'],['all','All events'],['history','Resolved']].map(([v,text])=>`<button data-action="monitor-tab" data-value="${v}" class="${state.monitorTab===v?'active':''}">${text}${v==='active'?` (${s.active})`:''}</button>`).join('')}</div><span>${m.alerts.length} most recent events · saved on this PC</span></div>
      <div class="table-scroll"><table class="data-table mon-alert-table"><thead><tr><th>SEVERITY</th><th>SIGNAL / EVIDENCE</th><th>STATUS</th><th>TIME</th><th>ACTIONS</th></tr></thead><tbody>${monitorAlertRows(rows)}</tbody></table></div>
      <div class="mon-alert-bottom">${ic('info',14)} Alerts auto-resolve when measured conditions normalize. “Test alert” creates a <strong>TEST</strong> event only; it does not fabricate network traffic.</div>
    </section>
    <div class="mon-privacy"><span>${ic('check',15)} <b>Local-only processing.</b> Raw packets, passwords and browsing history are not collected.</span><button class="text-link" data-action="nav" data-page="live">View raw adapter counters ${ic('arrow',13)}</button></div>`;
}
function monitorRulesModal(){
  const r=state.monitor?.rules||{};
  const check=(name,title,description)=>`<label class="mon-toggle"><input type="checkbox" id="rule-${name}" ${r[name]?'checked':''}><span><b>${title}</b><small>${description}</small></span></label>`;
  const input=(name,title,min,max,step,unit)=>`<label class="mon-field"><span>${title}</span><div><input type="number" id="rule-${name}" min="${min}" max="${max}" step="${step}" value="${esc(r[name])}" required><em>${unit}</em></div></label>`;
  return `<div class="mon-modal-backdrop" role="presentation"><section class="mon-modal" role="dialog" aria-modal="true" aria-labelledby="mon-modal-title">
     <div class="mon-modal-head"><div><small>LOCAL TELEMETRY / DETECTION</small><h2 id="mon-modal-title">Monitoring rules</h2></div><button class="icon-btn" data-action="monitor-close-rules" aria-label="Close rules">${ic('close',20)}</button></div>
     <div class="mon-modal-scroll"><p class="mon-modal-intro">These rules process only measured operating-system counters for the selected adapter. Changes are saved in SQLite.</p>
       ${check('enabled','Monitoring enabled','Pause/resume all real detection and alerts')}
       <div class="mon-modal-section-title">Statistical spike detection</div>
       ${check('spike_enabled','Traffic spike','Two consecutive abnormal readings after a rolling baseline is established')}
       <div class="mon-fields-grid">${input('spike_min_excess_mbps','Minimum rise above median',0.2,200,0.1,'Mbps')}${input('spike_min_ratio','Minimum baseline multiplier',1.5,25,0.5,'×')}${input('spike_sensitivity','MAD sensitivity',2,15,0.5,'×')}</div>
       <div class="mon-modal-section-title">Health and error thresholds</div>
       ${check('high_util_enabled','High link utilization','Requires adapter link speed reported by Windows')}
       ${input('high_util_pct','High utilization trigger',10,100,1,'%')}
       ${check('link_down_enabled','Link-down alert','Notify when monitored interface disconnects')}
       ${check('error_enabled','OS-reported interface errors','Detect a sudden rise in driver error counters')}
       ${input('error_delta_limit','Error increase trigger',1,500,1,'errors')}
       <div class="mon-modal-section-title">Alert noise control</div>
       ${input('cooldown_seconds','Repeat-alert cooldown',10,3600,10,'seconds')}
       <p class="mon-modal-tip">Anomalies indicate unusual traffic volume—not proof of malware, hacking, data leaks or compromised Wi-Fi.</p>
     </div><div class="mon-modal-foot"><button class="btn" data-action="monitor-close-rules">Cancel</button><button class="btn btn-primary" data-action="monitor-save-rules">Save monitoring policy</button></div>
   </section></div>`;
}
function notifyAboutNewSignals(m){
  if(!state.notifications || !('Notification' in window) || window.Notification.permission!=='granted')return;
  const maxId=Math.max(0,...(m.alerts||[]).map(a=>a.id));
  const savedId=safeStorage.get('campusops-last-notified-id');
  let last=Number(savedId) || 0;
  // First-time activation is initialized by the explicit user click. This
  // fallback prevents historical alerts flooding a fresh browser session.
  if(savedId===null){safeStorage.set('campusops-last-notified-id',String(maxId));return;}
  const fresh=(m.alerts||[]).filter(a=>a.id>last && a.status==='open').reverse().slice(-3);
  fresh.forEach(a=>{try{new window.Notification(`CampusOps: ${a.title}`,{body:`${a.source==='test'?'TEST ONLY':'Real local reading'} · ${a.adapter} · ${a.detail}`});}catch(_){}});
  if(maxId>last)safeStorage.set('campusops-last-notified-id',String(maxId));
}

function eventRows(events){return `<div class="events-list">${events.length?events.map(x=>`<div class="event-line"><div class="timeline-mark ${esc(x.kind)}">${ic(x.kind==='critical'||x.kind==='warning'?'alert':x.kind==='success'?'check':'activity',14)}</div><div><strong>${esc(x.title)}</strong><span>${esc(x.details)}</span></div><time>${ago(x.created_at)}</time></div>`).join(''):`<div class="empty-state">No activity to display.</div>`}</div>`;}

function topologyGraphic(compact=false){const arr=state.data.devices;const map=Object.fromEntries(arr.map(d=>[d.id,d]));const xy=d=>({x:d.x*10.2+24,y:(d.y-8)*5.6+20});const links=arr.filter(d=>d.parent_id&&map[d.parent_id]).map(d=>{const a=xy(map[d.parent_id]),b=xy(d);let problematic=d.status==='offline'||map[d.parent_id].status==='offline';return `<path class="wire ${problematic?'wire-down':''}" d="M ${a.x} ${a.y+23} V ${a.y+46} H ${b.x} V ${b.y-24}"/>`;}).join('');const nodes=arr.map(d=>{const p=xy(d),kind=health(d),root=d.root_cause?`<title>Upstream outage: ${esc(d.root_cause)}</title>`:'';return `<g class="network-node ${kind} ${state.drawer===d.id?'focused':''}" data-action="inspect-device" data-id="${esc(d.id)}" role="button" tabindex="0" aria-label="Inspect ${esc(d.name)}"><rect class="node-rect" x="${p.x-68}" y="${p.y-24}" rx="5" width="136" height="48"/><circle class="node-status" cx="${p.x-55}" cy="${p.y-10}" r="4"/><text x="${p.x-43}" y="${p.y-5}" class="node-id">${esc(d.id)}</text><text x="${p.x-55}" y="${p.y+11}" class="node-name">${esc(d.name)}</text>${root}</g>`;}).join('');return `<div class="topology-board ${compact?'compact':''}"><svg viewBox="0 0 1100 520" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Campus virtual network diagram with ${arr.length} nodes"><defs><pattern id="topo-grid" width="21" height="21" patternUnits="userSpaceOnUse"><path d="M21 0H0V21" fill="none" class="board-grid"/></pattern></defs><rect width="1100" height="520" fill="url(#topo-grid)"/>${links}${nodes}</svg></div>`;}
function topologyPage(){const d=state.data.devices;const down=d.filter(x=>x.status==='offline');const roots=d.filter(x=>x.issue==='outage');return `${pageHead('Network topology','Explore physical relationships between 12 virtual devices and trace downstream impact.',`${modeButton('sim-open','Simulate failure','btn-primary','plus')}`)}<div class="topo-stats"><span>${ic('network',18)} <b>${d.length} devices</b> in the model</span><span><i class="legend-dot good"></i>${d.filter(x=>x.status==='online').length} reachable</span><span><i class="legend-dot bad"></i>${down.length} unreachable</span><span>${ic('layers',16)} 6 logical zones</span></div><div class="content-grid topology-page-grid"><section class="panel full-panel">${section('Logical campus topology','Select a device to open its details and view affected dependencies',`<span class="topology-mode">TOPOLOGY · READ ONLY</span>`)}${topologyGraphic()}<div class="legend-row"><span><i class="legend-dot good"></i>Healthy</span><span><i class="legend-dot warn"></i>Degraded</span><span><i class="legend-dot bad"></i>Offline / impacted</span><span class="legend-right">Lines represent configured upstream links</span></div></section><section class="panel half-panel">${section('Dependency analysis','Likely upstream causes based on simulated connections')}<div class="diagnostic-list">${roots.length?roots.map(r=>{const impacted=d.filter(x=>x.root_cause===r.id);return `<button class="diagnostic-row" data-action="inspect-device" data-id="${esc(r.id)}"><span class="diag-alert">${ic('alert',17)}</span><div><strong>${esc(r.name)}</strong><small>Root simulated outage · ${impacted.length} downstream node${impacted.length===1?'':'s'} affected</small></div>${ic('chevron',16)}</button>`;}).join(''):`<div class="empty-state compact">${ic('shield',24)}<strong>No active upstream failures</strong><span>All upstream devices are reachable.</span></div>`}</div></section><section class="panel half-panel">${section('Device categories','Inventory distribution by network function')}<div class="type-distribution">${[...new Set(d.map(x=>x.type))].map(t=>{const v=d.filter(x=>x.type===t);return `<div class="type-row"><span class="type-icon">${deviceTypeIcon(t)}</span><div><strong>${t}</strong><small>${v.filter(x=>x.status==='online').length} reachable</small></div><div class="type-count">${v.length}</div></div>`;}).join('')}</div></section></div>`;}

function sortedDevices(){let data=[...state.data.devices];if(state.search){const q=state.search.toLowerCase();data=data.filter(d=>[d.name,d.id,d.ip,d.zone,d.type].join(' ').toLowerCase().includes(q));}if(state.status!=='all')data=data.filter(d=>state.status==='online'?d.status==='online':state.status==='warning'?d.health==='warning':d.status==='offline');if(state.type!=='all')data=data.filter(d=>d.type===state.type);if(state.zone!=='all')data=data.filter(d=>d.zone===state.zone);data.sort((a,b)=>{const aa=a[state.sort],bb=b[state.sort];if(typeof aa==='number')return (aa-bb)*state.sortDir;return String(aa||'').localeCompare(String(bb||''))*state.sortDir;});return data;}
function sortHeader(key,label){return `<button data-action="sort" data-value="${key}" class="sort-h ${state.sort===key?'on':''}">${label}<span>${state.sort===key?(state.sortDir===1?'↑':'↓'):'↕'}</span></button>`;}
function deviceTable(devices){return `<div class="table-scroll"><table class="data-table"><thead><tr><th>${sortHeader('name','DEVICE')}</th><th>${sortHeader('ip','IP ADDRESS')}</th><th>${sortHeader('zone','LOCATION')}</th><th>TYPE</th><th>${sortHeader('status','HEALTH')}</th><th>${sortHeader('throughput_mbps','THROUGHPUT')}</th><th>${sortHeader('util_pct','UTILIZATION')}</th><th>${sortHeader('latency_ms','LATENCY')}</th><th aria-label="Actions"></th></tr></thead><tbody>${devices.length?devices.map(d=>`<tr><td><button class="device-cell" data-action="inspect-device" data-id="${esc(d.id)}"><span class="device-icon">${deviceTypeIcon(d.type)}</span><span><b>${esc(d.name)}</b><small>${esc(d.id)}</small></span></button></td><td class="mono">${esc(d.ip)}</td><td>${esc(d.zone)}</td><td>${esc(d.type)}</td><td>${healthChip(d)}</td><td class="tabular">${num(d.throughput_mbps,1)} <span class="unit">Mbps</span></td><td>${utilBar(d)}</td><td class="tabular">${d.status==='offline'?'—':num(d.latency_ms,1)+' ms'}</td><td><button class="row-more" title="Inspect ${esc(d.name)}" data-action="inspect-device" data-id="${esc(d.id)}">${ic('chevron',17)}</button></td></tr>`).join(''):`<tr><td colspan="9"><div class="empty-state">No devices match your filters. Try clearing the search.</div></td></tr>`}</tbody></table></div>`;}
function devicesPage(){const d=sortedDevices();const t=state.data.devices;const zones=[...new Set(t.map(x=>x.zone))].sort();return `${pageHead('Device inventory','Search, inspect and troubleshoot every device in the virtual network.',`${modeButton('export-devices','Export CSV','btn-outline','download')}${modeButton('sim-open','Simulate incident','btn-primary','plus')}`)}<div class="inventory-summary"><div><b>${t.length}</b><span>Managed assets</span></div><div><b>${t.filter(x=>x.status==='online').length}</b><span>Reachable</span></div><div><b>${t.filter(x=>x.health==='warning').length}</b><span>Warning</span></div><div><b>${t.filter(x=>x.status==='offline').length}</b><span>Offline</span></div></div><section class="panel table-panel">${section('Device inventory',`Showing ${d.length} of ${t.length} devices`,`<button class="text-link" data-action="reset-filters">Clear filters</button>`)}<div class="table-toolbar"><label class="search-field">${ic('search',17)}<input id="device-search" data-field="search" placeholder="Search name, IP, device ID, location..." value="${esc(state.search)}" autocomplete="off" aria-label="Search devices"/></label><label class="select-field">Status <select data-field="status"><option value="all" ${state.status==='all'?'selected':''}>All statuses</option><option value="online" ${state.status==='online'?'selected':''}>Reachable</option><option value="warning" ${state.status==='warning'?'selected':''}>Degraded</option><option value="offline" ${state.status==='offline'?'selected':''}>Offline</option></select></label><label class="select-field">Type <select data-field="type">${['all',...new Set(t.map(x=>x.type))].map(x=>`<option value="${esc(x)}" ${state.type===x?'selected':''}>${x==='all'?'All types':esc(x)}</option>`).join('')}</select></label><label class="select-field">Zone <select data-field="zone">${['all',...zones].map(x=>`<option value="${esc(x)}" ${state.zone===x?'selected':''}>${x==='all'?'All zones':esc(x)}</option>`).join('')}</select></label></div>${deviceTable(d)}<div class="table-footer"><span>Showing ${d.length} records · Values reflect the most recent local simulation tick.</span><span>Click a device for details ${ic('arrow',14)}</span></div></section>`;}
function incidentList(){let items=state.data.alerts.filter(a=>{if(state.incidentTab==='open')return !a.resolved_at;if(state.incidentTab==='ack')return !a.resolved_at&&!!a.acknowledged;if(state.incidentTab==='resolved')return !!a.resolved_at;return true;}).filter(a=>state.severity==='all'||a.severity===state.severity);return `<div class="table-scroll"><table class="data-table incident-table"><thead><tr><th>SEVERITY</th><th>INCIDENT</th><th>DEVICE</th><th>STATUS</th><th>FIRST SEEN</th><th>ACTION</th></tr></thead><tbody>${items.length?items.map(a=>`<tr><td>${severityChip(a)}</td><td><div class="incident-title">${esc(a.title)}<small>${esc(a.message)}</small></div></td><td><button class="device-reference" data-action="inspect-device" data-id="${esc(a.device_id)}">${esc(a.device_name)} <small>${esc(a.device_id)}</small></button></td><td>${a.resolved_at?chip('Resolved','normal'):a.acknowledged?chip('Acknowledged','acknowledged'):chip('Open','open')}</td><td><span class="timestamp">${ago(a.created_at)}<small>${fmtDate(a.created_at)} · ${fmtTime(a.created_at)}</small></span></td><td><div class="table-actions">${!a.resolved_at&&!a.acknowledged?`<button class="btn btn-xs" data-action="ack" data-id="${a.id}">Acknowledge</button>`:''}${!a.resolved_at?`<button class="btn btn-xs" data-action="restore-device" data-id="${esc(a.device_id)}">Restore</button>`:`<span class="unit">—</span>`}</div></td></tr>`).join(''):`<tr><td colspan="6"><div class="empty-state">No incidents match the selected view.</div></td></tr>`}</tbody></table></div><div class="table-footer"><span>${items.length} matching incident records · Saved locally in SQLite</span></div>`;}
function incidentsPage(){const alerts=state.data.alerts,open=activeAlerts();return `${pageHead('Incident center','Review simulated network faults, acknowledge incidents and restore affected assets.',`${modeButton('export-incidents','Export incidents','btn-outline','download')}${modeButton('restore-all','Restore all','btn-outline','refresh')}`)}<div class="incident-summary"><div><span>UNRESOLVED</span><strong>${open.length}</strong><small>Require attention</small></div><div><span>CRITICAL</span><strong class="text-danger">${open.filter(a=>a.severity==='critical').length}</strong><small>High priority</small></div><div><span>ACKNOWLEDGED</span><strong>${open.filter(a=>a.acknowledged).length}</strong><small>Under review</small></div><div><span>RESOLVED</span><strong>${alerts.filter(a=>a.resolved_at).length}</strong><small>Closed incidents</small></div></div><section class="panel table-panel">${section('Incident register','Persistent incident history and triage controls',modeButton('sim-open','Inject test event','btn-small','plus'))}<div class="table-toolbar incident-tools"><div class="page-tabs">${[['open','Open'],['ack','Acknowledged'],['resolved','Resolved'],['all','All incidents']].map(([value,label])=>`<button class="${state.incidentTab===value?'active':''}" data-action="incident-tab" data-value="${value}">${label}</button>`).join('')}</div><label class="select-field">Severity <select data-field="severity"><option value="all">All severity</option><option value="critical" ${state.severity==='critical'?'selected':''}>Critical</option><option value="warning" ${state.severity==='warning'?'selected':''}>Warning</option></select></label></div>${incidentList()}</section><section class="panel event-history">${section('Operations log','Recent actions and incident lifecycle events')}${eventRows(state.data.events)}</section>`;}
function analyticsPage(){const {devices:d,zones:z,summary:s,history:h}=state.data;const sorted=[...d].filter(x=>x.status==='online').sort((a,b)=>b.util_pct-a.util_pct);return `${pageHead('Traffic analytics','Analyze aggregate traffic, latency, capacity and campus usage patterns.',`${modeButton('export-devices','Export inventory','btn-outline','download')}`)}<div class="analytics-top"><div><span>Current throughput</span><strong>${unitTraffic(s.traffic_mbps)}</strong><small>Across ${s.online_devices} reachable assets</small></div><div><span>Average latency</span><strong>${num(s.avg_latency_ms,1)} <small>ms</small></strong><small>Current simulated readings</small></div><div><span>Peak recorded traffic</span><strong>${unitTraffic(Math.max(...h.map(x=>x.traffic_mbps)))}</strong><small>Within available history</small></div><div><span>Connected Wi-Fi clients</span><strong>${num(s.connected_clients)}</strong><small>Current sample</small></div></div><div class="content-grid analytics-grid"><section class="panel wide-panel">${section('Traffic volume','Aggregate throughput · Mbps',rangeTabs())}${chartSvg('traffic')}</section><section class="panel narrow-panel">${section('Highest utilization','Top devices by share of configured capacity')}<div class="top-device-list">${sorted.slice(0,6).map((d,i)=>`<button data-action="inspect-device" data-id="${esc(d.id)}" class="top-device"><span class="rank">${String(i+1).padStart(2,'0')}</span><div><b>${esc(d.name)}</b><small>${esc(d.zone)}</small><div class="bar"><span class="${d.util_pct>=85?'hot':d.util_pct>=70?'warm':''}" style="width:${d.util_pct}%"></span></div></div><strong>${num(d.util_pct,0)}%</strong></button>`).join('')}</div></section><section class="panel wide-panel">${section('Latency trend','Mean response latency across reachable devices')}${chartSvg('latency')}</section><section class="panel narrow-panel">${section('Capacity by site','Current simulated utilization')}<div class="zones analytics-zones">${z.map(zoneHealthRow).join('')}</div></section></div>`;}
function settingsPage(){const c=state.data.settings;return `${pageHead('Configuration','Manage health rules, local simulation controls and display preferences.',`${modeButton('restore-all','Reset network incidents','btn-outline','refresh')}`)}<div class="settings-layout"><div class="settings-column"><section class="panel settings-panel">${section('Health indication rules','These thresholds control warning indicators, not incident creation.')}<div class="settings-body"><label class="form-label">High utilization warning <span>Percentage of device capacity</span><div class="input-suffix"><input id="setting-util" type="number" min="50" max="99" value="${c.utilization_warning_pct}"><b>%</b></div></label><label class="form-label">High latency warning <span>Response latency threshold</span><div class="input-suffix"><input id="setting-lat" type="number" min="20" max="500" value="${c.latency_warning_ms}"><b>ms</b></div></label><p class="settings-help">Warning indicators are recalculated against incoming simulated readings. Injecting a test event creates a persisted incident independently.</p><button class="btn btn-primary" data-action="save-settings">${ic('check',15)} Save health thresholds</button></div></section><section class="panel settings-panel">${section('Local simulation','Use these controls to test response workflows safely.')}<div class="settings-body"><div class="settings-row"><div><strong>Automatic polling</strong><p>Check the simulation API every five seconds while the tab is visible.</p></div><button class="toggle ${state.auto?'on':''}" data-action="auto" aria-pressed="${state.auto}" aria-label="Toggle automatic polling"><i></i></button></div><div class="settings-row"><div><strong>Display theme</strong><p>Switch between light and dark operator workspaces.</p></div><button class="btn btn-small" data-action="theme">${ic(state.theme==='light'?'moon':'sun',15)} ${state.theme==='light'?'Use dark':'Use light'}</button></div><div class="settings-actions">${modeButton('sim-open','Inject incident','btn-outline','plus')}${modeButton('restore-all','Restore all devices','btn-outline','refresh')}</div></div></section></div><div class="settings-column"><section class="panel settings-panel">${section('Data and environment','Verify where the displayed information comes from.')}<div class="settings-body"><div class="property-list"><div><span>Mode</span><strong>Local simulation</strong></div><div><span>Backend</span><strong>Python FastAPI</strong></div><div><span>Storage</span><strong>SQLite</strong></div><div><span>Polling interval</span><strong>5 seconds</strong></div><div><span>Device inventory</span><strong>${state.data.devices.length} virtual assets</strong></div><div><span>External network access</span><strong>None</strong></div></div><div class="settings-links"><a href="/docs" target="_blank" rel="noopener">${ic('file',16)} Interactive API documentation ${ic('external',14)}</a><button data-action="export-devices">${ic('download',16)} Export device records ${ic('arrow',14)}</button><button data-action="export-incidents">${ic('download',16)} Export incident records ${ic('arrow',14)}</button></div></div></section><section class="panel settings-panel">${section('Troubleshooting notes','A realistic workflow for project demonstrations')}<div class="steps"><div><span>01</span><p><b>Inspect</b> a degraded asset in Device inventory.</p></div><div><span>02</span><p><b>Trace</b> the upstream parent in Network topology.</p></div><div><span>03</span><p><b>Acknowledge</b> an incident in Incident center.</p></div><div><span>04</span><p><b>Recover</b> the simulated device and verify history.</p></div></div></section></div></div>`;}
function simulationModal(){const d=state.data.devices;return `<div class="overlay" data-action="close-modal"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div class="modal-head"><div><div class="eyebrow">SIMULATION LAB</div><h2 id="modal-title">Inject a network event</h2><p>Test the workflow using a virtual device. No real hardware is affected.</p></div><button class="icon-btn" aria-label="Close dialog" data-action="close-modal">${ic('close',18)}</button></div><div class="modal-content"><label class="form-label">Target device<select id="sim-device">${d.map(x=>`<option value="${esc(x.id)}" ${x.id===state.modalDevice?'selected':''}>${esc(x.name)} — ${esc(x.id)}</option>`).join('')}</select></label><label class="form-label">Scenario<select id="sim-scenario"><option value="outage">Device outage — mark device unreachable</option><option value="congestion">Heavy utilization — elevated latency</option><option value="recover">Recover device — clear its issue</option></select></label><div class="simulation-explain">${ic('info',16)} An upstream outage will also affect all connected downstream virtual nodes. Changes are saved to local SQLite.</div></div><div class="modal-actions"><button class="btn" data-action="close-modal">Cancel</button><button class="btn btn-primary" data-action="sim-submit">${ic('bolt',16)} Apply scenario</button></div></section></div>`;}
function deviceDrawer(){const d=byId(state.drawer);if(!d)return'';const dependent=state.data.devices.filter(x=>x.upstream_chain?.includes(d.id));const related=state.data.events.filter(x=>x.device_id===d.id).slice(0,5);const alerts=state.data.alerts.filter(x=>x.device_id===d.id).slice(0,4);return `<div class="drawer-overlay" data-action="close-drawer"><aside class="drawer" role="dialog" aria-modal="true" aria-label="${esc(d.name)} details"><div class="drawer-top"><span>ASSET INSPECTOR</span><button class="icon-btn" data-action="close-drawer" aria-label="Close details">${ic('close',19)}</button></div><div class="drawer-title"><div class="drawer-icon">${deviceTypeIcon(d.type)}</div><div><h2>${esc(d.name)}</h2><div class="drawer-sub">${esc(d.id)} · ${esc(d.zone)}</div></div></div><div class="drawer-status">${healthChip(d)} <span>Updated ${fmtTime(d.updated_at)}</span></div><div class="drawer-scroll"><div class="drawer-section-label">CURRENT TELEMETRY</div><div class="drawer-metrics"><div><span>Throughput</span><strong>${num(d.throughput_mbps,1)}<small> Mbps</small></strong></div><div><span>Latency</span><strong>${d.status==='offline'?'—':num(d.latency_ms,1)+'<small> ms</small>'}</strong></div><div><span>Utilization</span><strong>${num(d.util_pct,0)}<small>%</small></strong></div><div><span>Clients</span><strong>${num(d.connected_clients)}</strong></div></div><div class="drawer-section-label">ASSET DETAILS</div><div class="property-list"><div><span>IP address</span><strong class="mono">${esc(d.ip)}</strong></div><div><span>Device category</span><strong>${esc(d.type)}</strong></div><div><span>Maximum capacity</span><strong>${num(d.capacity_mbps)} Mbps</strong></div><div><span>Site</span><strong>${esc(d.zone)}</strong></div><div><span>Upstream parent</span><strong>${d.parent_id?esc(byId(d.parent_id)?.name||d.parent_id):'Campus root'}</strong></div></div><div class="drawer-section-label">DEPENDENCY IMPACT</div><div class="impact-box">${ic('network',16)}<span>${dependent.length} downstream nodes depend on this asset.${d.root_cause?` Suspected upstream root cause: ${esc(d.root_cause)}.`:''}</span></div><div class="drawer-section-label">INCIDENTS</div><div class="drawer-related">${alerts.length?alerts.map(a=>`<div><span class="mini-dot ${severity(a.severity)}"></span><span><b>${esc(a.title)}</b><small>${a.resolved_at?'Resolved':'Open'} · ${ago(a.created_at)}</small></span></div>`).join(''):'<p>No incidents recorded for this device.</p>'}</div><div class="drawer-section-label">RECENT ACTIVITY</div><div class="drawer-related">${related.length?related.map(x=>`<div><span class="mini-dot ${severity(x.kind)}"></span><span><b>${esc(x.title)}</b><small>${ago(x.created_at)}</small></span></div>`).join(''):'<p>No activity recorded for this device.</p>'}</div></div><div class="drawer-footer"><button class="btn" data-action="sim-open" data-id="${esc(d.id)}">${ic('bolt',15)} Test scenario</button><button class="btn btn-primary" data-action="restore-device" data-id="${esc(d.id)}" ${!d.issue?'disabled':''}>${ic('refresh',15)} Recover asset</button></div></aside></div>`;}

// Phase 5 - real, manually authorized private-device checks. Never merge with simulated campus assets.
const infraBadge=result=>{
  const labels={reachable:'Responding',no_reply:'No reply',pending:'Awaiting check',paused:'Paused',unavailable:'Check unavailable',not_configured:'Needs setup'};
  return `<span class="infra-state ${esc(result||'pending')}"><i></i>${esc(labels[result]||'Awaiting check')}</span>`;
};
function infrastructurePage(){
  const x=state.infra;
  const head=pageHead('Infrastructure monitoring','Single-target checks of routers and switches you own or have permission to monitor.',`${modeButton('infra-export','Export checks','btn-outline','download')}${modeButton('infra-add-open','Add device','btn-primary','plus')}`);
  if(!x)return `${head}<section class="panel infra-placeholder"><h2>Connecting to the approved-device collector</h2><p>${esc(state.infraError||'Checking the local service...')}</p><button class="btn" data-action="refresh">Retry connection</button></section>`;
  const devices=x.targets||[],alerts=x.alerts||[],selectedId=state.infraSelected||devices[0]?.id;
  const selected=devices.find(v=>v.id===selectedId);
  const active=alerts.filter(a=>!a.resolved_at);
  const history=x.history||[];
  const snmpMode=x.snmp?.configured&&x.snmp?.available?'Configured':'Optional / setup required';
  const latest=selected?.last_check_at?`Last checked ${fmtTime(selected.last_check_at)}`:'Never checked';
  const chart=history.length<2?`<div class="infra-empty"><strong>No historical samples yet</strong><span>Select a device, run a check, and collect more measurements. This view never fabricates readings.</span></div>`:
    `<div class="infra-bars">${history.map((h,i)=>`<div title="${esc(h.recorded_at)}: ${h.result==='reachable'?(h.latency_ms===null?'SNMP response':h.latency_ms+' ms'):h.result}" class="infra-bar ${h.result==='reachable'?'ok':'fail'}" style="height:${h.result==='reachable'?Math.max(8,Math.min(100,(Number(h.latency_ms)||10)*1.8))+'%':'10%'}"></div>`).join('')}</div>
    <div class="infra-plot-caption"><span>${history.length} recorded checks</span><span>Bar height: ICMP round-trip time, max 55 ms · red = no reply</span></div>`;
  return `${head}
  <div class="infra-callout">${ic('shield',18)} <div><b>AUTHORIZED DEVICES ONLY</b><p>No discovery, CIDR scanning or packet capture. Devices are checked only after you manually add a private IP and confirm permission. ICMP non-response does not prove an outage.</p></div><span class="infra-pill">REAL TARGET CHECKS</span></div>
  <div class="infra-metrics">
    <div><span>Configured targets</span><strong>${x.summary.total}<small> / ${x.max_targets}</small></strong><p>Manually approved private IPv4</p></div>
    <div><span>Responding</span><strong class="infra-green">${x.summary.responding}</strong><p>Reply received on last check</p></div>
    <div><span>No ICMP / SNMP reply</span><strong class="infra-orange">${x.summary.no_reply}</strong><p>May be blocked by firewall</p></div>
    <div><span>Open reachability alerts</span><strong>${x.summary.active_alerts}</strong><p>Two consecutive failed checks</p></div>
  </div>
  <div class="infra-grid">
    <section class="panel infra-inventory">${section('Approved device inventory',`${devices.length} configured · checks every ${x.interval_seconds} sec`,modeButton('infra-add-open','Add target','btn-small','plus'))}
      ${devices.length?`<div class="infra-scroller"><table class="data-table infra-table"><thead><tr><th>Device / private IPv4</th><th>Method</th><th>Result</th><th>RTT</th><th>Last checked</th><th>Actions</th></tr></thead><tbody>
      ${devices.map(t=>`<tr class="${selectedId===t.id?'infra-chosen':''}"><td><button class="infra-device" data-action="infra-select" data-id="${t.id}"><b>${esc(t.name)}</b><small>${esc(t.ip)} · ${esc(t.kind)}</small></button></td><td class="infra-mono">${esc(t.method.toUpperCase())}</td><td>${infraBadge(t.last_result)}</td><td class="infra-mono">${t.last_latency_ms==null?'—':num(t.last_latency_ms,1)+' ms'}</td><td>${esc(t.last_check_at?fmtTime(t.last_check_at):'—')}</td><td class="infra-actions"><button class="btn btn-small" data-action="infra-check" data-id="${t.id}" ${!t.enabled?'disabled':''}>Check</button><button class="btn btn-small btn-outline" data-action="infra-toggle" data-id="${t.id}" data-enabled="${t.enabled}">${t.enabled?'Pause':'Resume'}</button><button class="btn btn-small btn-outline" data-action="infra-remove" data-id="${t.id}">Remove</button></td></tr>`).join('')}
      </tbody></table></div>`:`<div class="infra-empty">${ic('server',28)}<strong>No infrastructure devices added</strong><span>Add your own router, an authorized lab switch, or 127.0.0.1 for a safe localhost test. Nothing is scanned by default.</span><button class="btn btn-primary" data-action="infra-add-open">${ic('plus',14)} Add first device</button></div>`}
    </section>
    <section class="panel infra-inspector">${section('Device inspector',selected?`${esc(selected.name)} · ${esc(selected.ip)}`:'Select a device')}
      ${selected?`<div class="infra-summary">
      <div class="infra-inspector-head">${infraBadge(selected.last_result)} <small>${latest}</small></div>
      <div class="infra-properties"><div><span>Private IPv4</span><b>${esc(selected.ip)}</b></div><div><span>Monitoring method</span><b>${esc(selected.method.toUpperCase())}</b></div><div><span>Last response</span><b>${selected.last_latency_ms==null?'—':num(selected.last_latency_ms,1)+' ms'}</b></div><div><span>SNMP sysName</span><b>${esc(selected.sys_name||'Not available')}</b></div><div><span>SNMP sysUpTime</span><b>${esc(selected.sys_uptime||'Not available')}</b></div><div><span>Last detail</span><b>${esc(selected.last_detail||'No measurements yet')}</b></div></div>
      <div class="infra-history-head"><b>Recent check history</b><button class="text-link" data-action="infra-select" data-id="${selected.id}">Refresh history ${ic('refresh',12)}</button></div>
      ${chart}
      </div>`:`<div class="infra-empty">Choose a target from the inventory to inspect its saved check history.</div>`}
    </section>
    <section class="panel infra-incidents">${section('Connectivity events','Persistence and acknowledgement · real device checks')}
    ${alerts.length?`<div class="infra-alert-list">${alerts.slice(0,12).map(a=>`<div class="infra-alert"><span class="infra-alert-indicator ${a.resolved_at?'clear':'warn'}"></span><div><b>${esc(a.title)}</b><small>${esc(a.name)} (${esc(a.ip)}) · ${ago(a.created_at)}</small><p>${esc(a.detail)}</p></div><div class="infra-alert-tools">${a.resolved_at?'<span class="infra-muted">Resolved</span>':a.acknowledged_at?'<span class="infra-muted">Acknowledged</span>':`<button class="btn btn-small" data-action="infra-ack" data-id="${a.id}">Acknowledge</button>`}</div></div>`).join('')}</div>`:`<div class="infra-empty compact"><b>No connectivity alerts yet</b><span>Repeated non-responses create an alert; responding again closes it.</span></div>`}
    </section>
    <section class="panel infra-policy">${section('Data-source and safety policy','Built-in restrictions')}
      <div class="infra-policy-list"><div><b>Target scope</b><span>Only 10/8, 172.16/12, 192.168/16 and 127/8 private IPv4; 8 devices maximum</span></div><div><b>ICMP probes</b><span>One ping per registered host; ${x.interval_seconds}-second monitoring cadence</span></div><div><b>SNMPv3</b><span>${esc(snmpMode)} · read-only GET · SHA-256 + AES-128; credentials only from environment</span></div><div><b>Privacy</b><span>Host list, status and timestamps saved to local SQLite. No credentials, payloads or passwords in database.</span></div><div><b>Not a security IDS</b><span>Reachability and SNMP metadata are infrastructure diagnostics, not evidence of an attack.</span></div></div>
      <div class="infra-policy-note">${ic('info',15)} For campus-owned infrastructure, obtain explicit written permission from the network administrator before monitoring.</div>
    </section>
  </div>`;
}
function infraAddModal(){return `<div class="mon-modal-backdrop"><section class="mon-modal infra-modal" role="dialog" aria-modal="true" aria-labelledby="infra-modal-title">
  <div class="mon-modal-head"><div><small>NETWORK OPERATIONS / PHASE 5</small><h2 id="infra-modal-title">Add authorized device</h2></div><button class="icon-btn" data-action="infra-add-close" aria-label="Close">${ic('close',20)}</button></div>
  <div class="mon-modal-scroll">
    <p class="mon-modal-intro">Add ONE device you own or are permitted to monitor. No automatic IP discovery or port scanning.</p>
    <label class="infra-field"><span>Device label</span><input id="infra-name" maxlength="60" placeholder="My home router" autocomplete="off"></label>
    <label class="infra-field"><span>Private IPv4 address</span><input id="infra-ip" inputmode="decimal" placeholder="192.168.1.1" autocomplete="off"><small>To test safely on this laptop, use 127.0.0.1.</small></label>
    <div class="infra-form-row"><label class="infra-field"><span>Device category</span><select id="infra-kind"><option value="router">Router</option><option value="switch">Switch</option><option value="access-point">Access point</option><option value="server">Server</option><option value="other">Other</option></select></label>
    <label class="infra-field"><span>Monitoring method</span><select id="infra-method"><option value="icmp">ICMP ping (no credentials)</option><option value="snmpv3">SNMPv3 (read-only, optional setup)</option></select></label></div>
    <label class="infra-authorize"><input id="infra-authorized" type="checkbox"><span>I own this device or have explicit permission to monitor this exact IP address.</span></label>
    <div class="mon-modal-tip"><b>SNMPv3:</b> The router must support a read-only SHA-256/AES-128 account, and your local environment must be configured. No passwords are entered or saved here.</div>
  </div><div class="mon-modal-foot"><button class="btn" data-action="infra-add-close">Cancel</button><button class="btn btn-primary" data-action="infra-add-submit">Add to inventory</button></div></section></div>`;}


// -------- Phase 6: authenticated operations, ML analysis and security console --------
const isAdmin=()=>state.auth?.user?.role==='admin';
const canAnalyze=()=>['admin','analyst'].includes(state.auth?.user?.role);
const badgeSource=s=>s==='REAL_PC_ML'?'Real PC / ML':s==='REAL_PC_RULE'?'Real PC / rules':s==='AUTH_DEVICE_CHECK'?'Authorized device':'Account audit';
function renderAuth(){
  const setup = !state.auth?.initialized;
  app.innerHTML=`<div class="auth-screen"><div class="auth-aside"><div class="auth-wordmark"><span class="auth-symbol">${ic('network',26)}</span><div><b>CAMPUS<span>OPS</span></b><small>NETWORK OPERATIONS / RELEASE 6.0</small></div></div>
  <div class="auth-aside-main"><div class="auth-eyebrow">LOCAL OPERATIONS WORKSPACE</div><h1>Network visibility.<br>With accountable access.</h1><p>A single console for your own computer's measured traffic, authorized device checks, diagnostic events, and a separate campus simulation.</p>
  <div class="auth-aside-row"><span>01</span><div><b>Real telemetry</b><small>OS-provided measurements, no hidden discovery</small></div></div>
  <div class="auth-aside-row"><span>02</span><div><b>ML anomaly analytics</b><small>Unsupervised model, evidence-based reporting</small></div></div>
  <div class="auth-aside-row"><span>03</span><div><b>Role-based access</b><small>Local administrator, analyst and viewer roles</small></div></div></div>
  <div class="auth-aside-footer">CAMPUSOPS 6.0 · Localhost development system · Not an Internet-facing service</div></div>
  <div class="auth-main"><div class="auth-card"><div class="auth-topline">${setup?'FIRST-RUN CONFIGURATION':'SECURE LOCAL SIGN-IN'}</div><h2>${setup?'Create your administrator account':'Welcome back'}</h2><p>${setup?'Set up the only administrator account. Credentials stay in the local security database.':'Sign in to view network operations and authorized monitoring.'}</p>
    ${state.authError?`<div class="auth-error" role="alert">${ic('alert',16)} ${esc(state.authError)}</div>`:''}
    <form id="auth-form" autocomplete="on">
      ${setup?`<label>Display name<input name="display_name" placeholder="Network Administrator" autocomplete="name" required minlength="2" maxlength="70"></label>`:''}
      <label>Username<input name="username" placeholder="e.g. campusadmin" autocomplete="username" required minlength="3" maxlength="32" spellcheck="false"></label>
      <label>Password<input name="password" type="password" placeholder="${setup?'Minimum 12 characters':'Your account password'}" autocomplete="${setup?'new-password':'current-password'}" required ${setup?'minlength="12"':''}></label>
      ${setup?`<label>Confirm password<input name="confirm" type="password" placeholder="Repeat password" autocomplete="new-password" required minlength="12"></label>`:''}
      <button class="auth-submit" type="submit">${setup?'Create account and enter console':'Sign in to CampusOps'} ${ic('arrow',17)}</button>
    </form>
    <div class="auth-tip">${ic('shield',16)} <span>${setup?'Choose a unique password and keep it safe. The project ships with NO default password.':'This dashboard runs locally on 127.0.0.1; keep it on your own computer.'}</span></div>
  </div><div class="auth-bottom">LOCAL APPLICATION · PRIVACY-FIRST DEMO</div></div></div>`;
}
function mlLineChart(points){
  if(!points?.length)return `<div class="phase6-empty">No model scores yet. Train the model and let the collector record a few measurements.</div>`;
  const width=790,height=200,left=38,top=20,bottom=30,scale=170, w=width-left-15;
  const values=points.map(p=>Number(p.score||0));const min=Math.min(-.12,...values),max=Math.max(.12,...values),span=max-min;
  const x=i=>left+(i/Math.max(1,values.length-1))*w;const y=v=>top+scale-((v-min)/span)*scale;
  const path=values.map((v,i)=>`${i?'L':'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(' ');
  const marks=points.map((p,i)=>p.anomalous?`<circle cx="${x(i)}" cy="${y(values[i])}" r="3.2" fill="#b45a45"/>`:'' ).join('');
  return `<div class="phase6-chart"><svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Isolation Forest anomaly score history, threshold at zero"><line x1="${left}" y1="${y(0)}" x2="${width-15}" y2="${y(0)}" stroke="#b26958" stroke-dasharray="5 5" opacity=".75"/><text class="phase6-axis" x="4" y="${y(0)-6}">0.00</text><line x1="${left}" y1="${top+scale}" x2="${width-15}" y2="${top+scale}" class="chart-grid"/><path d="${path}" fill="none" stroke="var(--blue)" stroke-width="2.5" stroke-linejoin="round"/>${marks}<text class="phase6-axis" x="${left}" y="${height-6}">${esc(fmtTime(points[0].time))}</text><text class="phase6-axis" x="${width-90}" y="${height-6}">${esc(fmtTime(points.at(-1).time))}</text></svg></div>`;
}
function mlPage(){
 const m=state.ml||{}, e=m.events||[], active=e.filter(x=>!x.resolved_at),sample=m.available_samples||0,required=m.required_samples||40, ready=m.ready;
 const latest=m.current;const progress=Math.min(100,Math.round(sample/Math.max(1,required)*100));
 const benchmark=state.mlBenchmark;
 return `${pageHead('ML anomaly analytics','Local, unsupervised detection trained on real Wi-Fi / Ethernet counter history.',`${isAdmin()?modeButton('ml-train','Train / retrain','btn-primary','activity'):''}${canAnalyze()?modeButton('ml-benchmark','Run synthetic evaluation','btn-outline','chart'):''}`)}
 <div class="phase6-info">${ic('info',16)} <b>Evidence boundary</b><span>ML events indicate traffic unusual for your selected adapter. They are NOT validated cyberattack detections. Campus topology remains simulated.</span></div>
 <div class="phase6-metrics">
  <div><small>MODEL STATUS</small><strong>${!m.available?'Not installed':ready?'Trained':sample<required?'Collecting data':'Ready to train'}</strong><span>${ready?'Model held in server memory':`${sample} of ${required} measured samples`}</span></div>
  <div><small>LIVE ANOMALY SCORE</small><strong class="${latest?.anomalous?'phase6-warning':''}">${latest?num(latest.score,3):'—'}</strong><span>${latest?.anomalous?'Outlier relative to model':latest?'Within learned distribution':'Awaiting prediction'}</span></div>
  <div><small>UNRESOLVED ML EVENTS</small><strong>${active.length}</strong><span>${e.length} total event(s) recorded</span></div>
  <div><small>MODEL INPUT</small><strong>${esc(m.selected_adapter||'No adapter')}</strong><span>4 bandwidth & packet-rate features</span></div>
 </div>
 <div class="phase6-layout">
 <section class="panel phase6-main">${section('Anomaly score over time','Real local counter samples · zero is the model decision threshold',ready?`<span class="phase6-tag">LIVE ML / REAL PC</span>`:'<span class="phase6-tag quiet">MODEL NOT TRAINED</span>')}
  ${mlLineChart(m.score_history)}<div class="phase6-chart-caption"><span><i class="phase6-dot blue"></i> Isolation Forest decision score</span><span><i class="phase6-dot coral"></i> Outlier / below 0</span><span>3 consecutive outlier samples to raise an event</span></div>
 </section>
 <section class="panel phase6-side">${section('Training & data lineage','Explicit, auditable training process')}
  <div class="phase6-training"><div class="phase6-step"><span>STEP 1</span><b>Select an active adapter</b><small>Go to Local telemetry and choose Wi-Fi or Ethernet.</small></div>
  <div class="phase6-step"><span>STEP 2</span><b>Collect ${required} real measurements</b><div class="phase6-progress"><i style="width:${progress}%"></i></div><small>${sample}/${required} samples available. The collector polls every 2 seconds.</small></div>
  <div class="phase6-step"><span>STEP 3</span><b>Train with time-separated holdout</b><small>${m.training?.trained_at?`${esc(m.training.samples)} samples used, ${esc(m.training.holdout_samples)} reserved for review.`:'Training uses historical observations only. No attack labels.'}</small></div>
  <div class="phase6-step"><span>STEP 4</span><b>Review anomaly events</b><small>Events are rate limited and require 3 consecutive outliers.</small></div></div>
  ${!m.available?'<div class="phase6-warning-note">Install ML dependencies from requirements.txt, then restart.</div>':''}
 </section>
 <section class="panel phase6-events">${section('ML detection events','Persistent local alerts, isolated from simulated campus incidents',canAnalyze()?modeButton('ml-export','Export events','btn-outline','download'):'')}
  ${e.length?`<div class="phase6-table-wrap"><table class="phase6-table"><thead><tr><th>UTC timestamp</th><th>Adapter</th><th>Score</th><th>Observed traffic</th><th>State</th><th>Action</th></tr></thead><tbody>${e.slice(0,25).map(x=>`<tr><td>${esc(fmtDate(x.created_at))} ${esc(fmtTime(x.created_at))}</td><td>${esc(x.adapter)}</td><td>${num(x.score,3)}</td><td>RX ${num(x.download_mbps,2)} / TX ${num(x.upload_mbps,2)} Mbps</td><td>${x.resolved_at?'Resolved':x.acknowledged_at?'Acknowledged':'Active'}</td><td>${!x.resolved_at&&canAnalyze()?`<button class="btn btn-xs" data-action="ml-ack" data-id="${x.id}">Acknowledge</button> <button class="btn btn-xs btn-outline" data-action="ml-resolve" data-id="${x.id}">Resolve</button>`:'—'}</td></tr>`).join('')}</tbody></table></div>`:'<div class="phase6-empty">No ML anomaly events yet. That is normal on a stable connection.</div>'}
 </section>
 ${benchmark?`<section class="panel phase6-eval">${section('Synthetic perturbation benchmark','Teaching aid only — NOT evidence of real-world accuracy')}
 <div class="phase6-eval-grid"><div><small>Injected spikes</small><b>${benchmark.injected_spike_samples}</b></div><div><small>Holdout normal samples</small><b>${benchmark.natural_holdout_samples}</b></div><div><small>Precision (synthetic)</small><b>${num(100*benchmark.precision_on_injected_spikes,1)}%</b></div><div><small>Recall (synthetic)</small><b>${num(100*benchmark.recall_on_injected_spikes,1)}%</b></div><div><small>Holdout outlier flags</small><b>${benchmark.false_positive_count_on_unlabeled_holdout}</b></div></div><p>Artificial spikes are generated only in memory for evaluation. They do not enter the real alert history.</p></section>`:''}
 </div>`;
}
function securityPage(){
 const user=state.auth?.user||{}, sec=state.security?.events||[], accounts=state.users?.users||[];
 return `${pageHead('Security & access','Local accounts, operator permissions and a unified diagnostic event trail.',`${canAnalyze()?modeButton('security-refresh','Refresh audit log','btn-outline','refresh'):''}`)}
 <div class="phase6-info">${ic('shield',16)} <b>Security boundary</b><span>Only localhost is supported. Administrator actions require CSRF checks; passwords use salted PBKDF2, and sessions use HttpOnly cookies.</span></div>
 <div class="phase6-layout phase6-sec-layout">
 <section class="panel phase6-account">${section('Current session','Signed-in identity and authorized operations')}
   <div class="phase6-account-top"><span class="phase6-account-avatar">${esc(user.display_name?.split(' ').map(n=>n[0]).slice(0,2).join('').toUpperCase()||'CO')}</span><div><b>${esc(user.display_name)}</b><small>@${esc(user.username)}</small></div><span class="phase6-tag">${esc((user.role||'viewer').toUpperCase())}</span></div>
   <div class="phase6-permissions"><div><b>Viewer</b><span>Read dashboards</span></div><div><b>Analyst</b><span>Acknowledge, evaluate, export</span></div><div><b>Admin</b><span>Configure, train, manage users</span></div></div>
   <div class="phase6-actions"><button class="btn btn-outline" data-action="change-password-open">Change password</button><button class="btn" data-action="auth-logout">Sign out</button></div>
 </section>
 <section class="panel phase6-members">${section('Team access',isAdmin()?'Create limited-role local users':'Only an administrator can manage accounts')}
   ${isAdmin()?`<div class="phase6-members-list">${accounts.map(x=>`<div class="phase6-member"><span class="phase6-member-icon">${ic('shield',15)}</span><div><b>${esc(x.display_name)}</b><small>${esc(x.username)} · ${esc(x.role)}</small></div><span class="phase6-tag ${x.active?'':'quiet'}">${x.active?'Active':'Inactive'}</span>${x.active&&x.role!=='admin'?`<button class="btn btn-xs btn-outline" data-action="deactivate-user" data-id="${x.id}">Disable</button>`:''}</div>`).join('')}</div><form class="phase6-create" id="create-user-form"><h3>Create account</h3><div class="phase6-form-grid"><label>Username<input name="username" required pattern="[A-Za-z][A-Za-z0-9_.-]{2,31}" placeholder="e.g. labanalyst"></label><label>Display name<input name="display_name" required placeholder="Lab Analyst"></label><label>Role<select name="role"><option value="analyst">Analyst</option><option value="viewer">Viewer</option></select></label><label>Temporary password (12+)<input name="password" type="password" autocomplete="new-password" minlength="12" required placeholder="Create a strong password"></label></div><button class="btn btn-primary" type="submit">Create local user</button></form>`:`<div class="phase6-empty">Your account has ${esc(user.role)} permissions. Contact the local administrator for account changes.</div>`}
 </section>
 <section class="panel phase6-audit">${section('Security event timeline','Audit actions, local anomaly alerts, and approved-device diagnostic events')}
  ${!canAnalyze()?'<div class="phase6-empty">Detailed event history is available to analysts and administrators.</div>':sec.length?`<div class="phase6-audit-list">${sec.slice(0,60).map(x=>`<div class="phase6-event"><span class="phase6-event-mark ${x.severity==='warning'||x.severity==='critical'?'warn':''}"></span><div><b>${esc(x.title)}</b><span>${esc(x.detail)}</span><small>${esc(badgeSource(x.source))} · ${esc(x.actor||'system')} · ${esc(fmtDate(x.occurred_at))} ${esc(fmtTime(x.occurred_at))}</small></div><span class="phase6-tag ${x.severity==='warning'?'attention':'quiet'}">${esc(x.severity)}</span></div>`).join('')}</div>`:'<div class="phase6-empty">No diagnostic events have been recorded.</div>'}
 </section>
 </div>${state.pwdModal?changePasswordModal():''}`;
}
function changePasswordModal(){return `<div class="mon-modal-backdrop"><section class="mon-modal infra-modal" role="dialog" aria-modal="true"><div class="mon-modal-head"><div><small>ACCOUNT SECURITY</small><h2>Change your password</h2></div><button class="icon-btn" data-action="change-password-close" aria-label="Close">${ic('close',18)}</button></div><form id="pwd-form" class="phase6-password-form"><label>Current password<input name="current_password" type="password" autocomplete="current-password" required></label><label>New password (12+ characters)<input name="new_password" type="password" minlength="12" autocomplete="new-password" required></label><label>Confirm new password<input name="confirm" type="password" minlength="12" autocomplete="new-password" required></label><button class="btn btn-primary" type="submit">Update password</button></form></section></div>`;}

function opsSize(bytes){return Number(bytes||0)<1048576?`${num(Number(bytes||0)/1024,0)} KB`:`${num(Number(bytes||0)/1048576,1)} MB`;}
function operationsPage(){
 if(!isAdmin())return `${pageHead('Operations & recovery','Administrator access is required.')}<section class="panel"><div class="phase6-empty">Administrator access required.</div></section>`;
 const o=state.ops||{}, db=o.databases||[], warnings=o.warnings||[], checks=o.checks||[];
 const ready=db.filter(x=>x.exists).length, last=o.latest_backup_utc?fmtDate(o.latest_backup_utc)+' '+fmtTime(o.latest_backup_utc):'Never';
 return `${pageHead('Operations & recovery','Deployment readiness, local data stores, encrypted backups and repeatable verification.',modeButton('ops-refresh','Refresh checks','btn-outline','refresh'))}
 <div class="phase7-intro"><div class="phase7-intro-icon">${ic('shield',22)}</div><div><b>CampusOps 7.0 · Local-first deployment</b><p>Designed for a Windows workstation and supervised campus demonstrations. Database restoration is deliberately terminal-only, requires a passphrase and stops if this server holds the data lock.</p></div><span>LOCAL ONLY</span></div>
 <div class="phase7-stats"><div><small>DATA STORES</small><strong>${ready} <i>/ ${db.length||4}</i></strong><span>SQLite files initialized</span></div><div><small>ENCRYPTED BACKUPS</small><strong>${Number(o.backup_count||0)}</strong><span>Latest: ${esc(last)}</span></div><div><small>FREE DISK SPACE</small><strong>${o.free_bytes==null?'Unknown':opsSize(o.free_bytes)}</strong><span>On the data volume</span></div><div><small>EXECUTION MODE</small><strong class="phase7-mode">${esc(o.mode||'Windows local')}</strong><span>Bound to loopback by launcher</span></div></div>
 <div class="phase7-layout"><section class="panel">${section('Runtime checks','Deployment safeguards and current readiness')}
 <div class="phase7-check-list">${checks.map(x=>`<div><span class="phase7-check-icon">${ic('check',15)}</span><div><b>${esc(x.name)}</b><small>${esc(x.detail)}</small></div><span class="phase7-ok">Configured</span></div>`).join('')}
 ${warnings.map(x=>`<div class="phase7-warning-row"><span class="phase7-warn-icon">${ic('alert',15)}</span><div><b>Action recommended</b><small>${esc(x)}</small></div></div>`).join('')}</div></section>
 <section class="panel">${section('Recovery workflow','Encrypted offline backup · manual operator approval')}
 <div class="phase7-steps"><div><em>01</em><div><b>Create backup</b><p>Run the Windows backup script. Set a strong passphrase and keep it separately from the encrypted file.</p><code>.\\BACKUP_WINDOWS.bat</code></div></div>
 <div><em>02</em><div><b>Verify backup</b><p>Prove that the passphrase, authentication tag, hashes and SQLite integrity checks pass.</p><code>python -m ops.manage verify backups\\YOUR_FILE.co7bak</code></div></div>
 <div><em>03</em><div><b>Restore safely</b><p>Stop the server (Ctrl+C), then run the offline recovery command. Existing sessions are invalidated.</p><code>.\\RESTORE_WINDOWS.bat backups\\YOUR_FILE.co7bak</code></div></div></div>
 <p class="phase7-note">Backups contain sensitive records. They are never served by the web API. No default recovery password exists.</p></section>
 <section class="panel">${section('Database inventory','Committed SQLite storage; ML model is retrained after restart')}
 <div class="phase7-db-table"><div class="phase7-db-head"><span>DATABASE</span><span>SIZE</span><span>STATUS</span></div>${db.map(x=>`<div><span>${esc(x.name)}</span><span>${opsSize(x.size_bytes)}</span><span class="${x.exists?'phase7-green':'phase7-red'}">${x.exists?'Available':'Missing'}</span></div>`).join('')}</div>
 <div class="phase7-note">Database sizes do not include SQLite WAL files during active collection. The backup tool uses SQLite's online backup API.</div></section>
 <section class="panel">${section('Validation & deployment','Repeatable commands and delivery constraints')}
 <div class="phase7-commands"><label>Run the full automated test suite</label><code>.\\TEST_PROJECT_WINDOWS.bat</code><label>Run database integrity diagnostics</label><code>.\\DIAGNOSTICS_WINDOWS.bat</code><label>Optional isolated Docker demo</label><code>docker compose up --build</code></div>
 <div class="phase7-note">Docker observes container network interfaces, NOT your Windows Wi-Fi adapter. Use the Windows launcher for real host telemetry. No public-facing deployment is supported.</div></section></div>
 <div class="phase7-disclosure">${ic('info',16)} <span><b>Interpretation boundary:</b> the campus is simulated, Windows adapter metrics are real, approved-device probes are real, and ML outliers are not proof of intrusions. This project is a local educational prototype, not a security-certified product.</span></div>`;
}

function render(){if(!state.auth?.authenticated){renderAuth();return;}
  document.documentElement.dataset.role=state.auth.user?.role||'viewer';
  if(!state.data){app.innerHTML=`<div class="boot"><div class="boot-mark">C<span>O</span></div><p>${state.error?esc(state.error):'Connecting to local simulation service…'}</p><button class="btn" data-action="refresh">Try again</button></div>`;return;}
  const prevSearch=document.activeElement?.id==='device-search';const pos=prevSearch?document.activeElement.selectionStart:null;
  const keepY=window.scrollY;const drawerScroll=document.querySelector('.drawer-scroll')?.scrollTop||0;
  const pages={overview,operations:operationsPage,live:livePage,monitor:monitorPage,ml:mlPage,infrastructure:infrastructurePage,topology:topologyPage,devices:devicesPage,incidents:incidentsPage,analytics:analyticsPage,security:securityPage,settings:settingsPage};
  app.innerHTML=shell((pages[state.page]||overview)());
  if(prevSearch){const next=document.getElementById('device-search');if(next){next.focus();try{next.setSelectionRange(pos,pos);}catch(_){}}}
  const draw=document.querySelector('.drawer-scroll');if(draw)draw.scrollTop=drawerScroll;
  window.scrollTo({top:keepY,behavior:'instant'});
  document.documentElement.dataset.theme=state.theme;
}
let toastTimer;
function toast(message,isError=false){const a=document.querySelector('#toast-area');if(!a)return;a.innerHTML=`<div class="toast ${isError?'toast-error':''}">${ic(isError?'alert':'check',17)}<span>${esc(message)}</span></div>`;clearTimeout(toastTimer);toastTimer=setTimeout(()=>{if(document.getElementById('toast-area'))document.getElementById('toast-area').innerHTML='';},4000);}
async function req(path,payload){
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),22000);
 try{
  const response=await fetch(path,{method:payload===undefined?'GET':'POST',credentials:'same-origin',
    headers:{'Content-Type':'application/json','X-CampusOps-Request':'dashboard',...(state.auth?.csrf?{'X-CSRF-Token':state.auth.csrf}:{})},
    cache:'no-store',body:payload===undefined?undefined:JSON.stringify(payload),signal:abort.signal});
  const json=await response.json().catch(()=>({}));
  if(!response.ok){
    if(response.status===401&&!path.startsWith('/api/auth/')){state.auth={initialized:true,authenticated:false};state.data=null;state.authError='Session expired. Sign in again.';renderAuth();}
    throw Error(typeof json.detail==='string'?json.detail:`Request failed: ${response.status}`);
  }
  return json;
 }finally{clearTimeout(timer);}
}
async function refresh(say=false){
  if(state.loading)return;
  state.loading=true;
  try{
    const [sim,local,monitor,infra,ml,security,users,ops]=await Promise.allSettled([
      req('/api/snapshot'),req('/api/local/status?window='+encodeURIComponent(state.liveWindow)),
      req('/api/monitor/status'),req('/api/infrastructure/status'+(state.infraSelected?'?target_id='+state.infraSelected:'')),
      req('/api/ml/status'),
      state.page==='security'&&canAnalyze()?req('/api/security/timeline'):Promise.resolve(state.security||{events:[]}),
      state.page==='security'&&isAdmin()?req('/api/auth/users'):Promise.resolve(state.users||{users:[]}),
      state.page==='operations'&&isAdmin()?req('/api/operations/status'):Promise.resolve(state.ops||{})
    ]);
    if(sim.status==='rejected')throw sim.reason;
    state.data=sim.value;
    if(local.status==='fulfilled'){state.live=local.value;state.liveError='';}
    else{state.liveError=local.reason?.message||'Local collector unavailable';}
    if(monitor.status==='fulfilled'){state.monitor=monitor.value;state.monitorError='';notifyAboutNewSignals(state.monitor);}
    else{state.monitorError=monitor.reason?.message||'Detection engine unavailable';}
    if(infra.status==='fulfilled'){state.infra=infra.value;state.infraError='';} else{state.infraError=infra.reason?.message||'Approved-device collector unavailable';}
    if(ml.status==='fulfilled'){state.ml=ml.value;state.mlError='';}else{state.mlError=ml.reason?.message||'ML unavailable';}
    if(security.status==='fulfilled')state.security=security.value;
    if(users.status==='fulfilled')state.users=users.value;
    if(ops.status==='fulfilled')state.ops=ops.value;
    state.error='';state.refreshAt=Date.now();
    if(!state.modal&&!state.ruleEditor&&!state.infraModal&&!state.pwdModal)render();
    if(say)toast('Latest data loaded');
  }catch(ex){state.error=ex.message||'Unable to connect';render();if(say)toast(state.error,true);}
  finally{state.loading=false;}
}
async function action(path,payload,message){try{await req(path,payload);state.modal=false;await refresh();toast(message||'Saved');}catch(e){toast(e.message||'Action failed',true);}}
function openPage(page){state.page=page;state.sidebar=false;state.drawer=null;window.scrollTo(0,0);refresh();render();}
app.addEventListener('click',async e=>{const t=e.target.closest('[data-action]');if(!t)return;const a=t.dataset.action;
  if(a==='close-modal'&&e.target.closest('.modal')&&t.classList.contains('overlay'))return;
  if(a==='close-drawer'&&e.target.closest('.drawer')&&t.classList.contains('drawer-overlay'))return;
  if(a==='nav'){openPage(t.dataset.page);return;}

  if(a==='auth-logout'){try{await req('/api/auth/logout',{});}catch(_){/* expired session */}state.auth={initialized:true,authenticated:false};state.authError='Signed out of the local console.';state.data=null;renderAuth();return;}
  if(a==='ml-train'){if(!isAdmin())return toast('Administrator access required',true);try{const r=await req('/api/ml/train',{});state.mlBenchmark=null;await refresh();toast(`Model trained on ${r.samples} measured samples`);}catch(ex){toast(ex.message,true);}return;}
  if(a==='ml-benchmark'){if(!canAnalyze())return;try{state.mlBenchmark=await req('/api/ml/benchmark',{});render();toast('Synthetic evaluation completed — not a real-world accuracy claim');}catch(ex){toast(ex.message,true);}return;}
  if(a==='ml-ack'||a==='ml-resolve'){await action(`/api/ml/events/${encodeURIComponent(t.dataset.id)}/${a==='ml-ack'?'acknowledge':'resolve'}`,{},a==='ml-ack'?'ML event acknowledged':'ML event resolved');return;}
  if(a==='ml-export'){window.location.href='/api/ml/export.csv';return;}
  if(a==='security-refresh'||a==='ops-refresh'){await refresh(true);return;}
  if(a==='change-password-open'){state.pwdModal=true;render();return;}
  if(a==='change-password-close'){state.pwdModal=false;render();return;}
  if(a==='deactivate-user'){if(!isAdmin()||!window.confirm('Deactivate this user and revoke their sessions?'))return;await action('/api/auth/users/'+encodeURIComponent(t.dataset.id)+'/deactivate',{},'Account disabled');return;}
  if(a==='mobile'){state.sidebar=!state.sidebar;render();return;}
  if(a==='refresh'){await refresh(true);return;}
  if(a==='theme'){state.theme=state.theme==='light'?'dark':'light';safeStorage.set('campusops-theme',state.theme);render();return;}
  if(a==='auto'){state.auto=!state.auto;render();toast(state.auto?'Automatic polling resumed':'Automatic polling paused');return;}
  if(a==='search-open'){openPage('devices');document.getElementById('device-search')?.focus();return;}
  if(a==='export-devices'){window.location.href='/api/export/devices.csv';toast('Downloading device inventory CSV');return;}
  if(a==='export-incidents'){window.location.href='/api/export/incidents.csv';toast('Downloading incident log CSV');return;}
  if(a==='infra-export'){window.location.href='/api/infrastructure/export.csv';toast('Exporting real device checks');return;}
  if(a==='infra-select'){state.infraSelected=Number(t.dataset.id);await refresh();return;}
  if(a==='infra-add-open'){state.infraModal=true;render();return;}
  if(a==='infra-add-close'){state.infraModal=false;render();return;}
  if(a==='infra-add-submit'){
    const name=document.getElementById('infra-name')?.value?.trim(),ip=document.getElementById('infra-ip')?.value?.trim(),
          kind=document.getElementById('infra-kind')?.value,method=document.getElementById('infra-method')?.value,
          authorized=!!document.getElementById('infra-authorized')?.checked;
    try{const out=await req('/api/infrastructure/targets',{name,ip,kind,method,authorized});state.infraSelected=out.id;state.infraModal=false;await refresh();toast('Authorized target added; first real check pending');}catch(ex){toast(ex.message||'Could not add target',true);}return;
  }
  if(a==='infra-check'){try{const result=await req('/api/infrastructure/targets/'+encodeURIComponent(t.dataset.id)+'/check',{});state.infraSelected=Number(t.dataset.id);await refresh();toast('Check result: '+(result.result||'unknown'));}catch(ex){toast(ex.message,true);}return;}
  if(a==='infra-toggle'){await action('/api/infrastructure/targets/'+encodeURIComponent(t.dataset.id)+'/enabled',{enabled:t.dataset.enabled!=='true'},'Monitoring state updated');return;}
  if(a==='infra-ack'){await action('/api/infrastructure/alerts/'+encodeURIComponent(t.dataset.id)+'/acknowledge',{},'Reachability alert acknowledged');return;}
  if(a==='infra-remove'){
    if(!window.confirm('Remove this monitoring target and its locally saved check history?'))return;
    try{const res=await fetch('/api/infrastructure/targets/'+encodeURIComponent(t.dataset.id),{method:'DELETE',cache:'no-store',credentials:'same-origin',headers:{'X-CampusOps-Request':'dashboard','X-CSRF-Token':state.auth?.csrf||''}});if(!res.ok)throw Error('Unable to remove device');state.infraSelected=null;await refresh();toast('Monitoring target removed');}catch(ex){toast(ex.message,true);}return;
  }
  if(a==='monitor-export'){window.location.href='/api/monitor/export.csv';toast('Downloading local alert history');return;}
  if(a==='monitor-tab'){state.monitorTab=t.dataset.value;render();return;}
  if(a==='monitor-test'){await action('/api/monitor/test-alert',{},'TEST ONLY alert created — no traffic fabricated');return;}
  if(a==='monitor-ack'){await action(`/api/monitor/alerts/${encodeURIComponent(t.dataset.id)}/acknowledge`,{},'Local event acknowledged');return;}
  if(a==='monitor-resolve'){await action(`/api/monitor/alerts/${encodeURIComponent(t.dataset.id)}/resolve`,{},'Local event resolved');return;}
  if(a==='monitor-edit'){state.ruleEditor=true;render();return;}
  if(a==='monitor-close-rules'){state.ruleEditor=false;render();return;}
  if(a==='monitor-save-rules'){
    const r={};for(const key of ['enabled','spike_enabled','high_util_enabled','link_down_enabled','error_enabled'])r[key]=!!document.getElementById('rule-'+key)?.checked;
    for(const key of ['spike_min_excess_mbps','spike_min_ratio','spike_sensitivity'])r[key]=Number(document.getElementById('rule-'+key)?.value);
    for(const key of ['high_util_pct','error_delta_limit','cooldown_seconds'])r[key]=Number(document.getElementById('rule-'+key)?.value);
    try{await req('/api/monitor/rules',{updates:r});state.ruleEditor=false;await refresh();toast('Detection policy saved');}catch(ex){toast(ex.message||'Check your settings',true);}return;
  }
  if(a==='monitor-notifications'){
    if(!('Notification' in window)){toast('Browser desktop notifications are unavailable',true);return;}
    if(state.notifications){state.notifications=false;safeStorage.set('campusops-desktop-notify','no');render();toast('Desktop alerts disabled');return;}
    try{const permission=await window.Notification.requestPermission();if(permission==='granted'){state.notifications=true;safeStorage.set('campusops-desktop-notify','yes');safeStorage.set('campusops-last-notified-id',String(Math.max(0,...(state.monitor?.alerts||[]).map(x=>x.id))));render();toast('Browser alerts enabled for NEW local events');}else{toast('Notification permission was not granted',true);}}catch(ex){toast('Browser alerts unavailable',true);}return;
  }
  if(a==='export-local'){window.location.href='/api/local/export.csv?window=6h';toast('Downloading real local telemetry');return;}
  if(a==='local-range'){state.liveWindow=t.dataset.value;await refresh();return;}
  if(a==='select-local'){await action('/api/local/adapter',{adapter:t.dataset.value},'Selected local network adapter');return;}
  if(a==='inspect-device'){state.drawer=t.dataset.id;render();return;}
  if(a==='close-drawer'){state.drawer=null;render();return;}
  if(a==='sim-open'){state.modalDevice=t.dataset.id||state.drawer||'RTR-CORE';state.drawer=null;state.modal=true;render();return;}
  if(a==='close-modal'){state.modal=false;render();return;}
  if(a==='sim-submit'){const device=document.getElementById('sim-device')?.value,scenario=document.getElementById('sim-scenario')?.value;if(!device||!scenario)return;await action('/api/simulate',{device_id:device,scenario},'Scenario applied. Dependent devices recalculated.');return;}
  if(a==='ack'){await action(`/api/alerts/${encodeURIComponent(t.dataset.id)}/acknowledge`,{},'Incident acknowledged');return;}
  if(a==='restore-device'){state.drawer=null;await action(`/api/devices/${encodeURIComponent(t.dataset.id)}/restore`,{},'Device recovered in the simulator');return;}
  if(a==='restore-all'){if(window.confirm('Resolve all simulated incidents and recover all virtual devices?'))await action('/api/restore-all',{},'All virtual devices restored');return;}
  if(a==='sort'){let key=t.dataset.value;if(state.sort===key)state.sortDir*=-1;else{state.sort=key;state.sortDir=1;}render();return;}
  if(a==='reset-filters'){state.search='';state.status='all';state.type='all';state.zone='all';render();return;}
  if(a==='incident-tab'){state.incidentTab=t.dataset.value;render();return;}
  if(a==='range'){state.range=t.dataset.value;render();return;}
  if(a==='save-settings'){const util=Number(document.getElementById('setting-util')?.value),lat=Number(document.getElementById('setting-lat')?.value);if(!Number.isInteger(util)||!Number.isInteger(lat)){toast('Enter valid whole numbers',true);return;}await action('/api/settings',{utilization_warning_pct:util,latency_warning_ms:lat},'Health thresholds updated');return;}
});
app.addEventListener('input',e=>{if(e.target.dataset.field==='search'){state.search=e.target.value;render();}});
app.addEventListener('change',async e=>{const fld=e.target.dataset.field;
  if(fld==='status'||fld==='zone'||fld==='type'){state[fld]=e.target.value;render();}
  if(fld==='severity'){state.severity=e.target.value;render();}
  if(fld==='live-adapter'){await action('/api/local/adapter',{adapter:e.target.value},'Adapter preference saved');}
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(state.pwdModal){state.pwdModal=false;render();}else if(state.infraModal){state.infraModal=false;render();}else if(state.ruleEditor){state.ruleEditor=false;render();}else if(state.modal){state.modal=false;render();}else if(state.drawer){state.drawer=null;render();}else if(state.sidebar){state.sidebar=false;render();}}
  if((e.key==='Enter'||e.key===' ')&&e.target.matches('.network-node')){e.preventDefault();state.drawer=e.target.dataset.id;render();}
  if(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName)&&!state.modal){e.preventDefault();openPage('devices');document.getElementById('device-search')?.focus();}
});
app.addEventListener('submit',async e=>{
 if(!['auth-form','create-user-form','pwd-form'].includes(e.target?.id))return;
 e.preventDefault();const id=e.target.id,form=e.target,data=Object.fromEntries(new FormData(form).entries());
 if(id==='auth-form'){
  if(!state.auth?.initialized&&data.password!==data.confirm){state.authError='Passwords do not match';renderAuth();return;}
  try{
   const setup=!state.auth?.initialized;
   await req(setup?'/api/auth/bootstrap':'/api/auth/login',setup?{username:data.username,display_name:data.display_name,password:data.password}:{username:data.username,password:data.password});
   state.authError='';state.auth=await req('/api/auth/state');await refresh();
  }catch(ex){state.authError=ex.message||'Sign in failed';renderAuth();}return;
 }
 if(id==='create-user-form'){
  try{await req('/api/auth/users',{username:data.username,display_name:data.display_name,password:data.password,role:data.role});form.reset();await refresh();toast('Local user created');}catch(ex){toast(ex.message,true);}return;
 }
 if(id==='pwd-form'){
  if(data.new_password!==data.confirm){toast('Passwords do not match',true);return;}
  try{await req('/api/auth/change-password',{current_password:data.current_password,new_password:data.new_password});state.auth={initialized:true,authenticated:false};state.authError='Password changed. Sign in again.';state.data=null;state.pwdModal=false;renderAuth();}catch(ex){toast(ex.message,true);}return;
 }
});
(async()=>{try{state.auth=await req('/api/auth/state');if(state.auth.authenticated)await refresh();else renderAuth();}catch(ex){state.auth={initialized:true,authenticated:false};state.authError='Unable to connect to the local server';renderAuth();}})();
setInterval(()=>{if(state.auth?.authenticated&&state.auto&&!document.hidden&&!state.modal&&!state.ruleEditor&&!state.infraModal&&!state.pwdModal&&!state.drawer&&state.page!=='settings')refresh();},5000);
})();
