import React, { useEffect, useState } from 'react';
import { Activity, Database, Cpu, CheckCircle2, AlertCircle } from 'lucide-react';
import { getHealth } from '../api/client';

export const Diagnostics: React.FC = () => {
  const [health, setHealth] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        const data = await getHealth();
        setHealth(data);
      } catch (err) {
        console.error('Failed to get health diagnostics', err);
      } finally {
        setLoading(false);
      }
    };
    fetchHealth();
  }, []);

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">System Diagnostics & Health</h2>
        <p className="text-sm text-slate-500 mt-1">
          Verify runtime connectivity with SQLite, FAISS embeddings engine, and OpenRouter LLM APIs.
        </p>
      </div>

      <div className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        {loading ? (
          <div className="p-8 text-center text-slate-400">Querying diagnostics...</div>
        ) : !health ? (
          <div className="p-4 rounded-lg bg-rose-50 text-rose-800 text-sm">
            Backend is offline or unreachable at http://127.0.0.1:8000
          </div>
        ) : (
          <div className="space-y-6">
            <div className="flex items-center justify-between p-4 bg-slate-50 rounded-lg border border-slate-200">
              <div className="flex items-center space-x-3">
                <Activity className="w-5 h-5 text-blue-600" />
                <div>
                  <h4 className="text-sm font-semibold text-slate-900">Core REST API</h4>
                  <p className="text-xs text-slate-500">Service: {health.service} • v{health.version}</p>
                </div>
              </div>
              <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-emerald-100 text-emerald-800">
                {health.status.toUpperCase()}
              </span>
            </div>

            <div className="flex items-center justify-between p-4 bg-slate-50 rounded-lg border border-slate-200">
              <div className="flex items-center space-x-3">
                <Database className="w-5 h-5 text-indigo-600" />
                <div>
                  <h4 className="text-sm font-semibold text-slate-900">SQLite Database</h4>
                  <p className="text-xs text-slate-500">Local WAL metadata store</p>
                </div>
              </div>
              <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-emerald-100 text-emerald-800">
                {health.components?.database?.toUpperCase()}
              </span>
            </div>

            <div className="flex items-center justify-between p-4 bg-slate-50 rounded-lg border border-slate-200">
              <div className="flex items-center space-x-3">
                <Cpu className="w-5 h-5 text-amber-600" />
                <div>
                  <h4 className="text-sm font-semibold text-slate-900">Embedding Engine</h4>
                  <p className="text-xs text-slate-500">Local sentence-transformers (all-MiniLM-L6-v2)</p>
                </div>
              </div>
              <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-emerald-100 text-emerald-800">
                {health.components?.embedding_provider?.toUpperCase()}
              </span>
            </div>

            <div className="p-4 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-3">
                  <Activity className="w-5 h-5 text-purple-600" />
                  <div>
                    <h4 className="text-sm font-semibold text-slate-900">OpenRouter LLM Provider</h4>
                    <p className="text-xs text-slate-500">
                      Model: {health.components?.llm_provider?.model || 'meta-llama/llama-3.1-8b-instruct:free'}
                    </p>
                  </div>
                </div>
                <span
                  className={`px-2.5 py-1 text-xs font-bold rounded-full ${
                    health.components?.llm_provider?.status?.includes('not configured')
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-emerald-100 text-emerald-800'
                  }`}
                >
                  {health.components?.llm_provider?.status}
                </span>
              </div>
              <p className="text-xs text-slate-500 pl-8">
                To activate live OpenRouter LLM generation, ensure <code>OPENROUTER_API_KEY</code> is set in <code>.env</code>.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
