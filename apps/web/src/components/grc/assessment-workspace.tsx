"use client";

import { downloadFile } from "@/lib/api";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { AssessmentHistory, RemediationOverview } from "@/components/grc/assessment-records";
import { AssessmentResults } from "@/components/grc/assessment-results";
import { ControlWorkspace } from "@/components/grc/control-workspace";
import { EvidenceRegister } from "@/components/grc/evidence";
import { LabeledSelect, Notice, Pagination } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { assessmentPath, grcError, listPath, type AssessedControl, type Assessment, type Page, type Permission } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function AssessmentWorkspace({
  assessmentId, userId, permissions, locale, text,
}: {
  assessmentId: string;
  userId: string;
  permissions: Set<Permission>;
  locale: GrcLocale;
  text: GrcMessages;
}) {
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<unknown>(null);
  const [revision, setRevision] = useState(0);
  const [message, setMessage] = useState("");
  const [controlId, setControlId] = useState("");
  const [offset, setOffset] = useState(0);
  const path = assessmentPath(assessmentId);
  const assessment = useGrcQuery<Assessment>(path);
  const query = useGrcQuery<Page<AssessedControl>>(
    assessment.data ? listPath(`${path}/controls`, offset) : null, revision,
  );
  const controls = query.data?.items ?? [];
  const selected = controls.find((control) => control.id === controlId);

  async function exportAssessment() {
    setExporting(true);
    setExportError(null);
    try {
      await downloadFile(`/grc${path}/export.csv`, `assessment-${assessmentId}.csv`);
    } catch (error) {
      setExportError(error);
    } finally {
      setExporting(false);
    }
  }

  function refresh(nextMessage = "") {
    setMessage(nextMessage);
    setRevision((value) => value + 1);
  }

  if (assessment.error) return <Notice error>{grcError(assessment.error, text)}</Notice>;
  if (!assessment.data) return <Notice>{text.loading}</Notice>;

  return (
    <section className="min-w-0 space-y-4" aria-label={text.assessmentWorkspace}>
      <Card className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="break-words text-xl font-semibold">{assessment.data.title}</h2>
            <p className="break-words text-sm text-slate-600">
              {assessment.data.framework_name} · <bdi>{assessment.data.framework_version}</bdi>
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" onClick={() => refresh()}>{text.refresh}</Button>
            <Button type="button" onClick={exportAssessment} disabled={exporting}>
              {locale === "ar" ? "تصدير التقييم بصيغة CSV" : "Export assessment CSV"}
            </Button>
          </div>
        </div>
        {assessment.data.synthetic && <Notice>{text.syntheticNotice}</Notice>}
        {exportError ? <Notice error>{grcError(exportError, text)}</Notice> : null}
        {message && <Notice>{message}</Notice>}
      </Card>
      <AssessmentResults path={path} revision={revision} text={text} locale={locale} />
      <EvidenceRegister path={path} canWrite={permissions.has("grc:evidence:write")}
        revision={revision} onChanged={refresh} text={text} locale={locale} />
      <Card className="space-y-4">
        <h3 className="text-lg font-semibold">{text.controls}</h3>
        {query.loading && <Notice>{text.loading}</Notice>}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {query.data?.total === 0 && <Notice>{text.controlsEmpty}</Notice>}
        {!!controls.length && (
          <LabeledSelect label={text.control} value={selected?.id ?? ""} onChange={(event) => setControlId(event.target.value)}>
            <option value="">{text.chooseControl}</option>
            {controls.map((control) => (
              <option key={control.id} value={control.id}>{control.code} · {control.title}</option>
            ))}
          </LabeledSelect>
        )}
        {query.data && (
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={(value) => {
              setOffset(value);
              setControlId("");
            }} />
        )}
        {selected && (
          <ControlWorkspace key={selected.id} control={selected} permissions={permissions} userId={userId}
            path={path} revision={revision} onChanged={refresh} text={text} locale={locale} />
        )}
      </Card>
      <RemediationOverview path={path} revision={revision} controls={controls} selectedControl={selected}
        canWrite={permissions.has("grc:remediation:write")} onChanged={refresh} text={text} />
      {permissions.has("grc:audit:read") && (
        <AssessmentHistory path={path} revision={revision} text={text} locale={locale} controls={controls} />
      )}
    </section>
  );
}
