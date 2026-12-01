"use client";

import { useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorNote } from "@/components/ui/status-badge";
import { useVulnerabilityQuery } from "@/hooks/useVulnerabilityQuery";
import { api, describeError } from "@/lib/api";
import type { Assessment, AssessedControl, Page } from "@/lib/grc";
import {
  displayDate, findingTriagePath, triagePath,
  type AssetInventory, type CandidateGap, type Criticality,
  type FindingRemediation, type RemediationStatus, type Role, type TriageFinding,
} from "@/lib/vulnerabilities";

const pageSize = 20;
const criticalities: Criticality[] = ["low", "medium", "high", "critical"];
const statuses: RemediationStatus[] = ["open", "in_progress", "resolved"];

function TriageDetail({ finding, canWrite, onChanged }: {
  finding: TriageFinding;
  canWrite: boolean;
  onChanged: () => void;
}) {
  const [status, setStatus] = useState<RemediationStatus>(finding.remediation?.status ?? "open");
  const [plan, setPlan] = useState(finding.remediation?.plan ?? "");
  const [assessmentOffset, setAssessmentOffset] = useState(0);
  const [assessmentId, setAssessmentId] = useState("");
  const [gapOffset, setGapOffset] = useState(0);
  const [controlId, setControlId] = useState("");
  const [rationale, setRationale] = useState("");
  const [linkRevision, setLinkRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [notice, setNotice] = useState("");
  const path = findingTriagePath(finding.finding_id);
  const links = useVulnerabilityQuery<CandidateGap[]>(`${path}/candidate-gaps`, linkRevision);
  const assessments = useVulnerabilityQuery<Page<Assessment>>(
    canWrite ? `/grc/assessments?offset=${assessmentOffset}&limit=20` : null,
  );
  const gaps = useVulnerabilityQuery<Page<AssessedControl>>(
    canWrite && assessmentId ? `/grc/assessments/${assessmentId}/gaps?offset=${gapOffset}&limit=20` : null,
  );

  async function saveRemediation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!plan.trim() || busy) return;
    setBusy(true); setError(undefined); setNotice("");
    try {
      const result = await api<FindingRemediation>(`${path}/remediation`, {
        method: "PUT",
        body: JSON.stringify({ expected_version: finding.remediation?.version ?? 0, status, plan: plan.trim() }),
      });
      setStatus(result.status);
      setPlan(result.plan);
      setNotice("Remediation saved.");
      onChanged();
    } catch (cause) {
      setError(describeError(cause));
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  async function addCandidate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!assessmentId || !controlId || !rationale.trim() || busy) return;
    setBusy(true); setError(undefined); setNotice("");
    try {
      await api<CandidateGap>(`${path}/candidate-gaps`, {
        method: "POST",
        body: JSON.stringify({ assessment_id: assessmentId, control_id: controlId, rationale: rationale.trim() }),
      });
      setRationale("");
      setLinkRevision((current) => current + 1);
      setNotice("Candidate gap linked. GRC conclusions are unchanged.");
    } catch (cause) {
      setError(describeError(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="min-w-0 space-y-5 p-4 sm:p-5" aria-label={`Triage ${finding.title}`}>
      <div>
        <h3 className="break-words text-lg font-semibold">{finding.title}</h3>
        <p className="break-all text-xs text-slate-600">{finding.source} · {finding.external_id} · {finding.cve ?? "No CVE"}</p>
        <p className="mt-1 text-sm text-slate-700">
          Latest observation {displayDate(finding.observed_at)} · {finding.severity} severity · CVSS {finding.cvss_score ?? "—"}
        </p>
      </div>
      {error && <ErrorNote message={error} />}
      {notice && <p role="status" className="text-sm text-emerald-800">{notice}</p>}
      <section className="space-y-2" aria-label="Remediation">
        <h4 className="font-semibold">Remediation</h4>
        {finding.remediation && (
          <p className="text-xs text-slate-600">
            Version {finding.remediation.version} · updated {displayDate(finding.remediation.updated_at)}
          </p>
        )}
        {canWrite ? (
          <form className="space-y-2" onSubmit={saveRemediation}>
            <label className="block text-sm font-medium">Status
              <select value={status} onChange={(event) => setStatus(event.target.value as RemediationStatus)}
                className="mt-1 block w-full max-w-xs rounded-md border border-slate-300 bg-white px-3 py-2">
                {statuses.map((value) => <option key={value} value={value}>{value.replace("_", " ")}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium">Plan
              <textarea value={plan} onChange={(event) => setPlan(event.target.value)} required maxLength={2000} rows={3}
                className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2" />
            </label>
            <Button type="submit" size="sm" disabled={busy || !plan.trim()}>Save remediation</Button>
          </form>
        ) : (
          <p className="whitespace-pre-wrap break-words text-sm text-slate-700">
            {finding.remediation ? `${finding.remediation.status.replace("_", " ")} · ${finding.remediation.plan}` : "No remediation plan yet."}
          </p>
        )}
      </section>
      <section className="space-y-2" aria-label="Candidate GRC gaps">
        <h4 className="font-semibold">Candidate GRC gaps</h4>
        <p className="text-xs text-slate-600">These links are advisory. They do not change assessment conclusions or approve evidence.</p>
        {links.loading && <p role="status" className="text-sm text-slate-600">Loading links…</p>}
        <ErrorNote message={links.error} />
        {links.data?.length === 0 && <p className="text-sm text-slate-600">No candidate links yet.</p>}
        <ul className="space-y-2">
          {links.data?.map((link) => (
            <li key={`${link.assessment_id}:${link.control_id}`} className="rounded-md border border-slate-200 p-3 text-sm">
              <Link className="font-medium text-brand underline" href={`/grc?assessment=${link.assessment_id}`}>
                {link.assessment_title} · {link.control_code} {link.control_title}
              </Link>
              <p className="mt-1 whitespace-pre-wrap break-words">{link.rationale}</p>
              <p className="mt-1 text-xs text-slate-600">Linked {displayDate(link.created_at)}</p>
            </li>
          ))}
        </ul>
        {canWrite && (
          <form className="space-y-2 rounded-md border border-slate-200 p-3" onSubmit={addCandidate}>
            <h5 className="text-sm font-medium">Link a current assessment gap</h5>
            <ErrorNote message={assessments.error ?? gaps.error} />
            <label className="block text-sm">Assessment
              <select value={assessmentId} onChange={(event) => { setAssessmentId(event.target.value); setGapOffset(0); setControlId(""); }}
                className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2">
                <option value="">Select assessment</option>
                {assessments.data?.items.map((item) => <option key={item.id} value={item.id}>{item.title} · {item.framework_name}</option>)}
              </select>
            </label>
            {assessments.data && assessments.data.total > assessments.data.limit && (
              <div className="flex gap-2">
                <Button type="button" size="sm" variant="outline" disabled={assessmentOffset === 0}
                  onClick={() => { setAssessmentOffset(Math.max(0, assessmentOffset - 20)); setAssessmentId(""); }}>Previous assessments</Button>
                <Button type="button" size="sm" variant="outline"
                  disabled={assessmentOffset + assessments.data.limit >= assessments.data.total}
                  onClick={() => { setAssessmentOffset(assessmentOffset + 20); setAssessmentId(""); }}>Next assessments</Button>
              </div>
            )}
            {assessmentId && <>
              <label className="block text-sm">Gap control
                <select value={controlId} onChange={(event) => setControlId(event.target.value)}
                  className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2">
                  <option value="">Select control</option>
                  {gaps.data?.items.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.title}</option>)}
                </select>
              </label>
              {gaps.data?.total === 0 && <p className="text-xs text-slate-600">This assessment has no current gaps.</p>}
              {gaps.data && gaps.data.total > gaps.data.limit && (
                <div className="flex gap-2">
                  <Button type="button" size="sm" variant="outline" disabled={gapOffset === 0}
                    onClick={() => { setGapOffset(Math.max(0, gapOffset - 20)); setControlId(""); }}>Previous gaps</Button>
                  <Button type="button" size="sm" variant="outline" disabled={gapOffset + gaps.data.limit >= gaps.data.total}
                    onClick={() => { setGapOffset(gapOffset + 20); setControlId(""); }}>Next gaps</Button>
                </div>
              )}
            </>}
            <label className="block text-sm">Rationale
              <textarea value={rationale} onChange={(event) => setRationale(event.target.value)}
                required maxLength={2000} rows={2} className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2" />
            </label>
            <Button type="submit" size="sm" disabled={busy || !controlId || !rationale.trim()}>Link candidate gap</Button>
          </form>
        )}
      </section>
    </Card>
  );
}

export function AssetTriage({ targetId, role }: { targetId: string; role: Role }) {
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [selectedId, setSelectedId] = useState("");
  const [criticality, setCriticality] = useState<Criticality>("medium");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [notice, setNotice] = useState("");
  const canWrite = role !== "viewer";
  const canProfile = role === "owner" || role === "admin";
  const inventory = useVulnerabilityQuery<AssetInventory>(
    `${triagePath(targetId)}/inventory?offset=${offset}&limit=${pageSize}`, revision,
  );
  const selected = inventory.data?.findings.find((item) => item.finding_id === selectedId);

  async function saveCriticality(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(undefined); setNotice("");
    try {
      await api(`${triagePath(targetId)}/profile`, {
        method: "PUT", body: JSON.stringify({ criticality }),
      });
      setNotice("Asset criticality saved. Priorities will refresh.");
      setRevision((current) => current + 1);
    } catch (cause) {
      setError(describeError(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-4" aria-label="Asset vulnerability triage">
      <Card className="space-y-3 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold">Asset triage</h2>
            <p className="text-sm text-slate-600">Deduplicated findings across imports, with asset context and remediation.</p>
          </div>
          <Button type="button" size="sm" variant="outline" disabled={inventory.loading}
            onClick={() => setRevision((current) => current + 1)}>Refresh triage</Button>
        </div>
        {inventory.loading && <p role="status" className="text-sm text-slate-600">Loading asset inventory…</p>}
        <ErrorNote message={inventory.error ?? error} />
        {notice && <p role="status" className="text-sm text-emerald-800">{notice}</p>}
        <p className="text-sm">Business criticality: <strong>{inventory.data?.asset.criticality ?? "not set"}</strong></p>
        {canProfile && <form className="flex flex-wrap items-end gap-2" onSubmit={saveCriticality}>
          <label className="text-sm font-medium">Set criticality
            <select value={criticality} onChange={(event) => setCriticality(event.target.value as Criticality)}
              className="mt-1 block rounded-md border border-slate-300 bg-white px-3 py-2">
              {criticalities.map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <Button type="submit" size="sm" disabled={busy}>Save criticality</Button>
        </form>}
      </Card>
      {inventory.data && <Card className="overflow-hidden p-0">
        {inventory.data.findings.length === 0 ? (
          <p className="p-4 text-sm text-slate-600">No imported findings on this page.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[38rem] text-start text-sm">
              <caption className="sr-only">Deduplicated vulnerability findings for this asset</caption>
              <thead className="bg-slate-50 text-xs text-slate-600"><tr>
                <th scope="col" className="px-3 py-2 text-start">Finding</th>
                <th scope="col" className="px-3 py-2 text-start">Priority</th>
                <th scope="col" className="px-3 py-2 text-start">Severity</th>
                <th scope="col" className="px-3 py-2 text-start">Remediation</th>
                <th scope="col" className="px-3 py-2 text-start">Action</th>
              </tr></thead>
              <tbody>{inventory.data.findings.map((item) => (
                <tr key={item.finding_id} className="border-t border-slate-100 align-top">
                  <td className="px-3 py-3"><span className="font-medium">{item.title}</span>
                    <span className="block break-all text-xs text-slate-600">{item.source} · {item.external_id}</span></td>
                  <td className="px-3 py-3 capitalize">{item.priority ?? "—"}</td>
                  <td className="px-3 py-3 capitalize">{item.severity}</td>
                  <td className="px-3 py-3 capitalize">{item.remediation?.status.replace("_", " ") ?? "Unplanned"}</td>
                  <td className="px-3 py-3"><Button type="button" size="sm" variant="outline"
                    aria-pressed={selectedId === item.finding_id}
                    onClick={() => setSelectedId(item.finding_id)}>Triage</Button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        {(offset > 0 || inventory.data.has_next) && <div className="flex gap-2 border-t border-slate-100 p-3">
          <Button type="button" size="sm" variant="outline" disabled={offset === 0}
            onClick={() => { setOffset(Math.max(0, offset - pageSize)); setSelectedId(""); }}>Previous findings</Button>
          <Button type="button" size="sm" variant="outline" disabled={!inventory.data.has_next}
            onClick={() => { setOffset(offset + pageSize); setSelectedId(""); }}>Next findings</Button>
        </div>}
      </Card>}
      {selected && <TriageDetail key={selected.finding_id} finding={selected} canWrite={canWrite}
        onChanged={() => setRevision((current) => current + 1)} />}
    </section>
  );
}
