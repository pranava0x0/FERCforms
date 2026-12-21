import {rankUtilities, compareRows, ownShare, rankingCsv} from './account-rankings.mjs';
const $ = id => document.getElementById(id);
const node = (tag, text) => {const e=document.createElement(tag); if(text!=null)e.textContent=text; return e;};
const money = v => v == null ? '—' : Number(v).toLocaleString('en-US',{maximumFractionDigits:2});
const share = (a,b) => a==null || b==null || Number(b)<=0 ? '—' : `${(100*Number(a)/Number(b)).toFixed(1)}%`;
let data, utilities, loading, generation=0;
$('theme-toggle').addEventListener('click',()=>{const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;try{localStorage.setItem('ferc-theme',t);}catch(e){}});
async function details() {
  if(utilities)return utilities;
  if(!loading)loading=(async()=>{
    const response=await fetch('data/transmission_utilities.json');
    if(!response.ok)throw new Error('Utility request failed');
    const raw=await response.arrayBuffer();
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),b=>b.toString(16).padStart(2,'0')).join('');
    if(hash!==data.utilities_sha256)throw new Error('Utility data version differs; reload the page');
    utilities=JSON.parse(new TextDecoder().decode(raw));return utilities;
  })().finally(()=>{loading=null;});
  return loading;
}
function draw(rows) {
  const root=$('account-chart');root.replaceChildren();
  const s=(tag,attrs,text)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(text!=null)e.textContent=text;return e;};
  root.append(s('title',{id:'chart-title'},`${data.accounts[$('account').value]}: nominal additions`),s('desc',{id:'chart-desc'},'One bar per reported year. Missing values have no bar. Exact amounts and coverage are in the following table.'));
  const vals=rows.map(r=>r.amount==null?null:Number(r.amount)/1e9),lo=Math.min(0,...vals.filter(v=>v!=null)),hi=Math.max(0,...vals.filter(v=>v!=null));
  const range=hi-lo||1, y=v=>275-(v-lo)/range*235, step=870/rows.length;
  [lo,(hi+lo)/2,hi].forEach(v=>{root.append(s('line',{x1:100,x2:970,y1:y(v),y2:y(v),class:'grid'}),s('text',{x:90,y:y(v)+5,'text-anchor':'end'},`${v.toLocaleString('en-US',{maximumFractionDigits:3})}B`));});
  root.append(s('line',{x1:100,x2:970,y1:y(0),y2:y(0),class:'grid'}));
  rows.forEach((r,i)=>{const x=100+i*step;root.append(s('text',{x:x+step/2,y:302,'text-anchor':'middle'},r.year));if(vals[i]!==null){const v=vals[i],bar=s('rect',{x:x+step*.2,y:Math.min(y(0),y(v)),width:step*.6,height:Math.max(1,Math.abs(y(v)-y(0))),class:v<0?'negative':'positive'});bar.append(s('title',{},`${r.year}: $${money(r.amount)}`));root.append(bar);}});
}
async function render() {
  const token=++generation, cid=$('utility').value, account=$('account').value;
  $('error').hidden=true; $('status').hidden=false;
  $('status').textContent=cid==='all'?'Loading account coverage…':'Loading utility filings…';
  // Hide stale values while the selected utility is loading or unavailable.
  $('values').querySelector('tbody').replaceChildren();$('account-chart').replaceChildren();$('coverage').textContent='';
  try {
    const records=cid==='all'?null:(await details())[cid];
    if(token!==generation)return;
    if(cid!=='all'&&!records)throw new Error('Utility records unavailable');
    const rows=data.years.map(y=>{
      if(cid==='all'){const a=y.accounts[account];return {year:y.year,amount:a.additions_usd,total:a.matched_total_usd,coverage:`${a.reporters} / ${y.total_reporters}`,missing:y.missing_totals};}
      const f=records.find(f=>f.year===y.year);
      return {year:y.year,amount:f?.additions_usd[account]??null,total:f?.additions_usd.Total??null,filing:f};
    });
    $('account-heading').textContent=data.accounts[account];
    $('scope').textContent=cid==='all'?'All reporting utilities · paired account/total population':`${$('utility').selectedOptions[0].textContent} · names follow the latest held year`;
    const labels=cid==='all'?['Year','Account additions ($)','Matched totals ($)','Share','Account / total reporters','Missing totals']:['Year','Account additions ($)','Reported total ($)','Share','Filing ID','Accepted (UTC)','Footnote','Total less available components ($)'];
    const tr=node('tr');labels.forEach(t=>{const th=node('th',t);th.scope='col';tr.append(th);});$('values').querySelector('thead').replaceChildren(tr);
    const body=$('values').querySelector('tbody');body.replaceChildren(...rows.map(r=>{const tr=node('tr');const values=[r.year,money(r.amount),money(r.total),share(r.amount,r.total)];if(cid==='all')values.push(r.coverage,r.missing);else values.push(r.filing?.report_id??'—',r.filing?.accepted_at??'—',r.filing?.footnoted_accounts.includes(account)?'Present; read filing':r.amount==null?'—':'Not marked',money(r.filing?.component_difference_usd));values.forEach(v=>tr.append(node('td',String(v))));return tr;}));
    draw(rows);$('coverage').textContent=`${rows.filter(r=>r.amount!=null).length} of ${rows.length} years have reported account values. ${cid==='all'?'Utilities without a total are excluded.':'Years without a matching fact remain gaps.'}`;
    $('status').hidden=true;
    syncUrl();
  }catch(e){if(token!==generation)return;$('status').hidden=true;$('error').hidden=false;$('error').textContent=`Account values could not load. ${e.message}. Select another utility or reload to retry.`;}
}
async function init(){try{
  const response=await fetch('data/transmission_explorer.json');if(!response.ok)throw new Error('Overview request failed');data=await response.json();if(data.version!==1||!data.years?.length)throw new Error('No account data');
  Object.entries(data.accounts).forEach(([k,v])=>{const o=node('option',v);o.value=k;$('account').append(o);});
  [...data.utilities].sort((a,b)=>a.company.localeCompare(b.company)||a.cid.localeCompare(b.cid)).forEach(u=>{const o=node('option',`${u.company} (${u.cid})`);o.value=u.cid;$('utility').append(o);});
  const params=new URLSearchParams(location.search);$('account').value=Object.hasOwn(data.accounts,params.get('account'))?params.get('account'):'StationEquipment';if(data.utilities.some(u=>u.cid===params.get('utility')))$('utility').value=params.get('utility');
  const s=data.source;$('provenance').textContent=`Captured ${s.captured_at}; API validation ${s.validated_at}. Source updated ${s.source_updated_at}. Export SHA-256: ${s.export_sha256}.`;$('provenance').style.overflowWrap='anywhere';$('source').href=s.source_url;
  setupViews(params);
  $('account-panel').hidden=false;$('account').addEventListener('change',()=>{render();refreshViews();});$('utility').addEventListener('change',render);await render();
}catch(e){$('status').hidden=true;$('error').hidden=false;$('error').textContent='Account overview could not load. Reload to retry, or download the CSV.';}}
const RANK_PREVIEW=15;
let rankShown=false, rankAll=false, ranked=null, rankGeneration=0, compareGeneration=0;
const pct=v=>v==null?'—':`${v.toFixed(1)}%`;
const compareCids=()=>['compare-1','compare-2','compare-3'].map(id=>$(id).value).filter(Boolean).filter((c,i,a)=>a.indexOf(c)===i);
function syncUrl(){
  const params=new URLSearchParams({account:$('account').value,utility:$('utility').value});
  if(rankShown)params.set('rank',$('rank-year').value);
  const cmp=compareCids();if(cmp.length)params.set('compare',cmp.join(','));
  history.replaceState(null,'',`?${params}`);
}
function openUtility(cid){$('utility').value=cid;render();$('account-panel').scrollIntoView();$('utility').focus({preventScroll:true});}
function drawRanking(){
  const body=$('rank-table').querySelector('tbody'),account=$('account').value,year=Number($('rank-year').value);
  const rows=rankAll?ranked.rows:ranked.rows.slice(0,RANK_PREVIEW);
  body.replaceChildren(...rows.map((r,i)=>{const tr=node('tr');tr.append(node('td',String(i+1)));const name=node('td');const b=node('button',`${r.company} (${r.cid})`);b.type='button';b.className='tx-link-btn';b.addEventListener('click',()=>openUtility(r.cid));name.append(b);tr.append(name);[money(r.amount),money(r.total),pct(ownShare(r.amount,r.total)),r.report_id].forEach(v=>tr.append(node('td',String(v))));return tr;}));
  $('rank-caption').textContent=`${data.accounts[account]}, ${year}. ${ranked.reporters} of ${ranked.filings} utility filings report this account; the rest are unreported, not zero. Nominal dollars; negative values are retained.`;
  $('rank-scroll').hidden=!ranked.rows.length;
  $('rank-more').hidden=rankAll||ranked.rows.length<=RANK_PREVIEW;$('rank-more').textContent=`Show all ${ranked.rows.length} utilities`;
  $('rank-export').hidden=!ranked.rows.length;
  $('rank-status').textContent=ranked.rows.length?`Showing ${rows.length} of ${ranked.rows.length} utilities.`:`No utility reported ${data.accounts[account].toLowerCase()} in ${year}. That is a reporting gap, not evidence of zero additions.`;
}
async function showRanking(){
  const token=++rankGeneration;rankShown=true;$('rank-status').textContent='Loading utility filings…';
  try{const u=await details();if(token!==rankGeneration)return;ranked=rankUtilities(u,$('account').value,Number($('rank-year').value));drawRanking();syncUrl();}
  catch(e){if(token!==rankGeneration)return;ranked=null;$('rank-scroll').hidden=true;$('rank-more').hidden=true;$('rank-export').hidden=true;$('rank-status').textContent=`Rankings could not load. ${e.message}. Reload to retry.`;}
}
async function showCompare(){
  const token=++compareGeneration,cids=compareCids(),body=$('compare-table').querySelector('tbody');
  if(!cids.length){$('compare-scroll').hidden=true;$('compare-status').textContent='Select a utility to start a comparison.';syncUrl();return;}
  $('compare-status').textContent='Loading utility filings…';$('compare-scroll').hidden=true;
  try{const u=await details();if(token!==compareGeneration)return;
    const names=cids.map(c=>data.utilities.find(x=>x.cid===c));
    const tr=node('tr');['Year',...names.map(n=>`${n.company} (${n.cid})`)].forEach(t=>{const th=node('th',t);th.scope='col';tr.append(th);});$('compare-table').querySelector('thead').replaceChildren(tr);
    const rows=compareRows(u,cids,$('account').value,data.years.map(y=>y.year));
    body.replaceChildren(...rows.map(r=>{const tr=node('tr');tr.append(node('td',String(r.year)));r.values.forEach(v=>{const s=ownShare(v.amount,v.total);tr.append(node('td',v.amount==null?'—':`${money(v.amount)}${s==null?'':` (${pct(s)})`}`));});return tr;}));
    $('compare-scroll').hidden=false;$('compare-status').textContent=`${data.accounts[$('account').value]} · ${cids.length} ${cids.length===1?'utility':'utilities'}.`;syncUrl();
  }catch(e){if(token!==compareGeneration)return;$('compare-status').textContent=`Comparison could not load. ${e.message}. Reload to retry.`;}
}
async function refreshViews(){if(rankShown)await showRanking();if(compareCids().length)await showCompare();}
function setupViews(params){
  [...data.years].reverse().forEach(y=>{const o=node('option',String(y.year));o.value=String(y.year);$('rank-year').append(o);});
  const rankYear=params.get('rank');if(data.years.some(y=>String(y.year)===rankYear))$('rank-year').value=rankYear;
  const sorted=[...data.utilities].sort((a,b)=>a.company.localeCompare(b.company)||a.cid.localeCompare(b.cid));
  ['compare-1','compare-2','compare-3'].forEach(id=>sorted.forEach(u=>{const o=node('option',`${u.company} (${u.cid})`);o.value=u.cid;$(id).append(o);}));
  (params.get('compare')||'').split(',').filter(c=>data.utilities.some(u=>u.cid===c)).slice(0,3).forEach((c,i)=>{$(`compare-${i+1}`).value=c;});
  $('rank-load').addEventListener('click',()=>{rankAll=false;showRanking();});
  $('rank-year').addEventListener('change',()=>{if(rankShown){rankAll=false;showRanking();}});
  $('rank-more').addEventListener('click',()=>{rankAll=true;drawRanking();});
  $('rank-export').addEventListener('click',()=>{const year=$('rank-year').value,account=$('account').value,blob=new Blob(['\uFEFF'+rankingCsv(ranked,account,Number(year))],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`transmission-${account}-${year}-ranking.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
  ['compare-1','compare-2','compare-3'].forEach(id=>$(id).addEventListener('change',showCompare));
  $('rank-panel').hidden=false;$('compare-panel').hidden=false;
  if(rankYear&&data.years.some(y=>String(y.year)===rankYear))showRanking();
  if(compareCids().length)showCompare();
}
init();
