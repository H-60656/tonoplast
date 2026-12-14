import { useMemo, useState } from 'react';
import type { WorkspaceConfigDto } from '../lib/api';
import { downloadCsv, formatCurrency, safeNumber } from '../lib/format';

const AP_LABELS: Record<string, { label: string; badge: string }> = {
  DUPLICATE_INVOICE: { label: 'Duplicate Invoice', badge: 'bg-danger-soft text-danger border-danger/25' },
  RATE_ABOVE_PO: { label: 'Rate Overcharge vs PO', badge: 'bg-warning-soft text-warning border-warning/25' },
  INVOICE_EXCEEDS_GRN: { label: 'Billed Exceeds GRN', badge: 'bg-danger-soft text-danger border-danger/25' },
  UNMATCHED_PO: { label: 'Unmatched PO', badge: 'bg-warning-soft text-warning border-warning/25' },
  SHORT_DELIVERY_VARIANCE: { label: 'Short Delivery Variance', badge: 'bg-warning-soft text-warning border-warning/25' },
  CLEAN_3WAY_MATCH: { label: 'Clean 3-Way Match', badge: 'bg-sage-soft text-forest border-forest/25' },
};

interface ApReconciliationTabProps {
  config: WorkspaceConfigDto | null;
  apRows: Record<string, unknown>[];
  apSummary: Record<string, unknown>;
  onGoImport: () => void;
  onLoadDemo: () => Promise<void>;
}

export function ApReconciliationTab({
  config,
  apRows,
  apSummary,
  onGoImport,
  onLoadDemo,
}: ApReconciliationTabProps) {
  const [filterMode, setFilterMode] = useState<'all' | 'disputed' | 'flagged'>('all');

  const filtered = useMemo(() => {
    return apRows.filter((row) => {
      if (filterMode === 'disputed') return safeNumber(row.disputed_cash_amount) > 0;
      if (filterMode === 'flagged') return String(row.ap_verdict || '') !== 'CLEAN_3WAY_MATCH';
      return true;
    });
  }, [apRows, filterMode]);

  if (!apRows.length) {
    return (
      <div className="rounded-2xl border border-border bg-surface p-8 space-y-4">
        <h2 className="text-lg font-bold text-ink">3-Way AP Cash Defense (PO &harr; ASN/GRN &harr; Invoice)</h2>
        <p className="text-sm text-moss max-w-2xl leading-relaxed">
          No supplier invoices loaded yet. Upload a vendor bill export to <code>SUPPLIER_INVOICES</code> in{' '}
          <strong>3. Import &amp; Templates</strong>, or load the sample manufacturing dataset to inspect 3-way AP discrepancy detection.
        </p>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={onGoImport}
            className="rounded-xl bg-forest px-4 py-2.5 text-sm font-semibold text-white hover:bg-canopy"
          >
            Import Invoices
          </button>
          <button
            type="button"
            onClick={onLoadDemo}
            className="rounded-xl border border-border bg-ivory px-4 py-2.5 text-sm font-semibold text-ink hover:border-forest"
          >
            Load Sample Plant &amp; AP Dataset
          </button>
        </div>
      </div>
    );
  }

  const totalBilled = safeNumber(apSummary.total_billed_amount);
  const disputedCash = safeNumber(apSummary.disputed_cash_amount);
  const approvedPayable = safeNumber(apSummary.approved_payable_amount);
  const rateOver = safeNumber(apSummary.rate_overcharge_amount);
  const qtyOver = safeNumber(apSummary.qty_overbill_amount);
  const flaggedCount = safeNumber(apSummary.flagged_invoice_count);

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-ink">3-Way AP Cash Defense (PO &harr; ASN/GRN &harr; Invoice)</h2>
          <p className="text-xs text-moss">
            Cross-checks supplier bills against PO unit rates and harmonized GRN receipts before accounts payable release.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-border bg-surface p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setFilterMode('all')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'all' ? 'bg-forest text-white' : 'text-moss'}`}
            >
              All ({apRows.length})
            </button>
            <button
              type="button"
              onClick={() => setFilterMode('disputed')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'disputed' ? 'bg-forest text-white' : 'text-moss'}`}
            >
              Disputed Cash
            </button>
            <button
              type="button"
              onClick={() => setFilterMode('flagged')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'flagged' ? 'bg-forest text-white' : 'text-moss'}`}
            >
              All Exceptions ({flaggedCount})
            </button>
          </div>
          <button
            type="button"
            onClick={() => downloadCsv('tonoplast_ap_discrepancies.csv', filtered)}
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-forest"
          >
            Export CSV
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="rounded-xl border border-border bg-surface p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">Invoices Billed</div>
          <div className="mt-1 text-xl font-bold text-ink tabular-nums">{formatCurrency(totalBilled, config || undefined)}</div>
          <div className="text-xs text-moss">{apRows.length.toLocaleString()} Line(s) Audited</div>
        </div>
        <div className="rounded-xl border border-danger/25 bg-danger-soft/40 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-danger">Blocked Cash Leak</div>
          <div className="mt-1 text-xl font-bold text-danger tabular-nums">{formatCurrency(disputedCash, config || undefined)}</div>
          <div className="text-xs text-danger/90">{flaggedCount.toLocaleString()} Flagged Line(s)</div>
        </div>
        <div className="rounded-xl border border-forest/25 bg-sage-soft/40 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-forest">Approved Payable</div>
          <div className="mt-1 text-xl font-bold text-canopy tabular-nums">{formatCurrency(approvedPayable, config || undefined)}</div>
          <div className="text-xs text-forest">Verified against GRN &amp; PO</div>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">Rate vs Qty Overcharges</div>
          <div className="mt-1 text-xl font-bold text-ink tabular-nums">{formatCurrency(rateOver, config || undefined)}</div>
          <div className="text-xs text-moss">Qty Overbill: {formatCurrency(qtyOver, config || undefined)}</div>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-2xs">
        <table className="min-w-full divide-y divide-border text-left text-xs">
          <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
            <tr>
              <th className="px-3.5 py-2.5 font-semibold">Invoice</th>
              <th className="px-3.5 py-2.5 font-semibold">Verdict</th>
              <th className="px-3.5 py-2.5 font-semibold">PO Ref</th>
              <th className="px-3.5 py-2.5 font-semibold">Part Num</th>
              <th className="px-3.5 py-2.5 text-right font-semibold">Billed / GRN Qty</th>
              <th className="px-3.5 py-2.5 text-right font-semibold">Billed / PO Rate</th>
              <th className="px-3.5 py-2.5 text-right font-semibold">Blocked Cash</th>
              <th className="px-3.5 py-2.5 text-right font-semibold">Approved Payable</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-light">
            {filtered.map((row, idx) => {
              const verdict = String(row.ap_verdict || '');
              const meta = AP_LABELS[verdict] || { label: verdict, badge: 'bg-surface-muted text-ink border-border' };
              const disputed = safeNumber(row.disputed_cash_amount);
              return (
                <tr key={idx} className="hover:bg-ivory/60">
                  <td className="px-3.5 py-2.5 font-mono font-semibold text-ink whitespace-nowrap">{String(row.invoice_number || '')}</td>
                  <td className="px-3.5 py-2.5 whitespace-nowrap">
                    <span className={`inline-flex rounded-md border px-2 py-0.5 text-[11px] font-semibold ${meta.badge}`}>
                      {meta.label}
                    </span>
                  </td>
                  <td className="px-3.5 py-2.5 font-mono text-moss whitespace-nowrap">{String(row.po_number_ref || '—')}</td>
                  <td className="px-3.5 py-2.5 font-mono text-forest whitespace-nowrap">{String(row.internal_part_num || '—')}</td>
                  <td className="px-3.5 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                    {safeNumber(row.harmonized_billed_qty).toLocaleString()} / {safeNumber(row.effective_grn_received_qty).toLocaleString()}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                    {safeNumber(row.effective_billed_unit_price).toFixed(2)} / {safeNumber(row.po_unit_price).toFixed(2)}
                  </td>
                  <td className={`px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums whitespace-nowrap ${disputed > 0 ? 'text-danger' : 'text-moss'}`}>
                    {formatCurrency(disputed, config || undefined)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-mono font-semibold text-forest tabular-nums whitespace-nowrap">
                    {formatCurrency(row.approved_payable_amount, config || undefined)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
