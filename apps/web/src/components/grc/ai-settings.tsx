"use client";

import { useState, type FormEvent } from "react";
import { Label, LabeledSelect, Notice } from "@/components/grc/ui";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { checkModelHealth, saveModelPolicy, type ModelProvider, type ModelSettings, type ModelUsage } from "@/lib/grc-ai";
import { grcError } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

const usdScale = 1_000_000;
const proposalRoute = "assessment_proposal";

export function AiSettings({ locale, text }: { locale: GrcLocale; text: GrcMessages }) {
  const [show, setShow] = useState(false);

  return (
    <Card>
      <details onToggle={(event) => setShow(event.currentTarget.open)}>
        <summary className="cursor-pointer text-lg font-semibold">{text.aiSettings}</summary>
        {show && <SettingsBody locale={locale} text={text} />}
      </details>
    </Card>
  );
}

function SettingsBody({ locale, text }: { locale: GrcLocale; text: GrcMessages }) {
  const query = useGrcQuery<ModelSettings>("/ai/settings");
  return (
    <div className="mt-4 grid min-w-0 items-start gap-6 lg:grid-cols-2">
      <div className="min-w-0 space-y-3">
        {query.loading && <Notice>{text.loading}</Notice>}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {query.data && <PolicyForm initial={query.data} text={text} />}
      </div>
      <UsageSummary locale={locale} text={text} />
    </div>
  );
}

function PolicyForm({ initial, text }: { initial: ModelSettings; text: GrcMessages }) {
  const [settings, setSettings] = useState(initial);
  const [privateOnly, setPrivateOnly] = useState(initial.policy.private_only);
  const [primary, setPrimary] = useState(initial.policy.routes[proposalRoute]?.primary ?? "");
  const [fallback, setFallback] = useState(initial.policy.routes[proposalRoute]?.fallback ?? "");
  const [tokens, setTokens] = useState(String(initial.policy.daily_token_limit));
  const [cost, setCost] = useState(String(initial.policy.daily_cost_limit_microusd / usdScale));
  const [pending, setPending] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const providers = settings.available_providers.filter((provider) => !privateOnly || provider.private);
  const tokenLimit = Number(tokens);
  const costLimit = Math.round(Number(cost) * usdScale);
  const validLimits = !!tokens && !!cost &&
    Number.isSafeInteger(tokenLimit) && tokenLimit >= 0 && tokenLimit <= settings.daily_token_ceiling &&
    Number.isSafeInteger(costLimit) && costLimit >= 0 && costLimit <= settings.daily_cost_ceiling_microusd;
  const validRoute = (!primary || providers.some((provider) => provider.id === primary)) &&
    (!fallback || (!!primary && primary !== fallback && providers.some((provider) => provider.id === fallback)));

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!validLimits || !validRoute || pending) return;
    setPending(true);
    setSaved(false);
    setError(null);
    try {
      const routes = { ...settings.policy.routes };
      if (primary) routes[proposalRoute] = { primary, fallback: fallback || null };
      else delete routes[proposalRoute];
      const response = await saveModelPolicy({
        private_only: privateOnly,
        daily_token_limit: tokenLimit,
        daily_cost_limit_microusd: costLimit,
        routes,
      });
      setSettings(response);
      setSaved(true);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  function changePrivacy(enabled: boolean) {
    setPrivateOnly(enabled);
    if (!enabled) return;
    if (!settings.available_providers.some((provider) => provider.id === primary && provider.private)) setPrimary("");
    if (!settings.available_providers.some((provider) => provider.id === fallback && provider.private)) setFallback("");
  }

  return (
    <form onSubmit={save} className="space-y-3">
      {settings.demo && <Notice>{text.aiDemo}</Notice>}
      <label className="flex w-fit items-center gap-2 text-sm font-medium">
        <input type="checkbox" checked={privateOnly} onChange={(event) => changePrivacy(event.target.checked)} />
        {text.aiPrivateOnly}
      </label>
      <p className="text-xs text-slate-600">{text.aiPrivateOnlyDescription}</p>
      <fieldset className="grid gap-3 rounded-md border border-slate-200 p-3 sm:grid-cols-2">
        <legend className="px-1 text-sm font-medium">{text.aiAssessmentProposals}</legend>
        <LabeledSelect label={text.aiPrimary} value={primary}
          onChange={(event) => {
            setPrimary(event.target.value);
            if (!event.target.value || event.target.value === fallback) setFallback("");
          }}>
          <option value="">{text.aiChooseProvider}</option>
          {providers.map((provider) => (
            <option key={provider.id} value={provider.id}>{provider.id} · {provider.model}</option>
          ))}
        </LabeledSelect>
        <LabeledSelect label={text.aiFallback} value={fallback} onChange={(event) => setFallback(event.target.value)}>
          <option value="">{text.aiNoFallback}</option>
          {providers.filter((provider) => provider.id !== primary).map((provider) => (
            <option key={provider.id} value={provider.id}>{provider.id} · {provider.model}</option>
          ))}
        </LabeledSelect>
      </fieldset>
      {providers.length === 0 && <Notice>{text.aiNoProviders}</Notice>}
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          <span>{text.aiTokenLimit}</span>
          <Input type="number" required step={1} min={0} max={settings.daily_token_ceiling}
            value={tokens} onChange={(event) => setTokens(event.target.value)} />
        </Label>
        <Label>
          <span>{text.aiCostLimit}</span>
          <Input type="number" required step={1 / usdScale} min={0}
            max={settings.daily_cost_ceiling_microusd / usdScale} value={cost}
            onChange={(event) => setCost(event.target.value)} />
        </Label>
      </div>
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      {saved && <Notice>{text.aiSettingsSaved}</Notice>}
      <Button type="submit" disabled={pending || !validLimits || !validRoute}>
        {pending ? text.saving : text.aiSaveSettings}
      </Button>
      {!!providers.length && (
        <div className="space-y-2 border-t border-slate-200 pt-3">
          <h3 className="font-medium">{text.aiProviderHealth}</h3>
          <ul className="space-y-2">
            {providers.map((provider) => <ProviderHealth key={provider.id} provider={provider} text={text} />)}
          </ul>
        </div>
      )}
    </form>
  );
}

function ProviderHealth({ provider, text }: { provider: ModelProvider; text: GrcMessages }) {
  const [pending, setPending] = useState(false);
  const [reachable, setReachable] = useState<boolean | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function check() {
    setPending(true);
    setError(null);
    setReachable(null);
    try {
      setReachable((await checkModelHealth(provider.id)).reachable);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <li className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 break-words text-sm"><bdi>{provider.id} · {provider.model}</bdi></span>
        <Button type="button" size="sm" variant="outline" disabled={pending} onClick={() => void check()}>
          {pending ? text.loading : text.aiCheckHealth}
        </Button>
      </div>
      {reachable !== null && <Notice>{reachable ? text.aiReachable : text.aiUnreachable}</Notice>}
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
    </li>
  );
}

function UsageSummary({ locale, text }: { locale: GrcLocale; text: GrcMessages }) {
  const [revision, setRevision] = useState(0);
  const query = useGrcQuery<ModelUsage>("/ai/usage", revision);
  const number = new Intl.NumberFormat(locale);
  const dollars = new Intl.NumberFormat(locale, { style: "currency", currency: "USD", maximumFractionDigits: 6 });
  const usage = query.data;

  return (
    <section className="space-y-3" aria-label={text.aiUsage}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-medium">{text.aiUsage}</h3>
        <Button type="button" size="sm" variant="outline" disabled={query.loading}
          onClick={() => setRevision((value) => value + 1)}>{text.refresh}</Button>
      </div>
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {usage && (
        <>
          <p className="text-sm text-slate-600"><time dateTime={usage.day}><bdi>{usage.day} UTC</bdi></time></p>
          <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 text-sm">
            <dt>{text.aiChargedTokens}</dt><dd>{number.format(usage.charged_tokens)}</dd>
            <dt>{text.aiChargedCost}</dt><dd>{dollars.format(usage.charged_cost_microusd / usdScale)}</dd>
            <dt>{text.aiAttempts}</dt><dd>{number.format(usage.provider_attempts)}</dd>
            <dt>{text.aiReportedAttempts}</dt><dd>{number.format(usage.provider_reported_attempts)}</dd>
            <dt>{text.aiInputTokens}</dt><dd>{number.format(usage.provider_reported_input_tokens)}</dd>
            <dt>{text.aiOutputTokens}</dt><dd>{number.format(usage.provider_reported_output_tokens)}</dd>
          </dl>
        </>
      )}
    </section>
  );
}
