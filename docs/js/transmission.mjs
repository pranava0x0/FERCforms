const $ = id => document.getElementById(id);
const bands = ['≤230 kV', '345 kV', '≥500 kV'];
const fmt = n => n == null ? 'Not available' : n.toLocaleString('en-US', {maximumFractionDigits: 1});
const node = (tag, text, cls) => { const e=document.createElement(tag); if(text!=null)e.textContent=text; if(cls)e.className=cls; return e; };
const link = (label, href) => { const e=node('a',label); e.href=href; return e; };
const svgNS='http://www.w3.org/2000/svg';
function svg(tag, attrs, text) {const e=document.createElementNS(svgNS,tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(text!=null)e.textContent=text;return e;}
let data, sources, spending, moneyLabel, moneyUnits, moneyReal, shown=5;
function chooseSpending() {
  moneyReal = $("spending-source").value === "real";
  moneyLabel = moneyReal ? "Form 1 additions, EIA GDP-deflated" : "Reported Form 1 plant additions";
  moneyUnits = moneyReal ? "2023 dollars" : "nominal dollars";
  spending = Object.fromEntries((moneyReal ? data.real_additions.years : data.plant_additions.years).map(r => [r.year, moneyReal ? r.billion_2023_usd : r.billion_nominal_usd]));
}
function accountDetail(year) {
  const root = $("account-detail"), row = data.plant_additions.years.find(r => r.year === year);
  root.replaceChildren();
  if (!row) { root.append(node("p", "No numeric Form 1 observations for this year.")); return; }
  root.append(node("p", `${year}: $${fmt(Number(row.total_usd))} reported by ${row.respondents} utilities; ${row.missing_totals} utility records lack totals and are excluded.`));
  const table = node("table"), head = node("tr");
  ["Account", "Reported dollars", "Reporting utilities"].forEach(label => { const th=node("th",label); th.scope="col"; head.append(th); });
  const thead=node("thead"); thead.append(head); table.append(thead);
  const body=node("tbody");
  Object.entries(row.components_usd).forEach(([key,value]) => { const tr=node("tr"); [data.plant_additions.accounts[key],row.component_reporters[key]?Number(value).toLocaleString("en-US",{maximumFractionDigits:2}):"Not reported",String(row.component_reporters[key])].forEach(value => tr.append(node("td",value))); body.append(tr); });
  table.append(body); const wrapper=node("div",null,"tx-table-scroll"); wrapper.append(table); root.append(wrapper);
  if (row.reconciliation_gaps.length) root.append(node("p", `Source reconciliation: reported totals differ from the sum of available components by $${fmt(Number(row.component_difference_usd))}. ${row.reconciliation_gaps.length} utility filings have nonzero differences; totals are preserved as reported.`));
  row.reconciliation_gaps.forEach(gap => root.append(node("p", `${gap.company} (${gap.cid}, filing ${gap.report_id}): $${fmt(Number(gap.difference_usd))} difference.`)));
  root.append(link("FERC dataset and complete-filing guidance",data.plant_additions.source_url));
}
$('theme-toggle').addEventListener('click',()=>{const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;try{localStorage.setItem('ferc-theme',t);}catch(e){}});
function selectedRows() {return data.miles.filter(r=>r.year>=+$('from-year').value&&r.year<=+$('to-year').value);}
function chosenBands() {return $('voltage').value==='high'?bands.slice(1):bands;}
function miles(row) {return chosenBands().reduce((s,b)=>s+(row.bands[b]??0),0);}
function fillYears(id, years, selected) {const el=$(id);el.replaceChildren(...years.map(y=>{const o=node('option',String(y));o.value=y;return o;}));el.value=selected;}
function detail() {
 const r=data.miles.find(r=>r.year===+$('inspect-year').value);if(!r)return;
 const d=$('year-detail');d.replaceChildren();
 d.append(node('p',`${r.year}: ${fmt(miles(r))} reported miles (${ $('voltage').value==='high'?'345 kV and above':'all published bands'}).`));
 d.append(node('p',spending[r.year]==null?'Spending: not available in this source.':`${moneyLabel}: $${fmt(spending[r.year])}B (${moneyUnits}).`));
 if(Math.abs(Object.values(r.bands).reduce((a,b)=>a+b,0)-r.total)>.21)d.append(node('p',`Source discrepancy: the voltage rows sum to ${fmt(Object.values(r.bands).reduce((a,b)=>a+b,0))} miles; the printed total is ${fmt(r.total)}. Bars use the voltage rows.`));
 accountDetail(r.year);
 const earlier=data.observations.find(o=>o.year===r.year&&o.report_year===r.year);
 if(earlier && earlier.report_year!==r.report_year)d.append(node('p',`Printed total: ${fmt(earlier.total)} miles in December ${earlier.report_year}; ${fmt(r.total)} miles in the selected December ${r.report_year} report.`));
 d.append(link(`Read December ${r.report_year} table · PDF page ${r.pdf_page}`,`${sources[r.source_id].url}#page=${r.pdf_page}`));
}
function chart() {
 const rows=selectedRows(), active=chosenBands(), show=$('show-spending').checked;
 const s=$('chart');s.replaceChildren(svg('title',{id:'svg-title'},'Completed transmission miles and plant additions'),svg('desc',{id:'svg-desc'},`Latest held FERC observations from ${rows[0].year} to ${rows.at(-1).year}. Bars are reported completed line miles; the optional dashed line is ${moneyLabel} in billions of ${moneyUnits}. Exact displayed values and sources are in the table below.`));
 const left=65,right=920,top=42,bottom=360,w=right-left,h=bottom-top,step=w/rows.length;
 const ymax=Math.max(1000,Math.ceil(Math.max(...rows.map(miles))/1000)*1000), moneyMax=Math.max(50,Math.ceil(Math.max(...rows.map(r=>spending[r.year]??0))/10)*10);
 const xy=(row,i)=>[left+step*(i+.5),bottom-miles(row)/ymax*h];
 const picked=rows.findIndex(r=>r.year===+$('inspect-year').value);
 s.append(svg('rect',{x:left+step*picked,y:top,width:step,height:h,class:'selected-year'}));
 for(let i=0;i<=5;i++) {const y=bottom-h*i/5;s.append(svg('line',{x1:left,x2:right,y1:y,y2:y,class:'grid'}),svg('text',{x:left-10,y:y+5,'text-anchor':'end'},fmt(ymax*i/5)));if(show)s.append(svg('text',{x:right+10,y:y+5},`$${moneyMax*i/5}B`));}
 s.append(svg('text',{x:left,y:22},'Reported miles'),svg('text',{x:right,y:22,'text-anchor':'end'},show?`Additions · ${moneyUnits}`:''));
 rows.forEach((row,i)=>{let base=bottom;active.forEach(b=>{const val=row.bands[b];if(val==null)return;const height=val/ymax*h;const rect=svg('rect',{x:left+step*i+step*.18,y:base-height,width:step*.64,height,class:`tx-band-${bands.indexOf(b)}`});rect.append(svg('title',{},`${row.year}, ${b}: ${fmt(val)} miles`));s.append(rect);base-=height;});s.append(svg('text',{x:xy(row,i)[0],y:bottom+25,'text-anchor':'middle'},String(row.year)));});
 if(show) {let segment=[];const flush=()=>{if(segment.length>1)s.append(svg('polyline',{points:segment.join(' '),class:'spending'}));segment=[];}; rows.forEach((r,i)=>{if(spending[r.year]==null){flush();return;}const x=xy(r,i)[0],y=bottom-spending[r.year]/moneyMax*h;segment.push(`${x},${y}`);const p=svg('circle',{cx:x,cy:y,r:3.5,class:'point'});p.append(svg('title',{},`${r.year}: $${fmt(spending[r.year])}B (${moneyUnits})`));s.append(p);});flush();}
 $('legend').replaceChildren(...active.map(b=>{const span=node('span');span.append(node('i','',`tx-swatch tx-band-${bands.indexOf(b)}`),document.createTextNode(b));return span;}));
 if(show){const span=node('span');span.append(node('i','','tx-line-swatch'),document.createTextNode(moneyLabel));$('legend').append(span);}
 const avg=rows.reduce((n,r)=>n+miles(r),0)/rows.length;
 const kpis=[ [`${rows[0].year}–${rows.at(-1).year}`,'Years of reported completions'],[fmt(Math.round(avg)),'Mean reported miles / year in selected range'],[`${rows.filter(r=>spending[r.year]!=null).length} / ${rows.length}`,'Years with selected additions observations'] ];
 $('kpis').replaceChildren(...kpis.map(([v,l])=>{const d=node('div',null,'tx-kpi');d.append(node('strong',v),node('span',l));return d;}));
 detail();
}
function table() {
 const t=$('annual-table');const header=node('tr');['Year',...bands,'Total miles',`Additions ($B, ${moneyUnits})`,'Sources'].forEach(v=>{const th=node('th',v);th.scope='col';header.append(th);});t.querySelector('thead').replaceChildren(header);
 t.querySelector('tbody').replaceChildren(...selectedRows().map(r=>{const tr=node('tr');[r.year,...bands.map(b=>r.bands[b]==null?'—':fmt(r.bands[b])),fmt(r.total),spending[r.year]==null?'—':`${fmt(spending[r.year])}`].forEach(v=>tr.append(node('td',String(v))));const td=node('td');td.append(link('FERC',`${sources[r.source_id].url}#page=${r.pdf_page}`));if(spending[r.year]!=null){td.append(document.createTextNode(' · '),link('Form 1',data.plant_additions.source_url));if(moneyReal)td.append(document.createTextNode(' · '),link('EIA API values','data/eia_deflator.json'));}tr.append(td);return tr;}));
}
function update(changed) {chooseSpending();if(+$('from-year').value>+$('to-year').value){if(changed==='from-year')$('to-year').value=$('from-year').value;else $('from-year').value=$('to-year').value;}const years=selectedRows().map(r=>r.year);const old=+$('inspect-year').value;fillYears('inspect-year',years,years.includes(old)?old:years.at(-1));chart();table();const params=new URLSearchParams({from:$('from-year').value,to:$('to-year').value,voltage:$('voltage').value,spending:$('show-spending').checked?'1':'0',series:$('spending-source').value});history.replaceState(null,'',`?${params}`);}
function evidence() {
 const q=$('evidence-search').value.trim().toLowerCase();const rows=data.evidence.filter(r=>[r.company,r.docket,r.quote].some(v=>(v||'').toLowerCase().includes(q)));const docs=new Set(rows.map(r=>r.id));
 $('evidence-count').textContent=`${rows.length} matching passages in ${docs.size} documents · ${data.corpus_documents} documents in the full corpus`;
 $('evidence').replaceChildren(...rows.slice(0,shown).map(r=>{const a=node('article',null,'tx-evidence');a.append(node('div',`${r.docket||'Docket not stated'} · ${r.issued_date||'Date not stated'} · ${r.doc_type||r.collection}`,'meta'),node('h3',r.company),node('blockquote',r.quote));const links=node('div',null,'links');links.append(link(`Source PDF · page ${r.pdf_page}`,`${r.source_url}#page=${r.pdf_page}`),link('Open in explorer',`index.html#/${encodeURIComponent(r.collection)}?open=${encodeURIComponent(r.id)}`));a.append(links);return a;}));
 if(!rows.length)$('evidence').append(node('p','No matching cited passages. Try another utility, docket or phrase.'));
 $('more-evidence').hidden=shown>=rows.length;
}
async function init() {
 try {const response=await fetch('data/transmission.json');if(!response.ok)throw new Error(`Data request failed (${response.status})`);data=await response.json();if(!data.miles?.length||!data.receipts?.length)throw new Error('Annual series is empty');
 sources=Object.fromEntries(data.sources.map(s=>[s.id,s]));spending=Object.fromEntries(data.real_additions.years.map(s=>[s.year,s.billion_2023_usd]));
 const years=data.miles.map(r=>r.year),params=new URLSearchParams(location.search);fillYears('from-year',years,years.includes(+params.get('from'))?+params.get('from'):years[0]);fillYears('to-year',years,years.includes(+params.get('to'))?+params.get('to'):years.at(-1));$('voltage').value=params.get('voltage')==='high'?'high':'all';$('show-spending').checked=params.get('spending')!=='0';$('spending-source').value=params.get('series')==='real'?'real':'ferc';
 ['from-year','to-year','voltage','show-spending','spending-source'].forEach(id=>$(id).addEventListener('change',()=>update(id)));$('inspect-year').addEventListener('change',chart);$('evidence-search').addEventListener('input',()=>{shown=5;evidence();});$('more-evidence').addEventListener('click',()=>{shown+=5;evidence();});
 $('receipts').replaceChildren(...data.receipts.map(r=>{const li=node('li');li.append(link(r.id,r.url),document.createTextNode(` · captured ${r.captured_at} · SHA-256 ${r.sha256}`));return li;}));
 const validation=node('li');validation.append(link('Complete Form 1 JSON comparison','data/transmission_validation.json'),document.createTextNode(` · ${fmt(data.plant_additions.validation.facts_compared)} facts · checked ${data.plant_additions.validation.validated_at.slice(0,10)}`));$('receipts').append(validation);
 const inflation=node('li');inflation.append(link('EIA GDPDIUS numeric API values and queries','data/eia_deflator.json'),document.createTextNode(` · captured ${data.real_additions.captured_at.slice(0,10)} · annual SHA-256 ${data.real_additions.annual_response_sha256}`));$('receipts').append(inflation);
 $('status').textContent=`Sources captured ${[...new Set(data.receipts.map(r=>r.captured_at))].join(', ')}. Mileage through ${years.at(-1)}; numeric Form 1 additions ${data.plant_additions.years[0].year}–${data.plant_additions.years.at(-1).year}. FERC dataset updated ${data.plant_additions.source_updated_at.slice(0,10)}.`;
 $('ideas').replaceChildren(...data.opportunities.map(o=>{const d=node('article');d.append(node('h3',o.title),node('p',`${o.documents} documents · ${o.passages} cited passages`,'tx-note'),node('p',o.next_step));if(o.title==='Who pays for large loads?')d.append(link('Open the VA / SC timeline','large-load.html'));return d;}));
 $('content').hidden=false;update();evidence();
 } catch(e) {$('status').textContent='';$('error').hidden=false;$('error').textContent=`The transmission view could not load. ${e.message}. Reload to retry, or use the CSV download.`;$('error').append(link('Download CSV','data/transmission.csv'));}
}
init();
