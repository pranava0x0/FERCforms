const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const source = a => `${a.source_url.split('#')[0]}#page=${a.pdf_page}`;
export function selectEvents(data, filters) {
  if(data.schema_version !== 1 || !Array.isArray(data.events)) throw new Error('Unsupported timeline data. Rebuild or reload the site.');
  const {company='',category='',role='',through=''}=filters;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(through) || !Number.isFinite(Date.parse(through)) || new Date(through).toISOString().slice(0,10)!==through) throw new Error('Choose a valid document cutoff date.');
  if(company && !data.events.some(e=>e.company===company)) throw new Error('Choose a utility or proceeding in this pilot.');
  if(category && !data.categories[category]) throw new Error('Choose a term in this pilot.');
  if(role && !data.roles[role]) throw new Error('Choose a statement role in this pilot.');
  return data.events.filter(e=>e.issued_date<=through && (!company||e.company===company) && (!category||e.categories.includes(category)) && (!role||e.passage.statement_role===role));
}
/** Held entries per utility and term, through the cutoff (and role, if chosen). Latest = newest document date. */
export function termMatrix(data, filters) {
  const events=selectEvents(data,{...filters,company:'',category:''});
  const companies=[...new Set(data.events.map(e=>e.company))].sort(), cells={};
  for(const c of companies)cells[c]={};
  for(const e of events)for(const cat of e.categories){
    const cell=cells[e.company][cat]??={count:0,latest:null};
    cell.count+=1;if(!cell.latest||e.issued_date>=cell.latest.issued_date)cell.latest=e;
  }
  return {companies,categories:Object.keys(data.categories),cells,total:events.length};
}
export function scheduledLabel(e,through) {
  if(!e.effective_date) return 'Scheduled start not annotated for this entry.';
  return `${e.effective_date>through?'Scheduled after cutoff':'Scheduled date reached by cutoff'}: ${e.effective_date}. This does not verify subsequent tariff changes.`;
}
const cell=v=>`"${String(v??'').replace(/^[=+@\-\t\r]/,m=>"'"+m).replace(/"/g,'""')}"`;
export function evidenceCsv(data,events,filters) {
  const rows=[['cutoff','company_filter','term_filter','role_filter','entry_id','document_date','utility','jurisdiction','docket','title','categories','scheduled_start','date_status','citation_kind','speaker','role','outcome_for_entry','quote','source_page','source_sha256','source_captured_at','attribution_quote','attribution_source']];
  for(const e of events){
    const citations=[['term',e.passage],...e.context.map(a=>['context',a]),...(e.adoption?[['adoption',e.adoption]]:[]),...(e.effective_basis?[['scheduled_start_basis',e.effective_basis]]:[])];
    for(const [kind,a] of citations) rows.push([filters.through,filters.company||'',filters.category||'',filters.role||'',e.id,e.issued_date,e.company,e.jurisdiction,e.docket,e.title,e.categories.map(c=>data.categories[c]).join('; '),e.effective_date||'',scheduledLabel(e,filters.through),kind,a.speaker,data.roles[a.statement_role],data.outcomes[e.outcome],a.quote,source(a),a.pdf_sha256,a.captured_at,a.attribution_quote,`${a.source_url.split('#')[0]}#page=${a.attribution_page}`]);
  }
  return rows.map(r=>r.map(cell).join(',')).join('\r\n')+'\r\n';
}
function quote(a,data){return `<p class="ll-role">${esc(a.speaker)} · ${esc(data.roles[a.statement_role])}</p><blockquote>${esc(a.quote)}</blockquote><a href="${esc(source(a))}">Read source PDF · page ${a.pdf_page}</a>`;}
function eventCard(e,data,through){
  const contexts=[...e.context];if(e.effective_basis&&!contexts.some(a=>a.id===e.effective_basis.id)&&e.passage.id!==e.effective_basis.id)contexts.push(e.effective_basis);
  return `<li class="ll-event" id="${esc(e.id)}"><article class="brief-card"><p class="ll-date"><time datetime="${e.issued_date}">${e.issued_date}</time> · ${esc(e.jurisdiction)} · ${esc(e.docket)}</p><h2>${esc(e.title)}</h2><p>${esc(e.company)}</p><p class="ll-meta">${e.categories.map(c=>esc(data.categories[c])).join(' · ')} · ${esc(e.doc_type)}</p>${quote(e.passage,data)}<div class="ll-outcome"><strong>${esc(data.outcomes[e.outcome])}</strong>${e.adoption?`<p>Separate adoption passage in this order:</p>${quote(e.adoption,data)}`:''}</div><p class="ll-meta">${esc(scheduledLabel(e,through))}</p>${contexts.length?`<details><summary>Applicability, exemptions and date context (${contexts.length})</summary>${contexts.map(a=>quote(a,data)).join('')}</details>`:''}<details><summary>Attribution and provenance</summary><blockquote>${esc(e.passage.attribution_quote)}</blockquote><a href="${esc(e.passage.source_url.split('#')[0])}#page=${e.passage.attribution_page}">Attribution · PDF page ${e.passage.attribution_page}</a><p class="ll-meta">Captured ${esc(e.passage.captured_at)} · SHA256 ${esc(e.passage.pdf_sha256)}</p></details><div class="ll-links"><a href="index.html#/state_rate_case?open=${encodeURIComponent(e.report_id)}">Open document in explorer</a><a href="#${esc(e.id)}">Link to entry</a></div></article></li>`;
}
async function boot(){
  const $=id=>document.getElementById(id), form=$('timeline-filters');let data,current=[],filters;
  const header=document.querySelector('.site-header');
  const measureHeader=()=>document.documentElement.style.setProperty('--ll-header-offset',`${header.getBoundingClientRect().height+16}px`);
  measureHeader();new ResizeObserver(measureHeader).observe(header);
  const controls={company:$('ll-company'),category:$('ll-category'),role:$('ll-role'),through:$('ll-date')};
  const read=()=>Object.fromEntries(Object.entries(controls).map(([k,e])=>[k,e.value]));
  function render(push=true){
    try {filters=read();current=selectEvents(data,filters);$('ll-error').hidden=true;
      $('timeline').innerHTML=current.length?current.map(e=>eventCard(e,data,filters.through)).join(''):'<li class="ll-empty">No annotated terms match these filters. This does not establish that no policy exists.</li>';
      $('ll-status').textContent=`${current.length} entries · ${new Set(current.map(e=>e.report_id)).size} source documents · issued through ${filters.through}. Evidence captured ${data.captured_at}.`;
      $('ll-export').disabled=!current.length;
      drawMatrix();
      if(push){const u=new URL(location.href);Object.entries(filters).forEach(([k,v])=>v?u.searchParams.set(k,v):u.searchParams.delete(k));u.hash='';history.pushState(null,'',u);}
    }catch(error){$('ll-error').textContent=error.message;$('ll-error').hidden=false;$('timeline').replaceChildren();$('ll-status').textContent='Filters need attention.';$('ll-export').disabled=true;current=[];}
  }
  function drawMatrix(){
    const m=termMatrix(data,filters),table=$('ll-matrix');
    const head=document.createElement('tr');head.append(Object.assign(document.createElement('th'),{scope:'col',textContent:'Utility / proceeding'}));
    m.categories.forEach(c=>head.append(Object.assign(document.createElement('th'),{scope:'col',textContent:data.categories[c]})));
    table.tHead.replaceChildren(head);
    table.tBodies[0].replaceChildren(...m.companies.map(company=>{const tr=document.createElement('tr');tr.append(Object.assign(document.createElement('th'),{scope:'row',textContent:company}));
      m.categories.forEach(cat=>{const td=document.createElement('td'),cell=m.cells[company][cat];
        if(!cell){td.textContent='—';td.title='No held entry. This does not establish that no term exists.';}
        else{const b=document.createElement('button');b.type='button';b.className='ll-cell';b.dataset.company=company;b.dataset.category=cat;
          b.append(Object.assign(document.createElement('strong'),{textContent:`${cell.count} ${cell.count===1?'entry':'entries'}`}),Object.assign(document.createElement('span'),{textContent:`Latest ${cell.latest.issued_date}`}),Object.assign(document.createElement('span'),{textContent:data.roles[cell.latest.passage.statement_role]}));
          b.setAttribute('aria-label',`${company}, ${data.categories[cat]}: ${cell.count} ${cell.count===1?'entry':'entries'}, latest ${cell.latest.issued_date}, ${data.roles[cell.latest.passage.statement_role]}. Show in timeline.`);
          td.append(b);}
        tr.append(td);});return tr;}));
    $('ll-matrix-note').textContent=`${m.total} entries issued through ${filters.through}${filters.role?`, role: ${data.roles[filters.role]}`:''}. Counts are held annotations, not complete dockets.`;
  }
  function loadLocation(){const q=new URLSearchParams(location.search);Object.entries(controls).forEach(([k,e])=>{const value=q.get(k)|| (k==='through'?data.captured_at:'');if(e.tagName==='SELECT'&&value&&!Array.from(e.options).some(o=>o.value===value)){const option=new Option(`Unknown selection: ${value}`,value);e.add(option);}e.value=value;});render(false);}
  $('theme-toggle').addEventListener('click',()=>{const theme=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=theme;try{localStorage.setItem('ferc-theme',theme);}catch(e){}});
  try {const response=await fetch('data/large_load.json');if(!response.ok)throw new Error(`Timeline unavailable (HTTP ${response.status}).`);data=await response.json();
    for(const company of [...new Set(data.events.map(e=>e.company))].sort())controls.company.add(new Option(company,company));
    for(const [key,label] of Object.entries(data.categories))controls.category.add(new Option(label,key));
    for(const [key,label] of Object.entries(data.roles))controls.role.add(new Option(label,key));
    form.querySelectorAll('[disabled]').forEach(e=>e.disabled=false);loadLocation();
    form.addEventListener('submit',e=>{e.preventDefault();render();});
    $('ll-matrix').addEventListener('click',e=>{const b=e.target.closest('button.ll-cell');if(!b)return;controls.company.value=b.dataset.company;controls.category.value=b.dataset.category;render();$('ll-status').scrollIntoView();$('ll-status').focus({preventScroll:true});});
    $('ll-reset').addEventListener('click',()=>{Object.entries(controls).forEach(([k,e])=>e.value=k==='through'?data.captured_at:'');render();});
    addEventListener('popstate',loadLocation);
    $('ll-export').addEventListener('click',()=>{const blob=new Blob(['\uFEFF'+evidenceCsv(data,current,filters)],{type:'text/csv;charset=utf-8'});const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=`large-load-${filters.through}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
    if(location.hash){document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();}
  }catch(error){$('ll-status').textContent='Timeline could not load.';$('ll-error').textContent=error.message;$('ll-error').hidden=false;}
}
if(typeof document!=='undefined')boot();
