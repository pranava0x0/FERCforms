/* Source-only case preparation: deterministic retrieval, no generated claims. */
const norm = value => String(value || "").replace(/\s+/g, " ").trim();
const docketKey = value => norm(value).toUpperCase();
export const pageUrl = (url, page) => `${url.split("#")[0]}#page=${page}`;
const groupNames = ["Same case", "Same utility history", "Same-state examples", "Other-state analogies"];

export function prepareBrief(index, input) {
  if (index.schema_version !== 1 || !Array.isArray(index.documents)) throw new Error("Unsupported brief data. Reload after the site is rebuilt.");
  const scope = { jurisdiction: input.jurisdiction, company: input.company || "", docket: docketKey(input.docket),
    as_of: input.as_of, theme: input.theme || "", phrase: norm(input.phrase), analogies: !!input.analogies };
  if (!["VA", "SC"].includes(scope.jurisdiction)) throw new Error("Choose Virginia or South Carolina.");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(scope.as_of || "") || !Number.isFinite(Date.parse(scope.as_of))
      || new Date(scope.as_of).toISOString().slice(0, 10) !== scope.as_of) throw new Error("Enter a valid review-as-of date.");
  if (scope.company && !index.documents.some(d => d.jurisdiction === scope.jurisdiction && d.company === scope.company)) throw new Error("Choose a utility from the selected state.");
  if (scope.theme && !index.themes.includes(scope.theme)) throw new Error("Choose a topic in this pilot.");
  const documents = index.documents.filter(d => d.jurisdiction === scope.jurisdiction || scope.analogies);
  const ledger = documents.map(d => {
    const reason = !d.issued_date ? "Date unknown — excluded" : d.issued_date > scope.as_of ? "Issued after cutoff — excluded"
      : !d.receipt.pdf_sha256 ? "Source PDF unavailable in verification snapshot"
      : !d.receipt.readable_pages ? "No readable PDF text"
      : !d.passages.length ? "Readable source; no selected annotations" : "Selected source-checked passages searched";
    return { document: d, reason, eligible: !!d.issued_date && d.issued_date <= scope.as_of };
  });
  const eligible = ledger.filter(l => l.eligible).map(l => l.document);
  const searched = eligible.filter(d => d.receipt.readable_pages > 0 && d.passages.length);
  const results = [];
  for (const d of searched) {
    const group = d.jurisdiction !== scope.jurisdiction ? 3 : scope.docket && docketKey(d.docket) === scope.docket ? 0
      : scope.company && d.company === scope.company ? 1 : 2;
    for (const a of d.passages) {
      if (scope.theme && a.theme !== scope.theme) continue;
      if (scope.phrase && !norm(`${a.quote} ${a.attribution_quote} ${a.speaker}`).toLowerCase().includes(scope.phrase.toLowerCase())) continue;
      results.push({ document: d, passage: a, group: groupNames[group], group_order: group,
        match_reason: [scope.theme ? `Topic: ${scope.theme}` : "Selected topic passage",
          scope.phrase ? `Literal phrase: ${scope.phrase}` : "No phrase restriction"].join("; ") });
    }
  }
  results.sort((a,b) => a.group_order-b.group_order || (b.document.issued_date || "").localeCompare(a.document.issued_date || "")
    || a.document.id.localeCompare(b.document.id) || a.passage.id.localeCompare(b.passage.id));
  const matched = [...new Map(results.map(r => [r.document.id, r.document])).values()];
  const coverage = { held_documents: documents.length, date_eligible_documents: eligible.length,
    later_documents_excluded: ledger.filter(l => l.reason.startsWith("Issued after")).length,
    undated_documents_excluded: ledger.filter(l => !l.document.issued_date).length,
    readable_documents: eligible.filter(d => d.receipt.readable_pages > 0).length,
    searched_documents: searched.length, unannotated_documents: eligible.filter(d => !d.passages.length).length,
    source_unavailable_documents: eligible.filter(d => !d.receipt.pdf_sha256).length,
    documents_with_scanned_pages: eligible.filter(d => d.receipt.scanned_pages.length).length,
    matched_documents: matched.length, matched_passages: results.length,
    matched_cases: new Set(matched.filter(d => d.docket).map(d => `${d.jurisdiction}:${docketKey(d.docket)}`)).size,
    ungrouped_matched_documents: matched.filter(d => !d.docket).length };
  return { scope, coverage, ledger, results, corpus_version: index.corpus_version, roles: index.roles, outcomes: index.outcomes };
}

const md = value => String(value ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/([\\`*_[\]#])/g,"\\$1");
const mdLink = (label, url) => `[${md(label)}](<${url.replace(/>/g,"%3E").replace(/</g,"%3C")}>)`;
export function markdownBrief(brief) {
  const s = brief.scope;
  const lines = ["# Case-preparation brief", "", `State: ${s.jurisdiction} · Review as of: ${s.as_of}`,
    `Utility: ${md(s.company || "All held utilities")} · Target docket: ${md(s.docket || "Not supplied")}`,
    `Topic: ${md(s.theme || "All pilot topics")} · Literal phrase: ${md(s.phrase || "None")}`,
    `Other-state analogies: ${s.analogies ? "Included" : "Excluded"}`, `Corpus version: ${brief.corpus_version}`, "",
    "Search covers selected source-checked passages, not full documents or complete dockets. Positions are not outcomes. No match does not establish compliance. Dates are document issuance dates; this is a retrospective library view, not proof that every source was held on the review date.", "", "## Coverage", ""];
  Object.entries(brief.coverage).forEach(([k,v]) => lines.push(`- ${k === "documents_with_scanned_pages" ? "documents with low-text page flags" : k.replaceAll("_"," ")}: ${v}`));
  let group = "";
  for (const r of brief.results) {
    const d = r.document, a = r.passage;
    if (r.group !== group) { group = r.group; lines.push("",`## ${group}`,""); }
    lines.push(`### ${md(a.theme)}`, `${md(d.company)} · ${md(d.docket || "Docket not captured")} · ${d.issued_date}`,
      `Document: ${md(d.doc_type)} · Issuer/source: ${md(d.source)} · Captured: ${d.captured_at}`,
      `Annotation checked: ${a.captured_at} · PDF SHA256: ${a.pdf_sha256}`,
      `Speaker: ${md(a.speaker)} · ${brief.roles[a.statement_role]} · ${brief.outcomes[a.outcome]}`,
      `Match: ${md(r.match_reason)} · Evidence ID: ${a.id}`, "",
      ...a.quote.split("\n").map(line => `> ${md(line)}`), "", mdLink(`Source PDF p. ${a.pdf_page}`,pageUrl(a.source_url,a.pdf_page)),
      "", "Attribution basis:", ...a.attribution_quote.split("\n").map(line => `> ${md(line)}`),
      mdLink(`Attribution PDF p. ${a.attribution_page}`,pageUrl(a.source_url,a.attribution_page)), "");
  }
  if (!brief.results.length) lines.push("", "No match in the searched passages.");
  lines.push("", "## Held-document chronology and search coverage", "");
  brief.ledger.forEach(({document:d,reason}) => lines.push(`- ${d.issued_date || "Date unknown"} · ${md(d.company)} · ${md(d.docket || "Ungrouped")} · ${mdLink(d.doc_type,d.source_url)} — ${reason}`));
  return lines.join("\n")+"\n";
}

export function csvCell(value) {
  let s = String(value ?? "");
  if (/^[\s\uFEFF]*[=+@-]/u.test(s)) s = "'" + s;
  return '"' + s.replaceAll('"','""') + '"';
}
export function csvBrief(brief) {
  const columns = ["record_type","corpus_version","review_as_of","jurisdiction","company","docket","issued_date","doc_type","source","captured_at","group","evidence_id","theme","speaker","statement_role","outcome","quote","pdf_page","source_url","attribution_quote","attribution_page","attribution_source_url","annotation_captured_at","pdf_sha256","match_reason","coverage"];
  const rows = [{record_type:"scope",corpus_version:brief.corpus_version,review_as_of:brief.scope.as_of,coverage:JSON.stringify({scope:brief.scope,counts:brief.coverage})}];
  const identity = d => ({jurisdiction:d.jurisdiction,company:d.company,docket:d.docket,issued_date:d.issued_date,doc_type:d.doc_type,source:d.source,captured_at:d.captured_at});
  brief.results.forEach(r => { const a=r.passage; rows.push({record_type:"evidence",corpus_version:brief.corpus_version,review_as_of:brief.scope.as_of,...identity(r.document),group:r.group,evidence_id:a.id,theme:a.theme,speaker:a.speaker,statement_role:brief.roles[a.statement_role],outcome:brief.outcomes[a.outcome],quote:a.quote,pdf_page:a.pdf_page,source_url:pageUrl(a.source_url,a.pdf_page),attribution_quote:a.attribution_quote,attribution_page:a.attribution_page,attribution_source_url:pageUrl(a.source_url,a.attribution_page),annotation_captured_at:a.captured_at,pdf_sha256:a.pdf_sha256,match_reason:r.match_reason}); });
  brief.ledger.forEach(({document:d,reason}) => rows.push({record_type:"document",...identity(d),source_url:d.source_url,coverage:reason}));
  return [columns,...rows.map(r => columns.map(c => r[c]))].map(row => row.map(csvCell).join(",")).join("\r\n")+"\r\n";
}

function node(tag, text, cls) {
  const n=document.createElement(tag); if(text != null)n.textContent=text; if(cls)n.className=cls;return n;
}
function sourceLink(label,url) {
  const n=node("a",label,"btn-secondary"); n.href=url;n.target="_blank";n.rel="noopener";return n;
}
function renderBrief(brief) {
  const summary=document.getElementById("brief-summary"),results=document.getElementById("brief-results");
  summary.replaceChildren(node("h2",`${brief.coverage.matched_passages} passages · ${brief.coverage.matched_documents} documents · ${brief.coverage.matched_cases} cases`),
    node("p",`Review as of ${brief.scope.as_of}. ${brief.scope.jurisdiction} · ${brief.scope.company || "All held utilities"}.`),
    node("p",`Docket priority: ${brief.scope.docket || "None"}. Topic: ${brief.scope.theme || "All pilot topics"}. Literal phrase: ${brief.scope.phrase || "None"}. Other-state analogies: ${brief.scope.analogies ? "Included" : "Excluded"}.`),
    node("p",`Coverage: ${brief.coverage.searched_documents} annotated documents searched of ${brief.coverage.date_eligible_documents} date-eligible documents (${brief.coverage.held_documents} held); ${brief.coverage.source_unavailable_documents} sources unavailable; ${brief.coverage.documents_with_scanned_pages} documents have low-text page flags. Expand coverage for exclusions and source links.`));
  const counts=node("dl",null,"brief-counts");
  Object.entries(brief.coverage).forEach(([key,value]) => counts.append(node("dt",key === "documents_with_scanned_pages" ? "documents with low-text page flags" : key.replaceAll("_"," ")),node("dd",String(value))));
  document.getElementById("brief-coverage-counts").replaceChildren(counts);
  const ledger=document.getElementById("brief-ledger");ledger.replaceChildren();
  brief.ledger.forEach(({document:d,reason}) => {
    const li=node("li");li.append(node("span",`${d.issued_date || "Date unknown"} · ${d.jurisdiction} · ${d.company} · ${d.docket || "Ungrouped"}. ${reason}. `),sourceLink(d.doc_type,d.source_url));ledger.append(li);
  });
  results.replaceChildren();let group="";
  for (const r of brief.results) {
    const d=r.document,a=r.passage;
    if(r.group!==group){group=r.group;results.append(node("h2",group));}
    const card=node("article",null,"brief-card");card.dataset.evidenceId=a.id;
    card.append(node("h3",a.theme),node("p",`${d.company} · ${d.docket || "Docket not captured"} · ${d.issued_date}`),
      node("p",`${d.doc_type} · ${d.source} · Captured ${d.captured_at}`,"citation-note"));
    const labels=node("p",`${a.speaker} · ${brief.roles[a.statement_role]} · ${brief.outcomes[a.outcome]}`,"brief-annotation");
    labels.append(" ",sourceLink("Check attribution",pageUrl(a.source_url,a.attribution_page)));
    card.append(labels,node("blockquote",a.quote),sourceLink(`Source PDF · p. ${a.pdf_page}`,pageUrl(a.source_url,a.pdf_page)),node("p",r.match_reason,"citation-note"));
    card.append(node("p",`Annotation checked ${a.captured_at} · PDF SHA256 ${a.pdf_sha256}`,"citation-note"));
    const basis=node("details",null,"amount-citation");basis.append(node("summary","Read attribution basis"),node("blockquote",a.attribution_quote),sourceLink(`Attribution PDF · p. ${a.attribution_page}`,pageUrl(a.source_url,a.attribution_page)));
    card.append(basis);results.append(card);
  }
  if(!brief.results.length)results.append(node("p","No match in the searched passages. Change the topic, phrase or cutoff, or use the coverage list to open unannotated sources.","brief-card"));
}

async function init() {
  let index,brief;
  const form=document.getElementById("brief-form"),error=document.getElementById("brief-error"),status=document.getElementById("brief-status");
  const get=id=>document.getElementById(id);
  get("theme-toggle").addEventListener("click",()=>{
    const next=document.documentElement.dataset.theme==="dark" ? "light" : "dark";
    document.documentElement.dataset.theme=next;
    try {localStorage.setItem("ferc-theme",next);} catch(e) {}
  });
  function input(){return {jurisdiction:get("brief-state").value,company:get("brief-company").value,docket:get("brief-docket").value,as_of:get("brief-date").value,theme:get("brief-theme").value,phrase:get("brief-phrase").value,analogies:get("brief-analogies").checked};}
  function generate(){
    try {brief=prepareBrief(index,input());renderBrief(brief);error.hidden=true;status.textContent="Brief ready. Coverage and source links are below.";
      get("export-markdown").disabled=get("export-csv").disabled=false;
    } catch(e){error.textContent=e.message;error.hidden=false;get("export-markdown").disabled=get("export-csv").disabled=true;}
  }
  function companies(){const sel=get("brief-company");sel.replaceChildren(new Option("All held utilities",""),...Array.from(new Set(index.documents.filter(d=>d.jurisdiction===get("brief-state").value).map(d=>d.company))).sort().map(c=>new Option(c,c)));}
  try {
    const response=await fetch("data/case_preparation.json");if(!response.ok)throw new Error(`HTTP ${response.status}`);index=await response.json();
    if(index.schema_version!==1)throw new Error("Unsupported brief data version");
    get("brief-theme").append(...index.themes.map(t=>new Option(t,t)));
    get("brief-date").value=index.documents.map(d=>d.receipt.verified_at).sort().at(-1);
    companies();form.querySelectorAll("input,select,button").forEach(el=>el.disabled=false);generate();
  } catch(e){error.textContent=`Couldn’t load the brief data: ${e.message}. Reload to retry.`;error.hidden=false;status.textContent="Brief unavailable.";return;}
  get("brief-state").addEventListener("change",companies);
  form.addEventListener("input",()=>{status.textContent="Scope changed. Generate the brief to apply it.";get("export-markdown").disabled=get("export-csv").disabled=true;});
  form.addEventListener("submit",e=>{e.preventDefault();generate();});
  for(const [id,content,type,ext] of [["export-markdown",markdownBrief,"text/markdown","md"],["export-csv",csvBrief,"text/csv","csv"]])get(id).addEventListener("click",()=>{
    const url=URL.createObjectURL(new Blob([content(brief)],{type:`${type};charset=utf-8`}));const a=node("a");a.href=url;a.download=`case-brief-${brief.scope.jurisdiction}-${brief.scope.as_of}.${ext}`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
}
if(typeof document!=="undefined")init();
