// Pure helpers for the account explorer's ranking and comparison views.
// Values stay as reported strings until display; missing facts stay null, never zero.

/** Utilities with a reported value for `account` in `year`, largest first. */
export function rankUtilities(utilities, account, year) {
  const rows = [];
  let filings = 0;
  for (const [cid, records] of Object.entries(utilities)) {
    const f = records.find(r => r.year === year);
    if (!f) continue;
    filings += 1;
    const amount = f.additions_usd[account];
    if (amount == null) continue;
    rows.push({cid, company: f.company, amount, total: f.additions_usd.Total ?? null, report_id: f.report_id});
  }
  rows.sort((a, b) => Number(b.amount) - Number(a.amount) || a.company.localeCompare(b.company) || a.cid.localeCompare(b.cid));
  return {rows, filings, reporters: rows.length};
}

/** One row per year with each selected utility's value (null when unreported or no filing). */
export function compareRows(utilities, cids, account, years) {
  return years.map(year => ({
    year,
    values: cids.map(cid => {
      const f = (utilities[cid] || []).find(r => r.year === year);
      return {amount: f?.additions_usd[account] ?? null, total: f?.additions_usd.Total ?? null};
    }),
  }));
}

/** Percent of a utility's own reported total; null when either side is missing or the total is nonpositive. */
export function ownShare(amount, total) {
  if (amount == null || total == null || Number(total) <= 0) return null;
  return 100 * Number(amount) / Number(total);
}

// Exact numbers (including negative amounts) pass through; other text gets a spreadsheet-formula guard.
const cell = v => {
  const t = String(v ?? '');
  return `"${(/^-?\d+(\.\d+)?$/.test(t) ? t : t.replace(/^[=+@\-\t\r]/, m => "'" + m)).replace(/"/g, '""')}"`;
};
/** CSV for the current ranking view; values are exact reported dollars. */
export function rankingCsv(ranked, account, year) {
  const head = ['rank', 'year', 'account', 'cid', 'utility', 'account_additions_usd', 'reported_total_usd', 'share_of_own_total_pct', 'filing_id'];
  const body = ranked.rows.map((r, i) => {
    const s = ownShare(r.amount, r.total);
    return [i + 1, year, account, r.cid, r.company, r.amount, r.total ?? '', s == null ? '' : s.toFixed(1), r.report_id];
  });
  return [head, ...body].map(r => r.map(cell).join(',')).join('\r\n') + '\r\n';
}
