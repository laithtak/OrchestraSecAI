"use client";

import { useState, type FormEvent } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label, LabeledSelect, Notice, Pagination, Textarea } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, listPath, writeGrc } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

type Risk = {
  id: string;
  title: string;
  description: string;
  inherent_score: number;
  residual_score: number;
  treatment: string;
  acceptance_current: boolean;
  acceptance_expires_at: string | null;
};

const ratings = [
  ["likelihood", "Likelihood", "الاحتمالية"],
  ["impact", "Impact", "الأثر"],
  ["residual_likelihood", "Residual likelihood", "الاحتمالية المتبقية"],
  ["residual_impact", "Residual impact", "الأثر المتبقي"],
] as const;

export function RiskRegister({ userId, canWrite, locale, text }: {
  userId: string; canWrite: boolean; locale: GrcLocale; text: GrcMessages;
}) {
  const ar = locale === "ar";
  const [open, setOpen] = useState(false);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const query = useGrcQuery<Risk[]>(open ? listPath("/risks", offset, 11) : null, revision);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const field = (name: string) => String(data.get(name) ?? "").trim();
    setSaving(true);
    setError(null);
    try {
      await writeGrc("/risks", {
        owner_id: userId, title: field("title"), description: field("description"),
        treatment: field("treatment"),
        ...Object.fromEntries(ratings.map(([name]) => [name, Number(field(name))])),
      });
      form.reset();
      setOffset(0);
      setRevision(value => value + 1);
    } catch (reason) {
      setError(reason);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <details onToggle={event => setOpen(event.currentTarget.open)}>
        <summary className="cursor-pointer font-semibold">{ar ? "سجل مخاطر المؤسسة" : "Organization risk register"}</summary>
        {canWrite && (
          <form onSubmit={submit} className="my-4 grid gap-3">
            <Label>{ar ? "عنوان الخطر" : "Risk title"}<Input name="title" required maxLength={200} /></Label>
            <Label>{ar ? "وصف الخطر" : "Risk description"}<Textarea name="description" required maxLength={4000} /></Label>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {ratings.map(([name, en, arabic]) => (
                <LabeledSelect key={name} name={name} label={ar ? arabic : en} required defaultValue="">
                  <option value="" disabled>1–5</option>
                  {[1, 2, 3, 4, 5].map(value => <option value={value} key={value}>{value}</option>)}
                </LabeledSelect>
              ))}
            </div>
            <Label>{ar ? "خطة المعالجة" : "Risk treatment"}<Textarea name="treatment" required maxLength={4000} /></Label>
            <Button className="justify-self-start" disabled={saving} type="submit">
              {ar ? "تسجيل الخطر باسمي" : "Register risk with me as owner"}
            </Button>
            {error ? <Notice error>{grcError(error, text)}</Notice> : null}
          </form>
        )}
        {query.loading && <Notice>{text.loading}</Notice>}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {query.data?.length === 0 && <Notice>{ar ? "لا توجد مخاطر مسجلة" : "No risks registered."}</Notice>}
        <ul className="divide-y">
          {query.data?.slice(0, 10).map(risk => (
            <li key={risk.id} className="space-y-1 break-words py-3 text-sm">
              <h3 className="font-semibold">{risk.title}</h3>
              <p>{risk.description}</p>
              <p>{ar ? "الخطر الكامن" : "Inherent risk"} {risk.inherent_score}/25 · {ar ? "الخطر المتبقي" : "Residual risk"} {risk.residual_score}/25</p>
              <p>{risk.treatment}</p>
              {risk.acceptance_current && risk.acceptance_expires_at && (
                <p>{ar ? "مقبول حتى" : "Accepted until"} {new Date(risk.acceptance_expires_at).toLocaleString(locale)}</p>
              )}
            </li>
          ))}
        </ul>
        <Pagination offset={offset} limit={10} hasMore={(query.data?.length ?? 0) > 10} onChange={setOffset} text={text} />
      </details>
    </Card>
  );
}
