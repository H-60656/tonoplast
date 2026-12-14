import { useMemo, useState } from 'react';
import type { WorkspaceConfigDto } from '../lib/api';
import { api } from '../lib/api';
import { downloadCsv, formatCurrency, safeNumber } from '../lib/format';

const ACTION_VERDICTS = new Set([
  'UNMATCHED_PO',
  'SKU_REVIEW_REQUIRED',
  'INVALID_OR_MISSING_ETA',
  'CRITICAL_SHORT_SHIPMENT_EXPOSED',
  'SHORT_AGAINST_PO',
]);

const VERDICT_LABELS: Record<string, { label: string; badge: string }> = {
  CRITICAL_SHORT_SHIPMENT_EXPOSED: { label: 'Line Shortage', badge: 'bg-danger-soft text-danger border-danger/25' },
  SHORT_AGAINST_PO: { label: 'Short Against PO', badge: 'bg-warning-soft text-warning border-warning/25' },
  UNMATCHED_PO: { label: 'Unmatched PO', badge: 'bg-danger-soft text-danger border-danger/25' },
  SKU_REVIEW_REQUIRED: { label: 'SKU Review Needed', badge: 'bg-warning-soft text-warning border-warning/25' },
  INVALID_OR_MISSING_ETA: { label: 'Missing ETA', badge: 'bg-warning-soft text-warning border-warning/25' },
  DUPLICATE_PAYLOAD_SUPPRESSED: { label: 'Duplicate Ignored', badge: 'bg-surface-muted text-moss border-border' },
  FALSE_STARVATION_CLEARED_BY_UDF: { label: 'UOM/SKU Resolved', badge: 'bg-sage-soft text-forest border-forest/25' },
  HARMONIZED_BUFFER_RESTORED: { label: 'Buffer Restored', badge: 'bg-sage-soft text-forest border-forest/25' },
  CLEAN_MATCH: { label: 'Clean Match', badge: 'bg-sage-soft text-forest border-forest/25' },
};

interface TriageTabProps {
  config: WorkspaceConfigDto | null;
  triageRows: Record<string, unknown>[];
  onGoImport: () => void;
  onLoadDemo: () => Promise<void>;
  onRefresh: () => Promise<void>;
}

export function TriageTab({ config, triageRows, onGoImport, onLoadDemo, onRefresh }: TriageTabProps) {
  const [filterMode, setFilterMode] = useState<'all' | 'action' | 'resolved'>('all');
  const [search, setSearch] = useState('');
  const [selectedAsn, setSelectedAsn] = useState('');
  const [partInput, setPartInput] = useState('');
  const [qtyInput, setQtyInput] = useState('');
  const [uomInput, setUomInput] = useState('EA');
  const [etaInput, setEtaInput] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return triageRows.filter((row) => {
      const verdict = String(row.operational_verdict || '');
      if (filterMode === 'action' && !ACTION_VERDICTS.has(verdict)) return false;
      if (filterMode === 'resolved' && ACTION_VERDICTS.has(verdict)) return false;
      if (!q) return true;
      return (
        String(row.asn_line_id || '').toLowerCase().includes(q) ||
        String(row.po_number_ref || '').toLowerCase().includes(q) ||
        String(row.supplier_name || '').toLowerCase().includes(q) ||
        String(row.raw_supplier_sku || '').toLowerCase().includes(q) ||
        String(row.resolved_part_num || '').toLowerCase().includes(q)
      );
    });
  }, [triageRows, filterMode, search]);

  const activeRow = useMemo(() => {
    if (!filtered.length) return null;
    return filtered.find((r) => String(r.asn_line_id) === selectedAsn) || filtered[0];
  }, [filtered, selectedAsn]);

  if (!triageRows.length) {
    return (
      <div className="rounded-2xl border border-border bg-surface p-8 space-y-4">
        <h2 className="text-lg font-bold text-ink">Workspace Ready &mdash; No Dispatch Data Loaded</h2>
        <p className="text-sm text-moss max-w-2xl leading-relaxed">
          Start by uploading your Purchase Orders, Inventory Counts, and Supplier Dispatches in{' '}
          <strong>3. Import &amp; Templates</strong>, or load the synthetic manufacturing dataset to inspect UOM normalization, unmatched PO detection, True ATP, and BOM shortages.
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={onGoImport}
            className="rounded-xl bg-forest px-4 py-2.5 text-sm font-semibold text-white hover:bg-canopy transition-colors"
          >
            Open 3. Import &amp; Templates
          </button>
          <button
            type="button"
            onClick={onLoadDemo}
            className="rounded-xl border border-border bg-ivory px-4 py-2.5 text-sm font-semibold text-ink hover:border-forest transition-colors"
          >
            Load Sample Plant Dataset
          </button>
        </div>
      </div>
    );
  }

  const actionCount = triageRows.filter((r) => ACTION_VERDICTS.has(String(r.operational_verdict || ''))).length;
  const resolvedCount = triageRows.length - actionCount;

  const populateForm = (row: Record<string, unknown>) => {
    setSelectedAsn(String(row.asn_line_id || ''));
    setPartInput(String(row.resolved_part_num || row.po_internal_part_num || ''));
    setQtyInput(String(safeNumber(row.harmonized_shipped_qty || row.raw_shipped_qty)));
    setUomInput(String(row.normalized_uom || row.po_ordered_uom || 'EA'));
    setEtaInput(String(row.normalized_eta_date || new Date().toISOString().slice(0, 10)).slice(0, 10));
    setStatusMsg(null);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-ink">Reconciliation Exception Queue</h2>
          <p className="text-xs text-moss">
            Surfaces unmatched POs, SKU/UOM conversions, short shipments, and duplicate notices cleanly.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-border bg-surface p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setFilterMode('all')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'all' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
            >
              All ({triageRows.length})
            </button>
            <button
              type="button"
              onClick={() => setFilterMode('action')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'action' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
            >
              Action ({actionCount})
            </button>
            <button
              type="button"
              onClick={() => setFilterMode('resolved')}
              className={`rounded-md px-2.5 py-1 font-medium ${filterMode === 'resolved' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
            >
              Resolved ({resolvedCount})
            </button>
          </div>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter SKU, PO, supplier..."
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink placeholder:text-moss"
          />
          <button
            type="button"
            onClick={() => downloadCsv('tonoplast_reconciliation_queue.csv', filtered)}
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-forest"
          >
            Export CSV
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-2xs">
        <table className="min-w-full divide-y divide-border text-left text-xs">
          <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
            <tr>
              <th className="px-2.5 py-2 font-semibold">Status</th>
              <th className="px-2.5 py-2 font-semibold">Dispatch</th>
              <th className="px-2.5 py-2 font-semibold">PO</th>
              <th className="px-2.5 py-2 font-semibold">Supplier</th>
              <th className="px-2.5 py-2 font-semibold">Submitted SKU / Qty</th>
              <th className="px-2.5 py-2 font-semibold">Resolved SKU</th>
              <th className="px-2.5 py-2 text-right font-semibold">Norm / PO Qty</th>
              <th className="px-2.5 py-2 text-right font-semibold">Exposure</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-light">
            {filtered.slice(0, 100).map((row) => {
              const id = String(row.asn_line_id || '');
              const verdict = String(row.operational_verdict || '');
              const badge = VERDICT_LABELS[verdict] || {
                label: verdict,
                badge: 'bg-surface-muted text-ink border-border',
              };
              const isSelected = activeRow && String(activeRow.asn_line_id) === id;
              return (
                <tr
                  key={id}
                  onClick={() => populateForm(row)}
                  className={`cursor-pointer transition-colors ${isSelected ? 'bg-sage-soft/45' : 'hover:bg-ivory/60'}`}
                >
                  <td className="px-2.5 py-2 whitespace-nowrap">
                    <span className={`inline-flex rounded-md border px-2 py-0.5 text-[11px] font-semibold ${badge.badge}`}>
                      {badge.label}
                    </span>
                  </td>
                  <td className="px-2.5 py-2 font-mono font-semibold text-ink whitespace-nowrap">{id}</td>
                  <td className="px-2.5 py-2 font-mono text-moss whitespace-nowrap">{String(row.po_number_ref || '—')}</td>
                  <td className="px-2.5 py-2 text-ink max-w-[140px] truncate" title={String(row.supplier_name || '')}>
                    {String(row.supplier_name || row.supplier_id || '—')}
                  </td>
                  <td className="px-2.5 py-2 font-mono text-moss max-w-[175px] truncate">
                    {String(row.raw_supplier_sku || '')} ({safeNumber(row.raw_shipped_qty)} {String(row.raw_shipped_uom || '')})
                  </td>
                  <td className="px-2.5 py-2 font-mono text-forest whitespace-nowrap">{String(row.resolved_part_num || '—')}</td>
                  <td className="px-2.5 py-2 text-right font-mono tabular-nums whitespace-nowrap">
                    {safeNumber(row.harmonized_shipped_qty).toLocaleString()} / {safeNumber(row.po_ordered_qty).toLocaleString()}
                  </td>
                  <td className="px-2.5 py-2 text-right font-mono font-semibold tabular-nums whitespace-nowrap">
                    {formatCurrency(row.revenue_at_risk_net, config || undefined)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {activeRow && (
        <div className="rounded-xl border border-border bg-surface p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-light pb-3">
            <div>
              <h3 className="text-sm font-bold text-ink">Manual Review &amp; Cryptographic Approval</h3>
              <p className="text-xs text-moss">
                Commits an immutable local SHA-256 ledger event for <span className="font-mono font-semibold text-ink">{String(activeRow.asn_line_id)}</span>.
              </p>
            </div>
            {statusMsg && <span className="text-xs font-medium text-forest">{statusMsg}</span>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-moss">Resolved Part Num</span>
              <input
                value={partInput || String(activeRow.resolved_part_num || '')}
                onChange={(e) => setPartInput(e.target.value)}
                className="w-full rounded-lg border border-border bg-ivory/60 px-3 py-2 font-mono text-xs text-ink"
              />
            </label>
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-moss">Normalized Qty</span>
              <input
                type="number"
                value={qtyInput || String(safeNumber(activeRow.harmonized_shipped_qty || activeRow.raw_shipped_qty))}
                onChange={(e) => setQtyInput(e.target.value)}
                className="w-full rounded-lg border border-border bg-ivory/60 px-3 py-2 font-mono text-xs text-ink"
              />
            </label>
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-moss">Normalized UOM</span>
              <input
                value={uomInput}
                onChange={(e) => setUomInput(e.target.value)}
                className="w-full rounded-lg border border-border bg-ivory/60 px-3 py-2 font-mono text-xs text-ink"
              />
            </label>
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-moss">Normalized ETA Date</span>
              <input
                type="date"
                value={etaInput || String(activeRow.normalized_eta_date || new Date().toISOString().slice(0, 10)).slice(0, 10)}
                onChange={(e) => setEtaInput(e.target.value)}
                className="w-full rounded-lg border border-border bg-ivory/60 px-3 py-2 font-mono text-xs text-ink"
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              disabled={submitting}
              onClick={async () => {
                setSubmitting(true);
                setStatusMsg(null);
                try {
                  await api.approveOverride({
                    asn_line_id: String(activeRow.asn_line_id),
                    resolved_part_num: (partInput || String(activeRow.resolved_part_num || 'UNKNOWN')).trim(),
                    normalized_qty: safeNumber(qtyInput || activeRow.harmonized_shipped_qty),
                    normalized_uom: uomInput.trim() || 'EA',
                    normalized_eta_date: (etaInput || new Date().toISOString().slice(0, 10)).slice(0, 10),
                    action: 'PLANNER_APPROVED_EXPEDITE',
                    user: 'cockpit_operator',
                  });
                  await onRefresh();
                  setStatusMsg('Approved and recorded in SHA-256 audit ledger.');
                } catch (err) {
                  setStatusMsg(err instanceof Error ? err.message : 'Approval failed.');
                } finally {
                  setSubmitting(false);
                }
              }}
              className="rounded-lg bg-forest px-4 py-2 text-xs font-semibold text-white hover:bg-canopy disabled:opacity-50"
            >
              Approve &amp; Log Override
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={async () => {
                setSubmitting(true);
                setStatusMsg(null);
                try {
                  await api.revertOverride(String(activeRow.asn_line_id));
                  await onRefresh();
                  setStatusMsg('Reverted override and logged rollback hash.');
                } catch (err) {
                  setStatusMsg(err instanceof Error ? err.message : 'Revert failed.');
                } finally {
                  setSubmitting(false);
                }
              }}
              className="rounded-lg border border-border bg-ivory px-4 py-2 text-xs font-semibold text-ink hover:border-danger disabled:opacity-50"
            >
              Revert Override
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
