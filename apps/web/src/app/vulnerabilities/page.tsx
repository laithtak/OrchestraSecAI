"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorNote } from "@/components/ui/status-badge";
import { ImportForm } from "@/components/vulnerabilities/import-form";
import { AssetTriage } from "@/components/vulnerabilities/asset-triage";
import { ReportInventory } from "@/components/vulnerabilities/report-inventory";
import { useVulnerabilityQuery } from "@/hooks/useVulnerabilityQuery";
import { getToken } from "@/lib/api";
import {
  assetImportPath,
  displayDate,
  importPage,
  pageSize,
  type ImportReceipt,
  type Role,
  type VulnerabilityAsset,
} from "@/lib/vulnerabilities";

function AssetWorkspace({ targetId, canUpload }: { targetId: string; canUpload: boolean }) {
  const [selected, setSelected] = useState<ImportReceipt>();
  const [receiptOffset, setReceiptOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState("");
  const reports = useVulnerabilityQuery<ImportReceipt[]>(
    importPage(assetImportPath(targetId), receiptOffset), revision,
  );
  const activeReceipt = selected ?? reports.data?.[0];
  const visible = reports.data?.slice(0, pageSize) ?? [];
  const hasNext = (reports.data?.length ?? 0) > pageSize;

  function uploaded(receipt: ImportReceipt) {
    setSelected(receipt);
    setReceiptOffset(0);
    setRevision((current) => current + 1);
    setNotice("Import receipt ready.");
  }

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(15rem,1fr)_minmax(0,2.35fr)]">
      <aside className="space-y-4" aria-label="Report management">
        {canUpload ? (
          <ImportForm targetId={targetId} onUploaded={uploaded} />
        ) : (
          <Card className="p-4 text-sm text-slate-600">
            Ask an organization owner, administrator, or analyst to import a report.
          </Card>
        )}
        {notice && <p role="status" className="text-sm text-emerald-800">{notice}</p>}

        <Card className="p-4 sm:p-5">
          <h2 className="font-semibold">Import history</h2>
          {reports.loading && (
            <p role="status" className="mt-2 text-sm text-slate-600">Loading reports…</p>
          )}
          <ErrorNote message={reports.error} />
          {reports.data && visible.length === 0 && (
            <p className="mt-2 text-sm text-slate-600">
              {receiptOffset > 0 ? "No reports on this page." : "This asset has no imported reports."}
            </p>
          )}
          <ul className="mt-2 space-y-1">
            {visible.map((report) => (
              <li key={report.id}>
                <button type="button" aria-pressed={report.id === activeReceipt?.id}
                  onClick={() => { setSelected(report); setNotice(""); }}
                  className="block w-full rounded-md px-2 py-2 text-start hover:bg-slate-50 aria-pressed:bg-blue-50 aria-pressed:text-blue-900">
                  <span className="block break-words text-sm font-medium">{report.source}</span>
                  <span className="mt-0.5 block text-xs text-slate-600">
                    {displayDate(report.created_at)} · {report.format.toUpperCase()}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {(receiptOffset > 0 || hasNext) && (
            <div className="mt-3 flex flex-wrap gap-2">
              <Button type="button" variant="outline" size="sm"
                disabled={receiptOffset === 0 || reports.loading}
                onClick={() => setReceiptOffset(Math.max(0, receiptOffset - pageSize))}>Previous reports</Button>
              <Button type="button" variant="outline" size="sm" disabled={!hasNext || reports.loading}
                onClick={() => setReceiptOffset(receiptOffset + pageSize)}>Next reports</Button>
            </div>
          )}
        </Card>
      </aside>
      {activeReceipt ? (
        <ReportInventory key={activeReceipt.id} receipt={activeReceipt} />
      ) : (
        <Card className="p-5">
          <h2 className="text-lg font-semibold">Finding inventory</h2>
          <p className="mt-1 text-sm text-slate-600">
            {reports.loading ? "Loading the asset’s import history…" : "Select an import to view its findings."}
          </p>
        </Card>
      )}
    </div>
  );
}

export default function VulnerabilityPage() {
  const router = useRouter();
  const [signedIn, setSignedIn] = useState(false);
  const [targetId, setTargetId] = useState("");
  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setSignedIn(true);
  }, [router]);

  const session = useVulnerabilityQuery<{ user: { role: Role } }>(signedIn ? "/me" : null);
  const assets = useVulnerabilityQuery<VulnerabilityAsset[]>(signedIn ? "/targets" : null);
  const asset = assets.data?.find((item) => item.id === targetId) ?? assets.data?.[0];
  const role = session.data?.user.role;
  const canUpload = role === "owner" || role === "admin" || role === "analyst";

  return (
    <DashboardShell>
      <div className="space-y-5">
        <h1 className="text-2xl font-bold">Vulnerability intelligence</h1>
        <ErrorNote message={session.error ?? assets.error} />
        {(!signedIn || session.loading || assets.loading) && (
          <p role="status" className="text-sm text-slate-600">Loading vulnerability workspace…</p>
        )}
        {assets.data?.length === 0 && (
          <Card className="p-5">
            <p className="text-sm">Register a target to associate imported findings with an asset.</p>
            <Link className="mt-2 inline-block text-sm font-medium text-brand underline" href="/targets">
              Open targets
            </Link>
          </Card>
        )}
        {asset && role && (
          <>
            <label className="block max-w-lg text-sm font-medium">
              Asset
              <select value={asset.id} onChange={(event) => setTargetId(event.target.value)}
                className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm">
                {assets.data?.map((item) => (
                  <option value={item.id} key={item.id}>{item.base_url}</option>
                ))}
              </select>
            </label>
            <AssetTriage key={`triage:${asset.id}`} targetId={asset.id} role={role} />
            <AssetWorkspace key={asset.id} targetId={asset.id} canUpload={canUpload} />
          </>
        )}
      </div>
    </DashboardShell>
  );
}
