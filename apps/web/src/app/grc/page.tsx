"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AiSettings } from "@/components/grc/ai-settings";
import { RiskRegister } from "@/components/grc/risk-register";
import { AssessmentList } from "@/components/grc/assessment-list";
import { AssessmentWorkspace } from "@/components/grc/assessment-workspace";
import { FrameworkLibrary } from "@/components/grc/framework-library";
import { LabeledSelect, Notice } from "@/components/grc/ui";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { api, getToken } from "@/lib/api";
import { grcError, type Assessment, type Permission } from "@/lib/grc";
import { grcMessages, type GrcLocale } from "@/lib/grc-messages";

const localeKey = "grc_locale";

export default function GrcPage() {
  const router = useRouter();
  const [locale, setLocale] = useState<GrcLocale>("en");
  const [signedIn, setSignedIn] = useState(false);
  const [user, setUser] = useState<{ id: string; role: string } | null>(null);
  const [sessionError, setSessionError] = useState<unknown>(null);
  const [assessmentId, setAssessmentId] = useState("");
  const [listRevision, setListRevision] = useState(0);

  useEffect(() => {
    if (localStorage.getItem(localeKey) === "ar") setLocale("ar");
    const linkedAssessment = new URLSearchParams(window.location.search).get("assessment");
    if (linkedAssessment && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(linkedAssessment)) {
      setAssessmentId(linkedAssessment);
    }
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setSignedIn(true);
    let active = true;
    api<{ user: { id: string; role: string } }>("/me").then(
      (data) => { if (active) setUser(data.user); },
      (error: unknown) => { if (active) setSessionError(error); },
    );
    return () => { active = false; };
  }, [router]);

  const text = grcMessages[locale];
  const query = useGrcQuery<{ permissions: Permission[] }>(signedIn ? "/capabilities" : null);
  const permissions = new Set<Permission>(query.data?.permissions);
  const canReadFrameworks = permissions.has("grc:frameworks:read");
  const canReadAssessments = permissions.has("grc:assessments:read");

  function assessmentCreated(assessment: Assessment) {
    setAssessmentId(assessment.id);
    setListRevision((value) => value + 1);
  }

  return (
    <DashboardShell>
      <div className="space-y-6" dir={locale === "ar" ? "rtl" : "ltr"} lang={locale}>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h1 className="text-2xl font-bold">{text.title}</h1>
          <LabeledSelect label={text.language} value={locale} onChange={(event) => {
            const value = event.target.value === "ar" ? "ar" : "en";
            setLocale(value);
            localStorage.setItem(localeKey, value);
          }}>
            <option value="en" lang="en">English</option>
            <option value="ar" lang="ar">العربية</option>
          </LabeledSelect>
        </div>
        {sessionError ? <Notice error>{grcError(sessionError, text)}</Notice> : null}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {((!user && !sessionError) || query.loading) && <Notice>{text.loading}</Notice>}
        {query.data && !canReadFrameworks && !canReadAssessments && <Notice>{text.accessDenied}</Notice>}
        {user?.role === "owner" && <AiSettings locale={locale} text={text} />}
        {user && permissions.has("grc:risks:read") && (
          <RiskRegister userId={user.id} canWrite={permissions.has("grc:risks:write")}
            locale={locale} text={text} />
        )}
        {user && (canReadFrameworks || canReadAssessments) && (
          <div className="grid items-start gap-5 lg:grid-cols-[minmax(17rem,1fr)_minmax(0,2fr)]">
            <aside className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
              {canReadFrameworks && (
                <FrameworkLibrary canCreate={permissions.has("grc:assessments:create")} text={text}
                  onCreated={assessmentCreated} />
              )}
              {canReadAssessments && (
                <AssessmentList activeId={assessmentId} onSelect={setAssessmentId}
                  revision={listRevision} text={text} locale={locale} />
              )}
            </aside>
            {canReadAssessments && (assessmentId ? (
              <AssessmentWorkspace key={assessmentId} assessmentId={assessmentId}
                userId={user.id} permissions={permissions} locale={locale} text={text} />
            ) : <Notice>{text.chooseAssessment}</Notice>)}
          </div>
        )}
      </div>
    </DashboardShell>
  );
}
