"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ConclusionDetails } from "@/components/grc/control-workspace";
import { Label, Notice, Pagination } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, listPath, writeGrc, type Conclusion, type Control, type Page, type Remediation } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function AssessmentHistory({
  path, revision, text, locale, controls,
}: {
  path: string;
  revision: number;
  text: GrcMessages;
  locale: GrcLocale;
  controls: Control[];
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Conclusion>>(listPath(`${path}/history`, offset), revision);

  return (
    <Card className="space-y-4">
      <h3 className="text-lg font-semibold">{text.history}</h3>
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.data?.total === 0 && <Notice>{text.noReviews}</Notice>}
      {query.data && (
        <>
          <ul className="divide-y divide-slate-200">
            {query.data.items.map((item) => (
              <li key={item.id} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <p className="break-words text-sm font-medium">
                  {text.control} · <bdi>{controls.find((control) => control.id === item.control_id)?.code ?? item.control_id}</bdi>
                </p>
                <ConclusionDetails conclusion={item} text={text} locale={locale} />
              </li>
            ))}
          </ul>
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}

export function RemediationOverview({
  path, revision, controls, selectedControl, canWrite, onChanged, text,
}: {
  path: string;
  revision: number;
  controls: Control[];
  selectedControl: Control | undefined;
  canWrite: boolean;
  onChanged: (message: string) => void;
  text: GrcMessages;
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Remediation>>(listPath(`${path}/remediations`, offset), revision);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function setStatus(item: Remediation) {
    setPending(true);
    setError(null);
    try {
      const status = item.status === "done" ? "open" : "done";
      await writeGrc<Remediation>(`${path}/remediations/${item.id}`, { status }, "PATCH");
      onChanged(text.remediationSaved);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <Card className="space-y-4">
      <h3 className="text-lg font-semibold">{text.remediation}</h3>
      {canWrite && selectedControl && (
        <RemediationForm key={selectedControl.id} path={path} control={selectedControl} text={text}
          onCreated={() => {
            setOffset(0);
            onChanged(text.remediationSaved);
          }} />
      )}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      {query.data?.total === 0 && <Notice>{text.noRemediation}</Notice>}
      {query.data && (
        <>
          <ul className="divide-y divide-slate-200">
            {query.data.items.map((item) => (
              <li key={item.id} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <p className="break-words font-medium">{item.title}</p>
                <p className="break-words text-sm text-slate-600">
                  {item.status === "done" ? text.completed : text.open} · <bdi>
                    {controls.find((control) => control.id === item.control_id)?.code ?? item.control_id}
                  </bdi>
                </p>
                {canWrite && (
                  <Button type="button" variant="outline" size="sm" disabled={pending}
                    onClick={() => void setStatus(item)}>
                    {item.status === "done" ? text.reopen : text.markDone}
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}

function RemediationForm({
  path, control, text, onCreated,
}: {
  path: string;
  control: Control;
  text: GrcMessages;
  onCreated: () => void;
}) {
  const [title, setTitle] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await writeGrc<Remediation>(`${path}/remediations`, { title: title.trim(), control_id: control.id });
      setTitle("");
      onCreated();
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <Label>
        <span>{text.taskTitle} · <bdi>{control.code}</bdi></span>
        <Input required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
      </Label>
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <Button type="submit" disabled={pending || !title.trim()}>
        {pending ? text.saving : text.addRemediation}
      </Button>
    </form>
  );
}
