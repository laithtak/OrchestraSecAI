import { api } from "@/lib/api";

export interface ModelRoute {
  primary: string;
  fallback: string | null;
}

export interface ModelPolicy {
  private_only: boolean;
  daily_token_limit: number;
  daily_cost_limit_microusd: number;
  routes: Record<string, ModelRoute>;
}

export interface ModelProvider {
  id: string;
  kind: string;
  model: string;
  private: boolean;
}

export interface ModelSettings {
  policy: ModelPolicy;
  demo: boolean;
  daily_token_ceiling: number;
  daily_cost_ceiling_microusd: number;
  available_providers: ModelProvider[];
}

export interface ModelUsage {
  day: string;
  charged_tokens: number;
  charged_cost_microusd: number;
  provider_attempts: number;
  provider_reported_attempts: number;
  provider_reported_input_tokens: number;
  provider_reported_output_tokens: number;
}

export function saveModelPolicy(policy: ModelPolicy) {
  return api<ModelSettings>("/grc/ai/settings", {
    method: "PUT",
    body: JSON.stringify(policy),
  });
}

export function checkModelHealth(providerId: string) {
  return api<{ reachable: boolean }>(`/grc/ai/providers/${encodeURIComponent(providerId)}/health`);
}
