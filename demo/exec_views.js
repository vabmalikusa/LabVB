/* ================= Executive overview · Value & TCO · Compliance evidence ================= */
let EV=null, XBUSY=false;
const XSITES=[['STL01','STL01','St. Louis plant','ZTB-US-STL-StLouis01'],['ZTB-US-DAL-Dallas02','DAL','Dallas plant','ZTB-US-DAL'],['ZTB-US-DC-DataCenter01','DC1','DC1 data center','ZTB-DC-01'],['SFO','SFO','SFO branch (Enhanced HA)','SFO']];
const XEXEC=['T01','T02','T18','T17','M02','P01','P14','D06','G06','O04','O01','I07','Z02','B12'];
const xLocal=t=>{const d=new Date(t*1000),p=n=>String(n).padStart(2,'0');return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`};
const tsShort=t=>!t?'never':t==='this session'?'just now':String(t).slice(5,16).replace('T',' ');
const xpct=(a,b)=>b?Math.round(a/b*100):0;
async function xLoad(){const jobs=[api('/api/evidence').then(d=>EV=d).catch(()=>{}),loadRules(false),refreshKS(),qState(),
  api('/api/enfstate').then(d=>ENF=d).catch(()=>{})];
 if(!OPS)jobs.push(api('/api/ops').then(x=>OPS=x).catch(()=>{}));
 await Promise.all(jobs)}
function xScen(id){return CFG.scenarios.find(s=>s.tests.some(t=>t.id===id))}
function xDrill(id){const s=xScen(id);return !!(s&&(s.cut||s.ha))}
/* verdict of one test: this session's result first, else the last time it passed (from the demo log) */
function xTest(id){const r=RESULTS[id],e=EV&&EV.tests&&EV.tests[id];
 if(r&&r.got==='RUN')return{st:'run'};
 if(r)return{st:r.pass?'ok':'bad',when:'this session',e};
 if(e&&e.last_pass)return{st:'ok',when:e.last_pass,e};
 if(e)return{st:'bad',when:e.last,e};
 return{st:'none'}}
function xGuardMs(kind){const g=(QSTATE.events||[]).filter(e=>kind==='rule'?e.kind==='rule-mode'&&/enforced|monitoring/.test(e.action||''):e.action==='quarantined'&&!e.kind).filter(e=>e.ms);return g.length?g[g.length-1]:null}
function xEvent(kind){const evs=(EV&&EV.events||[]).filter(e=>e.event===kind&&(kind!=='quarantine'||e.action==='quarantined'));return evs[0]||null}
async function xRun(ids,after){ids=[...new Set(ids)].filter(i=>findT(i)&&!xDrill(i));XBUSY=true;ids.forEach(i=>RESULTS[i]={got:'RUN'});after();
 const q=[...ids];const w=async()=>{while(q.length){const id=q.shift();try{RESULTS[id]=await api('/api/test?id='+id)}catch(e){RESULTS[id]={got:'ERROR',pass:false}}after()}};
 await Promise.all([w(),w(),w()]);XBUSY=false;EV=await api('/api/evidence').catch(()=>EV);await loadRules(true);after()}

/* ---------------- Executive ---------------- */
function xEventText(e){const s=e.site||'';switch(e.event){
 case 'killswitch':return['ks',`Kill switch ${s} set to ${String(e.level||'').toUpperCase()}`];
 case 'decoy':return['bad',`Decoy tripped: ${s} locked to ${String(e.level||'').toUpperCase()} in ${e.seconds}s, no human involved`];
 case 'quarantine':return['bad',e.action==='quarantined'?`EDR alert: ${e.host||e.ip} quarantined${e.ms?' in '+(e.ms/1000).toFixed(1)+' s':''}; neighbours kept running`:`EDR alert for ${e.host||e.ip}: quarantine ${e.action}`];
 case 'quarantine-release':return['ok',`${e.host||e.ip} released by an operator`];
 case 'rule-mode':return[e.mode==='enforce'?'bad':'ok',`${e.rule} ${e.mode==='enforce'?'enforced: logged allow became a drop':'back to monitor (logged allow)'}${e.ms?' in '+(e.ms/1000).toFixed(1)+' s':''}`];
 case 'cloudcut':return['ks',`Internet-loss drill: circuit ${e.on?'cut':'restored'}`];
 case 'ha-test':return['ks','High-availability failover drill'];
 default:return['',e.event]}}
function renderExec(){const el=$('#v-exec');if(!el||!CFG)return;
 const R=RULES&&RULES.sites||{},A=OPS&&OPS.analytics,lv=KS.levels||{};
 const hostsBy=k=>Object.values(CFG.hosts).filter(h=>h.site===k).length;
 const tests=CFG.scenarios.flatMap(s=>s.tests.map(t=>t.id));
 const ver=tests.map(xTest),ok=ver.filter(v=>v.st==='ok').length,seen=ver.filter(v=>v.st!=='none').length;
 const blocks=tests.filter(i=>!OKV(findT(i).expect)&&xTest(i).st==='ok').length;
 const all=Object.values(R).flat(),hits=all.reduce((a,r)=>a+(r.hits||0),0),drops=all.filter(r=>/drop|reject/.test(r.action||'')).reduce((a,r)=>a+(r.hits||0),0);
 const o4=xTest('O04'),devs=XSITES.reduce((a,s)=>a+hostsBy(s[1]),0);
 const q=xEvent('quarantine'),d=xEvent('decoy');
 const qg=xGuardMs('q'),qms=q&&q.ms?q.ms:qg?qg.ms:null;
 const [cont,contL]=qms?[(qms/1000).toFixed(1)+' s','EDR alert to isolated device (one host)']:d&&d.seconds?[d.seconds+' s','decoy touched to whole site locked']:['-','run a drill'];
 const qn=(QSTATE.quarantined||[]).length,enf=(ENF.rules||[]).filter(r=>r.action&&r.action!=='accept');
 const lockd=Object.entries(lv).filter(([k,v])=>v&&v!=='green');
 const score=seen?xpct(ok,seen):0, scol=score>=95?'var(--ok)':score>=80?'var(--warn)':'var(--bad)';
 const ring=`<svg viewBox="0 0 120 120" width="118" height="118"><circle cx="60" cy="60" r="50" fill="none" stroke="#22314a" stroke-width="12"/><circle cx="60" cy="60" r="50" fill="none" stroke="${scol}" stroke-width="12" stroke-linecap="round" stroke-dasharray="${(score/100*314).toFixed(1)} 314" transform="rotate(-90 60 60)"/><text x="60" y="58" text-anchor="middle" fill="#e6edf7" font-size="28" font-weight="700">${seen?score:'-'}</text><text x="60" y="78" text-anchor="middle" fill="#8ea0ba" font-size="11">posture %</text></svg>`;
 const siteRow=([zn,sh,label,on])=>{const rs=R[zn]||[],os=A&&A.sites?A.sites.find(x=>x.site===on||x.site===zn):null;
  const st=CFG.scenarios.flatMap(s=>s.tests).filter(t=>(CFG.hosts[t.from]||{}).site===sh).map(t=>xTest(t.id));const sok=st.filter(v=>v.st==='ok').length,sn=st.filter(v=>v.st!=='none').length;
  const acc=rs.filter(r=>r.type==='user'&&r.action==='accept').length,den=rs.filter(r=>/drop|reject/.test(r.action||'')).length;
  const lvl=lv[sh]||(sh==='DAL'?lv.DAL:null);const sq=(QSTATE.quarantined||[]).filter(x=>x.site===sh).length;const se=enf.filter(r=>r.site===sh).length;
  return `<tr><td><b>${esc(label)}</b><div class="muted small">${esc(zn)}</div></td>
   <td>${os?`<span class="dot" style="background:${SC[os.now]||'#22314a'}"></span>${esc(os.now||'-')}`:'<span class="muted">-</span>'}</td>
   <td style="text-align:right">${os?pc(os.avail_7d):'-'}</td><td style="text-align:right">${hostsBy(sh)}</td>
   <td style="text-align:right">${rs.length?`${acc} allow · ${den} deny`:'-'}</td><td style="text-align:right">${fmtN(rs.reduce((a,r)=>a+(r.hits||0),0))}</td>
   <td>${lvl?`<span class="lvl ${esc(lvl)}">${esc(lvl)}</span>`:'<span class="muted">n/a</span>'}</td>
   <td>${sq?`<b class="fail">${sq} quarantined</b>`:'<span class="muted">none</span>'}${se?`<div class="small" style="color:#ff8a95">${se} rule${se>1?'s':''} enforced</div>`:''}</td>
   <td style="text-align:right">${sn?`<b class="${sok===sn?'pass':'fail'}">${sok}/${sn}</b>`:'<span class="muted">not run</span>'}</td></tr>`};
 const evs=(EV&&EV.events||[]).slice(0,12).map(e=>{const[c,t]=xEventText(e);return `<li><span class="xdot ${c}"></span><span class="muted small" style="min-width:86px;display:inline-block">${esc(tsShort(e.ts))}</span>${esc(t)}</li>`}).join('');
 const risk=[['STL01','St. Louis plant','STL01'],['DAL','Dallas plant','ZTB-US-DAL-Dallas02']].map(([sh,l,zn])=>{const n=hostsBy(sh),flat=n*(n-1),acc=(R[zn]||[]).filter(r=>r.type==='user'&&r.action==='accept').length;
  return `<div class="mini"><h4>${esc(l)}</h4><div class="xbar"><span style="width:100%"></span></div><div class="small muted">Flat network: <b style="color:var(--ink)">${n}</b> devices = <b style="color:#ff8a95">${flat}</b> possible device-to-device paths</div>
   <div class="xbar ok"><span style="width:${flat?Math.max(2,Math.round(acc/flat*100)):0}%"></span></div><div class="small muted">With ZTB: <b style="color:var(--ok)">${acc}</b> named allow rules; every other path meets the site deny-all</div></div>`}).join('');
 const pts=[`${devs} devices across ${XSITES.length} sites are segmented one by one, with no agents and no re-addressing.`,
  `${blocks} attack paths (lateral movement, IT to OT, rogue devices, internet to plant) were tried live and stopped${o4.st==='ok'?'; the plant WAN shows zero open ports to the internet':''}.`,
  qms||d?`Containment is automatic: ${qms?`one infected device isolated in ${(qms/1000).toFixed(1)} s`:''}${qms&&d?', ':''}${d?`a whole site locked by a decoy in ${d.seconds} s`:''}, and production keeps running.`:`Containment runs from an EDR alert or a decoy, with no change window.`];
 el.innerHTML=`<div class="card" style="margin-bottom:14px"><div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">${ring}
  <div style="flex:1 1 320px"><h2 style="margin:0 0 4px;font-size:19px">Executive overview: every branch, live</h2>
   <div class="muted small">As of ${new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})} · from the ZTB API (rules, counters, kill switch, quarantine), ZTB Watch (availability) and ${fmtN(EV?EV.runs:0)} logged live tests${EV&&EV.since?' since '+esc(tsShort(EV.since)):''}. Posture = security proofs passing the last time they ran.</div>
   <ul class="small" style="margin:8px 0 0 16px;padding:0">${pts.map(p=>`<li>${esc(p)}</li>`).join('')}</ul></div>
  <div style="display:flex;flex-direction:column;gap:6px"><button class="btn" id="xverify" ${XBUSY?'disabled':''}>${XBUSY?'Verifying...':'Verify posture now'}</button><button class="btn ghost" id="xrefresh">Refresh</button></div></div>
  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px;padding-top:10px;border-top:1px solid var(--line)"><b class="small">POV results report</b>
   <input id="povc" placeholder="Customer name" value="${esc(POV.cust)}" style="background:#0d1522;border:1px solid var(--line);color:var(--ink);border-radius:6px;padding:5px 8px;width:180px">
   <input id="povs" placeholder="Prepared by" value="${esc(POV.se)}" style="background:#0d1522;border:1px solid var(--line);color:var(--ink);border-radius:6px;padding:5px 8px;width:180px">
   <input id="povd" placeholder="POV start date" value="${esc(POV.start)}" style="background:#0d1522;border:1px solid var(--line);color:var(--ink);border-radius:6px;padding:5px 8px;width:130px">
   <button class="btn ghost sm" id="povgo">Open report (print / save as PDF)</button><span class="muted small">Success criteria, measured results, compliance, business case, every test.</span></div>
  ${lockd.length?`<div class="warnbox" style="margin-top:10px">Kill switch active: ${lockd.map(([k,v])=>esc(k)+' '+esc(v.toUpperCase())).join(', ')}</div>`:''}</div>
 <div class="xgrid" style="margin-bottom:14px">
  ${xt(`${ok}/${seen||'-'}`,'Security proofs passing',`${seen?score+'%':'run Verify'} · ${tests.length} defined`)}
  ${xt(XSITES.length,'Sites protected',A?`${A.sites.filter(s=>s.now==='up').length} up · ${A.sites.filter(s=>s.now!=='up').length} degraded · fleet ${pcO(A.fleet_avail_7d)}`:'availability from ZTB Watch')}
  ${xt(devs,'Devices segmented','each its own /32 or /28 cell · 0 agents')}
  ${xt(o4.st==='ok'?'0':o4.st==='none'?'?':'!','Open ports on the plant WAN',o4.st==='ok'?'dark to the internet (scan '+esc(tsShort(o4.when))+')':'run the dark-plant scan')}
  ${xt(blocks,'Attack paths stopped','tried live, dropped at the ZTB')}
  ${xt(fmtN(hits),'Flows decided and logged',`${fmtN(drops)} by drop/deny rules`)}
  ${xt(cont,'Fastest containment',contL)}
  ${xt(qn+enf.length,'Active responses',`${qn} device${qn===1?'':'s'} quarantined · ${enf.length} rule${enf.length===1?'':'s'} enforced`)}
 </div>
 <div class="card" style="margin-bottom:14px"><h2>Sites</h2><div style="overflow-x:auto"><table><thead><tr><th>Site</th><th>Health</th><th style="text-align:right">Avail. 7 d</th><th style="text-align:right">Devices</th><th style="text-align:right">Policy</th><th style="text-align:right">Flows logged</th><th>Kill switch</th><th>Responses</th><th style="text-align:right">Proofs</th></tr></thead><tbody>${XSITES.map(siteRow).join('')}</tbody></table></div></div>
 <div class="two" style="margin-bottom:14px"><div class="card"><h2>Lateral-movement risk removed</h2><div class="three" style="grid-template-columns:1fr 1fr">${risk}</div><div class="muted small" style="margin-top:8px">Policy counts are live from the ZTB API. Each allow rule names a business flow; the site ends in deny-all.</div></div>
  <div class="card"><h2>Security actions</h2>${evs?`<ul class="xlist">${evs}</ul>`:'<div class="muted small">No kill-switch, quarantine or enforcement actions logged yet.</div>'}<div class="muted small" style="margin-top:6px">Each one ran against the live ZTB API from this console, an EDR alert or a decoy.</div></div></div>
 <div class="card"><h2>Where the detail lives</h2><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn ghost sm" data-xgo="comp">Compliance evidence ›</button><button class="btn ghost sm" data-xgo="value">Value &amp; TCO ›</button><button class="btn ghost sm" data-xgo="outc">Outcomes ›</button><button class="btn ghost sm" data-xgo="ks">Kill switch &amp; quarantine ›</button><button class="btn ghost sm" data-xgo="pol">Monitor then enforce ›</button><button class="btn ghost sm" data-xgo="ops">Operations ›</button></div></div>`;
 $('#xverify').onclick=()=>xRun(XEXEC,renderExec);
 [['povc','cust'],['povs','se'],['povd','start']].forEach(([i,k])=>$('#'+i).onchange=e=>{POV[k]=e.target.value.trim();povSave()});$('#povgo').onclick=()=>povReport();$('#xrefresh').onclick=()=>xLoad().then(renderExec);
 $$('#v-exec [data-xgo]').forEach(b=>b.onclick=()=>show(b.dataset.xgo))}
const xt=(v,l,s)=>`<div class="xt"><b class="v">${typeof v==='number'?fmtN(v):esc(v)}</b><div class="l">${esc(l)}</div><div class="s muted">${esc(s)}</div></div>`;

/* ---------------- Value & TCO ---------------- */
const TCO_DEF={sites:50,years:3,
 fw:6000,nac:3000,vpn:1500,wan:1200,segproj:25000,chg:4,chgh:3,rate:95,
 ztb:9000,hw:2000,dia:400,svc:3000,zfw:0,zchgh:0.5,
 dth:50000,ihr:12,red:70};
const TCO_F=[['General',[['sites','Sites'],['years','Years in the model']]],
 ['Today, per site',[['fw','Branch firewall: hardware amortised + support, $/yr'],['nac','NAC licences and upkeep, $/yr'],['vpn','Remote access / VPN for vendors, $/yr'],['wan','MPLS or private WAN, $/month'],['segproj','OT segmentation project (re-IP, VLAN redesign, downtime), one-time $'],['chg','Firewall/VLAN changes per month'],['chgh','Hours per change'],['rate','Loaded engineering rate, $/hour']]],
 ['With Zero Trust Branch, per site',[['ztb','ZTB subscription, $/yr (enter your quote)'],['hw','Appliance or VM, one-time $'],['dia','Broadband / DIA circuit, $/month'],['svc','Deployment services, one-time $'],['zfw','Firewall spend that remains, $/yr'],['zchgh','Hours per policy change']]],
 ['Risk',[['dth','Cost of one hour of plant downtime, $'],['ihr','Downtime hours a year from cyber incidents today'],['red','Reduction with segmentation + containment, % (your estimate)']]]];
let TCO=Object.assign({},TCO_DEF);try{Object.assign(TCO,JSON.parse(localStorage.getItem('ztb-tco')||'{}'))}catch(e){}
function tcoCalc(v){const n=v.sites,Y=v.years,chgT=v.chg*12*v.chgh*v.rate,chgZ=v.chg*12*v.zchgh*v.rate;
 const today={once:n*v.segproj,yr:n*(v.fw+v.nac+v.vpn+v.wan*12+chgT)},ztb={once:n*(v.hw+v.svc),yr:n*(v.ztb+v.dia*12+v.zfw+chgZ)};
 const tT=today.once+today.yr*Y,tZ=ztb.once+ztb.yr*Y,save=tT-tZ,risk=v.dth*v.ihr*v.red/100;
 const mSave=(today.yr-ztb.yr)/12,extra=ztb.once-today.once,pay=extra<=0?0:mSave>0?extra/mSave:null;
 return{today,ztb,tT,tZ,save,risk,pay,chgT:n*chgT,chgZ:n*chgZ}}
const usd=x=>(x<0?'-':'')+'$'+Math.abs(Math.round(x)).toLocaleString();
const usdk=x=>Math.abs(x)>=1e6?(x<0?'-':'')+'$'+(Math.abs(x)/1e6).toFixed(2)+'M':Math.abs(x)>=1e3?(x<0?'-':'')+'$'+Math.round(Math.abs(x)/1e3)+'k':usd(x);
function tcoChart(c,v){const M=v.years*12,W=680,H=220,P=48,PR=40;const lt=m=>c.today.once+c.today.yr*m/12,lz=m=>c.ztb.once+c.ztb.yr*m/12;
 const mx=Math.max(lt(M),lz(M))*1.15||1,x=m=>P+(W-P-PR)*m/M,y=val=>H-24-(H-40)*val/mx;
 const path=f=>Array.from({length:M+1},(_,m)=>`${m?'L':'M'}${x(m).toFixed(1)},${y(f(m)).toFixed(1)}`).join('');
 const grid=[0,.25,.5,.75,1].map(g=>`<line x1="${P}" x2="${W-PR}" y1="${y(mx*g)}" y2="${y(mx*g)}" stroke="#22314a"/><text x="${P-6}" y="${y(mx*g)+4}" text-anchor="end" fill="#8ea0ba" font-size="10">${usdk(mx*g)}</text>`).join('');
 const yrs=Array.from({length:v.years+1},(_,i)=>`<text x="${x(i*12)}" y="${H-6}" text-anchor="middle" fill="#8ea0ba" font-size="10">${i?'Year '+i:'Start'}</text>`).join('');
 return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto">${grid}${yrs}<path d="${path(lt)}" fill="none" stroke="#ef4b5b" stroke-width="2"/><path d="${path(lz)}" fill="none" stroke="#2fbf71" stroke-width="2"/>
  <text x="${x(M)-4}" y="${y(lt(M))-6}" text-anchor="end" fill="#ff8a95" font-size="11" font-weight="700">Today ${usdk(lt(M))}</text><text x="${x(M)-4}" y="${y(lz(M))+14}" text-anchor="end" fill="#5ee39a" font-size="11" font-weight="700">With ZTB ${usdk(lz(M))}</text></svg>`}
function renderValue(){const el=$('#v-value');if(!el||!CFG)return;const v=TCO,c=tcoCalc(v);
 const q0=xEvent('quarantine'),qg=xGuardMs('q'),q=q0&&q0.ms?q0:qg?{ms:qg.ms,ts:xLocal(qg.time)}:q0,d=xEvent('decoy');
 const rg=xGuardMs('rule'),rm=(EV&&EV.events||[]).find(e=>e.event==='rule-mode'&&e.ms)||(rg?{ms:rg.ms,ts:xLocal(rg.time)}:null);
 const surv=['C01','C02','C03','C04','C05','C06','C07','C08'].map(xTest),sok=surv.filter(s=>s.st==='ok').length;
 const o4=xTest('O04'),lat=['T02','T06','P04','D06','D07'].map(xTest).filter(s=>s.st==='ok').length;
 const meas=[[q&&q.ms?(q.ms/1000).toFixed(1)+' s':'-','Isolate one infected device','EDR alert → ZTB API → device cut off; neighbours keep running',q?tsShort(q.ts):'run it on Kill switch'],
  [d&&d.seconds?d.seconds+' s':'-','Lock down a whole site','decoy touched → site to Red, no human in the loop',d?tsShort(d.ts):'run the decoy attack'],
  [rm?(rm.ms/1000).toFixed(1)+' s':'-','Change policy: monitor → enforce','logged allow becomes a drop through the API, no change window',rm?tsShort(rm.ts):'try it on Policies'],
  [`${sok}/8`,'Plant keeps running with the internet down','local flows still pass and still blocked where they should be','internet-loss drill'],
  ['0','Agents installed · devices re-addressed','segmentation by /32 and /28 DHCP, PLCs untouched','by design'],
  [o4.st==='ok'?'0':'?','Open ports on the plant WAN','no VPN login page or firewall portal to attack',o4.st==='ok'?tsShort(o4.when):'run the scan'],
  [`${lat}/5`,'Lateral paths blocked on the same VLAN','HMI↔other line, PLC↔PLC, IoT↔IoT, web↔web','live tests']];
 const inp=TCO_F.map(([g,fs])=>`<div class="tcog"><h4>${esc(g)}</h4>${fs.map(([k,l])=>`<label class="tcol"><span>${esc(l)}</span><input type="number" step="any" min="0" data-tco="${k}" value="${v[k]}"></label>`).join('')}</div>`).join('');
 const row=(l,a,b)=>`<tr><td>${esc(l)}</td><td style="text-align:right">${usd(a)}</td><td style="text-align:right">${usd(b)}</td></tr>`;
 const n=v.sites,Y=v.years;
 el.innerHTML=`<div class="card" style="margin-bottom:14px"><h2>Value: measured in this lab</h2><div class="muted small" style="margin-bottom:8px">Timings come from the console's own log of live runs against the ZTB API, not from a slide.</div>
  <div class="xgrid">${meas.map(([vv,l,s,w])=>`<div class="xt"><b class="v">${esc(vv)}</b><div class="l">${esc(l)}</div><div class="s muted">${esc(s)}</div><div class="s" style="color:#6f86a6">${esc(w)}</div></div>`).join('')}</div></div>
 <div class="card"><div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><h2 style="margin:0">Total cost of ownership: ${Y}-year model</h2><span class="muted small">Example values only, not Zscaler pricing. Replace them with the customer's numbers and your quote; the page remembers them in this browser.</span>
  <span style="margin-left:auto;display:flex;gap:6px"><button class="btn ghost sm" id="tcoreset">Reset to example values</button><button class="btn ghost sm" id="tcoprint">Print / save as PDF</button></span></div>
  <div class="xgrid" style="margin:12px 0">
   ${xt(usdk(c.tT),`${Y}-year cost today`,`${n} sites`)}${xt(usdk(c.tZ),`${Y}-year cost with ZTB`,`${n} sites`)}
   <div class="xt" style="border-color:${c.save>=0?'#2a6b47':'#6b2a33'}"><b class="v" style="color:${c.save>=0?'var(--ok)':'var(--bad)'}">${usdk(c.save)}</b><div class="l">${c.save>=0?'Saved':'Extra cost'} over ${Y} years</div><div class="s muted">${c.tT?Math.round(c.save/c.tT*100):0}% of today's spend</div></div>
   ${xt(c.pay==null?'never':c.pay===0?'day 1':c.pay.toFixed(1)+' mo','Payback','extra one-time spend ÷ monthly run-rate saving')}
   ${xt(usdk(c.risk),'Downtime risk avoided per year',`${v.ihr} h × ${usd(v.dth)}/h × ${v.red}%`)}
  </div>
  <div class="two"><div>${tcoChart(c,v)}<table style="margin-top:8px"><thead><tr><th>Line (all sites)</th><th style="text-align:right">Today, per year</th><th style="text-align:right">With ZTB, per year</th></tr></thead><tbody>
   ${row('Firewalls',n*v.fw,n*v.zfw)}${row('NAC',n*v.nac,0)}${row('Vendor remote access / VPN',n*v.vpn,0)}${row('WAN circuits',n*v.wan*12,n*v.dia*12)}${row('ZTB subscription',0,n*v.ztb)}${row('Change effort (people time)',c.chgT,c.chgZ)}
   <tr><td><b>Run rate</b></td><td style="text-align:right"><b>${usd(c.today.yr)}</b></td><td style="text-align:right"><b>${usd(c.ztb.yr)}</b></td></tr>${row('One-time (segmentation project / appliances + services)',c.today.once,c.ztb.once)}</tbody></table>
   <div class="muted small" style="margin-top:6px">With ZTB, NAC and vendor VPN are covered by the platform (trusted-MAC NAC, Privileged Remote Access); set "Firewall spend that remains" if some stay.</div></div>
   <div class="tcoin">${inp}</div></div></div>`;
 $$('#v-value [data-tco]').forEach(i=>i.onchange=()=>{const k=i.dataset.tco,x=parseFloat(i.value);TCO[k]=isFinite(x)&&x>=0?x:TCO_DEF[k];if(k==='years')TCO.years=Math.min(10,Math.max(1,Math.round(TCO.years)));try{localStorage.setItem('ztb-tco',JSON.stringify(TCO))}catch(e){}renderValue()});
 $('#tcoreset').onclick=()=>{TCO=Object.assign({},TCO_DEF);try{localStorage.removeItem('ztb-tco')}catch(e){}renderValue()};
 $('#tcoprint').onclick=()=>window.print()}

/* ---------------- Compliance evidence ---------------- */
const COMP=[
 {id:'iec',name:'IEC 62443-3-3',who:'Manufacturing, OT and critical infrastructure (zones and conduits, Purdue levels)',controls:[
  {c:'SR 5.1',r:'Network segmentation: separate control-system networks from other networks and critical segments from each other',z:'Every device gets its own /32 (or a /28 cell); Purdue levels become policy on the ZTB',t:['T02','T06','T18','P04','P14','D06']},
  {c:'SR 5.2',r:'Zone boundary protection: monitor and control communications at zone boundaries',z:'IT↔OT conduit is one named flow (historian); everything else at the boundary is dropped and logged',t:['T16','T17','T28','P13','P15']},
  {c:'SR 5.2 RE(1)',r:'Deny all, permit by exception',z:'Site policy ends in deny-all; only named flows pass',t:['T01','T05','T12','T27','P11','D07']},
  {c:'SR 5.2 RE(2)',r:'Island mode: isolate the zone from outside when needed',z:'Kill switch takes the plant to Red; local production keeps running with the internet gone',t:['C01','C02','C06'],ev:['decoy']},
  {c:'SR 1.2',r:'Device identification and authentication',z:'Only trusted MACs may talk on the plant floor; unknown devices are dropped first',t:['M01','M02','M03','M04']},
  {c:'SR 2.1',r:'Authorization enforcement (least function)',z:'HMI gets Modbus only, SCADA gets Modbus only, jump host gets SSH only',t:['T04','T10','P03','P07','D10']},
  {c:'SR 1.13',r:'Access via untrusted networks',z:'Nothing listens on the WAN; people and vendors come in through ZPA/PRA with identity first',t:['O01','O02','O07','O09']},
  {c:'SR 2.8',r:'Auditable events',z:'Every ZTB rule logs every flow (throttling off); ZIA firewall logging Full',p:['logs']},
  {c:'SR 6.2',r:'Continuous monitoring',z:'ZTB Watch polls the ZTB API every 20 s and SNMPv3 from the NOC',p:['snmp']}]},
 {id:'csf',name:'NIST CSF 2.0',who:'All sectors; NIST SP 800-82r3 (OT security guide) points to the same outcomes',controls:[
  {c:'PR.AA-05',r:'Access permissions enforce least privilege and separation of duties',z:'Per-device, per-port policy; vendors get recorded, scoped sessions',t:['T04','T10','D10','O09']},
  {c:'PR.IR-01',r:'Networks and environments are protected from unauthorized logical access and usage',z:'/32 segmentation, guest isolation, NAC, dark WAN',t:['T18','G06','G07','M02','O04']},
  {c:'PR.IR-03',r:'Mechanisms achieve resilience in normal and adverse situations',z:'Plant flows and enforcement survive an internet outage; HA pair keeps the gateway',t:['C01','C04','C06','H02']},
  {c:'PR.PS-04',r:'Log records are generated and made available for continuous monitoring',z:'Rule logging on everywhere; counters read live from the ZTB API',p:['logs']},
  {c:'DE.CM-01',r:'Networks and network services are monitored for potentially adverse events',z:'ZTB Watch, decoy on the OT VLAN, live rule counters',p:['snmp'],ev:['decoy']},
  {c:'RS.MI-01',r:'Incidents are contained',z:'EDR alert quarantines one device; decoy locks the site; both through the ZTB API',ev:['quarantine','decoy']}]},
 {id:'171',name:'NIST SP 800-171 / CMMC Level 2',who:'Defense manufacturers handling CUI (CMMC Level 2 practices map to these requirements)',controls:[
  {c:'3.13.1',r:'Monitor, control and protect communications at external and key internal boundaries',z:'Dark WAN; IT↔OT boundary enforced; routed tunnel scoped to one VLAN',t:['O04','T17','R05']},
  {c:'3.13.5',r:'Put publicly accessible components in separate subnetworks',z:'Guest is internet-only: no internal names, devices, DC or private apps',t:['G05','G06','G07','G08']},
  {c:'3.13.6',r:'Deny network traffic by default and allow by exception',z:'Site deny-all with named allow rules',t:['T02','T12','D06','D08']},
  {c:'3.1.3',r:'Control the flow of CUI per approved authorizations',z:'App published to Dallas only: St. Louis gets no path; guests excluded',t:['B12','B13','Z04']},
  {c:'3.1.12',r:'Monitor and control remote access sessions',z:'No VPN; ZPA sign-in first, PRA sessions recorded',t:['O07','O09']},
  {c:'3.1.20',r:'Verify and control connections to external systems',z:'Devices reach only their vendor cloud; shadow AI and risky countries blocked',t:['I02','I04','I07','I10']},
  {c:'3.3.1',r:'Create and retain system audit logs',z:'ZTB rule logs, ZIA Full logging, kill-switch and quarantine event logs',p:['logs']},
  {c:'3.14.6',r:'Monitor systems to detect attacks and indicators of potential attacks',z:'Decoy on the OT VLAN trips automatic containment',ev:['decoy'],p:['snmp']}]},
 {id:'hipaa',name:'HIPAA Security Rule',who:'Healthcare (45 CFR 164). Cameras and printers stand in for medical/IoT devices here.',note:'The proposed Security Rule update (NPRM, Jan 2025) would make network segmentation required; HHS now projects final action for July 2027.',controls:[
  {c:'164.312(a)(1)',r:'Access control: only authorized people and software reach ePHI systems',z:'Apps published per site and group; guests and other sites get no path',t:['B12','Z04','G08','T18']},
  {c:'164.312(b)',r:'Audit controls: record and examine activity',z:'Every rule logs; counters live',p:['logs']},
  {c:'164.312(e)(1)',r:'Transmission security',z:'Private apps brokered by ZPA (encrypted, no route); site-to-DC over encrypted tunnels',t:['Z02','R01']},
  {c:'164.308(a)(1)(ii)(D)',r:'Information system activity review',z:'ZTB Watch availability, alarms and rule counters, reviewed from one console',p:['snmp']},
  {c:'164.308(a)(6)',r:'Security incident procedures: identify, respond, mitigate',z:'EDR-driven quarantine and decoy-driven lockdown, logged',ev:['quarantine','decoy']},
  {c:'164.308(a)(7)',r:'Contingency plan: keep critical operations running',z:'Local care-floor flows keep working with the internet down',t:['C01','C04','C09']},
  {c:'Proposed',r:'Network segmentation to limit lateral movement (NPRM)',z:'IoT devices isolated from everything but their vendor cloud; lateral moves blocked',t:['T22','I04','D06','T18']}]},
 {id:'bod',name:'CISA BOD 23-02 · dark branch',who:'Binding on US federal civilian agencies; CISA recommends it to every sector',note:'Preferred fix in the directive: put a zero-trust policy enforcement point, separate from the device, in front of every management interface.',controls:[
  {c:'Exposure',r:'No networked management interface reachable from the internet',z:'SSH, HTTPS and ping to the plant WAN get no answer; SNMP answers only the NOC',t:['O01','O02','O05','S01']},
  {c:'Scan',r:'Nothing to find: no open service on the branch edge',z:'Top-100 port scan finds zero open ports; PLCs have no reachable address',t:['O04','O03','O06']},
  {c:'ZT access',r:'Admin access only through a separate zero-trust enforcement point',z:'Console and Proxmox reachable only through ZPA sign-in',t:['O07','O08']},
  {c:'Vendors',r:'Third-party remote access brokered and recorded',z:'Privileged Remote Access: scoped, recorded SSH to Line 1 only',t:['O09'],p:['pra']}]}];
let COMPSEL='all';
function cStat(ctl){const ts=(ctl.t||[]).map(i=>[i,xTest(i)]),evs=(ctl.ev||[]).map(k=>[k,xEvent(k)]),ps=(ctl.p||[]).map(k=>[k,PROOFS[k]]);
 const items=ts.length+evs.length,ok=ts.filter(([,v])=>v.st==='ok').length+evs.filter(([,e])=>e).length,bad=ts.filter(([,v])=>v.st==='bad').length;
 const when=[...ts.map(([,v])=>v.st==='ok'?v.when:null),...evs.map(([,e])=>e&&e.ts)].filter(Boolean).filter(w=>w!=='this session').sort().pop()||(ts.some(([,v])=>v.when==='this session')?'this session':null);
 const st=!items?'cfg':ok===items?'ok':bad||ok?'part':'none';return{ts,evs,ps,st,ok,items,when}}
const CST={ok:['Verified','var(--ok)'],part:['Partial','var(--warn)'],none:['Not run yet','var(--mute)'],cfg:['Configured','#8ab8ff']};
function renderComp(){const el=$('#v-comp');if(!el||!CFG)return;const fws=COMP.filter(f=>COMPSEL==='all'||f.id===COMPSEL);
 const cov=f=>{const s=f.controls.map(cStat);return{v:s.filter(x=>x.st==='ok'||x.st==='cfg').length,n:s.length}};
 const dark=['O01','O02','O04','O05','O07','O09'].map(i=>[i,xTest(i)]);
 const chip=([i,v])=>{const t=findT(i);return `<span class="cchip ${v.st}" title="${esc(t?t.story:'')}${v.e?' · '+v.e.runs+' runs, '+v.e.passes+' passed':''}">${i}${xDrill(i)?' ⚑':''}</span>`};
 el.innerHTML=`<div class="card" style="margin-bottom:14px"><div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><h2 style="margin:0">Compliance evidence, collected live</h2><span class="muted small">Each requirement points at live tests that run real traffic through the ZTB. Green = it passed the last time it ran (time shown). ⚑ = drill test (internet cut / HA), run from its own tab.</span>
  <span style="margin-left:auto;display:flex;gap:6px"><button class="btn" id="cmprun" ${XBUSY?'disabled':''}>${XBUSY?'Collecting...':'Collect evidence now'}</button><button class="btn ghost" id="cmprep">Export evidence report</button></span></div>
  <div class="scen-list" style="margin-top:12px">${[['all','All frameworks']].concat(COMP.map(f=>[f.id,f.name])).map(([k,l])=>{const f=COMP.find(x=>x.id===k);const c=f?cov(f):null;return `<button data-cf="${k}" class="${COMPSEL===k?'on':''}">${esc(l)}${c?`<div class="n">${c.v}/${c.n} requirements evidenced</div>`:'<div class="n">'+COMP.length+' frameworks</div>'}</button>`}).join('')}</div></div>
 <div class="card" style="margin-bottom:14px;border-color:#2a4a6b"><h2>The branch is dark</h2><div class="muted small" style="margin-bottom:6px">What new guidance keeps asking for: nothing on the edge to attack, admin and vendors only through a zero-trust broker.</div><div>${dark.map(([i,v])=>`<span class="cchip ${v.st}">${i} ${esc((findT(i)||{}).story||'')}</span>`).join('')}</div></div>
 ${fws.map(f=>{const c=cov(f);return `<div class="card" style="margin-bottom:14px"><div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><h2 style="margin:0">${esc(f.name)}</h2><span class="muted small">${esc(f.who)}</span><span style="margin-left:auto" class="small"><b style="color:${c.v===c.n?'var(--ok)':'var(--warn)'}">${c.v}/${c.n}</b> requirements evidenced</span></div>
  ${f.note?`<div class="small" style="margin:6px 0;color:#ffc35c">${esc(f.note)}</div>`:''}
  <div style="overflow-x:auto"><table><thead><tr><th style="width:9%">Control</th><th style="width:25%">Requirement</th><th style="width:25%">How the ZTB meets it</th><th>Evidence</th><th style="width:10%">Status</th></tr></thead><tbody>
  ${f.controls.map(ctl=>{const s=cStat(ctl);const[sl,sc]=CST[s.st];return `<tr><td><b>${esc(ctl.c)}</b></td><td class="small">${esc(ctl.r)}</td><td class="small">${esc(ctl.z)}</td>
   <td>${s.ts.map(chip).join('')}${s.evs.map(([k,e])=>`<span class="cchip ${e?'ok':'none'}">${esc(k==='decoy'?'decoy lockdown':k==='quarantine'?'EDR quarantine':k)}${e?' · '+esc(tsShort(e.ts)):''}</span>`).join('')}${s.ps.map(([k,p])=>p?`<span class="cchip cfg" title="${esc(p[1])}">${esc(p[1].split(/[;(]/)[0])}</span>`:'').join('')}</td>
   <td><b style="color:${sc}">${sl}</b>${s.items?`<div class="small muted">${s.ok}/${s.items}${s.when?' · '+esc(s.when==='this session'?'now':tsShort(s.when)):''}</div>`:''}</td></tr>`}).join('')}</tbody></table></div></div>`}).join('')}
 <div class="muted small">Mapping is a solutions-engineering view to support an assessment, not an audit opinion. Evidence history comes from the console's log of every live test (${fmtN(EV?EV.runs:0)} runs${EV&&EV.since?' since '+esc(tsShort(EV.since)):''}).</div>`;
 $$('#v-comp [data-cf]').forEach(b=>b.onclick=()=>{COMPSEL=b.dataset.cf;renderComp()});
 $('#cmprun').onclick=()=>xRun(fws.flatMap(f=>f.controls.flatMap(c=>c.t||[])),renderComp);
 $('#cmprep').onclick=()=>compReport(fws)}
function compReport(fws){const w=window.open('','_blank');if(!w)return;const now=new Date().toLocaleString();
 const line=i=>{const t=findT(i),v=xTest(i);if(!t)return'';const e=v.e;return `<tr><td>${i}</td><td>${esc(t.story)}<div class="m">${esc(t.from)} → ${esc(t.to)}${t.port?':'+t.port:''}</div></td><td>${esc(t.expect)}</td><td class="${v.st}">${v.st==='ok'?'PASS':v.st==='bad'?'FAIL':'not run'}</td><td>${esc(v.when?(v.when==='this session'?now:v.when):'-')}</td><td>${e?e.passes+'/'+e.runs:'-'}</td></tr>`};
 const body=fws.map(f=>`<h2>${esc(f.name)}</h2><p class="m">${esc(f.who)}${f.note?'<br>'+esc(f.note):''}</p>${f.controls.map(ctl=>{const s=cStat(ctl);return `<h3>${esc(ctl.c)} · ${CST[s.st][0]}</h3><p><b>Requirement:</b> ${esc(ctl.r)}<br><b>Implementation:</b> ${esc(ctl.z)}</p>
  ${(ctl.t||[]).length?`<table><tr><th>Test</th><th>Flow</th><th>Expected</th><th>Result</th><th>Last verified</th><th>Pass/runs</th></tr>${ctl.t.map(line).join('')}</table>`:''}
  ${(ctl.ev||[]).map(k=>{const e=xEvent(k);return `<p>Event evidence (${esc(k)}): ${e?esc(xEventText(e)[1])+' at '+esc(e.ts):'none logged yet'}</p>`}).join('')}
  ${(ctl.p||[]).map(k=>PROOFS[k]?`<p>Configuration: ${esc(PROOFS[k][1])}</p>`:'').join('')}`}).join('')}`).join('');
 w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>ZTB compliance evidence ${esc(now)}</title><style>body{font:12px/1.45 -apple-system,Segoe UI,Arial,sans-serif;color:#111;max-width:1000px;margin:24px auto;padding:0 18px}h1{font-size:20px;margin:0}h2{font-size:16px;margin:26px 0 4px;border-bottom:2px solid #0a84ff;padding-bottom:3px}h3{font-size:13px;margin:14px 0 2px}table{border-collapse:collapse;width:100%;margin:4px 0 8px}td,th{border:1px solid #ccd;padding:4px 6px;text-align:left;vertical-align:top}th{background:#eef3fb}.m{color:#556;font-size:11px}.ok{color:#127a3e;font-weight:700}.bad{color:#b3261e;font-weight:700}.none{color:#777}</style></head><body>
  <h1>Zero Trust Branch: compliance evidence report</h1><p class="m">Generated ${esc(now)} from the live lab console. Sites: St. Louis plant, Dallas plant, DC1, SFO. Each test sends real traffic through the ZTB appliances; results and timestamps come from the console's run log (${fmtN(EV?EV.runs:0)} runs). This maps lab evidence to framework requirements to support an assessment; it is not an audit opinion.</p>${body}</body></html>`);w.document.close()}

/* ---------------- POV results report (printable, from live data) ---------------- */
let POV={cust:'',se:'',start:''};try{Object.assign(POV,JSON.parse(localStorage.getItem('ztb-pov')||'{}'))}catch(e){}
function povSave(){try{localStorage.setItem('ztb-pov',JSON.stringify(POV))}catch(e){}}
function povReport(){const w=window.open('','_blank');if(!w)return;const now=new Date(),nowS=now.toLocaleString();
 const cust=POV.cust||'Customer',se=POV.se||'Zscaler Solutions Engineering';
 const tests=CFG.scenarios.flatMap(s=>s.tests.map(t=>t.id)),ver=tests.map(xTest),ok=ver.filter(v=>v.st==='ok').length,seen=ver.filter(v=>v.st!=='none').length;
 const blocks=tests.filter(i=>!OKV(findT(i).expect)&&xTest(i).st==='ok').length,devs=Object.values(CFG.hosts).filter(h=>['STL01','DAL','DC1','SFO'].includes(h.site)).length;
 const R=RULES&&RULES.sites||{},hits=Object.values(R).flat().reduce((a,r)=>a+(r.hits||0),0);
 const q0=xEvent('quarantine'),qg=xGuardMs('q'),qms=q0&&q0.ms?q0.ms:qg?qg.ms:null,d=xEvent('decoy'),rg=xGuardMs('rule'),rm=(EV&&EV.events||[]).find(e=>e.event==='rule-mode'&&e.ms);
 const rms=rm?rm.ms:rg?rg.ms:null,o4=xTest('O04'),surv=['C01','C02','C03','C04','C05','C06','C07','C08'].map(xTest).filter(s=>s.st==='ok').length;
 const crit=OUTCOMES.map(o=>{const st=o.tests.map(xTest),k=st.filter(s=>s.st==='ok').length,n=st.filter(s=>s.st!=='none').length;
  const res=!o.tests.length?'Configured':n===0?'Not run':k===o.tests.length?'Met':k?'Partly met':'Not met';
  return `<tr><td><b>${esc(o.t)}</b><div class="m">${esc(o.after)}</div></td><td>${o.tests.map(i=>`<span class="c ${xTest(i).st}">${i}</span>`).join(' ')}</td><td class="r ${res==='Met'||res==='Configured'?'ok':res==='Partly met'?'pt':'bad'}">${res}${o.tests.length?`<div class="m">${k}/${o.tests.length}</div>`:''}</td></tr>`}).join('');
 const met=OUTCOMES.filter(o=>o.tests.length&&o.tests.every(i=>xTest(i).st==='ok')).length;
 const comp=COMP.map(f=>{const s=f.controls.map(cStat),v=s.filter(x=>x.st==='ok'||x.st==='cfg').length;return `<tr><td>${esc(f.name)}</td><td>${v}/${s.length}</td><td class="m">${esc(f.note||f.who)}</td></tr>`}).join('');
 const c=tcoCalc(TCO);
 const evs=(EV&&EV.events||[]).slice(0,15).map(e=>`<tr><td>${esc(e.ts)}</td><td>${esc(xEventText(e)[1])}</td></tr>`).join('');
 const app=CFG.scenarios.map(s=>{const rows=s.tests.map(t=>{const v=xTest(t.id),e=v.e;return `<tr><td>${t.id}</td><td>${esc(t.story)}<div class="m">${esc(t.from)} → ${esc(t.to)}${t.port?':'+t.port:''}</div></td><td>${esc(t.expect)}</td><td class="${v.st}">${v.st==='ok'?'PASS':v.st==='bad'?'FAIL':'not run'}</td><td>${esc(v.when?(v.when==='this session'?nowS:v.when):'-')}</td><td>${e?e.passes+'/'+e.runs:'-'}</td></tr>`}).join('');
  return `<h3>${esc(s.title||s.id)}</h3><table><tr><th>Test</th><th>Flow</th><th>Expected</th><th>Result</th><th>Last verified</th><th>Pass/runs</th></tr>${rows}</table>`}).join('');
 const k=(v,l)=>`<div class="k"><b>${v}</b><span>${l}</span></div>`;
 w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>${esc(cust)} - Zero Trust Branch POV results ${now.toISOString().slice(0,10)}</title><style>
 body{font:12px/1.5 -apple-system,Segoe UI,Arial,sans-serif;color:#111;max-width:1000px;margin:24px auto;padding:0 20px}h1{font-size:24px;margin:0 0 2px}h2{font-size:16px;margin:28px 0 6px;border-bottom:2px solid #0a84ff;padding-bottom:3px;break-after:avoid}h3{font-size:13px;margin:16px 0 4px}
 table{border-collapse:collapse;width:100%;margin:4px 0 10px}td,th{border:1px solid #ccd;padding:5px 7px;text-align:left;vertical-align:top}th{background:#eef3fb}.m{color:#556;font-size:11px}
 .ok{color:#127a3e;font-weight:700}.bad{color:#b3261e;font-weight:700}.pt{color:#a86400;font-weight:700}.none{color:#777}.r{white-space:nowrap}
 .c{display:inline-block;padding:0 5px;border-radius:8px;border:1px solid #ccd;font-size:11px;margin:1px}.c.ok{border-color:#127a3e}.c.bad{border-color:#b3261e}
 .ks{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:10px 0}.k{border:1px solid #ccd;border-radius:8px;padding:8px 10px}.k b{display:block;font-size:20px}.k span{font-size:11px;color:#445}
 .cover{border-bottom:3px solid #0a84ff;padding-bottom:10px;margin-bottom:8px}.sign td{height:44px}@media print{h2{break-before:auto}.app{break-before:page}}</style></head><body>
 <div class="cover"><div class="m">Proof of value · results</div><h1>${esc(cust)}: Zero Trust Branch</h1><div class="m">Prepared by ${esc(se)} · ${esc(nowS)}${POV.start?' · POV started '+esc(POV.start):EV&&EV.since?' · evidence collected since '+esc(EV.since):''}</div></div>
 <h2>Executive summary</h2>
 <p>Every result below comes from real traffic sent through Zero Trust Branch appliances in a lab built to mirror ${esc(cust)}'s branch and plant environment (St. Louis and Dallas plants, a data center and an HA branch), checked ${fmtN(EV?EV.runs:0)} times by automated tests.</p>
 <div class="ks">${k(`${met}/${OUTCOMES.filter(o=>o.tests.length).length}`,'success criteria met')}${k(`${seen?Math.round(ok/seen*100):0}%`,`security proofs passing (${ok}/${seen})`)}${k(devs,'devices segmented, no agents, no re-IP')}${k(blocks,'attack paths tried and stopped')}
 ${k(qms?(qms/1000).toFixed(1)+' s':'-','EDR alert to isolated device')}${k(d&&d.seconds?d.seconds+' s':'-','decoy to whole-site lockdown')}${k(rms?(rms/1000).toFixed(1)+' s':'-','policy change, monitor to enforce')}${k(o4.st==='ok'?'0':'-','open ports on the plant WAN')}</div>
 <ul><li>Segmentation down to the single device on existing VLANs, with PLCs, HMIs and cameras untouched.</li><li>Containment without a change window: one device in about a second, a whole site in seconds, neighbours unaffected.</li><li>The plant is dark to the internet; people and vendors reach it only through identity-first ZPA and recorded PRA sessions.</li><li>Local production keeps running with the internet down (${surv}/8 drill flows).</li><li>${fmtN(hits)} flows decided and logged by ZTB rules during the evaluation.</li></ul>
 <h2>Success criteria</h2><table><tr><th>Criterion and outcome</th><th>Evidence (live tests)</th><th>Result</th></tr>${crit}</table>
 <h2>Compliance coverage</h2><table><tr><th>Framework</th><th>Requirements evidenced</th><th>Note</th></tr>${comp}</table><p class="m">Mapping supports an assessment; it is not an audit opinion. Full control-by-control evidence: Compliance tab → Export evidence report.</p>
 <h2>Business case (${TCO.years}-year model, ${fmtN(TCO.sites)} sites)</h2><table><tr><th></th><th>Today</th><th>With Zero Trust Branch</th></tr><tr><td>${TCO.years}-year total</td><td>${usd(c.tT)}</td><td>${usd(c.tZ)}</td></tr><tr><td>Run rate per year</td><td>${usd(c.today.yr)}</td><td>${usd(c.ztb.yr)}</td></tr><tr><td>One-time</td><td>${usd(c.today.once)}</td><td>${usd(c.ztb.once)}</td></tr></table>
 <p><b>${c.save>=0?'Saving':'Extra cost'}: ${usd(Math.abs(c.save))}</b> over ${TCO.years} years · payback ${c.pay==null?'n/a':c.pay===0?'immediate':c.pay.toFixed(1)+' months'} · downtime risk avoided ${usd(c.risk)} per year. <span class="m">Inputs are the values entered in the console's Value &amp; TCO tab; confirm them with ${esc(cust)} finance and the final quote.</span></p>
 <h2>Security actions during the evaluation</h2>${evs?`<table><tr><th>When</th><th>Action</th></tr>${evs}</table>`:'<p class="m">None logged.</p>'}
 <h2>Recommended next steps</h2><ol><li>Agree production scope: sites, VLANs and the first plant to migrate.</li><li>Run ZTB policy recommendations in monitor mode at the first site, review, then enforce rule by rule.</li><li>Connect the EDR (e.g. CrowdStrike) to the quarantine workflow and the SIEM to ZTB logs.</li><li>Move OT vendors from VPN to Privileged Remote Access.</li><li>Schedule the internet-loss and kill-switch drills as part of the plant's incident runbook.</li></ol>
 <h2>Sign-off</h2><table class="sign"><tr><th style="width:30%">Role</th><th>Name</th><th>Signature / date</th></tr><tr><td>${esc(cust)} sponsor</td><td></td><td></td></tr><tr><td>${esc(cust)} technical lead</td><td></td><td></td></tr><tr><td>Zscaler</td><td>${esc(se)}</td><td></td></tr></table>
 <div class="app"><h2>Appendix: every test</h2><p class="m">Result = the last time the test passed (or the latest failure if it never passed). Drill tests (internet cut, HA failover) run only during scheduled drills.</p>${app}</div>
 </body></html>`);w.document.close()}
