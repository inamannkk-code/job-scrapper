"use client";

import { useEffect, useState } from "react";
import {
  Key,
  Sparkles,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Eye,
  EyeOff,
  Zap,
  Save,
  Server,
  DollarSign,
  AlertCircle,
  HelpCircle,
  Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { getUserTimezone, setUserTimezone, formatDate } from "@/lib/utils";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

interface SettingsData {
  workspace_id: string;
  ai_enabled: boolean;
  ai_provider: string;
  api_key_masked: string;
  api_base_url?: string | null;
  selected_model: string;
  monthly_spend_limit_usd: number;
  current_month_spend_usd: number;
  is_connected: boolean;
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<SettingsData>({
    workspace_id: "00000000-0000-0000-0000-000000000001",
    ai_enabled: true,
    ai_provider: "openrouter",
    api_key_masked: "",
    selected_model: "openrouter/free",
    monthly_spend_limit_usd: 50.0,
    current_month_spend_usd: 0.0,
    is_connected: true,
  });

  const [rawApiKey, setRawApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [selectedTimezone, setSelectedTimezone] = useState<string>("auto");
  const [currentTimePreview, setCurrentTimePreview] = useState<string>("");
  const [effectiveTz, setEffectiveTz] = useState<string>("UTC");
  const [browserTz, setBrowserTz] = useState<string>("");
  const [mounted, setMounted] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{
    valid: boolean;
    latency_ms?: number;
    error?: string;
  } | null>(null);

  useEffect(() => {
    setMounted(true);
    if (typeof window !== "undefined") {
      try {
        setBrowserTz(Intl.DateTimeFormat().resolvedOptions().timeZone || "");
      } catch {}
      const saved = localStorage.getItem("job_scraper_timezone") || "auto";
      setSelectedTimezone(saved);
      const active = getUserTimezone();
      setEffectiveTz(active);
      setCurrentTimePreview(formatDate(new Date().toISOString(), active));
    }
    const timer = setInterval(() => {
      const active = getUserTimezone();
      setEffectiveTz(active);
      setCurrentTimePreview(formatDate(new Date().toISOString(), active));
    }, 1000);
    return () => clearInterval(timer);
  }, [selectedTimezone]);


  useEffect(() => {
    fetchSettings();
  }, []);

  const fetchSettings = async () => {
    try {
      setIsLoading(true);
      const res = await fetch(`${API_BASE_URL}/settings`);
      if (res.ok) {
        const data = await res.json();
        setSettings(data);
      }
    } catch (err) {
      console.error("Failed to load platform settings:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSave = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    try {
      setIsSaving(true);
      setSaveSuccess(false);

      const payload: Record<string, any> = {
        ai_enabled: settings.ai_enabled,
        ai_provider: settings.ai_provider,
        selected_model: settings.selected_model,
        monthly_spend_limit_usd: Number(settings.monthly_spend_limit_usd),
      };

      if (rawApiKey.trim()) {
        payload.api_key = rawApiKey.trim();
      }

      const res = await fetch(`${API_BASE_URL}/settings`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        const updated = await res.json();
        setSettings(updated);
        setRawApiKey("");
        setSaveSuccess(true);
        setTimeout(() => setSaveSuccess(false), 4000);
      }
    } catch (err) {
      console.error("Failed to save settings:", err);
    } finally {
      setIsSaving(false);
    }
  };

  const handleTestConnection = async () => {
    try {
      setIsTesting(true);
      setTestResult(null);

      const payload: Record<string, any> = {
        provider: settings.ai_provider,
        model: settings.selected_model,
      };

      if (rawApiKey.trim()) {
        payload.api_key = rawApiKey.trim();
      }

      const res = await fetch(`${API_BASE_URL}/settings/test-connection`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await res.json();
      setTestResult(data);
    } catch (err: any) {
      setTestResult({
        valid: false,
        error: err.message || "Failed to reach backend connection tester.",
      });
    } finally {
      setIsTesting(false);
    }
  };

  const getModelOptions = () => {
    if (settings.ai_provider === "openai") {
      return [
        { label: "GPT-4o Mini (Ultra-Fast & Cost-Effective)", value: "gpt-4o-mini" },
        { label: "GPT-4o (High-Precision Reasoning)", value: "gpt-4o" },
      ];
    } else if (settings.ai_provider === "openrouter") {
      return [
        { label: "OpenRouter Free (Auto-Routes to Best Free AI Models)", value: "openrouter/free" },
        { label: "NVIDIA Nemotron 3 Ultra (Free Tier)", value: "nvidia/nemotron-3-ultra-550b-a55b:free" },
        { label: "NVIDIA Nemotron 3 Super 120B (Free Tier)", value: "nvidia/nemotron-3-super-120b-a12b:free" },
        { label: "Google Gemma 4 26B A4B (Free Tier)", value: "google/gemma-4-26b-a4b-it:free" },
        { label: "Google Gemma 4 31B (Free Tier)", value: "google/gemma-4-31b-it:free" },
        { label: "Liquid LFM 2.5 (Free Tier)", value: "liquid/lfm-2.5-2.6b:free" },
        { label: "Google Gemini 2.0 Flash (Free Tier)", value: "google/gemini-2.0-flash-exp:free" },
        { label: "DeepSeek R1 (Free Tier)", value: "deepseek/deepseek-r1:free" },
        { label: "OpenRouter Auto (Auto-route Fast/Standard)", value: "openrouter/auto" },
        { label: "Google Gemini 1.5 Flash (Standard)", value: "google/gemini-flash-1.5" },
        { label: "Anthropic Claude 3.5 Haiku (Standard)", value: "anthropic/claude-3-5-haiku" },
      ];
    } else {
      return [
        { label: "Gemini 1.5 Flash (Recommended / Sub-second latency)", value: "gemini-1.5-flash" },
        { label: "Gemini 1.5 Pro (Deep Multimodal Document Analysis)", value: "gemini-1.5-pro" },
      ];
    }
  };

  if (isLoading) {
    return (
      <div className="p-8 max-w-4xl mx-auto space-y-6 animate-pulse">
        <div className="h-8 w-48 bg-slate-200 dark:bg-slate-800 rounded" />
        <div className="h-64 bg-slate-100 dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800" />
      </div>
    );
  }

  return (
    <div className="p-8 max-w-4xl mx-auto space-y-8 animate-in fade-in duration-300">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
          Platform Settings
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Configure API credentials, manage autonomous AI fallback models, and enforce spend limits.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Master AI Fallback Card */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div>
                  <CardTitle className="text-base font-semibold">
                    Autonomous AI Fallback Engine
                  </CardTitle>
                  <CardDescription className="text-xs">
                    Deterministic code-first parsing is always prioritized. AI is only triggered for non-standard, ambiguous layouts.
                  </CardDescription>
                </div>
              </div>

              {/* Master AI Toggle Switch */}
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.ai_enabled}
                  onChange={(e) => setSettings({ ...settings, ai_enabled: e.target.checked })}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                <span className="ml-3 text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {settings.ai_enabled ? "Enabled" : "Disabled"}
                </span>
              </label>
            </div>
          </CardHeader>

          <CardContent className="space-y-5 pt-2 border-t border-slate-100 dark:border-slate-800">
            {/* Provider Selection */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  AI Provider
                </label>
                <select
                  value={settings.ai_provider}
                  onChange={(e) => {
                    const newProvider = e.target.value;
                    const defaultModel =
                      newProvider === "openai"
                        ? "gpt-4o-mini"
                        : newProvider === "openrouter"
                        ? "openrouter/free"
                        : "gemini-1.5-flash";
                    setSettings({
                      ...settings,
                      ai_provider: newProvider,
                      selected_model: defaultModel,
                    });
                    setTestResult(null);
                  }}
                  className="w-full h-9 px-3 rounded-lg text-xs border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:ring-2 focus:ring-blue-500"
                >
                  <option value="openrouter">OpenRouter (Free Auto-Routing Gateway - Recommended)</option>
                  <option value="gemini">Google Gemini API (Official)</option>
                  <option value="openai">OpenAI (GPT-4o / GPT-4o-mini)</option>
                </select>
              </div>

              {/* Model Selector */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Inference Model
                </label>
                <select
                  value={settings.selected_model}
                  onChange={(e) => setSettings({ ...settings, selected_model: e.target.value })}
                  className="w-full h-9 px-3 rounded-lg text-xs border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:ring-2 focus:ring-blue-500"
                >
                  {getModelOptions().map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* API Key Input */}
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                  <Key className="h-3.5 w-3.5 text-slate-400" />
                  {settings.ai_provider === "openai"
                    ? "OpenAI API Key"
                    : settings.ai_provider === "openrouter"
                    ? "OpenRouter API Key"
                    : "Google Gemini API Key"}
                </label>
                {settings.api_key_masked && !rawApiKey && (
                  <span className="text-[11px] text-slate-400 font-mono">
                    Currently saved: {settings.api_key_masked}
                  </span>
                )}
              </div>

              <div className="relative">
                <Input
                  type={showKey ? "text" : "password"}
                  placeholder={
                    settings.api_key_masked
                      ? "Enter new key to replace existing..."
                      : settings.ai_provider === "gemini"
                      ? "AIzaSy..."
                      : "sk-..."
                  }
                  value={rawApiKey}
                  onChange={(e) => {
                    setRawApiKey(e.target.value);
                    setTestResult(null);
                  }}
                  className="h-9 pr-10 text-xs font-mono"
                />
                <button
                  type="button"
                  onClick={() => setShowKey(!showKey)}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
                >
                  {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <p className="text-[11px] text-slate-400 mt-1.5">
                Your key is encrypted in database storage using AES-256 (Fernet) and never sent to the browser unmasked.
              </p>
            </div>

            {/* Live Connection Test Button & Health Indicator */}
            <div className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={isTesting || (!rawApiKey && !settings.api_key_masked)}
                  onClick={handleTestConnection}
                  className="gap-1.5 h-8 text-xs font-medium"
                >
                  <Zap className="h-3.5 w-3.5 text-amber-500" />
                  {isTesting ? "Pinging Endpoint..." : "Test Connection"}
                </Button>

                {testResult && (
                  <div className="flex items-center gap-2">
                    {testResult.valid ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-4 w-4" />
                        Connected ({testResult.latency_ms}ms)
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-600 dark:text-rose-400">
                        <XCircle className="h-4 w-4" />
                        Failed: {testResult.error || "Invalid response"}
                      </span>
                    )}
                  </div>
                )}

                {!testResult && (
                  <span className="text-xs text-slate-500 flex items-center gap-1.5">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        settings.is_connected ? "bg-emerald-500" : "bg-slate-300 dark:bg-slate-600"
                      }`}
                    />
                    {settings.is_connected ? "Status: Operational" : "Status: Not configured"}
                  </span>
                )}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Cost & Guardrails */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400">
                <DollarSign className="h-5 w-5" />
              </div>
              <div>
                <CardTitle className="text-base font-semibold">Monthly Spending Limit & Guardrails</CardTitle>
                <CardDescription className="text-xs">
                  Automated circuit breaker to ensure AI fallback requests never exceed budget.
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Monthly Cap (USD)
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-2 text-slate-400 text-xs font-semibold">$</span>
                  <Input
                    type="number"
                    min="1"
                    max="1000"
                    step="1"
                    value={settings.monthly_spend_limit_usd}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        monthly_spend_limit_usd: parseFloat(e.target.value) || 0,
                      })
                    }
                    className="h-9 pl-7 text-xs"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Current Month Estimated Spend
                </label>
                <div className="h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700 dark:text-slate-300">
                    ${settings.current_month_spend_usd.toFixed(2)} / ${settings.monthly_spend_limit_usd.toFixed(2)}
                  </span>
                  <Badge variant="outline" className="text-[10px]">
                    {((settings.current_month_spend_usd / (settings.monthly_spend_limit_usd || 1)) * 100).toFixed(0)}% Used
                  </Badge>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Timezone & Localization Preferences */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400">
                <Clock className="h-5 w-5" />
              </div>
              <div>
                <CardTitle className="text-base font-semibold">Timezone & Timestamp Synchronization</CardTitle>
                <CardDescription className="text-xs">
                  Set the global display timezone used for all scraping execution logs, live monitors, and export timestamps.
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Display Timezone
                </label>
                <select
                  value={selectedTimezone}
                  onChange={(e) => {
                    const tz = e.target.value;
                    setSelectedTimezone(tz);
                    setUserTimezone(tz);
                  }}
                  className="w-full h-9 px-3 rounded-lg text-xs border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 focus:ring-2 focus:ring-blue-500 font-medium"
                >
                  <option value="auto">🌐 Auto-detect Browser Local {mounted && browserTz ? `(${browserTz})` : ""}</option>
                  <option value="Asia/Kolkata">🇮🇳 Asia/Kolkata (IST, UTC+5:30 - India)</option>
                  <option value="UTC">⏱️ UTC (Coordinated Universal Time)</option>
                  <option value="America/New_York">🇺🇸 America/New_York (EST/EDT, Eastern US & Canada)</option>
                  <option value="America/Chicago">🇺🇸 America/Chicago (CST/CDT, Central US & Canada)</option>
                  <option value="America/Denver">🇺🇸 America/Denver (MST/MDT, Mountain US & Canada)</option>
                  <option value="America/Los_Angeles">🇺🇸 America/Los_Angeles (PST/PDT, Pacific US & Canada)</option>
                  <option value="America/Toronto">🇨🇦 America/Toronto (Eastern Canada)</option>
                  <option value="America/Vancouver">🇨🇦 America/Vancouver (Pacific Canada)</option>
                  <option value="Europe/London">🇬🇧 Europe/London (GMT/BST - UK)</option>
                  <option value="Europe/Paris">🇪🇺 Europe/Paris (CET/CEST - Central Europe)</option>
                  <option value="Asia/Dubai">🇦🇪 Asia/Dubai (GST, UTC+4 - UAE)</option>
                  <option value="Asia/Singapore">🇸🇬 Asia/Singapore (SGT, UTC+8)</option>
                  <option value="Asia/Tokyo">🇯🇵 Asia/Tokyo (JST, UTC+9 - Japan)</option>
                  <option value="Australia/Sydney">🇦🇺 Australia/Sydney (AEST/AEDT)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Current Clock Preview
                </label>
                <div className="h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 flex items-center justify-between text-xs">
                  <span className="font-mono text-slate-800 dark:text-slate-200 font-semibold flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-blue-500" />
                    {currentTimePreview}
                  </span>
                  <Badge variant="outline" className="text-[10px] font-mono">
                    {effectiveTz}
                  </Badge>
                </div>
              </div>
            </div>
            <p className="text-[11px] text-slate-400">
              Timestamps in Jobs table, Sources status, Scrape Runs, and Activity logs will immediately adapt to this time standard.
            </p>
          </CardContent>
        </Card>

        {/* Save Bar */}
        <div className="flex items-center justify-between pt-2">
          <div>
            {saveSuccess && (
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400 animate-in fade-in">
                <CheckCircle2 className="h-4 w-4" />
                Settings saved successfully!
              </span>
            )}
          </div>

          <Button type="submit" disabled={isSaving} className="gap-2 h-9 px-6 text-xs font-semibold">
            <Save className="h-4 w-4" />
            {isSaving ? "Saving Changes..." : "Save Settings"}
          </Button>
        </div>
      </form>
    </div>
  );
}
