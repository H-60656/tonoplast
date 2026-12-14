import { useEffect, useState } from 'react';
import { api, type SummaryDto, type TableSchemaMeta } from '../lib/api';

interface AuditSqlTabProps {
  summary: SummaryDto | null;
}

export function AuditSqlTab({ summary }: AuditSqlTabProps) {
  const [subTab, setSubTab] = useState<'ledger' | 'sql' | 'schema'>('ledger');
  const [chainValid, setChainValid] = useState(true);
  const [auditEntries, setAuditEntries] = useState<Record<string, unknown>[]>([]);
  const [schemas, setSchemas] = useState<{ schema: string; tables: TableSchemaMeta[]; views: string[] } | null>(null);
  const [sqlText, setSqlText] = useState('');
  const [sqlResult, setSqlResult] = useState<{ columns: string[]; rows: Record<string, unknown>[]; count: number } | null>(null);
  const [sqlError, setSqlError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const schemaName = schemas?.schema || 'tonoplast';
  const presets: Record<string, string> = {
    'Quarantined / Flagged Dispatches': `SELECT asn_line_id, po_number_ref, raw_supplier_sku, resolved_part_num, operational_verdict, revenue_at_risk_net FROM ${schemaName}.vw_triage_dispatch_queue LIMIT 50`,
    '3-Way AP Discrepancies': `SELECT invoice_number, po_number_ref, internal_part_num, harmonized_billed_qty, effective_grn_received_qty, po_unit_price, effective_billed_unit_price, disputed_cash_amount, ap_verdict FROM ${schemaName}.vw_ap_three_way_reconciliation ORDER BY disputed_cash_amount DESC LIMIT 50`,
    'Warehouse True ATP': `SELECT storage_bin_id, internal_part_num, erp_system_on_hand_qty, wms_physical_counted_qty, phantom_inventory_qty, true_pickable_atp_qty FROM ${schemaName}.vw_inventory_true_atp ORDER BY phantom_inventory_qty DESC LIMIT 50`,
    'BOM Component Shortages': `SELECT assembly_line_id, component_part_num, gross_required_qty, harmonized_total_available_qty, true_net_deficit_qty, hours_to_starvation_harmonized FROM ${schemaName}.vw_bom_line_starvation_risk ORDER BY true_net_deficit_qty DESC LIMIT 50`,
  };

  useEffect(() => {
    api.getAudit().then((res) => {
      setChainValid(res.chain_valid);
      setAuditEntries(res.entries);
    }).catch(() => {});
    api.getSchemas().then((res) => {
      setSchemas(res);
      setSqlText((prev) =>
        prev ||
        `SELECT asn_line_id, po_number_ref, raw_supplier_sku, resolved_part_num, operational_verdict, revenue_at_risk_net FROM ${res.schema}.vw_triage_dispatch_queue LIMIT 50`,
      );
    }).catch(() => {});
  }, [summary?.telemetry]);

  const executeQuery = async () => {
    setRunning(true);
    setSqlError(null);
    try {
      const res = await api.runSql(sqlText);
      setSqlResult(res);
    } catch (err) {
      setSqlResult(null);
      setSqlError(err instanceof Error ? err.message : 'Query failed');
    } finally {
      setRunning(false);
    }
  };

  const counts = summary?.telemetry?.table_row_counts || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-ink">Audit Log &amp; Read-Only SQL Inspector</h2>
          <p className="text-xs text-moss">
            Verify sequential local SHA-256 override hashes or inspect DuckDB tables and views directly.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-border bg-surface p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setSubTab('ledger')}
            className={`rounded-md px-3 py-1.5 font-medium ${subTab === 'ledger' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
          >
            Local Audit Ledger
          </button>
          <button
            type="button"
            onClick={() => setSubTab('sql')}
            className={`rounded-md px-3 py-1.5 font-medium ${subTab === 'sql' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
          >
            SQL Console
          </button>
          <button
            type="button"
            onClick={() => setSubTab('schema')}
            className={`rounded-md px-3 py-1.5 font-medium ${subTab === 'schema' ? 'bg-forest text-white' : 'text-moss hover:text-ink'}`}
          >
            Schema &amp; Views
          </button>
        </div>
      </div>

      {subTab === 'ledger' && (
        <div className="space-y-4">
          <div
            className={`rounded-xl border px-4 py-3 text-xs font-medium ${
              chainValid ? 'border-forest/25 bg-sage-soft text-canopy' : 'border-danger/30 bg-danger-soft text-danger'
            }`}
          >
            {auditEntries.length === 0
              ? 'No manual approvals or rollbacks recorded yet. Approve or revert a dispatch in Tab 1 to append SHA-256 ledger entries.'
              : chainValid
                ? `Local SHA-256 hash chain verified across ${auditEntries.length} recorded override event(s).`
                : 'Audit ledger hash mismatch detected between sequential entries.'}
          </div>

          {auditEntries.length > 0 && (
            <div className="overflow-x-auto rounded-xl border border-border bg-surface">
              <table className="min-w-full divide-y divide-border text-left text-xs">
                <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
                  <tr>
                    <th className="px-3.5 py-2.5 font-semibold">Timestamp</th>
                    <th className="px-3.5 py-2.5 font-semibold">Action</th>
                    <th className="px-3.5 py-2.5 font-semibold">ASN Line</th>
                    <th className="px-3.5 py-2.5 font-semibold">Resolved SKU</th>
                    <th className="px-3.5 py-2.5 font-semibold">Operator</th>
                    <th className="px-3.5 py-2.5 font-semibold">SHA-256 Hash</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-light">
                  {auditEntries.map((entry, idx) => (
                    <tr key={idx}>
                      <td className="px-3.5 py-2 font-mono text-moss whitespace-nowrap">{String(entry.timestamp || '')}</td>
                      <td className="px-3.5 py-2 font-semibold text-ink whitespace-nowrap">{String(entry.action || entry.event_type || '')}</td>
                      <td className="px-3.5 py-2 font-mono text-ink whitespace-nowrap">{String(entry.asn_line_id || '')}</td>
                      <td className="px-3.5 py-2 font-mono text-forest whitespace-nowrap">{String(entry.resolved_part_num || '')}</td>
                      <td className="px-3.5 py-2 text-moss whitespace-nowrap">{String(entry.operator_id || '')}</td>
                      <td className="px-3.5 py-2 font-mono text-[11px] text-moss">{String(entry.sha256_hash || '').slice(0, 20)}&hellip;</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {subTab === 'sql' && (
        <div className="space-y-4">
          {Object.keys(counts).length > 0 && (
            <div className="flex flex-wrap gap-2">
              {Object.entries(counts).map(([tbl, cnt]) => (
                <span key={tbl} className="rounded-lg border border-border bg-surface px-2.5 py-1 text-[11px] font-mono text-ink">
                  {tbl}: <strong>{cnt}</strong>
                </span>
              ))}
            </div>
          )}

          <div className="rounded-xl border border-border bg-surface p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-ink">Read-Only DuckDB Console</span>
              <select
                onChange={(e) => {
                  const chosen = presets[e.target.value];
                  if (chosen) setSqlText(chosen);
                }}
                className="rounded-lg border border-border bg-ivory px-3 py-1.5 text-xs text-ink"
              >
                {Object.keys(presets).map((label) => (
                  <option key={label} value={label}>
                    Preset: {label}
                  </option>
                ))}
              </select>
            </div>
            <textarea
              value={sqlText}
              onChange={(e) => setSqlText(e.target.value)}
              rows={4}
              className="w-full rounded-lg border border-border bg-ivory/70 p-3 font-mono text-xs text-ink"
            />
            <div className="flex items-center justify-between gap-3">
              <span className="text-[11px] text-moss">SELECT, WITH, DESCRIBE, SHOW, or EXPLAIN only</span>
              <button
                type="button"
                disabled={running}
                onClick={executeQuery}
                className="rounded-lg bg-forest px-4 py-2 text-xs font-semibold text-white hover:bg-canopy disabled:opacity-50"
              >
                {running ? 'Running...' : 'Run Query'}
              </button>
            </div>
          </div>

          {sqlError && (
            <div className="rounded-xl border border-danger/30 bg-danger-soft px-4 py-3 text-xs text-danger">{sqlError}</div>
          )}

          {sqlResult && (
            <div className="space-y-2">
              <div className="text-xs text-moss">Returned {sqlResult.count.toLocaleString()} row(s).</div>
              <div className="overflow-x-auto rounded-xl border border-border bg-surface">
                <table className="min-w-full divide-y divide-border text-left text-xs">
                  <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
                    <tr>
                      {sqlResult.columns.map((col) => (
                        <th key={col} className="px-3.5 py-2.5 font-semibold whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-light">
                    {sqlResult.rows.map((row, idx) => (
                      <tr key={idx} className="hover:bg-ivory/50">
                        {sqlResult.columns.map((col) => (
                          <td key={col} className="px-3.5 py-2 font-mono text-ink whitespace-nowrap">
                            {row[col] === null || row[col] === undefined ? '' : String(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {subTab === 'schema' && schemas && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {schemas.tables.map((tbl) => (
            <div key={tbl.table_name} className="rounded-xl border border-border bg-surface p-4 space-y-2">
              <div className="font-mono text-xs font-bold text-canopy">
                {schemas.schema}.{tbl.table_name}
              </div>
              <p className="text-xs text-moss">{tbl.description}</p>
              <div className="text-[11px] text-ink">
                <strong>Required:</strong> <code className="text-forest">{tbl.required_columns.join(', ')}</code>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
