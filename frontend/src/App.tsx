import { useCallback, useEffect, useMemo, useState } from 'react';
import { KpiHeader } from './components/KpiHeader';
import { Sidebar } from './components/Sidebar';
import { api, type SummaryDto, type WorkspaceConfigDto } from './lib/api';
import { ApReconciliationTab } from './tabs/ApReconciliationTab';
import { AuditSqlTab } from './tabs/AuditSqlTab';
import { ImportMapperTab } from './tabs/ImportMapperTab';
import { InventoryBomTab } from './tabs/InventoryBomTab';
import { SimulatorTab } from './tabs/SimulatorTab';
import { TriageTab } from './tabs/TriageTab';

const ACTION_VERDICTS = new Set([
  'UNMATCHED_PO',
  'SKU_REVIEW_REQUIRED',
  'INVALID_OR_MISSING_ETA',
  'CRITICAL_SHORT_SHIPMENT_EXPOSED',
  'SHORT_AGAINST_PO',
]);

type TabId = 'triage' | 'inventory' | 'import' | 'simulate' | 'audit' | 'ap';

const TABS: { id: TabId; label: string }[] = [
  { id: 'triage', label: '1. Reconciliation Queue' },
  { id: 'inventory', label: '2. Inventory & BOM' },
  { id: 'import', label: '3. Import & Templates' },
  { id: 'simulate', label: '4. What-If Planner' },
  { id: 'audit', label: '5. Audit & SQL' },
  { id: 'ap', label: '6. 3-Way AP Audit' },
];

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>('triage');
  const [config, setConfig] = useState<WorkspaceConfigDto | null>(null);
  const [summary, setSummary] = useState<SummaryDto | null>(null);
  const [triageRows, setTriageRows] = useState<Record<string, unknown>[]>([]);
  const [bomRows, setBomRows] = useState<Record<string, unknown>[]>([]);
  const [inventoryRows, setInventoryRows] = useState<Record<string, unknown>[]>([]);
  const [apRows, setApRows] = useState<Record<string, unknown>[]>([]);
  const [apSummary, setApSummary] = useState<Record<string, unknown>>({});
  const [busy, setBusy] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    setErrorBanner(null);
    try {
      const [cfgRes, sumRes, triRes, invRes, bomRes, apRes] = await Promise.all([
        api.getWorkspaceConfig(),
        api.getSummary(),
        api.getTriage(),
        api.getInventory(),
        api.getStarvation(),
        api.getApDiscrepancies(),
      ]);
      setConfig(cfgRes);
      setSummary(sumRes);
      setTriageRows(triRes.items);
      setInventoryRows(invRes.items);
      setBomRows(bomRes.items);
      setApRows(apRes.items);
      setApSummary(apRes.summary);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to load workspace analytics.');
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const runAction = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setErrorBanner(null);
    try {
      await fn();
      await refreshAll();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  const actionRequiredCount = useMemo(
    () => triageRows.filter((r) => ACTION_VERDICTS.has(String(r.operational_verdict || ''))).length,
    [triageRows],
  );

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-ivory text-ink">
      <Sidebar
        config={config}
        summary={summary}
        busy={busy}
        onRefresh={refreshAll}
        onResetApprovals={() => runAction(() => api.resetOverrides())}
        onClearWorkspace={() => runAction(() => api.clearWorkspace())}
        onLoadDemo={() => runAction(() => api.loadDemo())}
        onSwitchWorkspace={(name, create) => runAction(() => api.switchWorkspace(name, create))}
      />

      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 space-y-6">
        {errorBanner && (
          <div className="rounded-xl border border-danger/30 bg-danger-soft px-4 py-3 text-xs font-medium text-danger">
            {errorBanner}
          </div>
        )}

        <KpiHeader
          config={config}
          summary={summary}
          triageCount={triageRows.length}
          actionRequiredCount={actionRequiredCount}
        />

        <nav className="flex flex-wrap gap-1.5 rounded-xl border border-border bg-surface p-1.5 shadow-2xs" aria-label="Cockpit Views">
          {TABS.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-lg px-3.5 py-2 text-xs sm:text-sm font-medium transition-colors ${
                  active
                    ? 'bg-sage-soft text-forest font-semibold border border-forest/25'
                    : 'text-moss hover:text-ink hover:bg-ivory/70 border border-transparent'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        <section>
          {activeTab === 'triage' && (
            <TriageTab
              config={config}
              triageRows={triageRows}
              onGoImport={() => setActiveTab('import')}
              onLoadDemo={() => runAction(() => api.loadDemo())}
              onRefresh={refreshAll}
            />
          )}
          {activeTab === 'inventory' && (
            <InventoryBomTab config={config} bomRows={bomRows} inventoryRows={inventoryRows} />
          )}
          {activeTab === 'import' && <ImportMapperTab onRefresh={refreshAll} />}
          {activeTab === 'simulate' && <SimulatorTab config={config} />}
          {activeTab === 'audit' && <AuditSqlTab summary={summary} />}
          {activeTab === 'ap' && (
            <ApReconciliationTab
              config={config}
              apRows={apRows}
              apSummary={apSummary}
              onGoImport={() => setActiveTab('import')}
              onLoadDemo={() => runAction(() => api.loadDemo())}
            />
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
