import { useState } from 'react';
import {
  ArrowUpCircle,
  Command,
  Download,
  FolderPlus,
  MoreHorizontal,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import type { DesktopUpdateCheckDto, SummaryDto, WorkspaceConfigDto } from '../lib/api';
import { formatCurrency, safeNumber } from '../lib/format';

export type WorkbenchViewId = 'triage' | 'ap' | 'inventory' | 'simulate' | 'import' | 'audit';

interface TopCommandBarProps {
  config: WorkspaceConfigDto | null;
  summary: SummaryDto | null;
  activeView: WorkbenchViewId;
  triageCount: number;
  actionRequiredCount: number;
  busy: boolean;
  updateInfo: DesktopUpdateCheckDto | null;
  onSelectView: (view: WorkbenchViewId) => void;
  onOpenPalette: () => void;
  onRefresh: () => Promise<void>;
  onLoadDemo: () => Promise<void>;
  onResetApprovals: () => Promise<void>;
  onClearWorkspace: () => Promise<void>;
  onSwitchWorkspace: (name: string, create: boolean) => Promise<void>;
  onCheckUpdate: () => Promise<void>;
  onApplyUpdate: () => Promise<void>;
  updateMsg: string | null;
}

export function TopCommandBar({
  config,
  summary,
  activeView,
  triageCount,
  actionRequiredCount,
  busy,
  updateInfo,
  onSelectView,
  onOpenPalette,
  onRefresh,
  onLoadDemo,
  onResetApprovals,
  onClearWorkspace,
  onSwitchWorkspace,
  onCheckUpdate,
  onApplyUpdate,
  updateMsg,
}: TopCommandBarProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [newWsOpen, setNewWsOpen] = useState(false);
  const [newWsName, setNewWsName] = useState('');

  const exposure = summary?.exposure_summary || {};
  const wm = summary?.workspace_metrics || {};
  const ap = summary?.ap_summary || {};

  const netExposure = safeNumber(exposure.net_exposure);
  const criticalLines = safeNumber(wm.critical_shortage_lines);
  const phantomUnits = safeNumber(wm.phantom_inventory_units);
  const apDisputed = safeNumber(ap.disputed_cash_amount);
  const apFlagged = safeNumber(ap.flagged_invoice_count);

  const metrics: Array<{
    id: WorkbenchViewId;
    label: string;
    value: string;
    sub: string;
    alert?: boolean;
  }> = [
    {
      id: 'triage',
      label: 'Queue Action',
      value: `${actionRequiredCount}/${triageCount}`,
      sub: 'ASN lines',
      alert: actionRequiredCount > 0,
    },
    {
      id: 'ap',
      label: 'Blocked AP',
      value: formatCurrency(apDisputed, config || undefined),
      sub: `${apFlagged} flagged`,
      alert: apDisputed > 0,
    },
    {
      id: 'inventory',
      label: 'Net Risk',
      value: formatCurrency(netExposure, config || undefined),
      sub: `${criticalLines} crit • ${phantomUnits.toLocaleString()}u phm`,
      alert: netExposure > 0 || criticalLines > 0,
    },
  ];

  return (
    <header className="h-11 shrink-0 bg-surface border-b border-border px-2.5 flex items-center justify-between gap-2 select-none z-20">
      {/* Left: Brand & Plant Workspace */}
      <div className="flex items-center gap-2 min-w-0">
        <div className="flex items-center gap-2 pr-2 border-r border-border-light">
          <img src="/images/logo.png" alt="Tonoplast" className="h-6 w-6 rounded-sm border border-border-light" />
          <span className="font-bold text-xs tracking-tight text-ink hidden sm:inline">Tonoplast</span>
        </div>

        {config?.desktop_mode && config.workspaces.length > 0 ? (
          <div className="flex items-center gap-1">
            <select
              aria-label="Active Plant Workspace"
              value={config.active_workspace_slug || 'default'}
              onChange={(e) => onSwitchWorkspace(e.target.value, false)}
              disabled={busy}
              className="h-7 rounded-sm border border-border bg-ivory px-2 text-xs font-semibold text-ink max-w-[170px] focus:outline-none focus:border-forest"
            >
              {config.workspaces.map((ws) => (
                <option key={ws.slug} value={ws.slug}>
                  {ws.display_name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setNewWsOpen((v) => !v)}
              title="Create new plant workspace"
              className="h-7 w-7 inline-flex items-center justify-center rounded-sm border border-border bg-surface hover:bg-surface-muted text-moss hover:text-ink"
            >
              <FolderPlus className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : (
          <span className="text-xs font-semibold text-ink truncate max-w-[190px]" title={config?.facility_name}>
            {config?.facility_name || 'Default Plant Workspace'}
          </span>
        )}

        {newWsOpen && (
          <div className="absolute left-24 top-11 z-40 bg-surface border border-border shadow-md rounded-sm p-2.5 flex items-center gap-1.5">
            <input
              type="text"
              value={newWsName}
              onChange={(e) => setNewWsName(e.target.value)}
              placeholder="New plant workspace..."
              className="h-7 w-44 rounded-sm border border-border bg-ivory px-2 text-xs text-ink focus:outline-none focus:border-forest"
            />
            <button
              type="button"
              disabled={busy || !newWsName.trim()}
              onClick={async () => {
                const val = newWsName.trim();
                if (!val) return;
                await onSwitchWorkspace(val, true);
                setNewWsName('');
                setNewWsOpen(false);
              }}
              className="h-7 px-2.5 rounded-sm bg-forest text-white text-xs font-semibold hover:bg-canopy disabled:opacity-40"
            >
              Create
            </button>
          </div>
        )}
      </div>

      {/* Center: Compact Live Metric Strip (replaces tall KPI hero cards) */}
      <div className="hidden lg:flex items-center border border-border-light bg-ivory rounded-sm divide-x divide-border-light overflow-hidden">
        {metrics.map((m) => {
          const active = activeView === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => onSelectView(m.id)}
              className={`px-2 py-1 flex items-center gap-1.5 text-left transition-colors ${
                active ? 'bg-sage-soft/75' : 'hover:bg-surface'
              }`}
            >
              <span className="text-[10px] uppercase tracking-wider font-semibold text-moss">{m.label}</span>
              <span className={`text-[11px] font-mono font-bold tabular-nums ${m.alert ? 'text-danger' : 'text-forest'}`}>
                {m.value}
              </span>
              <span className="hidden 2xl:inline text-[10px] text-moss tabular-nums">({m.sub})</span>
            </button>
          );
        })}
      </div>

      {/* Right: Command Actions */}
      <div className="flex items-center gap-1.5 relative">
        <button
          type="button"
          onClick={onOpenPalette}
          className="h-7 px-2 rounded-sm border border-border bg-ivory hover:bg-surface-muted text-moss hover:text-ink inline-flex items-center gap-1.5 text-[11px]"
          title="Open Command Palette (Ctrl+K)"
        >
          <Command className="h-3 w-3" />
          <span className="hidden md:inline">Jump / SQL...</span>
          <kbd className="hidden sm:inline rounded-xs border border-border bg-surface px-1 font-mono text-[10px]">Ctrl+K</kbd>
        </button>

        <button
          type="button"
          onClick={() => onSelectView('import')}
          className={`h-7 px-2.5 rounded-sm border text-xs font-medium inline-flex items-center gap-1.5 ${
            activeView === 'import'
              ? 'border-forest bg-sage-soft text-canopy'
              : 'border-border bg-surface hover:bg-surface-muted hover:border-forest text-ink'
          }`}
          title="Upload CSV, Excel, or PDF exports and map columns"
        >
          <Upload className="h-3.5 w-3.5 text-forest" />
          <span className="hidden sm:inline">Import</span>
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onLoadDemo}
          className="h-7 px-2.5 rounded-sm border border-border bg-surface hover:bg-sage-soft hover:border-forest text-xs font-medium text-ink inline-flex items-center gap-1.5 disabled:opacity-50"
          title="Load synthetic sample plant & AP invoice dataset"
        >
          <Sparkles className="h-3.5 w-3.5 text-forest" />
          <span className="hidden sm:inline">Demo Data</span>
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onRefresh}
          className="h-7 w-7 inline-flex items-center justify-center rounded-sm border border-border bg-surface hover:bg-surface-muted text-moss hover:text-ink disabled:opacity-50"
          title="Recompute DuckDB reconciliation views"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
        </button>

        <a
          href="/api/v1/export/reconciliation"
          download="tonoplast_reconciliation_pack.xlsx"
          className="h-7 px-2.5 rounded-sm bg-forest hover:bg-canopy text-white text-xs font-semibold inline-flex items-center gap-1.5"
          title="Export 6-sheet Excel reconciliation workbook"
        >
          <Download className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Export XLSX</span>
        </a>

        {updateInfo?.update_available && (
          <button
            type="button"
            disabled={busy}
            onClick={onApplyUpdate}
            className="h-7 px-2 rounded-sm bg-warning-soft border border-warning/40 text-warning text-[11px] font-semibold inline-flex items-center gap-1 hover:bg-warning/15"
            title={`Install v${updateInfo.latest_version}`}
          >
            <ArrowUpCircle className="h-3.5 w-3.5" />
            <span>v{updateInfo.latest_version}</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => setMenuOpen((v) => !v)}
          className="h-7 w-7 inline-flex items-center justify-center rounded-sm border border-border bg-surface hover:bg-surface-muted text-moss hover:text-ink"
          title="Workspace & Engine Actions"
        >
          <MoreHorizontal className="h-3.5 w-3.5" />
        </button>

        {menuOpen && (
          <div className="absolute right-0 top-9 z-40 w-56 rounded-sm border border-border bg-surface shadow-lg py-1 text-xs">
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                setMenuOpen(false);
                await onResetApprovals();
              }}
              className="w-full px-3 py-1.5 text-left hover:bg-surface-muted flex items-center gap-2 text-ink"
            >
              <RotateCcw className="h-3.5 w-3.5 text-moss" />
              Reset Manual Approvals
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                setMenuOpen(false);
                await onClearWorkspace();
              }}
              className="w-full px-3 py-1.5 text-left hover:bg-danger-soft flex items-center gap-2 text-danger"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Workspace Tables
            </button>
            {config?.desktop_mode && (
              <>
                <div className="my-1 border-t border-border-light" />
                <button
                  type="button"
                  disabled={busy}
                  onClick={async () => {
                    setMenuOpen(false);
                    await onCheckUpdate();
                  }}
                  className="w-full px-3 py-1.5 text-left hover:bg-surface-muted flex items-center gap-2 text-ink"
                >
                  <ArrowUpCircle className="h-3.5 w-3.5 text-forest" />
                  Check Desktop Updates
                </button>
                {updateMsg && (
                  <div className="px-3 py-1 text-[11px] text-moss border-t border-border-light">{updateMsg}</div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
