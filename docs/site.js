'use strict';
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let records=[], selected=null, currentTex='';
function notification(s){const el=$('#toast');el.textContent=s;el.hidden=false;setTimeout(()=>el.hidden=true,3800)}
function show(item){selected=item;const e=window.LeanifyLatex.result(item),id=e.identifier,verify=e.verified;
  const parts=(Array.isArray(e.formulaParts)&&e.formulaParts.length?e.formulaParts:[{label:'Formal statement',math:e.formula}]);
  const math=`<div class="statement-parts">${parts.map(part=>`<div class="statement-part"><div class="part-label">${esc(part.label||'Statement')}</div><div class="formula math-scroll" role="region" tabindex="0" aria-label="Mathematical ${esc(part.label||'statement')}, horizontally scrollable if needed">\\[${esc(part.math)}\\]</div></div>`).join('')}</div>`;
  const outline=e.proofSteps.length?`<ol class="proof-outline">${e.proofSteps.map(step=>`<li>${esc(step.text)}${step.math?`<div class="formula math-scroll" role="region" tabindex="0" aria-label="Mathematical proof step, horizontally scrollable if needed">\\[${esc(step.math)}\\]</div>`:''}</li>`).join('')}</ol>`:'<p>No Lean proof steps are available yet.</p>';
  $('#detail').innerHTML=`<h3>${esc(id)}</h3><span class="badge ${verify?'':'warn'}">${verify?'Historically kernel verified':'Not verified'}</span>${item.demo?'<span class="badge warn">Included demonstration record</span>':''}<div class="label">ORIGINAL STATEMENT</div><p>${esc(e.informal)}</p><div class="label">MATHEMATICAL STATEMENT · FROM LEAN (DRAFT)</div>${math}<div class="label">READABLE PROOF OUTLINE · DRAFT</div>${outline}<div class="label">LEAN FORMAL STATEMENT</div><pre class="source">${esc(e.statement)}</pre><div class="label">EXACT LEAN PROOF</div><pre class="source">${esc(e.proof)}</pre><div class="detail-actions"><button class="smallbtn" id="copy-lean">Copy Lean</button><button class="smallbtn" id="copy-math" ${e.formula?'':'disabled'}>Copy formula</button><button class="smallbtn primary" id="download-tex">Download .tex</button></div><div class="note">${esc(e.verificationText)} The proof code, not the generated mathematical typesetting, is what the recorded verifier checked.</div><details><summary>Editable LaTeX document</summary><textarea id="tex-text" spellcheck="false"></textarea><div class="detail-actions"><button class="smallbtn" id="copy-tex">Copy document</button></div></details>`;
  const editor=$('#tex-text');editor.value=e.tex;
  $('#copy-lean').onclick=()=>copy(item.lean);
  $('#copy-math').onclick=()=>copy(e.formula);
  $('#copy-tex').onclick=()=>copy(editor.value);
  $('#download-tex').onclick=()=>{const blob=new Blob([editor.value],{type:'text/plain;charset=utf-8'}),url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=id+'.tex';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
  $$('#items .item').forEach(el=>el.classList.toggle('active',el.dataset.id===id));
  if(window.MathJax?.typesetPromise)window.MathJax.typesetPromise([$('#detail')]).catch(()=>{});
}
function $$(s){return [...document.querySelectorAll(s)]}
async function copy(s){try{await navigator.clipboard.writeText(s);notification('Copied to clipboard')}catch{notification('Clipboard blocked; select and copy the text manually')}}
(async()=>{try{
const r=await fetch('./data/experiments.json',{cache:'no-store'});if(!r.ok)throw Error('Experiment snapshot unavailable');const value=await r.json();if(!Array.isArray(value))throw Error('Invalid publication data');records=value;
$('#count').textContent=records.length;$('#verified-count').textContent=records.filter(x=>x?.status?.stage==='kernel_verified').length;
$('#items').innerHTML=records.map(x=>`<button class="item" data-id="${esc(x.problem)}"><strong>${esc(x.problem)}</strong><small>${esc(x.title||'Verified theorem')}${x.demo?' · DEMO':''}</small></button>`).join('')||'<div class="placeholder">No experiments published yet. See docs/PUBLISHING.md.</div>';
$('#items').onclick=e=>{const btn=e.target.closest('[data-id]');if(btn){const item=records.find(x=>x.problem===btn.dataset.id);if(item)show(item)}};
if(records.length)show(records[0]);
}catch(err){$('#detail').textContent='Could not load the public experiment snapshot: '+err.message;}
})();
