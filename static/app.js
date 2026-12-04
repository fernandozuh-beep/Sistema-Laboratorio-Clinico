
const $=s=>document.querySelector(s);
const ESTADOS=['Pendiente','En proceso','Hecha','Entregada','Cancelada'];
const EDOT={'Pendiente':'#94a3b8','En proceso':'#f59e0b','Hecha':'#3b82f6','Entregada':'#22c55e','Cancelada':'#64748b'};
const AVC=['#0ea5a5','#6366f1','#f59e0b','#ec4899','#22c55e','#8b5cf6'];
let T=sessionStorage.t,U=JSON.parse(sessionStorage.u||'null'),CAT=null,F='',O=[],AL=[],ws,idle,wsOk=false,refInt=null,reTimer=null,critPrev=null;
let PG=1;const PER=25;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const can=(...r)=>r.includes(U?.rol);
const norm=s=>String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const iniciales=n=>String(n||'?').trim().split(/\s+/).slice(0,2).map(w=>w[0]||'').join('').toUpperCase()||'?';
const avColor=s=>{let h=0;for(const c of String(s||''))h=(h*31+c.charCodeAt(0))>>>0;return AVC[h%AVC.length]};
function edadDe(f){if(!f)return null;const n=new Date(f+'T00:00:00'),h=new Date();if(isNaN(n))return null;let a=h.getFullYear()-n.getFullYear();if(h.getMonth()<n.getMonth()||(h.getMonth()==n.getMonth()&&h.getDate()<n.getDate()))a--;return a>=0?a:null}
function rolLine(u){if(!u)return '';switch(u.rol){case 'admin':return 'Administración del sistema';case 'medico':return 'Médico · '+(u.especialidad||'Medicina');case 'quimico':return 'Químico · Laboratorio clínico';case 'recepcion':return 'Recepción · Admisión';default:return u.rol||''}}
function relCorta(iso){const mins=Math.max(0,Math.round((Date.now()-new Date(iso))/6e4));return mins<1?'ahora':mins<60?`hace ${mins} min`:mins<1440?`hace ${Math.floor(mins/60)} h`:`hace ${Math.floor(mins/1440)} d`}
function toast(t,ok){const d=document.createElement('div');d.className='toast'+(ok?' ok':'');d.setAttribute('role',ok?'status':'alert');d.textContent=t;$('#toasts').append(d);setTimeout(()=>d.remove(),ok?3500:12000)}
async function api(p,o={}){const r=await fetch('/api'+p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+T}});
 if(r.status==401){logout();throw Error('Sesión expirada')}const d=await r.json().catch(()=>({}));
 if(!r.ok){const e=Error(typeof d.detail=='string'?d.detail:'Revisa los datos capturados');e.detail=d.detail;throw e}return d}
$('#lf').onsubmit=async e=>{e.preventDefault();$('#le').textContent='';
 const r=await fetch('/api/auth/login',{method:'POST',body:new URLSearchParams({username:$('#u').value,password:$('#pw').value})});const d=await r.json();
 if(!r.ok)return $('#le').textContent=d.detail;T=d.access_token;U=d;sessionStorage.t=T;sessionStorage.u=JSON.stringify(d);start()};
function logout(){sessionStorage.clear();location.reload()}$('#out').onclick=logout;
function temaIcon(){const b=$('#themeBtn');if(b)b.textContent=document.documentElement.dataset.theme=='dark'?'☀️':'🌙'}
$('#themeBtn').onclick=()=>{const h=document.documentElement,t=h.dataset.theme=='dark'?'light':'dark';h.dataset.theme=t;try{localStorage.setItem('ocac-theme',t)}catch(e){}temaIcon()};
temaIcon();
$('#navOrd').onclick=()=>{document.querySelectorAll('.nav-it').forEach(n=>n.classList.remove('on'));$('#navOrd').classList.add('on');scrollTo({top:0,behavior:'smooth'})};
function bump(){clearTimeout(idle);idle=setTimeout(()=>{toast('Sesión cerrada por inactividad');setTimeout(logout,1500)},15*60e3)}
['click','keydown'].forEach(e=>addEventListener(e,()=>T&&bump()));
async function start(){if(!T)return;$('#login').hidden=true;$('#app').hidden=false;
 $('#whoName').textContent=U.nombre;$('#whoRol').textContent=rolLine(U);
 const fl=new Date().toLocaleDateString('es-MX',{weekday:'long',day:'numeric',month:'long',year:'numeric'});$('#fechaLine').textContent='Hospital General · '+fl[0].toUpperCase()+fl.slice(1);
 $('#audBtn').hidden=$('#usrBtn').hidden=!can('admin');$('#nuevo').hidden=!can('admin','medico','recepcion');bump();
 CAT=await api('/catalogo');
 const areas=[...new Set(Object.values(CAT.paquetes).map(p=>p.area))].sort();
 $('#fArea').innerHTML='<option value="">Todas</option>'+areas.map(a=>`<option>${esc(a)}</option>`).join('');
 load();conectar();armRefresh()}
function conectar(){try{ws=new WebSocket(`${location.protocol=='https:'?'wss':'ws'}://${location.host}/ws/alertas?token=${T}`)}catch(e){wsOk=false;indAuto();armRefresh();reintentar();return}
 ws.onopen=()=>{wsOk=true;$('#liveInd').className='live';$('#liveTxt').textContent='En vivo';armRefresh()};
 ws.onclose=ws.onerror=()=>{wsOk=false;indAuto();armRefresh();reintentar()};
 ws.onmessage=e=>{const a=JSON.parse(e.data);toast(`⚠ ${a.mensaje} — ${a.paciente} (${a.folio})`);load()}}
function indAuto(){const i=$('#liveInd');if(i){i.className='live auto';$('#liveTxt').textContent='Actualización automática'}}
function reintentar(){clearTimeout(reTimer);if(T)reTimer=setTimeout(conectar,10000)}
function armRefresh(){clearInterval(refInt);refInt=setInterval(load,wsOk?30000:15000)}
function critKeys(){const s=new Set();for(const x of AL)for(const l of x.lineas)if(l.flag==='crítico'&&l.estado=='Con resultado')s.add(x.folio+'|'+l.nombre);return s}
function recibida(x){const d=new Date(x.creado),mins=Math.max(0,Math.round((Date.now()-d)/6e4));
 const rel=mins<1?'ahora':mins<60?`hace ${mins} min`:mins<1440?`hace ${Math.floor(mins/60)} h${mins%60?' '+mins%60+' min':''}`:`hace ${Math.floor(mins/1440)} d`;
 const tarde=x.prioridad=='Urgente'&&!['Entregada','Cancelada'].includes(x.estado)&&mins>=120;
 return `${d.toLocaleDateString('es-MX',{day:'2-digit',month:'short'})} ${d.toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit'})}<br>${tarde?`<span class="tag p-urgente">⚠ ${rel}</span>`:`<span class="mut">${rel}</span>`}`}
async function load(){if(!O.length&&!AL.length)$('#tb').innerHTML='<tr><td colspan="7" class="empty">Cargando órdenes…</td></tr>';
 try{const p=new URLSearchParams({q:$('#q').value,prioridad:$('#fPri').value,area:$('#fArea').value,dia:$('#fDia').value,hechas:$('#fHechas').value});
 if(F&&F!='crit')p.set('estado',F);
 const [d,s,al]=await Promise.all([api('/ordenes?'+p),api('/stats'),api('/ordenes')]);
 O=F=='crit'?d.ordenes.filter(x=>x.critico&&!['Entregada','Cancelada'].includes(x.estado)):d.ordenes;
 AL=al.ordenes;
 const ah=critKeys();if(critPrev&&!wsOk){for(const key of ah){if(!critPrev.has(key)){const[fo,pa]=key.split('|'),ox=AL.find(x=>x.folio==fo);toast(`⚠ Nuevo valor crítico: ${pa} — ${ox?ox.paciente:''} (${fo})`);break}}}critPrev=ah;renderAlertas();
 $('#kpis').innerHTML=`<button class="kpi ${F?'':'on'}" data-f=""><span>Todas</span><b>${s.total}</b></button>`+ESTADOS.map(x=>`<button class="kpi ${F==x?'on':''}" data-f="${x}"><span>${x}</span><b>${s.estados[x]||0}</b></button>`).join('')+`<button class="kpi crit ${F=='crit'?'on':''}" data-f="crit"><span>🚨 Críticas abiertas</span><b>${s.criticas}</b></button>`;
 document.querySelectorAll('[data-f]').forEach(b=>b.onclick=()=>{F=b.dataset.f;PG=1;load()});
 const vistaPrincipal=!$('#q').value&&!F&&!$('#fDia').value&&!$('#fHechas').value;
 $('#contador').innerHTML=`${O.length} ${O.length==1?'orden':'órdenes'}${d.entregadas?` · ${d.entregadas} entregada${d.entregadas>1?'s':''}`:''}`+
  (vistaPrincipal&&d.pendientes_anteriores?` · <b>${d.pendientes_anteriores} pendiente${d.pendientes_anteriores>1?'s':''} de días anteriores</b>`:'');
 if(O.length)render();else{$('#tb').innerHTML='<tr><td colspan="7" class="empty">No hay órdenes con este filtro. Crea una con “Nueva orden” o limpia los filtros.</td></tr>';$('#pgInfo').textContent='Sin resultados';$('#pgPrev').disabled=$('#pgNext').disabled=true}
 }catch(e){if(!O.length)$('#tb').innerHTML='<tr><td colspan="7" class="empty">No se pudieron cargar las órdenes. <button class="btn sm sec" onclick="load()">Reintentar</button></td></tr>';toast('No se pudieron cargar las órdenes: '+e.message)}}
function renderAlertas(){const list=[];
 for(const x of AL)for(const l of x.lineas)if(l.flag==='crítico'&&l.estado=='Con resultado')list.push({x,l,ac:(x.acuses||{})[l.nombre]});
 const el=$('#alertList');if(!el)return;
 if(!list.length){el.innerHTML='<div class="okbox">✓ Sin alertas. El panel se actualiza en tiempo real cuando un analizador reporta un valor crítico.</div>';return}
 el.innerHTML=list.map(({x,l,ac})=>{const cab=`<b>${esc(l.nombre)}</b> <span class="v">${l.operador||''}${l.valor??l.valor_txt??''} ${esc(l.unidad||'')}</span><small>${esc(x.paciente)} · ${esc(x.folio)} · ${relCorta(x.creado)}${x.solicitante?' · '+esc(x.solicitante):''}</small>`;
  return ac?`<div class="alert acked">${cab}<div class="ackbox">✓ Acusado por ${esc(ac.por)} · ${horaAcuse(ac.cuando)}</div></div>`
  :`<div class="alert">${cab}${can('admin','medico','quimico')?`<button class="ack" data-p="${esc(l.nombre)}" onclick="acusar(${x.id},this)">✓ Acusar recibo</button>`:''}<button class="go" onclick="atender(${x.id})">Atender ahora →</button></div>`}).join('')}
function horaAcuse(iso){if(!iso)return'';const d=new Date(iso),hm=d.toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit'});return (d.toDateString()==new Date().toDateString()?'hoy ':d.toLocaleDateString('es-MX',{day:'2-digit',month:'short'})+' ')+hm}
async function acusar(id,btn){try{await api(`/ordenes/${id}/acuse`,{method:'POST',body:JSON.stringify({parametro:btn.dataset.p})});toast('✓ Acuse registrado: '+btn.dataset.p,true);load()}catch(e){toast(e.message)}}
function atender(id){if(!O.find(o=>o.id==id)){const x=AL.find(o=>o.id==id);if(x)O.unshift(x)}res(id)}
function fila(x){const ed=edadDe(x.fecha_nac),bloqueada=['Entregada','Cancelada'].includes(x.estado);
 const resumen=x.analisis_resumen.slice(0,2).join(', ')+(x.analisis_resumen.length>2?` +${x.analisis_resumen.length-2}`:'');
 return `<tr class="${x.critico&&!bloqueada?'c':''}"><td><div class="who"><span class="av2" style="background:${avColor(x.paciente)}">${esc(iniciales(x.paciente))}</span><span class="pac"><b>${esc(x.paciente)}</b><small>${esc(x.expediente)}${ed!=null?' · '+ed+' años':''}${x.orden_original?' · corrección de '+esc(x.orden_original):''}</small></span></div></td>
 <td class="folio">${esc(x.folio)}${x.estado=='Entregada'?' 🔒':''}</td><td>${esc(resumen)}<br><span class="mut">${esc(x.areas.join(' · '))}</span></td>
 <td><span class="tag ${x.prioridad=='Urgente'?'p-urgente':'p-rutina'}">${x.prioridad}</span></td>
 <td><span class="st"><i style="background:${EDOT[x.estado]||'#94a3b8'}"></i>${x.estado}</span><br><span class="mut">${x.progreso[0]}/${x.progreso[1]} resueltas</span></td><td>${recibida(x)}</td><td><div class="acts">
 <button class="b2" onclick="res(${x.id})">${can('admin','quimico')&&!bloqueada?'Resultados':'Ver'}</button>
 ${can('admin','quimico')&&x.estado=='Hecha'?`<button class="b1" onclick="confirmarEntrega(${x.id})">Entregar</button>`:''}
 <button class="b3" aria-haspopup="menu" aria-expanded="false" aria-label="Más acciones para ${esc(x.folio)}" onclick="toggleMenu(event,${x.id})">⋯</button></div></td></tr>`}
var menuEl=null,menuBtn=null;
function closeMenu(){if(menuEl){menuEl.remove();menuEl=null}if(menuBtn){menuBtn.setAttribute('aria-expanded','false');menuBtn=null}}
function toggleMenu(ev,id){const b=ev.currentTarget,was=menuBtn===b;closeMenu();if(was)return;
 const x=O.find(o=>o.id==id);if(!x)return;const items=[],bloqueada=['Entregada','Cancelada'].includes(x.estado);
 items.push(`<button role="menuitem" onclick="closeMenu();res(${id})">Ver resultados</button>`);
 if(can('admin','medico','recepcion')&&!bloqueada)items.push(`<button role="menuitem" onclick="closeMenu();formOrden(${id})">Editar</button>`);
 if(x.progreso[0]>0)items.push(`<button role="menuitem" onclick="closeMenu();pdf(${id})">PDF</button>`,`<button role="menuitem" onclick="closeMenu();fhir(${id})">FHIR</button>`);
 if(x.estado=='Entregada'&&can('admin','medico'))items.push(`<button role="menuitem" onclick="closeMenu();formOrden(null,{correccionDe:${id}})">Crear orden de corrección</button>`);
 if(!bloqueada)items.push(`<button role="menuitem" onclick="closeMenu();cancelarDlg(${id})">Cancelar orden</button>`);
 if(can('admin')&&x.estado!='Entregada')items.push(`<button role="menuitem" class="danger" onclick="closeMenu();del(${id})">Eliminar</button>`);
 const m=document.createElement('div');m.className='menu';m.setAttribute('role','menu');m.innerHTML=items.join('');document.body.append(m);
 const r=b.getBoundingClientRect();m.style.left=Math.max(8,Math.min(r.right-m.offsetWidth,innerWidth-m.offsetWidth-8))+'px';
 m.style.top=(r.bottom+4+m.offsetHeight>innerHeight?Math.max(8,r.top-m.offsetHeight-4):r.bottom+4)+'px';
 b.setAttribute('aria-expanded','true');menuEl=m;menuBtn=b;const f=m.querySelector('button');if(f)f.focus()}
document.addEventListener('click',e=>{if(menuEl&&!menuEl.contains(e.target)&&menuBtn&&!menuBtn.contains(e.target))closeMenu()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menuEl){const b=menuBtn;closeMenu();if(b)b.focus()}});
addEventListener('scroll',()=>closeMenu(),true);
function render(){closeMenu();
 const pages=Math.max(1,Math.ceil(O.length/PER));if(PG>pages)PG=pages;
 const page=O.slice((PG-1)*PER,PG*PER);
 $('#tb').innerHTML=page.length?page.map(fila).join(''):'<tr><td colspan="7" class="empty">Ninguna orden coincide con los filtros.</td></tr>';
 $('#pgInfo').textContent=O.length?`Página ${PG} de ${pages} · ${O.length} ${O.length==1?'orden':'órdenes'}`:'Sin resultados';
 $('#pgPrev').disabled=PG<=1;$('#pgNext').disabled=PG>=pages}
['fPri','fArea','fDia','fHechas'].forEach(i=>$('#'+i).onchange=()=>{PG=1;load()});
$('#limpiar').onclick=()=>{$('#q').value='';$('#fPri').value='';$('#fArea').value='';$('#fDia').value='';$('#fHechas').value='';F='';PG=1;load()};
$('#pgPrev').onclick=()=>{if(PG>1){PG--;render()}};
$('#pgNext').onclick=()=>{PG++;render()};
$('#q').oninput=()=>{clearTimeout(window.dq);window.dq=setTimeout(()=>{PG=1;load()},300)};
function cerrar(){$('#dlg').close()}
async function act(fn,msg){if(act.busy)return;act.busy=true;try{await fn();toast(msg,1);cerrar();load()}catch(e){toast(e.message)}finally{act.busy=false}}
function del(id){const x=O.find(o=>o.id==id);if(!x)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Eliminar orden</h2><p>¿Eliminar la orden <b>${esc(x.folio)}</b> de ${esc(x.paciente)}?<br><span class="mut">Quedará registrada en la bitácora y su folio no se reutiliza.</span></p>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Cancelar</button><button class="btn red" id="delOk">Eliminar</button></div>`;
 $('#delOk').onclick=()=>act(()=>api('/ordenes/'+id,{method:'DELETE'}),'Orden eliminada');
 $('#dlg').showModal()}
function cancelarDlg(id){const x=O.find(o=>o.id==id)||AL.find(o=>o.id==id);if(!x)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Cancelar orden ${esc(x.folio)}</h2>
 <p>La orden quedará <b>Cancelada</b> y su folio <b>${esc(x.folio)}</b> no se reutilizará.</p>
 <label for="c_m">Motivo de cancelación *</label><textarea id="c_m" rows="2" placeholder="Ej. Orden duplicada, paciente dado de alta…"></textarea>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Volver</button><button class="btn red" id="cOk">Cancelar orden</button></div>`;
 $('#cOk').onclick=()=>{const m=$('#c_m').value.trim();if(m.length<3)return toast('Escribe el motivo de cancelación');
  act(()=>api(`/ordenes/${id}/cancelar`,{method:'POST',body:JSON.stringify({motivo:m})}),'Orden cancelada')};
 $('#dlg').showModal()}
function confirmarEntrega(id){const x=O.find(o=>o.id==id)||AL.find(o=>o.id==id);if(!x)return;
 const ninguna=x.lineas.length&&x.lineas.every(l=>l.estado=='No realizada');
 $('#dlg').innerHTML=`<h2 style="margin:0">Entregar orden ${esc(x.folio)}</h2>
 ${ninguna?'<p class="alerta-roja"><b>Ningún análisis de esta orden se realizó.</b> El documento de resultados lo indicará con los motivos registrados.</p>':''}
 <p>Al entregar, la orden queda <b>bloqueada</b>: ya no se podrá editar ni capturar resultados. Si después hay un error, se corrige con una orden de corrección nueva.</p>
 <p class="mut">${esc(x.paciente)} · ${x.progreso[0]}/${x.progreso[1]} análisis resueltos</p>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Volver</button><button class="btn" id="eOk">Entregar y bloquear</button></div>`;
 $('#eOk').onclick=()=>act(()=>api(`/ordenes/${id}/entregar`,{method:'POST',body:'{}'}),'Orden entregada');
 $('#dlg').showModal()}

/* ---------- Formulario de orden: sugerencias + selector múltiple ---------- */
function nombreClave(c){return CAT.paquetes[c]?.nombre||CAT.analitos[c]?.nombre||CAT.predefinidos[c]?.nombre||c}
function elementosDe(c){ // [{clave,serie}] expandidos de paquete/predefinido/analito
 const out=[];
 const rec=(k,serie)=>{if(CAT.predefinidos[k])CAT.predefinidos[k].contenido.forEach(s=>rec(s,serie));
  else if(CAT.paquetes[k])CAT.paquetes[k].elementos.forEach(e=>rec(e.clave,e.serie));
  else if(CAT.analitos[k])out.push({clave:k,serie:serie||null})};
 rec(c,null);return out}
function formOrden(id,opts={}){const orig=opts.correccionDe?O.find(o=>o.id==opts.correccionDe)||AL.find(o=>o.id==opts.correccionDe):null;
 const x=id?O.find(o=>o.id==id):orig?{expediente:orig.expediente,paciente:orig.paciente,sexo:orig.sexo,fecha_nac:orig.fecha_nac,nss:orig.nss,solicitante:orig.solicitante,diagnostico:orig.diagnostico,sintomas:orig.sintomas,prioridad:'Urgente',observaciones:''}
 :{sexo:'M',prioridad:'Rutina',solicitante:can('medico')?U.nombre:'',sintomas:[],diagnostico:'',observaciones:''};
 const sel=new Map(); // clave -> {excluidos:Set('clave|serie'), grupo}
 const sintomasSel=new Set(x.sintomas||[]);
 let sugeridosVistos=[],nucleoAplicado=new Set(),prioridadTocada=!!id||!!orig;
 if(id){const porGrupo={};x.lineas.forEach(l=>{(porGrupo[l.grupo||'']=porGrupo[l.grupo||'']||[]).push(l)});
  for(const[grupo,lineas]of Object.entries(porGrupo)){
   const pq=Object.entries(CAT.paquetes).find(([k,p])=>p.nombre==grupo);
   if(pq){const els=elementosDe(pq[0]),claves=new Set(lineas.map(l=>l.clave+'|'+(l.serie||'')));
    sel.set(pq[0],{excluidos:new Set(els.filter(e=>!claves.has(e.clave+'|'+(e.serie||''))).map(e=>e.clave+'|'+(e.serie||''))),grupo});
   }else lineas.forEach(l=>sel.set(l.clave,{excluidos:new Set(),grupo:grupo||null,serie:l.serie}))}}
 const expandirSel=()=>{const out=[],vistos=new Set();
  for(const[clave,info]of sel){for(const e of elementosDe(clave)){
   if(info.excluidos.has(e.clave+'|'+(e.serie||'')))continue;
   const serie=info.serie!==undefined?info.serie:e.serie,k=e.clave+'|'+(serie||'');
   if(vistos.has(k))continue;vistos.add(k);
   out.push({clave:e.clave,serie,grupo:info.grupo!==undefined?info.grupo:(CAT.paquetes[clave]||CAT.predefinidos[clave]?nombreClave(clave):null)})}}
  return out};
 $('#dlg').className='ancho';
 $('#dlg').innerHTML=`<h2 style="margin:0">${id?'Editar orden '+esc(x.folio):orig?'Orden de corrección de '+esc(orig.folio):'Nueva orden de análisis'}</h2>
 ${orig?`<p class="mut">Corrige la orden entregada <b>${esc(orig.folio)}</b>. Se genera folio nuevo; el solicitante queda fijo como en la original.</p>
 <label for="f_motivo">Motivo de la corrección *</label><input id="f_motivo" placeholder="Ej. Valor transcrito con error">`:''}
 <div class="g2">
 <div><label for="f_e">Expediente *</label><input id="f_e" value="${esc(x.expediente||'')}" ${id||orig?'readonly':''} placeholder="EXP-0007"></div>
 <div><label for="f_n">Nombre del paciente *</label><input id="f_n" value="${esc(x.paciente||'')}" ${orig?'readonly':''}></div>
 <div><label for="f_s">Sexo *</label><select id="f_s" ${orig?'disabled':''}><option value="M" ${x.sexo=='M'?'selected':''}>Masculino</option><option value="F" ${x.sexo=='F'?'selected':''}>Femenino</option></select></div>
 <div><label for="f_f">Fecha de nacimiento *</label><input id="f_f" type="date" value="${x.fecha_nac||''}" ${orig?'readonly':''}><p class="mut" id="f_edad" style="margin:2px 0 0"></p></div>
 <div><label for="f_nss">NSS (opcional, 11 dígitos)</label><input id="f_nss" inputmode="numeric" maxlength="11" value="${esc(x.nss||'')}" ${orig?'readonly':''}></div>
 <div><label for="f_m">Médico solicitante *</label><input id="f_m" value="${esc(x.solicitante||'')}" ${orig?'readonly':''} placeholder="Nombre del médico que solicita"></div>
 <div><label for="f_p">Prioridad</label><select id="f_p"><option ${x.prioridad=='Urgente'?'selected':''}>Urgente</option><option ${x.prioridad=='Rutina'?'selected':''}>Rutina</option></select></div>
 </div>
 <label>Síntomas (opcional)</label><div class="chips" id="f_sintomas">${CAT.sintomas.map(s=>`<button type="button" class="chip ${sintomasSel.has(s)?'on':''}" data-s="${esc(s)}">${esc(s)}</button>`).join('')}</div>
 <label for="f_dx">Diagnóstico presuntivo *</label><textarea id="f_dx" rows="2" placeholder="Ej. Dolor torácico, sospecha de síndrome coronario agudo">${esc(x.diagnostico||'')}</textarea>
 <div id="f_sugerencias"></div>
 <label for="f_busca">Análisis * <span class="mut" id="f_contador"></span></label>
 <input id="f_busca" type="search" placeholder="🔎 Buscar análisis, abreviatura o sinónimo (ej. BHC, ego, troponina)…">
 <div class="chips" id="f_predef">${Object.entries(CAT.predefinidos).map(([k,v])=>`<button type="button" class="chip predef" data-pre="${k}">＋ ${esc(v.nombre)}</button>`).join('')}</div>
 <div id="f_chips" class="chips"></div>
 <div id="f_catalogo" class="catalogo"></div>
 <div id="f_resumen"></div>
 <label for="f_o">Observaciones</label><textarea id="f_o" rows="2">${esc(x.observaciones||'')}</textarea>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Cancelar</button><button class="btn" id="sv">Guardar orden</button></div>`;
 const edad=()=>{const el=$('#f_edad'),v=$('#f_f').value;if(!v){el.textContent='';return}const a=edadDe(v);el.textContent=a==null?'':'Edad: '+a+(a==1?' año':' años')};
 $('#f_f').addEventListener('input',()=>{edad();pedirSugerencias()});edad();
 $('#f_s').addEventListener('change',pedirSugerencias);
 $('#f_p').addEventListener('change',()=>prioridadTocada=true);
 document.querySelectorAll('#f_sintomas .chip').forEach(b=>b.onclick=()=>{const s=b.dataset.s;
  sintomasSel.has(s)?sintomasSel.delete(s):sintomasSel.add(s);b.classList.toggle('on');pedirSugerencias()});
 document.querySelectorAll('[data-pre]').forEach(b=>b.onclick=()=>{toggleSel(b.dataset.pre);b.classList.toggle('on',sel.has(b.dataset.pre))});
 function toggleSel(clave){sel.has(clave)?sel.delete(clave):sel.set(clave,{excluidos:new Set()});pintar()}
 function pintar(){const lineas=expandirSel();
  $('#f_contador').textContent=lineas.length?`· ${lineas.length} ${lineas.length==1?'análisis':'análisis'} seleccionados`:'';
  $('#f_chips').innerHTML=[...sel.keys()].map(c=>`<span class="chip on">${esc(nombreClave(c))} <button type="button" aria-label="Quitar ${esc(nombreClave(c))}" data-quita="${c}">×</button></span>`).join('');
  document.querySelectorAll('[data-quita]').forEach(b=>b.onclick=()=>{sel.delete(b.dataset.quita);
   document.querySelectorAll('[data-pre]').forEach(p=>p.classList.toggle('on',sel.has(p.dataset.pre)));pintar()});
  pintarCatalogo(lineas);pintarResumen(lineas)}
 function pintarResumen(lineas){const tubos={},claves=new Set(lineas.map(l=>l.clave));
  lineas.forEach(l=>{const t=CAT.analitos[l.clave]?.tubo;if(t)tubos[t]=(tubos[t]||0)+1});
  const hayGlucosa=claves.has('glucosa'),hayAyuno=[...claves].some(c=>CAT.analitos[c]?.ayuno);
  $('#f_resumen').innerHTML=(lineas.length?`<p class="mut">Muestras: ${Object.entries(tubos).map(([t,n])=>`${esc(t)} ×${n}`).join(' · ')}</p>`:'')+
   (lineas.length>30?`<p class="alerta-ambar">⚠ Son ${lineas.length} análisis: revisa que todos sean necesarios.</p>`:'')+
   (hayGlucosa?`<label for="f_gt">Tipo de muestra de glucosa</label><select id="f_gt"><option value="ayuno">Ayuno</option><option value="casual">Casual</option><option value="postprandial">Postprandial (2 h)</option></select>`:'')+
   (hayAyuno?`<label for="f_ayuno">Ayuno del paciente (triglicéridos/lípidos)</label><select id="f_ayuno"><option value="">Sin registrar</option><option value="si">Sí, con ayuno</option><option value="no">No, sin ayuno</option></select><p class="mut">Sin ayuno, los triglicéridos se interpretan con cautela.</p>`:'');
  if(id&&x.lineas){const g=x.lineas.find(l=>l.glucosa_tipo),a=x.lineas.find(l=>l.ayuno!=null);
   if(g&&$('#f_gt'))$('#f_gt').value=g.glucosa_tipo;
   if(a&&$('#f_ayuno'))$('#f_ayuno').value=a.ayuno?'si':'no'}}
 function pintarCatalogo(lineas){const q=norm($('#f_busca').value.trim());
  const enPaquete=new Set();Object.values(CAT.paquetes).forEach(p=>p.elementos.forEach(e=>enPaquete.add(e.clave)));
  const coincide=(nombre,sin)=>!q||norm(nombre).includes(q)||(sin||[]).some(s=>norm(s).includes(q));
  const areas={};
  for(const[k,p]of Object.entries(CAT.paquetes))if(coincide(p.nombre,p.sinonimos)||p.elementos.some(e=>coincide(CAT.analitos[e.clave]?.nombre,CAT.analitos[e.clave]?.sinonimos)))(areas[p.area]=areas[p.area]||[]).push(['p',k]);
  for(const[k,a]of Object.entries(CAT.analitos))if((q||!enPaquete.has(k))&&coincide(a.nombre,a.sinonimos))(areas[a.area]=areas[a.area]||[]).push(['a',k]);
  $('#f_catalogo').innerHTML=Object.entries(areas).sort().map(([area,items])=>`<div class="cat-area"><h4>${esc(area)}</h4>${items.map(([tipo,k])=>{
   if(tipo=='a'){const a=CAT.analitos[k];return `<label class="cat-it"><input type="checkbox" data-sel="${k}" ${sel.has(k)?'checked':''}> ${esc(a.nombre)} <span class="mut">${esc(a.muestra||'')}</span></label>`}
   const p=CAT.paquetes[k],info=sel.get(k);
   return `<details class="cat-pq" ${info||q?'open':''}><summary><label><input type="checkbox" data-sel="${k}" ${info?'checked':''}> <b>${esc(p.nombre)}</b> <span class="mut">(${p.elementos.length})</span></label></summary>
   <div class="cat-els">${p.elementos.map(e=>`<label class="cat-it"><input type="checkbox" data-el="${k}|${e.clave}|${e.serie||''}" ${!info||!info.excluidos.has(e.clave+'|'+(e.serie||''))?'checked':''} ${info?'':'disabled'}> ${esc(CAT.analitos[e.clave]?.nombre||e.clave)}${e.serie?' ('+esc(e.serie)+')':''}</label>`).join('')}</div></details>`}).join('')}</div>`).join('')
   ||'<p class="mut">Sin resultados para esa búsqueda.</p>';
  document.querySelectorAll('[data-sel]').forEach(c=>c.onchange=()=>toggleSel(c.dataset.sel));
  document.querySelectorAll('[data-el]').forEach(c=>c.onchange=()=>{const[pq,clave,serie]=c.dataset.el.split('|'),info=sel.get(pq);if(!info)return;
   c.checked?info.excluidos.delete(clave+'|'+serie):info.excluidos.add(clave+'|'+serie);pintar()})}
 $('#f_busca').addEventListener('input',()=>pintarCatalogo(expandirSel()));
 let sugTimer;
 function pedirSugerencias(){clearTimeout(sugTimer);sugTimer=setTimeout(async()=>{
  const dx=$('#f_dx').value.trim();if(dx.length<3&&!sintomasSel.size){$('#f_sugerencias').innerHTML='';return}
  try{const s=await api('/sugerencias',{method:'POST',body:JSON.stringify({diagnostico:dx,sintomas:[...sintomasSel],sexo:$('#f_s').value,fecha_nac:$('#f_f').value||null})});
   sugeridosVistos=[...new Set([...s.nucleo,...s.adicionales])];
   let cambio=false;
   for(const c of s.nucleo)if(!nucleoAplicado.has(c)){nucleoAplicado.add(c);if(!sel.has(c)){sel.set(c,{excluidos:new Set()});cambio=true}}
   if(!prioridadTocada&&s.prioridad)$('#f_p').value=s.prioridad;
   $('#f_sugerencias').innerHTML=(s.nucleo.length||s.adicionales.length)?`<div class="sugerencias"><b>Sugeridos por el diagnóstico</b> <span class="mut">(ayuda, no se ordenan solos; prioridad sugerida: ${s.prioridad})</span>
    ${s.nucleo.length?`<div class="chips">${s.nucleo.map(c=>`<span class="chip ${sel.has(c)?'on':''}">${esc(nombreClave(c))}</span>`).join('')}</div>`:''}
    ${s.adicionales.length?`<div class="chips">${s.adicionales.map(c=>`<button type="button" class="chip" data-add="${c}">＋ ${esc(nombreClave(c))}</button>`).join('')}</div>`:''}</div>`:'';
   document.querySelectorAll('[data-add]').forEach(b=>b.onclick=()=>{if(!sel.has(b.dataset.add))sel.set(b.dataset.add,{excluidos:new Set()});pintar();pedirSugerencias()});
   if(cambio)pintar()}catch(e){}},600)}
 $('#f_dx').addEventListener('input',pedirSugerencias);
 pintar();if(x.diagnostico)pedirSugerencias();
 $('#sv').onclick=async()=>{const btn=$('#sv');if(btn.disabled)return;
  const lineas=expandirSel(),nss=$('#f_nss').value.trim();
  const falta=!$('#f_e').value.trim()?'el expediente':!$('#f_n').value.trim()?'el nombre del paciente':
   !$('#f_f').value?'la fecha de nacimiento':!$('#f_m').value.trim()?'el médico solicitante':
   $('#f_dx').value.trim().length<3?'el diagnóstico presuntivo':!lineas.length?'al menos un análisis':
   nss&&!/^\d{11}$/.test(nss)?'un NSS válido de 11 dígitos (o déjalo vacío)':
   orig&&$('#f_motivo').value.trim().length<3?'el motivo de la corrección':null;
  if(falta)return toast('Falta '+falta);
  btn.disabled=true;
  const gt=$('#f_gt')?.value||null,ay=$('#f_ayuno')?.value;
  try{if(orig){await api(`/ordenes/${orig.id}/correccion`,{method:'POST',body:JSON.stringify({motivo:$('#f_motivo').value.trim(),diagnostico:$('#f_dx').value.trim(),prioridad:$('#f_p').value,lineas})});
    toast('Orden de corrección creada',1)}
   else{const b={expediente:$('#f_e').value.trim(),nombre:$('#f_n').value.trim(),sexo:$('#f_s').value,fecha_nac:$('#f_f').value||null,
    nss:nss||null,solicitante:$('#f_m').value.trim(),sintomas:[...sintomasSel],diagnostico:$('#f_dx').value.trim(),
    prioridad:$('#f_p').value,observaciones:$('#f_o').value,lineas,glucosa_tipo:gt,
    ayuno:ay==='si'?true:ay==='no'?false:null,sugeridos:sugeridosVistos};
    await api(id?'/ordenes/'+id:'/ordenes',{method:id?'PUT':'POST',body:JSON.stringify(b)});
    toast(id?'Orden actualizada':'Orden creada',1)}
   cerrar();load()}catch(e){toast(e.message)}finally{btn.disabled=false}};
 $('#dlg').showModal()}
$('#nuevo').onclick=()=>can('admin','medico','recepcion')?formOrden():toast('Tu rol no puede crear órdenes');

/* ---------- Captura de resultados por línea ---------- */
function refTexto(l){if(l.ref_min==null&&l.ref_max==null)return'';
 return `Ref. ${l.ref_min??'—'}–${l.ref_max??'—'} ${esc(l.unidad||'')}${l.ref_individualizada===false?' *':''}`}
function critTexto(l){const p=[];if(l.crit_bajo!=null)p.push('&lt; '+l.crit_bajo);if(l.crit_alto!=null)p.push('&gt; '+l.crit_alto);
 return p.length?`<br><span class="mut">Crítico: ${p.join(' o ')}</span>`:''}
function flagTag(l){return l.flag?`<span class="tag f-${l.flag}">${l.flag.toUpperCase()}</span>`:''}
async function res(id){let x=O.find(o=>o.id==id)||AL.find(o=>o.id==id);if(!x)return;
 const bloqueada=['Entregada','Cancelada'].includes(x.estado),edit=can('admin','quimico')&&!bloqueada;
 const tg=x.lineas.find(l=>l.clave=='trigliceridos'&&l.estado=='Con resultado');
 const grupos=[];x.lineas.forEach(l=>{const g=l.grupo||l.nombre;if(!grupos.includes(g))grupos.push(g)});
 const lineaHtml=l=>{const auto=l.calculado&&CAT.analitos[l.clave]&&!['hco3_art','exceso_base_art'].includes(l.clave)
   &&!(l.clave=='ldl'&&tg&&tg.valor>400);
  const cab=`<label style="margin:0" for="r_${l.id}">${esc(l.nombre)}${l.serie?' ('+esc(l.serie)+')':''}${l.calculado?' <span class="tag calc">calculado</span>':''}
   <br><span class="mut">${esc(l.tipo_muestra||'')}${l.glucosa_tipo?' · muestra '+esc(l.glucosa_tipo):''}${l.ayuno!=null?(l.ayuno?' · con ayuno':' · sin ayuno'):''}</span>
   ${l.tipo=='numerico'?`<br><span class="mut">${refTexto(l)}</span>${critTexto(l)}`:''}</label>`;
  let campo='';
  if(l.estado=='No realizada')campo=`<span class="tag f-anormal">NO REALIZADA</span><br><span class="mut">${esc(l.motivo||'')}${l.motivo_texto?': '+esc(l.motivo_texto):''}</span>`;
  else if(l.estado=='No calculada')campo=`<span class="tag calc">NO CALCULADA</span><br><span class="mut">${esc(l.motivo||'')}</span>`;
  else if(auto)campo=`<b>${l.valor??'—'}</b> <span class="mut">${esc(l.unidad||'')}</span>`;
  else if(!edit)campo=`<b>${l.valor!=null?(l.operador||'')+l.valor:esc(l.valor_txt||'—')}</b> <span class="mut">${esc(l.unidad||'')}</span>`;
  else if(l.tipo=='numerico')campo=`<input id="r_${l.id}" data-linea="${l.id}" inputmode="decimal" placeholder="Valor" value="${l.valor!=null?(l.operador||'')+l.valor:''}"> <span class="mut">${esc(l.unidad||'')}</span>`;
  else if(l.opciones)campo=`<select id="r_${l.id}" data-linea="${l.id}"><option value="">—</option>${l.opciones.map(o=>`<option ${l.valor_txt==o?'selected':''}>${esc(o)}</option>`).join('')}</select>`;
  else campo=`<input id="r_${l.id}" data-linea="${l.id}" placeholder="Descripción" value="${esc(l.valor_txt||'')}">`;
  const nr=edit&&!auto&&l.estado!='No realizada'?`<button type="button" class="b3" title="Marcar no realizada" onclick="noRealizadaDlg(${x.id},${l.id})">No realizada</button>`:'';
  return `<div class="row">${cab}<span>${campo}</span><span>${flagTag(l)} ${nr}</span></div>`};
 $('#dlg').className='ancho';
 $('#dlg').innerHTML=`<h2 style="margin:0">${esc(x.analisis_resumen.join(', '))}</h2>
 <p class="mut">${esc(x.paciente)} · ${esc(x.folio)}${x.estado=='Entregada'?' 🔒':''} · ${x.estado} · ${x.progreso[0]}/${x.progreso[1]} resueltas
 <br>Solicitante: ${esc(x.solicitante||'—')} · Diagnóstico: ${esc(x.diagnostico||'—')}${x.orden_original?`<br>Corrección de la orden ${esc(x.orden_original)}: ${esc(x.motivo_correccion||'')}`:''}${x.corregida_por?`<br>Corregida por la orden ${esc(x.corregida_por)}`:''}${x.observaciones?'<br>Nota: '+esc(x.observaciones):''}</p>
 ${x.estado=='En proceso'?'<p class="alerta-ambar"><b>Resultado preliminar — Orden en proceso</b></p>':''}
 ${x.estado=='Hecha'?'<p class="alerta-ambar"><b>Resultado preliminar — No entregado</b></p>':''}
 ${x.lineas.length&&x.lineas.every(l=>l.estado=='No realizada')?'<p class="alerta-roja"><b>Ningún análisis de esta orden se realizó.</b></p>':''}
 ${x.estado=='Cancelada'?`<p class="alerta-roja">Orden cancelada${x.motivo_cancelacion?': '+esc(x.motivo_cancelacion):''}</p>`:''}
 <div class="progreso"><div style="width:${x.progreso[1]?Math.round(x.progreso[0]/x.progreso[1]*100):0}%"></div></div>
 ${grupos.map(g=>`<h3 class="grupo-tit">${esc(g)}</h3>${x.lineas.filter(l=>(l.grupo||l.nombre)==g).map(lineaHtml).join('')}`).join('')}
 ${x.lineas.some(l=>l.ref_individualizada===false&&l.estado=='Con resultado')?'<p class="mut">* Referencia no individualizada: faltan sexo o fecha de nacimiento.</p>':''}
 <div id="hist"></div>
 <div class="foot">
 ${x.progreso[0]>0?`<button class="btn sec" onclick="pdf(${id})">PDF</button><button class="btn sec" onclick="fhir(${id})">FHIR</button>`:''}
 ${x.estado=='Entregada'&&can('admin','medico')?`<button class="btn sec" onclick="formOrden(null,{correccionDe:${id}})">Crear orden de corrección</button>`:''}
 <button class="btn sec" onclick="cerrar()">Cerrar</button>
 ${edit?'<button class="btn" id="sr">Guardar resultados</button>':''}
 ${can('admin','quimico')&&!bloqueada?`<button class="btn" id="se" ${x.estado=='Hecha'?'':'disabled title="Faltan resultados por resolver"'}>Entregar</button>`:''}
 </div>`;
 if(edit)$('#sr').onclick=async()=>{const items=[];
  document.querySelectorAll('[data-linea]').forEach(i=>{const l=x.lineas.find(y=>y.id==i.dataset.linea);
   const actual=l.valor!=null?(l.operador||'')+l.valor:(l.valor_txt||'');
   if(i.value.trim()!==''&&i.value.trim()!==String(actual))items.push({id:l.id,valor:i.value.trim()})});
  if(!items.length)return toast('No hay cambios que guardar');
  const guardar=async(conf)=>{await api(`/ordenes/${id}/resultados`,{method:'PUT',
   body:JSON.stringify({lineas:items.map(i=>({...i,confirmado:!!conf}))})})};
  try{await guardar(false);toast('Resultados guardados',1);await refrescarOrden(id);load()}
  catch(e){if(e.detail&&e.detail.codigo=='confirmar'){
    if(confirm(e.detail.mensaje+':\n'+e.detail.lineas.map(l=>`${l.nombre} = ${l.valor}`).join('\n')+'\n¿Guardar de todos modos?')){
     try{await guardar(true);toast('Resultados guardados',1);await refrescarOrden(id);load()}catch(e2){toast(e2.message)}}
   }else toast(e.message)}};
 if($('#se'))$('#se').onclick=()=>confirmarEntrega(id);
 if(!$('#dlg').open)$('#dlg').showModal();
 try{const h=await api(`/ordenes/${id}/historial`);
  const t=Object.entries(h.series).filter(([k,s])=>s.length>1).map(([k,s])=>{
   const l=x.lineas.find(y=>y.nombre==k),last=s[s.length-1];
   return `<div style="margin-top:10px"><b>${esc(k)}</b> <span class="mut">${s.length} resultados · ${esc(l?.unidad||'')}</span><br><span class="mut">Último: <b>${last.valor} ${esc(l?.unidad||'')}</b> · ${new Date(last.fecha).toLocaleDateString('es-MX')}</span>${spark(s,l)}</div>`}).join('');
  if(t)$('#hist').innerHTML=`<h3 style="margin:16px 0 0">Tendencia del paciente</h3>${t}`}catch(e){}}
async function refrescarOrden(id){const d=await api('/ordenes?q='+encodeURIComponent((O.find(o=>o.id==id)||AL.find(o=>o.id==id)||{}).folio||''));
 const nueva=d.ordenes.find(o=>o.id==id);if(!nueva)return;
 const i=O.findIndex(o=>o.id==id);if(i>=0)O[i]=nueva;else O.unshift(nueva);res(id)}
function noRealizadaDlg(ordenId,lineaId){const x=O.find(o=>o.id==ordenId)||AL.find(o=>o.id==ordenId);
 const l=x?.lineas.find(y=>y.id==lineaId);if(!l)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Análisis no realizado</h2>
 <p><b>${esc(l.nombre)}</b> · ${esc(x.folio)}<br><span class="mut">El motivo queda registrado en la bitácora y en el documento de resultados.</span></p>
 <label for="nr_m">Motivo *</label><select id="nr_m"><option>Muestra insuficiente</option><option>Hemolizada</option><option>Rechazada</option><option>Otro</option></select>
 <label for="nr_t">Detalle (obligatorio si el motivo es «Otro»)</label><input id="nr_t" placeholder="Ej. Muestra coagulada, tubo roto…">
 <div class="foot"><button class="btn sec" onclick="res(${ordenId})">Volver</button><button class="btn" id="nrOk">Marcar no realizada</button></div>`;
 $('#nrOk').onclick=async()=>{const motivo=$('#nr_m').value,texto=$('#nr_t').value.trim();
  if(motivo=='Otro'&&texto.length<3)return toast('El motivo «Otro» exige un texto que lo explique');
  try{await api(`/ordenes/${ordenId}/lineas/${lineaId}/no-realizada`,{method:'POST',body:JSON.stringify({motivo,motivo_texto:texto})});
   toast('Análisis marcado como no realizado',1);await refrescarOrden(ordenId);load()}catch(e){toast(e.message)}};
 if(!$('#dlg').open)$('#dlg').showModal()}
$('#perfilBtn').onclick=()=>{
 $('#dlg').className='';
 $('#dlg').innerHTML=`<h2 style="margin:0">Mi perfil</h2><dl class="perfil">
 <div><dt>Nombre</dt><dd>${esc(U.nombre)}</dd></div>
 <div><dt>Usuario</dt><dd>${esc(U.usuario)}</dd></div>
 <div><dt>Rol</dt><dd>${esc(rolLine(U))}</dd></div>
 ${U.especialidad?`<div><dt>Especialidad</dt><dd>${esc(U.especialidad)}</dd></div>`:''}
 <div><dt>Estado</dt><dd>Activo</dd></div></dl>
 <p class="mut">Los cambios de tu cuenta los realiza el administrador.</p>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Cerrar</button></div>`;
 $('#dlg').showModal()};
$('#audBtn').onclick=async()=>{const a=await api('/auditoria');$('#dlg').className='';
 $('#dlg').innerHTML=`<h2 style="margin:0">Bitácora de auditoría</h2><div style="max-height:60vh;overflow:auto"><table style="min-width:0">${a.map(r=>`<tr><td class="mut">${new Date(r.fecha).toLocaleString('es-MX')}</td><td>${esc(r.usuario)}</td><td>${esc(r.accion)} ${esc(r.folio||'')}</td></tr>`).join('')}</table></div><div class="foot"><button class="btn sec" onclick="cerrar()">Cerrar</button></div>`;$('#dlg').showModal()};
const nav=performance.getEntriesByType('navigation')[0];
if(nav&&nav.type==='back_forward'&&sessionStorage.t){sessionStorage.clear();T=null;U=null}
addEventListener('pageshow',e=>{if(e.persisted&&T)logout()});
if(T)start();
async function blob(p){const r=await fetch(p,{headers:{Authorization:'Bearer '+T}});if(!r.ok){const d=await r.json().catch(()=>({}));throw Error(d.detail||'No se pudo generar')}return r.blob()}
async function pdf(id){const w=window.open('','_blank');try{w.location=URL.createObjectURL(await blob(`/api/ordenes/${id}/pdf`))}catch(e){w.close();toast(e.message)}}
async function fhir(id){try{const a=document.createElement('a');a.href=URL.createObjectURL(await blob(`/api/ordenes/${id}/fhir`));a.download='fhir-orden-'+id+'.json';a.click()}catch(e){toast(e.message)}}
function spark(pts,l){const W=300,H=64,v=pts.map(x=>x.valor),lo=Math.min(...v,l?.ref_min??Infinity),hi=Math.max(...v,l?.ref_max??-Infinity),r=(hi-lo)||1,y=n=>H-6-(n-lo)/r*(H-12),x=i=>pts.length>1?8+i*(W-16)/(pts.length-1):W/2;
 const banda=l&&l.ref_min!=null&&l.ref_max!=null?`<rect x="0" y="${y(l.ref_max)}" width="${W}" height="${Math.max(2,y(l.ref_min)-y(l.ref_max))}" fill="#7dd3fc" opacity=".25"/>`:'';
 return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Tendencia">${banda}<polyline fill="none" stroke="#4f46e5" stroke-width="2" points="${pts.map((q,i)=>x(i)+','+y(q.valor)).join(' ')}"/>${pts.map((q,i)=>`<circle cx="${x(i)}" cy="${y(q.valor)}" r="${i==pts.length-1?5:3}" fill="#4f46e5"><title>${q.valor} · ${new Date(q.fecha).toLocaleDateString('es-MX')}</title></circle>`).join('')}</svg>`}
$('#usrBtn').onclick=users;
async function users(){const L=await api('/usuarios');window.UL=L;$('#dlg').className='';
 $('#dlg').innerHTML=`<h2 style="margin:0">Usuarios del sistema</h2><table style="min-width:0">${L.map(x=>`<tr><td><b>${esc(x.nombre)}</b><br><span class="mut">${esc(x.username)} · ${x.rol}${x.especialidad?' · '+esc(x.especialidad):''}${x.activo?'':' · inactivo'}</span></td><td><button class="btn sm sec" onclick="uform(${x.id})">Editar</button></td></tr>`).join('')}</table><div class="foot"><button class="btn sec" onclick="cerrar()">Cerrar</button><button class="btn" onclick="uform()">+ Nuevo usuario</button></div>`;
 if(!$('#dlg').open)$('#dlg').showModal()}
function uform(id){const x=id?UL.find(u=>u.id==id):{rol:'medico',activo:true,especialidad:''};
 $('#dlg').innerHTML=`<h2 style="margin:0">${id?'Editar usuario':'Nuevo usuario'}</h2><label>Usuario (minúsculas, sin espacios)</label><input id="u_u" value="${esc(x.username||'')}" ${id?'readonly':''}><label>Nombre completo</label><input id="u_n" value="${esc(x.nombre||'')}"><label>Rol</label><select id="u_r">${['medico','quimico','recepcion','admin'].map(r=>`<option ${x.rol==r?'selected':''}>${r}</option>`).join('')}</select><label>Especialidad</label><input id="u_e" value="${esc(x.especialidad||'')}" placeholder="Ej. Medicina interna (solo aplica a médicos)"><label>${id?'Nueva contraseña (vacío = no cambiar)':'Contraseña (mínimo 8 caracteres)'}</label><input id="u_p" type="password" autocomplete="new-password"><div class="foot"><button class="btn sec" onclick="users()">Volver</button>${id?`<button class="btn sec" id="u_a">${x.activo?'Desactivar':'Activar'}</button>`:''}<button class="btn" id="u_s">Guardar usuario</button></div>`;
 if(id)$('#u_a').onclick=async()=>{try{await api(`/usuarios/${id}/activo`,{method:'POST',body:'{}'});toast('Cuenta actualizada',1);users()}catch(e){toast(e.message)}};
 $('#u_s').onclick=async()=>{try{await api(id?'/usuarios/'+id:'/usuarios',{method:id?'PUT':'POST',body:JSON.stringify({username:$('#u_u').value.trim(),nombre:$('#u_n').value.trim(),rol:$('#u_r').value,especialidad:$('#u_e').value.trim(),password:$('#u_p').value})});toast('Usuario guardado',1);users()}catch(e){toast(e.message)}}}
