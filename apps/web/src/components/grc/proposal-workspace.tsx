"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Label, Notice, Textarea } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, writeGrc } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

type Recommendation = "supported" | "gap" | "needs_review";

interface ProposalSummary {
  id: string;
  control_id: string;
  created_at: string;
  recommendation: Recommendation;
  synthetic: boolean;
}

interface Citation {
  artifact_id: string;
  ordinal: number;
  evidence_revision_id: string;
  sha256: string;
  page: number | null;
  section: string | null;
  excerpt: string;
}

interface Proposal extends ProposalSummary {
  assessment_id: string;
  query: string;
  requested_by: string;
  status: string;
  rationale: string;
  missing_evidence: string[];
  contradictory_evidence: string[];
  uncertainty: string | null;
  citations: Citation[];
  provider_id: string;
  model: string;
  prompt_version: string;
  current: boolean;
}

export function ProposalWorkspace({ path, controlId, canWrite, text, locale }: {
  path: string;
  controlId: string;
  canWrite: boolean;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const [query, setQuery] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [revision, setRevision] = useState(0);
  const [selectedId, setSelectedId] = useState("");
  const summaries = useGrcQuery<ProposalSummary[]>(`${path}/proposals?limit=50`, revision);
  const selected = useGrcQuery<Proposal>(selectedId ? `${path}/proposals/${selectedId}` : null);
  const rows = summaries.data?.filter((item) => item.control_id === controlId) ?? [];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canWrite || pending || query.trim().length < 3) return;
    setPending(true);
    setError(null);
    try {
      const created = await writeGrc<Proposal>(`${path}/controls/${controlId}/proposals`, {
        query: query.trim(),
      });
      setSelectedId(created.id);
      setRevision((value) => value + 1);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-3 border-t border-slate-200 pt-4" aria-label={text.aiProposalTitle}>
      <h5 className="font-semibold">{text.aiProposalTitle}</h5>
      <Notice>{text.aiProposalAdvisory}</Notice>
      {canWrite && (
        <form onSubmit={submit} className="space-y-2">
          <Label>
            <span>{text.aiProposalQuery}</span>
            <Textarea value={query} required minLength={3} maxLength={200}
              onChange={(event) => setQuery(event.target.value)} />
          </Label>
          {error ? <Notice error>{grcError(error, text)}</Notice> : null}
          <Button type="submit" disabled={pending || query.trim().length < 3}>
            {pending ? text.aiProposalGenerating : text.aiProposalGenerate}
          </Button>
        </form>
      )}
      {summaries.loading && <Notice>{text.loading}</Notice>}
      {summaries.error ? <Notice error>{grcError(summaries.error, text)}</Notice> : null}
      {summaries.data && rows.length === 0 && <Notice>{text.aiProposalEmpty}</Notice>}
      {rows.length > 0 && (
        <div>
          <p className="text-sm font-medium">{text.aiProposalHistory}</p>
          <ul className="mt-1 space-y-1">
            {rows.map((item) => (
              <li key={item.id}>
                <Button type="button" size="sm" variant="outline" aria-pressed={selectedId === item.id}
                  onClick={() => setSelectedId(item.id)}>
                  {text[`aiProposal_${item.recommendation}`]} · {new Date(item.created_at).toLocaleString(locale)}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {selected.loading && <Notice>{text.loading}</Notice>}
      {selected.error ? <Notice error>{grcError(selected.error, text)}</Notice> : null}
      {selected.data && selected.data.control_id === controlId && (
        <article className="space-y-3 rounded-md border border-slate-200 bg-slate-50 p-3 text-sm">
          <p className="font-semibold">
            {text[`aiProposal_${selected.data.recommendation}`]} · {selected.data.current ? text.aiProposalCurrent : text.aiProposalStale}
          </p>
          {selected.data.synthetic && <Notice>{text.aiProposalSynthetic}</Notice>}
          <p className="whitespace-pre-wrap break-words">{selected.data.rationale}</p>
          {selected.data.missing_evidence?.length > 0 && (
            <div>
              <p className="font-medium">{text.aiProposalMissingEvidence}</p>
              <ul className="list-disc space-y-1 ps-5">
                {selected.data.missing_evidence.map((item, index) => <li key={index} className="whitespace-pre-wrap break-words">{item}</li>)}
              </ul>
            </div>
          )}
          {selected.data.contradictory_evidence?.length > 0 && (
            <div>
              <p className="font-medium">{text.aiProposalContradictions}</p>
              <ul className="list-disc space-y-1 ps-5">
                {selected.data.contradictory_evidence.map((item, index) => <li key={index} className="whitespace-pre-wrap break-words">{item}</li>)}
              </ul>
            </div>
          )}
          {selected.data.uncertainty && (
            <p className="whitespace-pre-wrap break-words"><span className="font-medium">{text.aiProposalUncertainty}: </span>{selected.data.uncertainty}</p>
          )}
          <div>
            <p className="font-medium">{text.aiProposalCitations}</p>
            <ol className="mt-1 space-y-2">
              {selected.data.citations.map((citation) => (
                <li key={`${citation.artifact_id}:${citation.ordinal}`} className="rounded border border-slate-200 bg-white p-2">
                  <p className="break-all font-mono text-xs"><bdi>{citation.artifact_id}</bdi> · {text.revision} <bdi>{citation.evidence_revision_id}</bdi></p>
                  <p className="text-xs text-slate-600">
                    {citation.page != null ? `${text.aiProposalPage} ${citation.page}` : ""}
                    {citation.section ? ` · ${citation.section}` : ""}
                    {` · ${text.aiProposalChunk} ${citation.ordinal}`}
                  </p>
                  <p className="mt-1 whitespace-pre-wrap break-words">{citation.excerpt}</p>
                  <p className="mt-1 break-all font-mono text-xs text-slate-600">SHA-256: {citation.sha256}</p>
                </li>
              ))}
            </ol>
          </div>
          <p className="break-words text-xs text-slate-600">
            {text.aiProposalModel}: {selected.data.provider_id} / {selected.data.model} · {selected.data.prompt_version}
          </p>
        </article>
      )}
    </section>
  );
}
