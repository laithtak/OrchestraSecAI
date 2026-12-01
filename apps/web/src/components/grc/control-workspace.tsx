"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Label, LabeledSelect, Notice, Pagination, Textarea } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { ProposalWorkspace } from "@/components/grc/proposal-workspace";
import {
  grcError, listPath, proposedStatuses, writeGrc,
  type AssessedControl, type Conclusion, type Evidence, type Page, type Permission,
  type ProposedStatus, type Review,
} from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function ControlWorkspace({
  control, permissions, userId, path, revision, onChanged, text, locale,
}: {
  control: AssessedControl;
  permissions: Set<Permission>;
  userId: string;
  path: string;
  revision: number;
  onChanged: (message: string) => void;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const conclusion = control.conclusion;
  const canReview = !!conclusion && !conclusion.review && conclusion.submitted_by !== userId;
  const canApprove = canReview && permissions.has("grc:conclusions:approve");
  const canReject = canReview && permissions.has("grc:reviews:write");

  return (
    <section aria-label={text.control} className="space-y-4 rounded-md border border-slate-200 px-4 py-3">
      <div>
        <h4 className="break-words font-semibold"><bdi>{control.code}</bdi> · {control.title}</h4>
        <p className="break-words text-sm text-slate-600">{control.description}</p>
      </div>
      <p className="text-sm"><span className="font-medium">{text.effectiveConclusion}</span> · {text[control.effective_status]}</p>
      {conclusion && <ConclusionDetails conclusion={conclusion} text={text} locale={locale} />}
      <ProposalWorkspace path={path} controlId={control.id}
        canWrite={permissions.has("grc:conclusions:write")} text={text} locale={locale} />
      {conclusion && (canApprove || canReject) && (
        <ReviewForm conclusionId={conclusion.id} path={path} canApprove={canApprove}
          canReject={canReject} text={text} onChanged={onChanged} />
      )}
      {permissions.has("grc:conclusions:write") && (
        <ConclusionForm path={path} controlId={control.id} revision={revision} text={text} onChanged={onChanged} />
      )}
    </section>
  );
}

export function ConclusionDetails({
  conclusion, text, locale,
}: {
  conclusion: Conclusion;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  return (
    <div className="space-y-2 break-words text-sm">
      <p>
        <span className="font-medium">{text.proposedConclusion}</span> · {text[conclusion.status]}
        {" · "}{text.revision} {conclusion.revision}
      </p>
      <p className="text-slate-600">{conclusion.rationale}</p>
      <p className="text-xs text-slate-600">{text.submittedBy} · <bdi>{conclusion.submitted_by}</bdi></p>
      <time dateTime={conclusion.submitted_at} className="block text-xs text-slate-600">
        {new Date(conclusion.submitted_at).toLocaleString(locale)}
      </time>
      <div>
        <p className="font-medium">{text.linkedEvidence}</p>
        {conclusion.evidence_revision_ids.length === 0 ? <p>{text.noMappings}</p> : (
          <ul className="list-inside list-disc text-xs text-slate-600">
            {conclusion.evidence_revision_ids.map((id) => <li key={id}><bdi>{id}</bdi></li>)}
          </ul>
        )}
      </div>
      <div>
        <p className="font-medium">
          {conclusion.review ? text[conclusion.review.decision] : text.decisionPending}
        </p>
        {conclusion.review && (
          <>
            <p className="text-slate-600">{conclusion.review.rationale}</p>
            <p className="text-xs text-slate-600">
              {text.reviewedBy} · <bdi>{conclusion.review.reviewed_by}</bdi>
            </p>
            <time dateTime={conclusion.review.reviewed_at} className="text-xs text-slate-600">
              {new Date(conclusion.review.reviewed_at).toLocaleString(locale)}
            </time>
          </>
        )}
      </div>
    </div>
  );
}

function ConclusionForm({
  path, controlId, revision, text, onChanged,
}: {
  path: string;
  controlId: string;
  revision: number;
  text: GrcMessages;
  onChanged: (message: string) => void;
}) {
  const [status, setStatus] = useState<ProposedStatus>("compliant");
  const [rationale, setRationale] = useState("");
  const [selected, setSelected] = useState<Evidence[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const needsEvidence = status !== "not_applicable";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await writeGrc<Conclusion>(`${path}/controls/${controlId}/conclusions`, {
        status,
        rationale: rationale.trim(),
        evidence_revision_ids: needsEvidence ? selected.map((item) => item.current_revision.id) : [],
      });
      setRationale("");
      setSelected([]);
      onChanged(text.submissionSaved);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-slate-200 pt-4">
      <LabeledSelect label={text.conclusion}
        value={status}
        onChange={(event) => {
          const value = proposedStatuses.find((candidate) => candidate === event.target.value);
          if (value) setStatus(value);
        }}
      >
        {proposedStatuses.map((value) => <option key={value} value={value}>{text[value]}</option>)}
      </LabeledSelect>
      <Label>
        <span>{text.rationale}</span>
        <Textarea required maxLength={4000} value={rationale} onChange={(event) => setRationale(event.target.value)} />
      </Label>
      {needsEvidence && (
        <EvidencePicker path={path} revision={revision} text={text} selected={selected} onSelect={setSelected} />
      )}
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <Button type="submit" disabled={pending || !rationale.trim() || (needsEvidence && selected.length === 0)}>
        {pending ? text.saving : text.submitConclusion}
      </Button>
    </form>
  );
}

function EvidencePicker({
  path, revision, text, selected, onSelect,
}: {
  path: string;
  revision: number;
  text: GrcMessages;
  selected: Evidence[];
  onSelect: (items: Evidence[]) => void;
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Evidence>>(listPath(`${path}/evidence`, offset), revision);
  const items = query.data?.items ?? [];

  return (
    <div className="space-y-2">
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.data?.total === 0 && <Notice>{text.noEvidence}</Notice>}
      {items.length > 0 && (
        <LabeledSelect label={text.selectRevision} value="" disabled={selected.length >= 50} onChange={(event) => {
          const item = items.find((candidate) => candidate.id === event.target.value);
          if (item) onSelect([...selected.filter((candidate) => candidate.id !== item.id), item]);
        }}>
          <option value="">{text.selectEvidence}</option>
          {items.map((item) => (
            <option key={item.id} value={item.id} disabled={
              selected.some((candidate) => candidate.current_revision.id === item.current_revision.id)
            }>
              {item.title} · {text.revision} {item.current_revision.revision}
            </option>
          ))}
        </LabeledSelect>
      )}
      {query.data && (
        <Pagination offset={offset} limit={query.data.limit} text={text}
          hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
      )}
      {selected.length > 0 && (
        <div>
          <p className="text-sm font-medium">{text.selectedEvidence}</p>
          <ul className="space-y-2">
            {selected.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-2 text-sm">
                <span className="min-w-0 break-words">{item.title} · {text.revision} {item.current_revision.revision}</span>
                <Button type="button" size="sm" variant="outline"
                  aria-label={`${text.removeEvidence}: ${item.title}`}
                  onClick={() => onSelect(selected.filter((candidate) => candidate.id !== item.id))}>
                  {text.removeEvidence}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function ReviewForm({
  conclusionId, path, canApprove, canReject, text, onChanged,
}: {
  conclusionId: string;
  path: string;
  canApprove: boolean;
  canReject: boolean;
  text: GrcMessages;
  onChanged: (message: string) => void;
}) {
  const [rationale, setRationale] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const submitter = (event.nativeEvent as SubmitEvent).submitter;
    const decision = submitter instanceof HTMLButtonElement ? submitter.value : "";
    if ((decision !== "approve" || !canApprove) && (decision !== "reject" || !canReject)) return;
    setPending(true);
    setError(null);
    try {
      await writeGrc<Review>(`${path}/conclusions/${conclusionId}/review`, { decision, rationale: rationale.trim() });
      onChanged(text.reviewSaved);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <Label>
        <span>{text.note}</span>
        <Textarea required maxLength={4000} value={rationale} onChange={(event) => setRationale(event.target.value)} />
      </Label>
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <div className="flex flex-wrap gap-2">
        {canApprove && (
          <Button type="submit" value="approve" disabled={pending || !rationale.trim()}>
            {pending ? text.saving : text.approveConclusion}
          </Button>
        )}
        {canReject && (
          <Button type="submit" value="reject" variant="outline" disabled={pending || !rationale.trim()}>
            {pending ? text.saving : text.rejectConclusion}
          </Button>
        )}
      </div>
    </form>
  );
}
