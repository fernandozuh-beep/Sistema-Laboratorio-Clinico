
const $=s=>document.querySelector(s);
const ESTADOS=['Pendiente','En proceso','Hecha','Entregada','Cancelada'];
const EDOT={'Pendiente':'#94a3b8','En proceso':'#f59e0b','Hecha':'#3b82f6','Entregada':'#22c55e','Cancelada':'#64748b'};
const AVC=['#0ea5a5','#6366f1','#f59e0b','#ec4899','#22c55e','#8b5cf6'];
let T=sessionStorage.t,U=JSON.parse(sessionStorage.u||'null'),CAT=null,F='',HOY=false,DIA_PREV='',O=[],ws,idle,wsOk=false,refInt=null,reTimer=null;
let PG=1;const PER=25;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const can=(...r)=>r.includes(U?.rol);
/* Fecha de hoy (America/Mexico_City, igual que el folio y el filtro Día del servidor).
   Se calcula en cada uso: si la página cruza medianoche, «Hoy» pasa al día nuevo solo. */
const hoyISO=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Mexico_City',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
function fechaLinea(){const fl=new Date().toLocaleDateString('es-MX',{timeZone:'America/Mexico_City',weekday:'long',day:'numeric',month:'long',year:'numeric'});$('#fechaLine').textContent='Hospital General · '+fl[0].toUpperCase()+fl.slice(1)}
const norm=s=>String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const iniciales=n=>String(n||'?').trim().split(/\s+/).slice(0,2).map(w=>w[0]||'').join('').toUpperCase()||'?';
const avColor=s=>{let h=0;for(const c of String(s||''))h=(h*31+c.charCodeAt(0))>>>0;return AVC[h%AVC.length]};
function edadDe(f){if(!f)return null;const n=new Date(f+'T00:00:00'),h=new Date();if(isNaN(n))return null;let a=h.getFullYear()-n.getFullYear();if(h.getMonth()<n.getMonth()||(h.getMonth()==n.getMonth()&&h.getDate()<n.getDate()))a--;return a>=0?a:null}
function rolLine(u){if(!u)return '';switch(u.rol){case 'admin':return 'Administración del sistema';case 'medico':return 'Médico · '+(u.especialidad||'Medicina');case 'quimico':return 'Químico · Laboratorio clínico';case 'recepcion':return 'Recepción · Admisión';default:return u.rol||''}}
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
$('#navOrd').onclick=()=>verVista('ordenes');
$('#navReg').onclick=()=>verVista('registro');
function bump(){clearTimeout(idle);idle=setTimeout(()=>{toast('Sesión cerrada por inactividad');setTimeout(logout,1500)},15*60e3)}
['click','keydown'].forEach(e=>addEventListener(e,()=>T&&bump()));
async function start(){if(!T)return;$('#login').hidden=true;$('#app').hidden=false;
 $('#whoName').textContent=U.nombre;$('#whoRol').textContent=rolLine(U);
 fechaLinea();
 $('#audBtn').hidden=$('#usrBtn').hidden=!can('admin');$('#nuevo').hidden=!can('admin','medico','recepcion');bump();
 CAT=await api('/catalogo');
 const areas=[...new Set(Object.values(CAT.paquetes).map(p=>p.area))].sort();
 $('#fArea').innerHTML='<option value="">Todas</option>'+areas.map(a=>`<option>${esc(a)}</option>`).join('');
 load();conectar();armRefresh()}
function conectar(){try{ws=new WebSocket(`${location.protocol=='https:'?'wss':'ws'}://${location.host}/ws/alertas?token=${T}`)}catch(e){wsOk=false;indAuto();armRefresh();reintentar();return}
 ws.onopen=()=>{wsOk=true;$('#liveInd').className='live';$('#liveTxt').textContent='En vivo';armRefresh()};
 ws.onclose=ws.onerror=()=>{wsOk=false;indAuto();armRefresh();reintentar()};
 ws.onmessage=e=>{const a=JSON.parse(e.data);toast(`⚠ ${a.mensaje} — ${a.paciente} (${a.folio})`);refrescarVista()}}
function indAuto(){const i=$('#liveInd');if(i){i.className='live auto';$('#liveTxt').textContent='Actualización automática'}}
function reintentar(){clearTimeout(reTimer);if(T)reTimer=setTimeout(conectar,10000)}
function armRefresh(){clearInterval(refInt);refInt=setInterval(refrescarVista,wsOk?30000:15000)}
function recibida(x){const d=new Date(x.creado),mins=Math.max(0,Math.round((Date.now()-d)/6e4));
 const rel=mins<1?'ahora':mins<60?`hace ${mins} min`:mins<1440?`hace ${Math.floor(mins/60)} h${mins%60?' '+mins%60+' min':''}`:`hace ${Math.floor(mins/1440)} d`;
 const tarde=x.prioridad=='Urgente'&&!['Entregada','Cancelada'].includes(x.estado)&&mins>=120;
 return `${d.toLocaleDateString('es-MX',{day:'2-digit',month:'short'})} ${d.toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit'})}<br>${tarde?`<span class="tag p-urgente">⚠ ${rel}</span>`:`<span class="mut">${rel}</span>`}`}
async function load(){if(!O.length)$('#tb').innerHTML='<tr><td colspan="7" class="empty">Cargando órdenes…</td></tr>';
 if(HOY)$('#fDia').value=hoyISO(); /* «Hoy» siempre es el día en curso, también tras medianoche */
 fechaLinea();
 try{const p=new URLSearchParams({q:$('#q').value,prioridad:$('#fPri').value,area:$('#fArea').value,dia:$('#fDia').value,hechas:$('#fHechas').value});
 if(F)p.set('estado',F);
 const [d,s]=await Promise.all([api('/ordenes?'+p),api('/stats')]);
 O=d.ordenes;
 $('#kpis').innerHTML=`<button class="kpi ${F?'':'on'}" data-f=""><span>Todas</span><b>${s.total}</b></button>`+ESTADOS.filter(x=>x!='Cancelada').map(x=>`<button class="kpi ${F==x?'on':''}" data-f="${x}"><span>${x}</span><b>${s.estados[x]||0}</b></button>`).join('');
 document.querySelectorAll('[data-f]').forEach(b=>b.onclick=()=>{F=b.dataset.f;PG=1;load()});
 const bh=$('#fHoy');bh.textContent=`Hoy · ${s.hoy??0}`;bh.classList.toggle('on',HOY);bh.setAttribute('aria-pressed',HOY);
 const vistaPrincipal=!$('#q').value&&!F&&!$('#fDia').value&&!$('#fHechas').value;
 $('#contador').innerHTML=`${O.length} ${O.length==1?'orden':'órdenes'}${d.entregadas?` · ${d.entregadas} entregada${d.entregadas>1?'s':''}`:''}`+
  (vistaPrincipal&&d.pendientes_anteriores?` · <b>${d.pendientes_anteriores} pendiente${d.pendientes_anteriores>1?'s':''} de días anteriores</b>`:'');
 if(O.length)render();else{$('#tb').innerHTML='<tr><td colspan="7" class="empty">No hay órdenes con este filtro. Crea una con “Nueva orden” o limpia los filtros.</td></tr>';$('#pgInfo').textContent='Sin resultados';$('#pgPrev').disabled=$('#pgNext').disabled=true}
 }catch(e){if(!O.length)$('#tb').innerHTML='<tr><td colspan="7" class="empty">No se pudieron cargar las órdenes. <button class="btn sm sec" onclick="load()">Reintentar</button></td></tr>';toast('No se pudieron cargar las órdenes: '+e.message)}}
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
['fPri','fArea','fHechas'].forEach(i=>$('#'+i).onchange=()=>{PG=1;load()});
$('#fDia').onchange=()=>{HOY=$('#fDia').value===hoyISO();DIA_PREV='';PG=1;load()};
$('#fHoy').onclick=()=>{if(!HOY){DIA_PREV=$('#fDia').value;HOY=true;$('#fDia').value=hoyISO()}else{HOY=false;$('#fDia').value=DIA_PREV;DIA_PREV=''}PG=1;load()};
$('#limpiar').onclick=()=>{$('#q').value='';$('#fPri').value='';$('#fArea').value='';$('#fDia').value='';$('#fHechas').value='';F='';HOY=false;DIA_PREV='';PG=1;load()};
$('#pgPrev').onclick=()=>{if(PG>1){PG--;render()}};
$('#pgNext').onclick=()=>{PG++;render()};
$('#q').oninput=()=>{clearTimeout(window.dq);window.dq=setTimeout(()=>{PG=1;load()},300)};
function cerrar(){$('#dlg').close()}
async function act(fn,msg){if(act.busy)return;act.busy=true;try{await fn();toast(msg,1);cerrar();refrescarVista()}catch(e){toast(e.message)}finally{act.busy=false}}
function del(id){const x=O.find(o=>o.id==id);if(!x)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Eliminar orden</h2><p>¿Eliminar la orden <b>${esc(x.folio)}</b> de ${esc(x.paciente)}?<br><span class="mut">Quedará registrada en la bitácora y su folio no se reutiliza.</span></p>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Cancelar</button><button class="btn red" id="delOk">Eliminar</button></div>`;
 $('#delOk').onclick=()=>act(()=>api('/ordenes/'+id,{method:'DELETE'}),'Orden eliminada');
 $('#dlg').showModal()}
function cancelarDlg(id){const x=O.find(o=>o.id==id);if(!x)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Cancelar orden ${esc(x.folio)}</h2>
 <p>La orden quedará <b>Cancelada</b> y su folio <b>${esc(x.folio)}</b> no se reutilizará.</p>
 <label for="c_m">Motivo de cancelación *</label><textarea id="c_m" rows="2" placeholder="Ej. Orden duplicada, paciente dado de alta…"></textarea>
 <div class="foot"><button class="btn sec" onclick="cerrar()">Volver</button><button class="btn red" id="cOk">Cancelar orden</button></div>`;
 $('#cOk').onclick=()=>{const m=$('#c_m').value.trim();if(m.length<3)return toast('Escribe el motivo de cancelación');
  act(()=>api(`/ordenes/${id}/cancelar`,{method:'POST',body:JSON.stringify({motivo:m})}),'Orden cancelada')};
 $('#dlg').showModal()}
function confirmarEntrega(id){const x=O.find(o=>o.id==id);if(!x)return;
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
function formOrden(id,opts={}){const orig=opts.correccionDe?O.find(o=>o.id==opts.correccionDe):null;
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
async function res(id){let x=O.find(o=>o.id==id);if(!x)return;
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
  try{await guardar(false);toast('Resultados guardados',1);await refrescarOrden(id);refrescarVista()}
  catch(e){if(e.detail&&e.detail.codigo=='confirmar'){
    if(confirm(e.detail.mensaje+':\n'+e.detail.lineas.map(l=>`${l.nombre} = ${l.valor}`).join('\n')+'\n¿Guardar de todos modos?')){
     try{await guardar(true);toast('Resultados guardados',1);await refrescarOrden(id);refrescarVista()}catch(e2){toast(e2.message)}}
   }else toast(e.message)}};
 if($('#se'))$('#se').onclick=()=>confirmarEntrega(id);
 if(!$('#dlg').open)$('#dlg').showModal();
 try{const h=await api(`/ordenes/${id}/historial`);
  const t=Object.entries(h.series).filter(([k,s])=>s.length>1).map(([k,s])=>{
   const l=x.lineas.find(y=>y.nombre==k),last=s[s.length-1];
   return `<div style="margin-top:10px"><b>${esc(k)}</b> <span class="mut">${s.length} resultados · ${esc(l?.unidad||'')}</span><br><span class="mut">Último: <b>${last.valor} ${esc(l?.unidad||'')}</b> · ${new Date(last.fecha).toLocaleDateString('es-MX')}</span>${spark(s,l)}</div>`}).join('');
  if(t)$('#hist').innerHTML=`<h3 style="margin:16px 0 0">Tendencia del paciente</h3>${t}`}catch(e){}}
async function refrescarOrden(id){const d=await api('/ordenes?q='+encodeURIComponent((O.find(o=>o.id==id)||{}).folio||''));
 const nueva=d.ordenes.find(o=>o.id==id);if(!nueva)return;
 const i=O.findIndex(o=>o.id==id);if(i>=0)O[i]=nueva;else O.unshift(nueva);res(id)}
function noRealizadaDlg(ordenId,lineaId){const x=O.find(o=>o.id==ordenId);
 const l=x?.lineas.find(y=>y.id==lineaId);if(!l)return;
 $('#dlg').innerHTML=`<h2 style="margin:0">Análisis no realizado</h2>
 <p><b>${esc(l.nombre)}</b> · ${esc(x.folio)}<br><span class="mut">El motivo queda registrado en la bitácora y en el documento de resultados.</span></p>
 <label for="nr_m">Motivo *</label><select id="nr_m"><option>Muestra insuficiente</option><option>Hemolizada</option><option>Rechazada</option><option>Otro</option></select>
 <label for="nr_t">Detalle (obligatorio si el motivo es «Otro»)</label><input id="nr_t" placeholder="Ej. Muestra coagulada, tubo roto…">
 <div class="foot"><button class="btn sec" onclick="res(${ordenId})">Volver</button><button class="btn" id="nrOk">Marcar no realizada</button></div>`;
 $('#nrOk').onclick=async()=>{const motivo=$('#nr_m').value,texto=$('#nr_t').value.trim();
  if(motivo=='Otro'&&texto.length<3)return toast('El motivo «Otro» exige un texto que lo explique');
  try{await api(`/ordenes/${ordenId}/lineas/${lineaId}/no-realizada`,{method:'POST',body:JSON.stringify({motivo,motivo_texto:texto})});
   toast('Análisis marcado como no realizado',1);await refrescarOrden(ordenId);refrescarVista()}catch(e){toast(e.message)}};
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
$('#audBtn').onclick=()=>verVista('bitacora');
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

/* ---------- Vistas: Órdenes / Registro / Bitácora ---------- */
let VISTA='ordenes';
const REG={periodo:'semana',fecha:null,estado:'',prioridad:'',area:'',medico:'',q:'',abiertos:new Set(),datos:null,stats:null,montado:false,seq:0};
const BIT={periodo:'semana',fecha:null,usuario:'',accion:'',q:'',abiertos:new Set(),datos:null,montado:false,seq:0};
const EDOT2={'Pendiente':'d-pendiente','En proceso':'d-proceso','Hecha':'d-hecha','Entregada':'d-entregada','Cancelada':'d-cancelada'};
const ECOLOR={'Pendiente':'#94a3b8','En proceso':'#f59e0b','Hecha':'#2563eb','Entregada':'#0e7c86','Cancelada':'#dc2626'};
function verVista(v){VISTA=v;
 document.querySelectorAll('#side .nav-it').forEach(n=>n.classList.remove('on'));
 ({ordenes:$('#navOrd'),registro:$('#navReg'),bitacora:$('#audBtn')}[v]).classList.add('on');
 $('#vistaOrdenes').hidden=v!='ordenes';$('#vistaRegistro').hidden=v!='registro';$('#vistaBitacora').hidden=v!='bitacora';
 $('#tituloVista').textContent={ordenes:'Órdenes de laboratorio',registro:'Registro de órdenes',bitacora:'Bitácora de auditoría'}[v];
 $('#q').hidden=$('#nuevo').hidden=v!='ordenes';
 $('#btnExportar').hidden=!(v=='registro'&&can('admin'));
 scrollTo({top:0});fechaLinea();
 if(v=='ordenes')load();else if(v=='registro')cargarRegistro();else cargarBitacora()}
function refrescarVista(){if(VISTA=='registro')cargarRegistro(true);else if(VISTA=='bitacora')cargarBitacora(true);else load()}
function periodoHtml(pref){return `<div class="periodo">
 <div class="seg" role="tablist" aria-label="Periodo">${[['dia','Día'],['semana','Semana'],['mes','Mes'],['ano','Año']].map(([v,t])=>`<button data-per="${v}" role="tab">${t}</button>`).join('')}</div>
 <div class="pnav"><button class="flecha" data-nav="-1" title="Periodo anterior" aria-label="Periodo anterior">‹</button>
 <span class="plabel" id="${pref}Etiqueta"></span>
 <button class="flecha" data-nav="1" title="Periodo siguiente" aria-label="Periodo siguiente">›</button></div>
 <div class="sp"></div><button class="btn sm sec" data-hoy>Ir a hoy</button></div>`}
function moverFecha(state,dir){const f=new Date((state.fecha||hoyISO())+'T12:00:00');
 if(state.periodo=='dia')f.setDate(f.getDate()+dir);
 else if(state.periodo=='semana')f.setDate(f.getDate()+7*dir);
 else if(state.periodo=='mes'){f.setDate(1);f.setMonth(f.getMonth()+dir)}
 else f.setFullYear(f.getFullYear()+dir);
 state.fecha=f.toISOString().slice(0,10)}
function wirePeriodo(cont,state,cargar){
 cont.querySelectorAll('[data-per]').forEach(b=>b.onclick=()=>{state.periodo=b.dataset.per;cargar()});
 cont.querySelectorAll('[data-nav]').forEach(b=>b.onclick=()=>{moverFecha(state,+b.dataset.nav);cargar()});
 cont.querySelector('[data-hoy]').onclick=()=>{state.fecha=null;cargar()}}
function pintarPeriodo(cont,state,datos,pref){
 cont.querySelectorAll('[data-per]').forEach(b=>{b.classList.toggle('on',b.dataset.per==state.periodo);b.setAttribute('aria-selected',b.dataset.per==state.periodo)});
 $('#'+pref+'Etiqueta').textContent=datos.etiqueta;
 cont.querySelector('[data-nav="1"]').disabled=datos.hasta>=hoyISO()}
function kpiCard(titulo,valor,small){return `<div class="kpi"><span>${titulo}</span><b>${valor}</b><small>${small}</small></div>`}
function grupoHtml(state,g,sub,filasHtml,chipHoy){
 const abierto=state.abiertos.has(g.clave);
 return `<section class="grupo"><button class="g-head" aria-expanded="${abierto}" data-grupo="${esc(g.clave)}">
  <span class="chev">${abierto?'▾':'▸'}</span><span class="g-fecha">${esc(g.etiqueta)}</span>${chipHoy&&g.es_actual?'<span class="hoy-chip">Hoy</span>':''}
  <span class="g-sub">${sub}</span><span class="sp"></span>
  ${g.pct_entregadas!=null?`<span class="g-prog"><span class="g-bar"><div style="width:${g.pct_entregadas}%"></div></span>${g.pct_entregadas}% entregadas</span>`:''}
 </button>${abierto?filasHtml:''}</section>`}
function truncadoHtml(g){return g.truncado?`<p class="contador" style="padding:10px 13px">Mostrando las primeras ${g.filas.length} de ${g.total_filas} — usa los filtros para acotar.</p>`:''}
async function abrirOrdenFolio(folio){try{const d=await api('/ordenes?q='+encodeURIComponent(folio));
 const x=d.ordenes.find(o=>o.folio==folio);if(!x)return toast('Orden no encontrada');
 const i=O.findIndex(o=>o.id==x.id);if(i>=0)O[i]=x;else O.unshift(x);res(x.id)}catch(e){toast(e.message)}}
function wireGrupos(cont,state,recargarGrupo){
 cont.querySelectorAll('[data-grupo]').forEach(b=>b.onclick=async()=>{
  const clave=b.dataset.grupo;
  if(state.abiertos.has(clave)){state.abiertos.delete(clave);recargarGrupo();return}
  state.abiertos.add(clave);
  const g=state.datos.grupos.find(x=>x.clave==clave);
  if(g&&g.filas===null){try{await recargarGrupo(clave)}catch(e){toast(e.message);return}}
  recargarGrupo()})}
/* ---------- Registro ---------- */
function montarRegistro(){if(REG.montado)return;REG.montado=true;
 $('#vistaRegistro').innerHTML=periodoHtml('reg')+`
 <div class="kpis reg" id="regKpis"></div>
 <div class="card"><div class="filters">
  <label for="regEstado">Estado</label><select id="regEstado"><option value="">Todos</option>${ESTADOS.map(e=>`<option>${e}</option>`).join('')}</select>
  <label for="regPri">Prioridad</label><select id="regPri"><option value="">Todas</option><option>Urgente</option><option>Rutina</option></select>
  <label for="regArea">Área</label><select id="regArea"><option value="">Todas</option></select>
  <label for="regMed">Médico</label><select id="regMed"><option value="">Todos</option></select>
  <input class="buscar" id="regQ" type="search" placeholder="🔎 Buscar folio, paciente o NSS…" aria-label="Buscar en el registro">
  <button class="btn sm sec" id="regLimpiar">Limpiar filtros</button>
 </div></div>
 <div id="regCharts"></div>
 <div class="card"><div class="card-tit"><h2>Detalle del periodo</h2><span class="mut" id="regDetalleSub"></span></div><div id="regGrupos"></div></div>`;
 wirePeriodo($('#vistaRegistro .periodo'),REG,()=>cargarRegistro());
 ['regEstado','regPri','regArea','regMed'].forEach(id=>$('#'+id).onchange=()=>{
  REG.estado=$('#regEstado').value;REG.prioridad=$('#regPri').value;
  REG.area=$('#regArea').value;REG.medico=$('#regMed').value;cargarRegistro()});
 $('#regQ').oninput=()=>{clearTimeout(window.dqr);window.dqr=setTimeout(()=>{REG.q=$('#regQ').value;cargarRegistro()},300)};
 $('#regLimpiar').onclick=()=>{Object.assign(REG,{estado:'',prioridad:'',area:'',medico:'',q:''});
  ['regEstado','regPri','regArea','regMed'].forEach(id=>$('#'+id).value='');$('#regQ').value='';cargarRegistro()}}
function regParams(grupo){const p=new URLSearchParams({periodo:REG.periodo,fecha:REG.fecha||hoyISO(),
 estado:REG.estado,prioridad:REG.prioridad,area:REG.area,medico:REG.medico,q:REG.q});
 if(grupo)p.set('grupo',grupo);return p}
async function cargarRegistro(silencioso){
 montarRegistro();const seq=++REG.seq;
 try{const [d,s]=await Promise.all([api('/registro?'+regParams()),
   can('admin')?api('/registro/stats?'+regParams()):Promise.resolve(null)]);
  if(seq!=REG.seq)return;
  REG.datos=d;REG.stats=s;
  if(!silencioso||!REG.abiertos.size)REG.abiertos=new Set(d.grupo_abierto?[d.grupo_abierto]:[]);
  pintarPeriodo($('#vistaRegistro .periodo'),REG,d,'reg');
  pintarRegKpis(d);pintarRegFiltros(d);pintarRegCharts(s,d);pintarRegGrupos();
 }catch(e){if(!silencioso)toast('No se pudo cargar el registro: '+e.message)}}
function pintarRegKpis(d){const r=d.resumen;
 const meses=+d.desde.slice(0,4)==+hoyISO().slice(0,4)?+hoyISO().slice(5,7):12;
 const prom=REG.periodo=='dia'?'órdenes de hoy':REG.periodo=='ano'
  ?`promedio de ${(r.ordenes/meses).toFixed(1)} por mes`:`promedio de ${r.promedio_dia} por día`;
 $('#regKpis').innerHTML=
  kpiCard('Órdenes del periodo',r.ordenes,prom)+
  kpiCard('Entregadas',r.entregadas,`<b>${r.pct_entregadas}%</b> del periodo`)+
  kpiCard('Por entregar',r.por_entregar,r.hechas?`${r.hechas} hecha${r.hechas>1?'s':''}, lista${r.hechas>1?'s':''} para entregar`:'ninguna lista aún')+
  kpiCard('Urgentes',r.urgentes,`${r.pct_urgentes}% del periodo`)+
  kpiCard('Estudios solicitados',r.estudios,`${r.estudios_por_orden} por orden`)}
function pintarRegFiltros(d){
 const llena=(id,vals,todos,actual)=>{const el=$('#'+id);
  el.innerHTML=`<option value="">${todos}</option>`+vals.map(v=>`<option ${v==actual?'selected':''}>${esc(v)}</option>`).join('');
  el.value=actual};
 llena('regArea',d.filtros.areas,'Todas',REG.area);
 llena('regMed',d.filtros.medicos,'Todos',REG.medico)}
function filaRegistro(f){const resumen=f.analisis.slice(0,3).join(' · ')+(f.analisis.length>3?` +${f.analisis.length-3}`:'');
 return `<div class="fila" data-folio="${esc(f.folio)}" title="Ver orden ${esc(f.folio)}">
  <span class="hora">${f.hora}</span>
  <div class="who"><span class="av2" style="background:${avColor(f.paciente)}">${esc(iniciales(f.paciente))}</span>
   <div class="pac"><b>${esc(f.paciente)}</b><small>${esc(f.edad)}${f.edad&&f.sexo?' · ':''}${esc(f.sexo||'')}</small></div></div>
  <span class="folio">${esc(f.folio)}${f.estado=='Entregada'?' 🔒':''}</span>
  <div class="ana"><b>${esc(resumen)}</b><small>${esc(f.areas.join(' · '))}</small></div>
  <div class="med">${esc(f.medico)}${f.servicio?`<small>${esc(f.servicio)}</small>`:''}</div>
  <span><span class="tag ${f.prioridad=='Urgente'?'p-urgente':'p-rutina'}">${f.prioridad}</span></span>
  <div class="est"><span class="st"><i class="${EDOT2[f.estado]||'d-pendiente'}"></i>${f.estado}</span>
   <small>${f.estado=='Entregada'&&f.entregada_hora?'Entregada '+f.entregada_hora:f.progreso[0]+'/'+f.progreso[1]+' resueltas'}</small></div></div>`}
function pintarRegGrupos(){const d=REG.datos;if(!d)return;
 const unidad={dia:'turnos',semana:'días',mes:'semanas',ano:'meses'}[REG.periodo];
 $('#regDetalleSub').textContent=`${d.resumen.ordenes} órdenes · ${d.grupos.length} ${unidad} con registro · del más reciente al más antiguo`;
 $('#regGrupos').innerHTML=d.grupos.length?d.grupos.map(g=>{
  const sub=`${g.ordenes} ${g.ordenes==1?'orden':'órdenes'} · ${g.entregadas} entregada${g.entregadas==1?'':'s'}${g.urgentes?` · <span class="urg">${g.urgentes} urgente${g.urgentes==1?'':'s'}</span>`:''} · ${g.estudios} estudio${g.estudios==1?'':'s'}`;
  const filas=(g.filas||[]).map(filaRegistro).join('')+truncadoHtml(g);
  return grupoHtml(REG,g,sub,filas,REG.periodo=='semana')}).join('')
  :'<p class="empty">Sin órdenes en este periodo con estos filtros.</p>';
 wireGrupos($('#regGrupos'),REG,async clave=>{
  if(clave){const d2=await api('/registro?'+regParams(clave));
   const g2=d2.grupos.find(x=>x.clave==clave),g=REG.datos.grupos.find(x=>x.clave==clave);
   if(g&&g2){g.filas=g2.filas;g.truncado=g2.truncado}}
  pintarRegGrupos()});
 document.querySelectorAll('#regGrupos .fila').forEach(el=>el.onclick=()=>abrirOrdenFolio(el.dataset.folio))}
function hbarHtml(items,teal){const max=Math.max(1,...items.map(i=>i.valor));
 return items.length?items.map(i=>`<div class="hbar ${teal?'teal':''}"><span class="nom">${esc(i.nombre)}</span>
  <span class="val">${i.valor} <small>· ${i.pct}%</small></span>
  <div class="track"><div style="width:${Math.round(100*i.valor/max)}%"></div></div></div>`).join('')
  :'<p class="empty">Sin datos en el periodo.</p>'}
function pintarRegCharts(s,d){const cont=$('#regCharts');
 if(!s){cont.innerHTML='';return}
 const max=Math.max(1,...s.barras.map(b=>b.total)),muchas=s.barras.length>12;
 const lineas=[0,.25,.5,.75,1].map(fr=>`<div class="gridline" style="bottom:${fr*150}px"><span>${Math.round(max*fr)}</span></div>`).join('');
 const ORDEN_SEG=['Entregada','Hecha','En proceso','Pendiente','Cancelada'];
 const cols=s.barras.map(b=>{const h=b.total?Math.max(3,Math.round(150*b.total/max)):0;
  const seg=e=>{const n=b.estados[e]||0;
   return n?`<div style="height:${100*n/b.total}%;background:${ECOLOR[e]}" title="${e}: ${n}"></div>`:''};
  return `<div class="col ${b.futuro?'futuro':''}"><span class="tot">${b.futuro&&!b.total?'·':b.total}</span>
   <div class="pila" style="height:${h}px">${ORDEN_SEG.map(seg).join('')}</div></div>`}).join('');
 const eje=s.barras.map((b,i)=>`<div class="${b.es_actual?'eshoy':''}">${muchas&&i%3?'<b style="visibility:hidden">00</b>':`<b>${esc(b.etiqueta)}</b>`}${b.sub?'<br>'+esc(b.sub):''}</div>`).join('');
 const C=2*Math.PI*62;let off=0;
 const arcos=s.por_estado.map(e=>{const len=C*e.pct/100;
  const arc=`<circle cx="74" cy="74" r="62" fill="none" stroke="${ECOLOR[e.estado]}" stroke-width="19" stroke-dasharray="${len} ${C-len}" stroke-dashoffset="${-off}"><title>${e.estado}: ${e.ordenes}</title></circle>`;
  off+=len;return arc}).join('');
 cont.innerHTML=`<div class="grid2">
 <div class="card"><div class="card-tit"><h2>${esc(s.barras_titulo)}</h2><span class="mut">por estado</span></div>
  <div class="chart"><div class="barras ${muchas?'muchas':''}">${lineas}${cols}</div>
  <div class="eje ${muchas?'muchas':''}">${eje}</div></div>
  <div class="leyenda">${['Pendiente','En proceso','Hecha','Entregada','Cancelada'].map(e=>`<span><i style="background:${ECOLOR[e]}"></i>${e}</span>`).join('')}</div></div>
 <div class="card"><div class="card-tit"><h2>Análisis más solicitados</h2><span class="mut">estudios en el periodo</span></div>
  <div style="padding:4px 0 12px">${hbarHtml(s.top_analisis.map(a=>({nombre:a.nombre,valor:a.estudios,pct:a.pct})))}</div></div></div>
 <div class="grid3">
 <div class="card"><div class="card-tit"><h2>Por área</h2><span class="mut">estudios</span></div>
  <div style="padding:4px 0 12px">${hbarHtml(s.por_area.map(a=>({nombre:a.area,valor:a.estudios,pct:a.pct})),true)}</div></div>
 <div class="card"><div class="card-tit"><h2>Por estado</h2><span class="mut">al cierre del periodo</span></div>
  <div class="donut-wrap"><div class="donut"><svg width="148" height="148" viewBox="0 0 148 148">${arcos}</svg>
  <div class="centro"><b>${d.resumen.ordenes}</b><span>órdenes</span></div></div>
  <div class="dley">${s.por_estado.map(e=>`<div><i style="background:${ECOLOR[e.estado]}"></i>${e.estado}<b>${e.ordenes}</b><small>${e.pct}%</small></div>`).join('')||'<span class="mut">Sin órdenes.</span>'}</div></div></div>
 <div class="card"><div class="card-tit"><h2>Por servicio solicitante</h2><span class="mut">órdenes</span></div>
  <div style="padding:4px 0 12px">${hbarHtml(s.por_servicio.map(a=>({nombre:a.servicio,valor:a.ordenes,pct:a.pct})))}</div></div></div>`}
$('#btnExportar').onclick=async()=>{try{const a=document.createElement('a');
 a.href=URL.createObjectURL(await blob('/api/registro/exportar?'+regParams()));
 a.download=`registro-${REG.periodo}-${REG.fecha||hoyISO()}.csv`;a.click();
 toast('Periodo exportado en CSV',1)}catch(e){toast(e.message)}};
/* ---------- Bitácora ---------- */
function montarBitacora(){if(BIT.montado)return;BIT.montado=true;
 $('#vistaBitacora').innerHTML=periodoHtml('bit')+`
 <div class="kpis reg" id="bitKpis"></div>
 <div class="card"><div class="filters">
  <label for="bitUsuario">Usuario</label><select id="bitUsuario"><option value="">Todos</option></select>
  <label for="bitAccion">Acción</label><select id="bitAccion"><option value="">Todas</option></select>
  <input class="buscar" id="bitQ" type="search" placeholder="🔎 Buscar folio, usuario, acción o motivo…" aria-label="Buscar en la bitácora">
  <button class="btn sm sec" id="bitLimpiar">Limpiar filtros</button>
 </div></div>
 <div class="card"><div class="card-tit"><h2>Eventos del periodo</h2><span class="mut" id="bitDetalleSub"></span></div><div id="bitGrupos"></div></div>`;
 wirePeriodo($('#vistaBitacora .periodo'),BIT,()=>cargarBitacora());
 ['bitUsuario','bitAccion'].forEach(id=>$('#'+id).onchange=()=>{
  BIT.usuario=$('#bitUsuario').value;BIT.accion=$('#bitAccion').value;cargarBitacora()});
 $('#bitQ').oninput=()=>{clearTimeout(window.dqb);window.dqb=setTimeout(()=>{BIT.q=$('#bitQ').value;cargarBitacora()},300)};
 $('#bitLimpiar').onclick=()=>{Object.assign(BIT,{usuario:'',accion:'',q:''});
  $('#bitUsuario').value='';$('#bitAccion').value='';$('#bitQ').value='';cargarBitacora()}}
function bitParams(grupo){const p=new URLSearchParams({periodo:BIT.periodo,fecha:BIT.fecha||hoyISO(),
 usuario:BIT.usuario,accion:BIT.accion,q:BIT.q});
 if(grupo)p.set('grupo',grupo);return p}
async function cargarBitacora(silencioso){
 montarBitacora();const seq=++BIT.seq;
 try{const d=await api('/auditoria?'+bitParams());
  if(seq!=BIT.seq)return;
  BIT.datos=d;
  if(!silencioso||!BIT.abiertos.size)BIT.abiertos=new Set(d.grupo_abierto?[d.grupo_abierto]:[]);
  pintarPeriodo($('#vistaBitacora .periodo'),BIT,d,'bit');
  const r=d.resumen;
  $('#bitKpis').innerHTML=
   kpiCard('Eventos del periodo',r.eventos,'registro completo, sin borrado')+
   kpiCard('Órdenes creadas',r.creadas,'altas en el periodo')+
   kpiCard('Capturas',r.capturas,'resultados y no realizados')+
   kpiCard('Entregas',r.entregas,'órdenes entregadas')+
   kpiCard('Cancelaciones y correcciones',r.cancelaciones+r.correcciones,
     `${r.cancelaciones} cancelaciones · ${r.correcciones} correcciones`);
  const llena=(id,opciones,actual)=>{const el=$('#'+id);
   el.innerHTML=opciones;el.value=actual};
  llena('bitUsuario','<option value="">Todos</option>'+d.filtros.usuarios.map(u=>`<option ${u==BIT.usuario?'selected':''}>${esc(u)}</option>`).join(''),BIT.usuario);
  llena('bitAccion','<option value="">Todas</option>'+d.filtros.acciones.map(a=>`<option value="${esc(a.accion)}" ${a.accion==BIT.accion?'selected':''}>${esc(a.accion)} (${a.eventos})</option>`).join(''),BIT.accion);
  pintarBitGrupos();
 }catch(e){if(!silencioso)toast('No se pudo cargar la bitácora: '+e.message)}}
function accionClase(a){
 if(a=='Orden creada')return 'ac-creada';
 if(a=='Orden entregada')return 'ac-entrega';
 if(a=='Orden cancelada'||a=='Orden eliminada')return 'ac-cancela';
 if(a=='Resultado capturado'||a=='Análisis no realizado'||a=='Resultados HL7 recibidos')return 'ac-captura';
 if(a.includes('corrección')||a.includes('Solicitante'))return 'ac-correccion';
 if(a=='Alerta crítica acusada')return 'ac-acuse';
 if(a.startsWith('Login'))return 'ac-login';
 return 'ac-otra'}
function filaBitacora(f){return `<div class="fila bit" ${f.folio?`data-folio="${esc(f.folio)}" title="Ver orden ${esc(f.folio)}"`:''}>
 <span class="hora">${f.hora}</span><span class="usr">${esc(f.usuario)}</span>
 <span><span class="tag ${accionClase(f.accion)}">${esc(f.accion)}</span></span>
 <span class="folio">${esc(f.folio||'—')}</span>
 <span class="det">${esc(f.detalle||'')}</span></div>`}
function pintarBitGrupos(){const d=BIT.datos;if(!d)return;
 $('#bitDetalleSub').textContent=`${d.resumen.eventos} eventos · del más reciente al más antiguo · conservación indefinida`;
 $('#bitGrupos').innerHTML=d.grupos.length?d.grupos.map(g=>{
  const filas=(g.filas||[]).map(filaBitacora).join('')+truncadoHtml(g);
  return grupoHtml(BIT,g,`${g.eventos} evento${g.eventos==1?'':'s'}`,filas,BIT.periodo=='semana')}).join('')
  :'<p class="empty">Sin eventos en este periodo con estos filtros.</p>';
 wireGrupos($('#bitGrupos'),BIT,async clave=>{
  if(clave){const d2=await api('/auditoria?'+bitParams(clave));
   const g2=d2.grupos.find(x=>x.clave==clave),g=BIT.datos.grupos.find(x=>x.clave==clave);
   if(g&&g2){g.filas=g2.filas;g.truncado=g2.truncado}}
  pintarBitGrupos()});
 document.querySelectorAll('#bitGrupos .fila[data-folio]').forEach(el=>el.onclick=()=>abrirOrdenFolio(el.dataset.folio))}
