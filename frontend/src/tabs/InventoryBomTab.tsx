import type { WorkspaceConfigDto } from '../lib/api';
import { formatCurrency, safeNumber } from '../lib/format';

interface InventoryBomTabProps {
  config: WorkspaceConfigDto | null;
  bomRows: Record<string, unknown>[];
  inventoryRows: Record<string, unknown>[];
}

export function InventoryBomTab({ config, bomRows, inventoryRows }: InventoryBomTabProps) {
  const sortedBom = [...bomRows].sort(
    (a, b) => safeNumber(a.hours_to_starvation_harmonized) - safeNumber(b.hours_to_starvation_harmonized),
  );
  const sortedInv = [...inventoryRows].sort(
    (a, b) => safeNumber(b.phantom_inventory_value) - safeNumber(a.phantom_inventory_value),
  );

  return (
    <div className="space-y-8">
      {/* BOM Coverage Horizon */}
      <div className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-ink">BOM Component Coverage Horizon</h2>
          <p className="text-xs text-moss">
            Component inventory plus harmonized inbound receipts vs scheduled production demand across recursive BOM levels.
          </p>
        </div>

        {!sortedBom.length ? (
          <div className="rounded-xl border border-border bg-surface p-6 text-sm text-moss">
            Upload <code>ITEM_MASTER</code>, <code>BILL_OF_MATERIALS</code>, and <code>PRODUCTION_SCHEDULES</code> in{' '}
            <strong>3. Import &amp; Templates</strong> to compute assembly-line coverage horizons and component deficits.
          </div>
        ) : (
          <>
            <div className="rounded-xl border border-border bg-surface p-5 space-y-3">
              <div className="flex items-center justify-between text-xs text-moss">
                <span className="font-semibold text-ink">Projected Coverage Hours vs 48h Horizon</span>
                <div className="flex items-center gap-4">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-danger" /> &lt; 24h Critical
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-xs bg-forest" /> &ge; 24h Buffered
                  </span>
                </div>
              </div>
              <div className="space-y-2.5">
                {sortedBom.slice(0, 14).map((row, idx) => {
                  const hours = Math.min(72, Math.max(0, safeNumber(row.hours_to_starvation_harmonized)));
                  const pct = Math.min(100, (hours / 48) * 100);
                  const critical = hours < 24;
                  const label = `${String(row.assembly_line_id || '')} | ${String(row.component_part_num || '')}`;
                  return (
                    <div key={`${label}-${idx}`} className="grid grid-cols-12 items-center gap-3 text-xs">
                      <div className="col-span-5 sm:col-span-4 font-mono text-ink truncate" title={label}>
                        {label}
                      </div>
                      <div className="col-span-5 sm:col-span-7 relative h-5 rounded bg-surface-muted overflow-hidden">
                        <div
                          className={`h-full rounded transition-all ${critical ? 'bg-danger' : 'bg-forest'}`}
                          style={{ width: `${Math.max(2, pct)}%` }}
                        />
                      </div>
                      <div className="col-span-2 sm:col-span-1 text-right font-mono font-semibold tabular-nums text-ink">
                        {hours.toFixed(1)}h
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-border bg-surface">
              <table className="min-w-full divide-y divide-border text-left text-xs">
                <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
                  <tr>
                    <th className="px-3.5 py-2.5 font-semibold">Line</th>
                    <th className="px-3.5 py-2.5 font-semibold">Component SKU</th>
                    <th className="px-3.5 py-2.5 text-right font-semibold">Gross Req</th>
                    <th className="px-3.5 py-2.5 text-right font-semibold">Harmonized Avail</th>
                    <th className="px-3.5 py-2.5 text-right font-semibold">Net Deficit</th>
                    <th className="px-3.5 py-2.5 text-right font-semibold">Coverage</th>
                    <th className="px-3.5 py-2.5 text-right font-semibold">Stoppage Exposure</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-light">
                  {sortedBom.slice(0, 100).map((row, idx) => {
                    const deficit = safeNumber(row.true_net_deficit_qty);
                    return (
                      <tr key={idx} className="hover:bg-ivory/60">
                        <td className="px-3.5 py-2.5 font-mono font-semibold text-ink">{String(row.assembly_line_id || '—')}</td>
                        <td className="px-3.5 py-2.5 font-mono text-forest">{String(row.component_part_num || '—')}</td>
                        <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">{safeNumber(row.gross_required_qty).toLocaleString()}</td>
                        <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">{safeNumber(row.harmonized_total_available_qty).toLocaleString()}</td>
                        <td className={`px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums ${deficit > 0 ? 'text-danger' : 'text-forest'}`}>
                          {deficit.toLocaleString()}
                        </td>
                        <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">{safeNumber(row.hours_to_starvation_harmonized).toFixed(1)}h</td>
                        <td className="px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums">
                          {formatCurrency(row.total_stoppage_exposure || row.revenue_at_risk_net, config || undefined)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      {/* Warehouse True ATP */}
      <div className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-ink">Physical Warehouse True ATP &amp; Phantom Stock</h2>
          <p className="text-xs text-moss">
            Reconciles ERP system book balances against physical bin counts, shop-floor allocations, and QA holds.
          </p>
        </div>

        {!sortedInv.length ? (
          <div className="rounded-xl border border-border bg-surface p-6 text-sm text-moss">
            Upload <code>WAREHOUSE_INVENTORY_LEDGER</code> in <strong>3. Import &amp; Templates</strong> to isolate unpickable phantom stock.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-border bg-surface">
            <table className="min-w-full divide-y divide-border text-left text-xs">
              <thead className="bg-surface-muted text-[11px] uppercase tracking-wider text-moss">
                <tr>
                  <th className="px-3.5 py-2.5 font-semibold">Part Num</th>
                  <th className="px-3.5 py-2.5 font-semibold">Storage Bin</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">ERP Book Qty</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">WMS Physical</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">Phantom Delta</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">True Pickable ATP</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">Phantom Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-light">
                {sortedInv.slice(0, 120).map((row, idx) => {
                  const phantom = safeNumber(row.phantom_inventory_qty);
                  return (
                    <tr key={idx} className="hover:bg-ivory/60">
                      <td className="px-3.5 py-2.5 font-mono font-semibold text-ink">{String(row.internal_part_num || '—')}</td>
                      <td className="px-3.5 py-2.5 font-mono text-moss">{String(row.storage_bin_id || '—')}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">{safeNumber(row.erp_system_on_hand_qty).toLocaleString()}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">{safeNumber(row.wms_physical_counted_qty).toLocaleString()}</td>
                      <td className={`px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums ${phantom > 0 ? 'text-danger' : 'text-moss'}`}>
                        {phantom.toLocaleString()}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-mono font-semibold text-forest tabular-nums">
                        {safeNumber(row.true_pickable_atp_qty).toLocaleString()}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-mono tabular-nums">
                        {formatCurrency(row.phantom_inventory_value, config || undefined)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
