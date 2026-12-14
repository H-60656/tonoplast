import type { SummaryDto, WorkspaceConfigDto } from '../lib/api';
import { formatCurrency, safeNumber } from '../lib/format';

interface KpiHeaderProps {
  config: WorkspaceConfigDto | null;
  summary: SummaryDto | null;
  triageCount: number;
  actionRequiredCount: number;
}

export function KpiHeader({ config, summary, triageCount, actionRequiredCount }: KpiHeaderProps) {
  const exposure = summary?.exposure_summary || {};
  const wm = summary?.workspace_metrics || {};
  const ap = summary?.ap_summary || {};
  const counts = summary?.telemetry?.table_row_counts || {};
  const totalAsns = counts.ASN_LINES_RAW ?? 0;

  const scheduledOut = safeNumber(exposure.total_scheduled_value ?? exposure.total_scheduled_revenue_value);
  const netExposure = safeNumber(exposure.net_exposure);
  const criticalLines = safeNumber(wm.critical_shortage_lines);
  const totalLines = safeNumber(wm.total_production_lines);
  const phantomUnits = safeNumber(wm.phantom_inventory_units);
  const phantomVal = safeNumber(wm.phantom_inventory_value);
  const apDisputed = safeNumber(ap.disputed_cash_amount);
  const apFlagged = safeNumber(ap.flagged_invoice_count);

  const cards = [
    {
      label: 'Dispatches Flagged',
      value: triageCount.toLocaleString(),
      sub: `${actionRequiredCount.toLocaleString()} Action Needed \u2022 ${totalAsns.toLocaleString()} Total`,
      tone: actionRequiredCount > 0 ? 'text-warning' : 'text-forest',
    },
    {
      label: 'Scheduled Output',
      value: formatCurrency(scheduledOut, config || undefined),
      sub: `${totalLines.toLocaleString()} Assembly Line(s)`,
      tone: 'text-forest',
    },
    {
      label: 'Confirmed Net Exposure',
      value: formatCurrency(netExposure, config || undefined),
      sub: `${criticalLines.toLocaleString()} Critical Shortage(s)`,
      tone: netExposure > 0 ? 'text-danger' : 'text-forest',
    },
    {
      label: apDisputed > 0 ? 'AP Cash Leak Blocked' : 'Phantom Bin Variance',
      value: formatCurrency(apDisputed > 0 ? apDisputed : phantomVal, config || undefined),
      sub:
        apDisputed > 0
          ? `${apFlagged.toLocaleString()} Flagged Invoice(s) \u2022 Phantom: ${phantomUnits.toLocaleString()} u`
          : `${phantomUnits.toLocaleString()} Unpickable Units`,
      tone: apDisputed > 0 || phantomUnits > 0 ? 'text-danger' : 'text-forest',
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <img src="/images/logo.png" alt="Tonoplast logo" className="h-9 w-9 rounded-lg border border-border bg-surface p-0.5" />
          <div>
            <h1 className="text-xl font-bold text-ink tracking-tight">Tonoplast</h1>
            <p className="text-xs text-moss">Supply Chain Reconciliation, True ATP &amp; 3-Way AP Cash Defense</p>
          </div>
        </div>
        <div className="sm:text-right">
          <span className="inline-block rounded-md border border-border bg-surface px-2.5 py-1 text-xs font-semibold text-ink">
            {config?.facility_name || 'Default Plant Workspace'}
          </span>
          <div className="text-[11px] text-moss mt-1">
            {config?.planner_role || 'Inbound & Materials Operations'} &bull; {config?.currency_code || 'INR'} ({config?.currency_symbol || 'Rs'}) &bull;{' '}
            {config?.timezone || 'UTC'}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {cards.map((card) => (
          <div key={card.label} className="rounded-xl border border-border bg-surface p-4 shadow-2xs">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">{card.label}</div>
            <div className="mt-1.5 text-2xl font-bold text-ink tabular-nums tracking-tight">{card.value}</div>
            <div className={`mt-1 text-xs font-medium ${card.tone}`}>{card.sub}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
