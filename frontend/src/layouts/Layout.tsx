import React from 'react';
import { NavLink } from 'react-router-dom';
import { 
  LayoutDashboard, 
  GitBranch, 
  FileText, 
  Settings as SettingsIcon, 
  Activity, 
  BookOpen 
} from 'lucide-react';

interface NavbarProps {
  children: React.ReactNode;
}

export const Layout: React.FC<NavbarProps> = ({ children }) => {
  const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/analyze', label: 'Analyze Repository', icon: GitBranch },
    { to: '/repositories', label: 'Repositories', icon: BookOpen },
    { to: '/documents', label: 'Generated Documents', icon: FileText },
    { to: '/settings', label: 'Settings', icon: SettingsIcon },
    { to: '/health', label: 'Diagnostics', icon: Activity },
  ];

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-800">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800 shrink-0">
        <div className="p-6 border-b border-slate-800">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white shadow">
              AI
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight">DocAI</h1>
              <p className="text-xs text-slate-400">Multi-Agent Doc Gen</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-4 space-y-1.5 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center space-x-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400">
          <p>DocAI Platform v1.0.0</p>
          <p className="text-[10px] text-slate-500 mt-0.5">FastAPI • FAISS • OpenRouter</p>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-8 sticky top-0 z-10">
          <div className="flex items-center space-x-2 text-sm text-slate-500">
            <span>Repository Documentation Engine</span>
          </div>
          <div className="flex items-center space-x-3">
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">
              <span className="w-1.5 h-1.5 mr-1.5 rounded-full bg-emerald-500"></span>
              Local Engine Online
            </span>
          </div>
        </header>
        <div className="p-8 max-w-7xl w-full mx-auto">{children}</div>
      </main>
    </div>
  );
};
