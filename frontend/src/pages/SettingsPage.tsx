import React from 'react';
import { Sliders, ShieldCheck, KeyRound } from 'lucide-react';

export const SettingsPage: React.FC = () => {
  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">Application Configuration</h2>
        <p className="text-sm text-slate-500 mt-1">
          Review security policies and model configuration parameters.
        </p>
      </div>

      <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        <div className="flex items-start space-x-3 p-4 rounded-lg bg-blue-50 border border-blue-200 text-blue-900 text-xs">
          <ShieldCheck className="w-5 h-5 text-blue-600 shrink-0" />
          <div>
            <p className="font-semibold">Security Isolation Notice</p>
            <p className="mt-0.5">
              API credentials and local disk paths remain secured on the backend environment. Credentials are never sent to or cached in the browser.
            </p>
          </div>
        </div>

        <div className="space-y-4">
          <h3 className="font-semibold text-slate-900 text-sm flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-slate-500" /> OpenRouter Configuration
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200">
              <span className="font-medium text-slate-500 block">Default Model</span>
              <span className="font-mono text-slate-800 mt-1 block">meta-llama/llama-3.1-8b-instruct:free</span>
            </div>
            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200">
              <span className="font-medium text-slate-500 block">Fallback Model</span>
              <span className="font-mono text-slate-800 mt-1 block">google/gemma-2-9b-it:free</span>
            </div>
          </div>
        </div>

        <div className="space-y-4 pt-4 border-t border-slate-100">
          <h3 className="font-semibold text-slate-900 text-sm flex items-center gap-2">
            <Sliders className="w-4 h-4 text-slate-500" /> Storage & Resource Limits
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200">
              <span className="font-medium text-slate-500 block">Max Repo Size</span>
              <span className="font-semibold text-slate-800 mt-1 block">500 MB</span>
            </div>
            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200">
              <span className="font-medium text-slate-500 block">Max File Count</span>
              <span className="font-semibold text-slate-800 mt-1 block">10,000 files</span>
            </div>
            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200">
              <span className="font-medium text-slate-500 block">Retrieval Top-K</span>
              <span className="font-semibold text-slate-800 mt-1 block">10 Chunks</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
