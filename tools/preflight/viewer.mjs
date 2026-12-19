/* Private packet state exists only in memory. No storage, analytics or API keys. */
const get = id => document.getElementById(id);
const node = (tag,text,cls) => {const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
let packet=null,session="",importGeneration=0,pendingImport=null,draftPageIndex=0,editRevision=0,activeQuestionId=null;
const statuses={needs_review:"Needs review",addressed:"Addressed",dismissed:"Dismissed"};
async function request(path,value,signal) {
  const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Preflight-Session":session},body:JSON.stringify(value),cache:"no-store",signal});
  const result=await response.json();if(!response.ok)throw new Error(result.message || `Local request failed (${response.status})`);return result;
}
function showError(message){get("error").textContent=message;get("error").hidden=false;}
function invalidateImport(){importGeneration++;pendingImport?.abort();pendingImport=null;return importGeneration;}
function clearReview(){invalidateImport();packet=null;editRevision=0;activeQuestionId=null;get("return-question").hidden=true;get("review").hidden=true;get("items").replaceChildren();get("draft").replaceChildren();get("scope").replaceChildren();get("counts").replaceChildren();get("limitations").replaceChildren();get("question-count").textContent="";get("draft-page-select").replaceChildren();get("theme-filter").replaceChildren(new Option("All topics","all"));get("status-filter").value="all";get("page-position").textContent="";draftPageIndex=0;get("error").textContent="";get("error").hidden=true;get("export-path").value="";get("export-status").textContent="";get("packet-file").value="";get("open").disabled=true;get("clear").disabled=true;get("export").disabled=true;get("status").textContent="Session cleared. No in-memory draft or notes remain in the viewer.";}
function markEdited(){editRevision++;get("export-status").textContent="Unsaved reviewer edits.";}
function sourceLink(label,url){const a=node("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a;}
function utf16Offset(text,points){let units=0;for(const character of text){if(points--===0)break;units+=character.length;}return units;}
function focusTarget(target){if(target){target.focus();target.scrollIntoView({block:"start"});}}
function draftView(citation=null,questionId=null){
  if(questionId)activeQuestionId=questionId;
  if(citation){
    const index=packet.draft.pages.findIndex(p=>p.id===citation.page_id);
    if(index!==-1)draftPageIndex=index;
  }
  const p=packet.draft.pages[draftPageIndex];
  get("draft-page-select").value=p.id;
  get("previous-page").disabled=draftPageIndex===0;
  get("next-page").disabled=draftPageIndex===packet.draft.pages.length-1;
  get("page-position").textContent=`${draftPageIndex+1} of ${packet.draft.pages.length} pages or sections · ${p.label}`;
  const card=node("section",null,"draft-page");card.id=`draft-${p.id}`;card.tabIndex=-1;card.append(node("h3",p.label));
  if(p.low_text)card.append(node("p","Text unavailable or limited. This may be a blank, scanned or unreadable page; no OCR was performed.","context"));
  const text=node("pre");
  if(citation && citation.page_id===p.id){
    const start=utf16Offset(p.text,citation.start),end=utf16Offset(p.text,citation.end);
    text.append(document.createTextNode(p.text.slice(0,start)),node("mark",p.text.slice(start,end)),document.createTextNode(p.text.slice(end)));
  }else{text.textContent=p.text || "No extracted text.";}
  card.append(text);get("draft").replaceChildren(card);
  get("return-question").hidden=!activeQuestionId;
  if(citation){card.focus({preventScroll:true});(card.querySelector("mark") || card).scrollIntoView({block:"start"});}
}
function filteredItems(){
  const status=get("status-filter").value,theme=get("theme-filter").value;
  return packet.items.filter(i=>(status==="all" || i.status===status) && (theme==="all" || i.theme===theme));
}
function updateCount(){
  const c={needs_review:0,addressed:0,dismissed:0};packet.items.forEach(i=>c[i.status]++);
  get("question-count").textContent=`Showing ${filteredItems().length} of ${packet.items.length} suggested questions · ${c.needs_review} need review · ${c.addressed} addressed · ${c.dismissed} dismissed. Reviewer statuses are not source findings.${packet.coverage.questions_omitted_at_limit?` ${packet.coverage.questions_omitted_at_limit} additional matched questions were omitted at the 100-question limit. Review coverage and the remaining draft.`:""}`;
}
function renderItems(){
  get("items").replaceChildren();
  const docs=new Map(packet.documents.map(d=>[d.id,d])),evidence=new Map(packet.evidence.map(e=>[e.id,e])),history=new Map((packet.audit_history||[]).map(h=>[h.theme,h]));
  for(const item of filteredItems()){
    const card=node("article",null,"question");card.dataset.questionId=item.id;card.id=item.id;card.tabIndex=-1;card.append(node("h3",item.theme));
    const h=history.get(item.theme);
    if(h)card.append(node("p",`Audit history in eligible sources: ${h.findings} finding(s) in ${h.audits} audit report(s) issued ${h.first_issued} to ${h.last_issued} have a verified passage on this topic. Context, not a score or prediction.`,"audit-history muted"));
    const question=node("textarea");question.id=`edit-${item.id}`;question.value=item.question;question.maxLength=2000;question.spellcheck=false;question.autocomplete="off";question.setAttribute("autocapitalize","off");question.setAttribute("autocorrect","off");
    const qlabel=node("label","Reviewer question");qlabel.htmlFor=question.id;question.addEventListener("input",()=>{item.question=question.value;markEdited();});card.append(qlabel,question);
    const original=node("details");original.append(node("summary","Original suggested question"),node("p",item.original_question));card.append(original);
    const jump=node("a",`Read draft · ${item.draft_citation.label}`,"draft-jump");jump.href="#draft-heading";jump.addEventListener("click",event=>{event.preventDefault();draftView(item.draft_citation,item.id);});card.append(jump,node("blockquote",item.draft_citation.quote,"draft-quote"));
    card.append(node("p",`Literal draft terms: ${item.matched_terms.join(", ")}. ${item.occurrences} occurrence(s) of this exact segment.`,"muted"));
    if(item.negation_context)card.append(node("p","Negation or exception words are present. Read the full context; this match does not assert a problem.","context"));
    const sources=node("details",null,"sources");sources.append(node("summary",`${item.source_ids.length} historical source(s)`));
    for(const id of item.source_ids){
      const e=evidence.get(id),d=docs.get(e.document_id),source=node("section",null,"source");source.dataset.evidenceId=e.id;
      const relation=d.jurisdiction!==packet.scope.jurisdiction?"Other-jurisdiction analogy — review applicability":packet.scope.docket && (d.docket||"").toUpperCase()===packet.scope.docket.trim().toUpperCase()?"Same case":packet.scope.company===d.company?"Same utility history":"Same-jurisdiction example";
      source.append(node("h4",`${d.company} · ${d.jurisdiction} · ${d.docket || "Docket not captured"}`),node("p",`${d.issued_date} · ${d.doc_type}. ${relation}.`),node("p",`${e.kind} · ${e.speaker} · ${e.statement_role} · ${e.outcome}`,"source-role"),node("blockquote",e.quote,"source-quote"));
      if(d.forms.length)source.append(node("p",`Recorded source form context: ${d.forms.join(", ")}. Finding ${e.finding_index ?? "not separately indexed"}${e.recommendation_number?`, recommendation ${e.recommendation_number}`:""}.`,"muted"));
      const fileList=d.source_url.includes("elibrary.ferc.gov/eLibraryWebAPI/"),official=fileList?d.source_page_url:d.source_url;
      source.append(sourceLink(fileList?"Official FERC report file list":`Official source · PDF page ${e.pdf_page}`,fileList?official:`${official.split("#")[0]}#page=${e.pdf_page}`),sourceLink(`Cached public PDF · p. ${e.pdf_page}`,`/source/${encodeURIComponent(d.id)}.pdf#page=${e.pdf_page}`));
      source.append(node("p",`Evidence ${e.id} · PDF SHA256 ${d.pdf_sha256}`,"provenance"));
      if(d.date_receipt){const dateBasis=node("details");dateBasis.append(node("summary","Read source-date basis"),node("p",`Cutoff date basis: ${d.date_receipt.basis}.`),node("blockquote",d.date_receipt.quote),node("p",d.date_receipt.note),sourceLink(`Date basis · PDF page ${d.date_receipt.pdf_page}`,fileList?`/source/${encodeURIComponent(d.id)}.pdf#page=${d.date_receipt.pdf_page}`:`${official.split("#")[0]}#page=${d.date_receipt.pdf_page}`));source.append(dateBasis);}
      if(d.form_receipt){const formBasis=node("details");formBasis.append(node("summary","Read verified form context"),node("blockquote",d.form_receipt.quote),node("p",d.form_receipt.note),sourceLink(`Form context · PDF page ${d.form_receipt.pdf_page}`,`/source/${encodeURIComponent(d.id)}.pdf#page=${d.form_receipt.pdf_page}`));source.append(formBasis);}
      if(e.attribution_quote){const basis=node("details");basis.append(node("summary","Read attribution basis"),node("blockquote",e.attribution_quote),sourceLink(`Attribution · PDF page ${e.attribution_page}`,fileList?`/source/${encodeURIComponent(d.id)}.pdf#page=${e.attribution_page}`:`${official.split("#")[0]}#page=${e.attribution_page}`));source.append(basis);}
      sources.append(source);
    }
    card.append(sources);
    const select=node("select");select.id=`state-${item.id}`;for(const [key,label] of Object.entries(statuses))select.append(new Option(label,key));select.value=item.status;
    const label=node("label","Reviewer status");label.htmlFor=select.id;select.addEventListener("change",()=>{item.status=select.value;updateCount();markEdited();if(get("status-filter").value!=="all")renderItems();});
    const note=node("textarea");note.id=`note-${item.id}`;note.value=item.note;note.maxLength=4000;note.spellcheck=false;note.autocomplete="off";note.setAttribute("autocapitalize","off");note.setAttribute("autocorrect","off");const nlabel=node("label","Private reviewer note");nlabel.htmlFor=note.id;note.addEventListener("input",()=>{item.note=note.value;markEdited();});card.append(label,select,nlabel,note);get("items").append(card);
  }
  if(!packet.items.length)get("items").append(node("p","No source-linked question in the searched passages. This is not an all-clear. Check coverage, the original filing, and unsearched sources.","panel"));
  else if(!get("items").children.length)get("items").append(node("p","No questions match these topic and status filters."));
  updateCount();
}
function render(){
  editRevision=0;activeQuestionId=null;get("export-status").textContent="";
  const s=packet.scope;get("review").hidden=false;get("scope").replaceChildren(node("h2",packet.draft.filename),node("p",`${s.jurisdiction}${s.form?` · Form ${s.form}`:""} · Review as of ${s.as_of}. Utility priority: ${s.company||"None"}. Docket priority: ${s.docket||"None"}. Other-jurisdiction analogies: ${s.analogies?"Included":"Excluded"}.`),node("p",`Draft SHA256 ${packet.draft.sha256} · ${packet.draft.extractor}`,"provenance"),node("p",`Catalog ${packet.corpus_version} · Rules ${packet.rules_version}`,"provenance"));
  if(packet.coverage.draft_low_text_sections)get("scope").append(node("p",`${packet.coverage.draft_low_text_sections} draft page(s) or section(s) have limited extractable text and were not searched. Review the original filing.`,"context"));
  get("counts").replaceChildren();Object.entries(packet.coverage).forEach(([key,value])=>get("counts").append(node("dt",key.replaceAll("_"," ")),node("dd",String(value))));
  get("limitations").replaceChildren(...packet.limitations.map(text=>node("li",text)));get("status-filter").value="all";
  get("theme-filter").replaceChildren(new Option("All topics","all"),...[...new Set(packet.items.map(i=>i.theme))].sort().map(t=>new Option(t,t)));
  get("draft-page-select").replaceChildren(...packet.draft.pages.map(p=>new Option(p.label,p.id)));
  draftPageIndex=0;renderItems();draftView();get("clear").disabled=false;
}
document.querySelectorAll('.review-nav a[href^="#"]').forEach(link=>link.addEventListener("click",event=>{event.preventDefault();focusTarget(get(link.getAttribute("href").slice(1)));}));
get("theme").addEventListener("click",()=>{const current=document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme:dark)").matches?"dark":"light");document.documentElement.dataset.theme=current==="dark"?"light":"dark";});
get("packet-file").value="";
get("packet-file").addEventListener("change",()=>{invalidateImport();const file=get("packet-file").files[0];get("clear").disabled=!file && !packet;get("open").disabled=!file || !session;get("export").disabled=!packet || !get("export-path").value.trim();get("status").textContent=file?"File selected locally. Open review to validate it. Nothing has been saved.":"Choose a local packet.";});
get("open").addEventListener("click",async()=>{
  const file=get("packet-file").files[0];if(!file)return;const generation=invalidateImport();const controller=new AbortController();pendingImport=controller;get("error").textContent="";get("error").hidden=true;get("open").disabled=true;get("clear").disabled=false;get("export").disabled=true;get("status").textContent="Validating this packet locally…";
  try{if(file.size>24*1024*1024)throw new Error("Packet exceeds the 24 MiB viewer limit.");const text=await file.text();if(generation!==importGeneration)return;const value=JSON.parse(text);const validated=await request("/validate",value,controller.signal);if(generation!==importGeneration)return;packet=validated;render();get("status").textContent="Private packet verified against the local catalog. Edits remain in memory until export.";}catch(e){if(generation!==importGeneration)return;clearReview();showError(e.message);}finally{if(generation===importGeneration){pendingImport=null;get("open").disabled=!get("packet-file").files.length;get("export").disabled=!packet || !get("export-path").value.trim();}}
});
get("return-question").addEventListener("click",()=>{
  if(!packet || !activeQuestionId)return;
  if(!get(activeQuestionId)){get("status-filter").value="all";get("theme-filter").value="all";renderItems();}
  focusTarget(get(activeQuestionId));
});
get("clear").addEventListener("click",clearReview);
window.addEventListener("pagehide",clearReview);
get("status-filter").addEventListener("change",()=>{if(packet)renderItems();});
get("theme-filter").addEventListener("change",()=>{if(packet)renderItems();});
get("draft-page-select").addEventListener("change",()=>{if(packet){draftPageIndex=packet.draft.pages.findIndex(p=>p.id===get("draft-page-select").value);draftView();}});
get("previous-page").addEventListener("click",()=>{if(packet && draftPageIndex>0){draftPageIndex--;draftView();}});
get("next-page").addEventListener("click",()=>{if(packet && draftPageIndex<packet.draft.pages.length-1){draftPageIndex++;draftView();}});
get("export-path").addEventListener("input",()=>{get("export").disabled=!packet || !!pendingImport || !get("export-path").value.trim();});
get("export").addEventListener("click",async()=>{
  if(!packet)return;const generation=importGeneration,revision=editRevision;get("error").textContent="";get("error").hidden=true;get("export").disabled=true;
  try{const result=await request("/export",{path:get("export-path").value,packet});if(generation===importGeneration)get("export-status").textContent=revision===editRevision?result.message:"Saved an earlier version. Newer reviewer edits remain unsaved. Export again to a new private path.";}catch(e){if(generation===importGeneration)showError(e.message);}finally{if(generation===importGeneration)get("export").disabled=!packet || !!pendingImport || !get("export-path").value.trim();}
});
try{const response=await fetch("/session",{cache:"no-store"});if(!response.ok)throw new Error("Local session unavailable");session=(await response.json()).session;get("open").disabled=!get("packet-file").files.length;get("status").textContent=get("packet-file").files.length?"Local viewer ready. Selected file is local; open review to validate it.":"Local viewer ready. Choose a private packet; nothing is saved automatically.";}catch(e){showError(e.message);get("status").textContent="Local viewer unavailable. Restart the local CLI server.";}
