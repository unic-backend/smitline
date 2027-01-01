import { senegalDialUri } from './sim-dial.mjs';
const $ = (id) => document.getElementById(id);
let token = '', selected = null, fingerprint = null, generation = 0, polling = false;
const statusNames = {queued:'En attente',connecting:'Connexion',ringing:'Sonnerie',waiting:'Attente',in_progress:'En cours',summarizing:'Résumé',completed:'Terminé',failed:'Échec',canceled:'Annulé'};
const active = new Set(['queued','connecting','ringing','waiting','in_progress']);
function status(id, message) { $(id).textContent = message; }
function signOut() {
  generation++; token = ''; selected = null; fingerprint = null; $('login-form').reset();
  $('dashboard').hidden = true; $('login').hidden = false; $('logout').hidden = true;
  $('detail').hidden = true; $('calls').replaceChildren(); $('transcript').replaceChildren();
  $('provider').replaceChildren(); $('profile').textContent = ''; $('profile').hidden = true; $('sync').hidden = true;
  $('dial-form').reset(); $('sim-form').reset(); $('cloud-dial').hidden = true; $('instruction-form').reset();
  $('call-title').textContent = ''; $('call-objective').textContent = '';
  for (const id of ['sim-status','dial-status','list-status','action-status','profile-status']) status(id,'');
  status('connection','Connexion sécurisée');
}
async function api(path, data) {
  const response = await fetch('/mobile/api'+path,{method:data===undefined?'GET':'POST',headers:{Authorization:'Bearer '+token,...(data===undefined?{}:{'Content-Type':'application/json'})},body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'});
  const result = await response.json();
  if (response.status === 401) { signOut(); throw new Error('Clé incorrecte ou accès expiré.'); }
  if (!response.ok) throw new Error(result.error || 'Service indisponible.');
  return result;
}
function item(target,key,value) {
  const dt=document.createElement('dt'),dd=document.createElement('dd');
  dt.textContent=key;dd.textContent=value;target.append(dt,dd);
}
async function configuration() {
  const current = generation; const data=await api('/status'); if(current!==generation)return;
  const node=$('provider');node.replaceChildren();
  const simOnly = data.transport === 'android-sim';
  $('cloud-dial').hidden = simOnly;
  item(node,'Mode téléphonique',simOnly?'SIM Android (manuel uniquement)':'Cloud + option SIM manuelle');
  if(simOnly){item(node,'Audio IA sur SIM','Non disponible');return;}
  item(node,'Fournisseur',data.provider);
  for(const [label,key] of [['Identifiants fournisseur','providerCredentialsPresent'],['Numéro sortant','outboundNumberPresent'],['Numéro entrant','inboundNumberPresent'],['Réception activée','inboundEnabled'],['Téléphone propriétaire','ownerPhonePresent'],['Clé vocale','openaiKeyPresent']])item(node,label,data[key]?'Configuré':'À configurer');
}
async function loadDetail(id) {
  const current=generation;const data=await api('/calls/'+id);
  if(current!==generation||selected!==id)return;
  const call=data.call;$('detail').hidden=false;status('call-title',(call.to||'Numéro masqué')+' · '+(statusNames[call.status]||call.status));
  status('call-objective',call.objective||'');
  $('actions').hidden=!active.has(call.status);$('transfer').hidden=call.status!=='in_progress';$('instruction-form').hidden=call.status!=='in_progress';
  $('transcript').replaceChildren(...data.transcript.map(line=>{const el=document.createElement('li');el.textContent=(line.speaker==='agent'?'Assistant':'Interlocuteur')+' : '+(line.text||'');return el}));
}
async function refresh() {
  if(!token||polling)return;polling=true;const current=generation;
  try{
    const data=await api('/calls');if(current!==generation)return;
    $('calls').replaceChildren(...data.calls.map(call=>{const b=document.createElement('button');b.type='button';b.className='call-item';const name=document.createElement('span'),state=document.createElement('span');name.textContent=call.to||'Numéro masqué';state.textContent=statusNames[call.status]||call.status;b.append(name,state);b.onclick=()=>{selected=call.id;status('action-status','');$('instruction-form').reset();loadDetail(call.id).catch(e=>status('action-status',e.message))};return b}));
    status('list-status',data.calls.length?'':'Aucun appel.');
    if(selected)await loadDetail(selected);
  }catch(e){if(current===generation)status('list-status',e.message)}finally{polling=false}
}
$('login-form').onsubmit=async e=>{e.preventDefault();const button=e.currentTarget.querySelector('button');if(button.disabled)return;button.disabled=true;token=$('token').value.trim();$('token').value='';try{await configuration();$('login').hidden=true;$('dashboard').hidden=false;$('logout').hidden=false;status('connection','Connecté');await refresh()}catch(err){signOut();status('login-status',err.message)}finally{button.disabled=false}};
$('logout').onclick=signOut;
$('sim-form').onsubmit=e=>{e.preventDefault();if(!token)return;try{const uri=senegalDialUri($('sim-number').value);status('sim-status','Confirmez l’appel dans votre téléphone et choisissez Orange.');window.location.href=uri;}catch(err){status('sim-status',err.message)}};
$('dial-form').onsubmit=async e=>{e.preventDefault();const form=e.currentTarget,b=form.querySelector('button'),current=generation;if(b.disabled)return;b.disabled=true;status('dial-status','Demande en cours…');try{const data=await api('/calls',{to:$('number').value.trim(),objective:$('objective').value.trim(),maxMinutes:Number($('duration').value),confirmed:$('confirmed').checked});if(current!==generation)return;form.reset();selected=data.call.id;status('dial-status','Appel demandé.');await refresh()}catch(err){if(current===generation)status('dial-status',err.message+' Vérifiez la liste avant de réessayer.')}finally{b.disabled=false}};
async function action(kind,body){const id=selected,current=generation;if(!id)return;const b=kind==='instructions'?$('instruction-form').querySelector('button'):$(kind);if(b.disabled)return;b.disabled=true;status('action-status','Demande en cours…');try{const data=await api('/calls/'+id+'/'+kind,body);if(current!==generation||id!==selected)return;if(kind==='instructions') {status('action-status',data.delivered?'Consigne transmise.':'Consigne non reçue.');if(data.delivered)$('instruction-form').reset()}else if(kind==='transfer')status('action-status',data.transferred?'Appel transféré.':data.ringing?'Ton téléphone devrait sonner.':'Transfert non confirmé.');else status('action-status','Fin d’appel demandée.');await refresh()}catch(err){if(current===generation&&id===selected)status('action-status',err.message)}finally{b.disabled=false}}
$('transfer').onclick=()=>{if(confirm('Faire sonner le téléphone du propriétaire pour reprendre cet appel ?'))action('transfer',{confirmed:true})};
$('end').onclick=()=>{if(confirm('Terminer cet appel ?'))action('end',{confirmed:true})};
$('instruction-form').onsubmit=e=>{e.preventDefault();action('instructions',{text:$('instruction').value.trim(),silent:false})};
$('preview').onclick=async()=>{const b=$('preview'),current=generation;if(b.disabled)return;b.disabled=true;fingerprint=null;$('sync').hidden=true;$('profile').hidden=true;status('profile-status','Chargement…');try{const res=await api('/profile');if(current!==generation)return;fingerprint=res.fingerprint;$('profile').textContent=[res.profile.company,res.profile.specialty,res.profile.website].join('\n');$('profile').hidden=false;$('sync').hidden=false;status('profile-status','Vérifiez avant de confirmer.')}catch(err){if(current===generation)status('profile-status',err.message)}finally{b.disabled=false}};
$('sync').onclick=async()=>{const b=$('sync'),current=generation;if(b.disabled||!fingerprint||!confirm('Synchroniser uniquement cette fiche publique dans le profil vocal ?'))return;b.disabled=true;try{await api('/profile',{confirmed:true,fingerprint});if(current!==generation)return;status('profile-status','Fiche synchronisée.');fingerprint=null;b.hidden=true}catch(err){if(current===generation)status('profile-status',err.message)}finally{b.disabled=false}};
setInterval(()=>{if(!document.hidden)refresh()},2500);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
