"use client";

import { useState, type FormEvent } from "react";
import { EvidenceArtifacts } from "@/components/grc/evidence-artifacts";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label, Notice, Pagination, Textarea } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, listPath, writeGrc, type Evidence, type EvidenceRevision, type Page } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function EvidenceRegister({
  path, canWrite, revision, onChanged, text, locale,
}: {
  path: string;
  canWrite: boolean;
  revision: number;
  onChanged: (message: string) => void;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Evidence>>(listPath(`${path}/evidence`, offset), revision);

  return (
    <Card className="space-y-4">
      <h3 className="text-lg font-semibold">{text.evidence}</h3>
      {canWrite && <EvidenceForm path={`${path}/evidence`} text={text} onChanged={() => {
        setOffset(0);
        onChanged(text.evidenceSaved);
      }} />}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.data?.total === 0 && <Notice>{text.noEvidence}</Notice>}
      {query.data && (
        <>
          <ul className="divide-y divide-slate-200">
            {query.data.items.map((item) => (
              <EvidenceItem key={item.id} item={item} path={path} canWrite={canWrite}
                onChanged={() => onChanged(text.evidenceSaved)} text={text} locale={locale} />
            ))}
          </ul>
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}

function EvidenceItem({
  item, path, canWrite, onChanged, text, locale,
}: {
  item: Evidence;
  path: string;
  canWrite: boolean;
  onChanged: (message: string) => void;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const revision = item.current_revision;
  const [showHistory, setShowHistory] = useState(false);
  const [showArtifacts, setShowArtifacts] = useState(false);
  return (
    <li className="space-y-1 py-3 first:pt-0 last:pb-0">
      <p className="break-words font-medium">{item.title}</p>
      <p className="break-words text-sm text-slate-600">
        {text.revision} {revision.revision} · {revision.source}
      </p>
      <p className="break-words text-sm text-slate-600">{revision.description}</p>
      <p className="text-xs text-slate-600">
        {text.evidenceExpiration} · <time dateTime={revision.expires_at}>
          {new Date(revision.expires_at).toLocaleString(locale)}
        </time>
      </p>
      <details onToggle={(event) => setShowArtifacts(event.currentTarget.open)} className="pt-2">
        <summary className="cursor-pointer text-sm font-medium">{text.artifacts}</summary>
        {showArtifacts && (
          <EvidenceArtifacts path={path} evidenceId={item.id} currentRevisionId={revision.id}
            canWrite={canWrite} text={text} locale={locale}
            onChanged={() => onChanged(text.artifactUploaded)} />
        )}
      </details>
      <details onToggle={(event) => setShowHistory(event.currentTarget.open)} className="pt-2">
        <summary className="cursor-pointer text-sm font-medium">{text.evidenceHistory}</summary>
        {showHistory && (
          <EvidenceHistory key={revision.id} path={`${path}/evidence/${item.id}/revisions`}
            text={text} locale={locale} />
        )}
      </details>
      {canWrite && (
        <details className="pt-2">
          <summary className="cursor-pointer text-sm font-medium text-brand">{text.supersedeEvidence}</summary>
          <div className="mt-3">
            <EvidenceForm
              key={revision.id}
              path={`${path}/evidence/${item.id}/revisions`}
              superseding
              text={text}
              onChanged={() => onChanged(text.evidenceSaved)}
            />
          </div>
        </details>
      )}
    </li>
  );
}

function EvidenceHistory({
  path, text, locale,
}: {
  path: string;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<EvidenceRevision>>(listPath(path, offset));

  return (
    <div className="mt-3 space-y-3">
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.data && (
        <>
          <ol className="space-y-3">
            {query.data.items.map((revision) => (
              <li key={revision.id} className="break-words border-s border-slate-200 ps-3 text-sm">
                <p className="font-medium">{text.revision} {revision.revision} · {revision.source}</p>
                <p className="text-slate-600">{revision.description}</p>
                <time dateTime={revision.registered_at} className="block text-xs text-slate-600">
                  {new Date(revision.registered_at).toLocaleString(locale)}
                </time>
                <bdi className="text-xs text-slate-600">{revision.id}</bdi>
              </li>
            ))}
          </ol>
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </div>
  );
}

function EvidenceForm({
  path, text, onChanged, superseding = false,
}: {
  path: string;
  text: GrcMessages;
  onChanged: () => void;
  superseding?: boolean;
}) {
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const [description, setDescription] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    const revision = { source: source.trim(), description: description.trim() };
    try {
      await writeGrc<Evidence>(path, superseding ? revision : { title: title.trim(), ...revision });
      setTitle("");
      setSource("");
      setDescription("");
      onChanged();
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      {!superseding && (
        <Label>
          <span>{text.evidenceTitle}</span>
          <Input required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
        </Label>
      )}
      <Label>
        <span>{text.evidenceSource}</span>
        <Input required maxLength={500} value={source} onChange={(event) => setSource(event.target.value)} />
      </Label>
      <Label>
        <span>{text.evidenceSummary}</span>
        <Textarea required maxLength={4000} value={description} onChange={(event) => setDescription(event.target.value)} />
      </Label>
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <Button type="submit" disabled={pending || !source.trim() || !description.trim() || (!superseding && !title.trim())}>
        {pending ? text.saving : superseding ? text.supersedeEvidence : text.registerEvidence}
      </Button>
    </form>
  );
}
