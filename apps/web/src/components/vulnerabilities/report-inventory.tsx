"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorNote } from "@/components/ui/status-badge";
import { useVulnerabilityQuery } from "@/hooks/useVulnerabilityQuery";
import {
  displayDate,
  importedReportPath,
  importPage,
  pageSize,
  type AdvisoryReport,
  type FindingAdvisory,
  type ImportedObservation,
  type ImportReceipt,
} from "@/lib/vulnerabilities";
import { AdvisorySources } from "./advisory-sources";

const severityClass = {
  critical: "bg-rose-100 text-rose-900",
  high: "bg-orange-100 text-orange-900",
  medium: "bg-amber-100 text-amber-900",
  low: "bg-cyan-100 text-cyan-900",
  info: "bg-slate-100 text-slate-700",
  unknown: "bg-slate-100 text-slate-700",
};

const actions = {
  prioritize_remediation: "Prioritize remediation",
  review_exploitation_likelihood: "Review exploitation likelihood",
  assess_with_local_context: "Assess with local context",
};

function percent(score: number | null | undefined) {
  if (score == null) return "—";
  return new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 2 })
    .format(score);
}

function FindingRow({
  observation,
  advisory,
}: {
  observation: ImportedObservation;
  advisory: FindingAdvisory | undefined;
}) {
  return (
    <tr className="border-t border-slate-100 align-top">
      <td className="px-3 py-3">
        <div className="font-medium">{observation.title}</div>
        <div className="mt-1 break-all font-mono text-xs text-slate-600">
          {observation.external_id}
          {observation.cve && <><span className="px-1">·</span>{observation.cve}</>}
        </div>
        {observation.description && (
          <details className="mt-1.5 text-xs text-slate-700">
            <summary className="cursor-pointer">Description</summary>
            <p className="mt-1 whitespace-pre-wrap break-words">{observation.description}</p>
          </details>
        )}
      </td>
      <td className="px-3 py-3">
        <span className={`rounded px-2 py-0.5 text-xs font-semibold capitalize ${severityClass[observation.severity]}`}>
          {observation.severity}
        </span>
      </td>
      <td className="px-3 py-3 tabular-nums">{observation.cvss_score ?? "—"}</td>
      <td className="px-3 py-3 tabular-nums">
        {percent(advisory?.epss_score)}
        {advisory?.epss_percentile != null && (
          <div className="mt-1 text-xs text-slate-600">
            Percentile {percent(advisory.epss_percentile)}
          </div>
        )}
      </td>
      <td className="px-3 py-3">
        {advisory?.kev_listed === true ? "Listed" : advisory?.kev_listed === false ? "Unlisted" : "—"}
      </td>
      <td className="px-3 py-3">
        {advisory ? actions[advisory.next_action] : "—"}
      </td>
    </tr>
  );
}

export function ReportInventory({ receipt }: { receipt: ImportReceipt }) {
  const [offset, setOffset] = useState(0);
  const [advisoryRevision, setAdvisoryRevision] = useState(0);
  const reportPath = importedReportPath(receipt.id);
  const observations = useVulnerabilityQuery<ImportedObservation[]>(
    importPage(`${reportPath}/findings`, offset),
  );
  const advisories = useVulnerabilityQuery<AdvisoryReport>(
    importPage(`${reportPath}/advisories`, offset), advisoryRevision,
  );
  const metadata = new Map(advisories.data?.findings.map((finding) => [finding.finding_id, finding]));
  const visible = observations.data?.slice(0, pageSize) ?? [];
  const hasNext = (observations.data?.length ?? 0) > pageSize;

  return (
    <div className="min-w-0 space-y-4">
      <Card className="p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Finding inventory</h2>
            <p className="mt-1 text-sm text-slate-600">
              {receipt.source} · {receipt.format.toUpperCase()} · {displayDate(receipt.created_at)}
            </p>
          </div>
          <Button type="button" size="sm" variant="outline" disabled={advisories.loading}
            onClick={() => setAdvisoryRevision((revision) => revision + 1)}>
            Refresh advisory view
          </Button>
        </div>
        <dl className="mt-3 grid max-w-md grid-cols-3 gap-3 text-sm">
          <div>
            <dt className="text-xs text-slate-600">Findings</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">{receipt.finding_count}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-600">New findings</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">{receipt.new_finding_count}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-600">Previously seen</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">
              {receipt.finding_count - receipt.new_finding_count}
            </dd>
          </div>
        </dl>
        <details className="mt-3 text-xs text-slate-600">
          <summary className="cursor-pointer font-medium">Import provenance</summary>
          <dl className="mt-1 space-y-1 break-all">
            <div><dt className="font-medium">Report ID</dt><dd className="font-mono">{receipt.id}</dd></div>
            <div><dt className="font-medium">Uploaded by</dt><dd className="font-mono">{receipt.uploaded_by}</dd></div>
            <div><dt className="font-medium">SHA-256</dt><dd className="font-mono">{receipt.sha256}</dd></div>
          </dl>
        </details>
      </Card>

      <AdvisorySources
        sources={advisories.data?.sources ?? []}
        error={advisories.error}
        loading={advisories.loading}
      />

      <Card className="overflow-hidden p-0">
        {observations.loading && (
          <p role="status" className="p-4 text-sm text-slate-600">Loading findings…</p>
        )}
        {observations.error && <div className="p-4"><ErrorNote message={observations.error} /></div>}
        {observations.data && visible.length === 0 && (
          <p className="p-4 text-sm text-slate-600">No findings on this page.</p>
        )}
        {visible.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-start text-sm">
              <caption className="sr-only">Imported findings for the selected report</caption>
              <thead className="bg-slate-50 text-xs text-slate-600">
                <tr>
                  <th scope="col" className="w-1/3 px-3 py-2.5 text-start font-medium">Finding</th>
                  <th scope="col" className="px-3 py-2.5 text-start font-medium">Severity</th>
                  <th scope="col" className="px-3 py-2.5 text-start font-medium">CVSS</th>
                  <th scope="col" className="px-3 py-2.5 text-start font-medium">EPSS</th>
                  <th scope="col" className="px-3 py-2.5 text-start font-medium">CISA KEV</th>
                  <th scope="col" className="px-3 py-2.5 text-start font-medium">Triage action</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((observation) => (
                  <FindingRow key={observation.finding_id} observation={observation}
                    advisory={metadata.get(observation.finding_id)} />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {(offset > 0 || hasNext) && (
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3">
            <Button type="button" variant="outline" size="sm" disabled={offset === 0 || observations.loading}
              onClick={() => setOffset(Math.max(0, offset - pageSize))}>Previous findings</Button>
            <Button type="button" variant="outline" size="sm" disabled={!hasNext || observations.loading}
              onClick={() => setOffset(offset + pageSize)}>Next findings</Button>
          </div>
        )}
      </Card>
      <p className="text-xs text-slate-600">
        Advisory signals support remediation triage. Regulatory conclusions require supporting evidence
        and authorized review.
      </p>
    </div>
  );
}
