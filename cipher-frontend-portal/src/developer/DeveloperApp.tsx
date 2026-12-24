import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Eye,
  FileText,
  HelpCircle,
  Home,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Search,
  ShieldAlert,
  ShieldCheck,
  User,
  X,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';
import { fetchDeveloperSession } from './developerApi';
import { DeveloperLoginPage } from './DeveloperLoginPage';
import type { DeveloperSession } from './developerTypes';

const DeveloperObservatoryPage = lazy(() =>
  import('./DeveloperObservatoryPage').then((m) => ({ default: m.DeveloperObservatoryPage }))
);
const LiveAgentMonitorPage = lazy(() =>
  import('./LiveAgentMonitorPage').then((m) => ({ default: m.LiveAgentMonitorPage }))
);
const CentralOperationsReviewPage = lazy(() =>
  import('./CentralOperationsReviewPage').then((m) => ({ default: m.CentralOperationsReviewPage }))
);

export interface DeveloperAppProps {
  subPath: string;
  onNavigateDeveloper: (subPath: string) => void;
  onReturnToLanding: () => void;
}

type DevSection = 'agents' | 'observatory' | 'hitl' | 'central-review';

function parseDevSection(subPath: string): DevSection {
  const cleaned = subPath.replace(/^\/+/, '');
  const head = cleaned.split('/')[0] || '';
  if (head === 'agents') return 'agents';
  if (head === 'hitl') return 'hitl';
  if (head === 'central-review') return 'central-review';
  return 'observatory';
}

function extractExecutionId(subPath: string): string | undefined {
  const cleaned = subPath.replace(/^\/+/, '');
  const parts = cleaned.split('/').filter(Boolean);
  if (parts[0] === 'observatory' && parts[1]) {
    return decodeURIComponent(parts[1]);
  }
  return undefined;
}

interface NavGroup {
  id: string;
  label: string;
  items: Array<{
    label: string;
    href: string;
    internal?: DevSection;
    icon: React.FC<{ className?: string }>;
  }>;
}

const NAV_GROUPS: NavGroup[] = [
  {
    id: 'developer',
    label: 'Observability & Control',
    items: [
      { label: 'Live Agent Monitor', href: '#/developer/agents', internal: 'agents', icon: Activity },
      { label: 'Execution Observatory', href: '#/developer/observatory', internal: 'observatory', icon: Eye },
      { label: 'Central Operations Review', href: '#/developer/central-review', internal: 'central-review', icon: ShieldCheck },
      { label: 'HITL Escalation Queue', href: '#/developer/hitl', internal: 'hitl', icon: ShieldAlert },
    ],
  },
  {
    id: 'citizen',
    label: 'Citizen Portal Routes',
    items: [
      { label: 'Public Landing Page', href: '#', icon: Home },
      { label: 'Citizen Portal Home', href: '#/portal', icon: LayoutDashboard },
      { label: 'Conversational Intake', href: '#/portal/intake', icon: MessageSquare },
      { label: 'My Grievances', href: '#/portal/grievances', icon: FileText },
      { label: 'Notifications', href: '#/portal/notifications', icon: Activity },
      { label: 'Citizen Profile', href: '#/portal/profile', icon: User },
      { label: 'Help Center', href: '#/portal/help', icon: HelpCircle },
    ],
  },
  {
    id: 'admin',
    label: 'Admin / Domain Workspaces',
    items: [
      { label: 'Admin Portal Login', href: '#/admin/login', icon: ShieldCheck },
      { label: 'Admin HITL Inbox', href: '#/admin/hitl', icon: ShieldAlert },
      { label: 'Cybercrime Queue', href: '#/admin?workspace=cybercrime', icon: ShieldCheck },
      { label: 'Online Fraud Queue', href: '#/admin?workspace=online-fraud', icon: ShieldCheck },
      { label: 'Women Safety (Restricted)', href: '#/admin?workspace=women-safety', icon: ShieldAlert },
      { label: 'Child Safety Workspace', href: '#/admin?workspace=child-safety', icon: ShieldAlert },
    ],
  },
];

export const DeveloperApp: React.FC<DeveloperAppProps> = ({
  subPath,
  onNavigateDeveloper,
  onReturnToLanding,
}) => {
  const [session, setSession] = useState<DeveloperSession | null>(null);
  const [checking, setChecking] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [navSearch, setNavSearch] = useState('');
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    developer: true,
    citizen: true,
    admin: true,
  });

  const activeSection = parseDevSection(subPath);

  const checkSession = useCallback(async () => {
    setChecking(true);
    try {
      const s = await fetchDeveloperSession();
      setSession(s);
    } catch {
      setSession(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    void checkSession();
  }, [checkSession]);

  if (checking) {
    return (
      <div className="relative min-h-screen text-[#17283E] flex items-center justify-center text-sm font-medium">
        <SiteArchitecturalCanvas mode="welcome" fixed />
        <span className="relative z-10">Verifying Developer Observatory session...</span>
      </div>
    );
  }

  if (!session) {
    return (
      <DeveloperLoginPage
        onAuthenticated={(next) => {
          setSession(next);
          onNavigateDeveloper('/agents');
        }}
        onReturnToLanding={onReturnToLanding}
      />
    );
  }

  const q = navSearch.trim().toLowerCase();

  return (
    <div className="relative min-h-screen text-[#17283E] flex">
      <SiteArchitecturalCanvas mode="supporting" fixed />
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-[#17283E]/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Unified sandstone/ivory left navigation rail */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-[264px] shrink-0 bg-white border-r border-[#E8E4DC] flex flex-col transition-transform ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-[64px] px-4 border-b border-[#E8E4DC] flex items-center justify-between">
          <button
            type="button"
            onClick={onReturnToLanding}
            className="flex items-center gap-2 text-[#17283E]"
          >
            <CipherLogoMark size={28} />
            <div className="text-left">
              <p className="font-brand text-[14px] font-extrabold tracking-[0.12em] leading-none">
                CIPHER
              </p>
              <p className="font-mono text-[9.5px] uppercase tracking-[0.14em] text-[#8A6836] mt-0.5">
                Developer Portal
              </p>
            </div>
          </button>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-[#697586] hover:bg-[#F8F7F3]"
            aria-label="Close navigation"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-3 border-b border-[#F0ECE4]">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#697586] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={navSearch}
              onChange={(e) => setNavSearch(e.target.value)}
              placeholder="Jump to route..."
              className="w-full h-8 pl-8 pr-2.5 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] text-[12px] text-[#17283E] focus:outline-none focus:border-[#B38B52]"
            />
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-4">
          {NAV_GROUPS.map((group) => {
            const visibleItems = q
              ? group.items.filter((i) => i.label.toLowerCase().includes(q))
              : group.items;
            if (visibleItems.length === 0) return null;
            const expanded = q ? true : Boolean(openGroups[group.id]);
            return (
              <div key={group.id}>
                <button
                  type="button"
                  onClick={() =>
                    setOpenGroups((prev) => ({ ...prev, [group.id]: !prev[group.id] }))
                  }
                  className="w-full flex items-center justify-between px-2 py-1 font-mono text-[10px] uppercase tracking-[0.14em] text-[#697586] hover:text-[#17283E]"
                >
                  <span>{group.label}</span>
                  {expanded ? (
                    <ChevronDown className="w-3 h-3" />
                  ) : (
                    <ChevronRight className="w-3 h-3" />
                  )}
                </button>
                {expanded && (
                  <ul className="mt-1 space-y-0.5">
                    {visibleItems.map((item) => {
                      const Icon = item.icon;
                      const isActive = item.internal === activeSection;
                      if (item.internal) {
                        return (
                          <li key={item.href}>
                            <button
                              type="button"
                              onClick={() => {
                                onNavigateDeveloper(`/${item.internal}`);
                                setSidebarOpen(false);
                              }}
                              className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-[13px] transition-colors ${
                                isActive
                                  ? 'bg-[#17283E] text-white font-medium'
                                  : 'text-[#394658] hover:bg-[#F6F1E7]'
                              }`}
                            >
                              <Icon className="w-4 h-4 shrink-0" />
                              <span className="truncate">{item.label}</span>
                            </button>
                          </li>
                        );
                      }
                      return (
                        <li key={item.href}>
                          <a
                            href={item.href}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-[12.5px] text-[#4F5D71] hover:bg-[#F6F1E7] hover:text-[#17283E] transition-colors"
                          >
                            <span className="inline-flex items-center gap-2.5 truncate">
                              <Icon className="w-3.5 h-3.5 shrink-0 text-[#697586]" />
                              <span className="truncate">{item.label}</span>
                            </span>
                            <ExternalLink className="w-3 h-3 shrink-0 text-[#9CA6B3]" />
                          </a>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#E8E4DC] bg-[#FBFBF9] text-[11.5px] text-[#697586]">
          <p className="font-mono text-[10.5px] text-[#17283E] font-medium truncate">
            {session.username}
          </p>
          <p className="font-mono text-[10px] text-[#8A6836] uppercase tracking-[0.08em] mt-0.5">
            {session.role}
          </p>
        </div>
      </aside>

      {/* Main workspace area */}
      <div className="relative z-10 flex-1 min-w-0 flex flex-col">
        <div className="lg:hidden h-[56px] px-4 bg-white border-b border-[#E8E4DC] flex items-center justify-between sticky top-0 z-20">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="inline-flex items-center gap-2 text-[13px] font-medium text-[#17283E]"
          >
            <Menu className="w-4 h-4" />
            Menu
          </button>
          <span className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#8A6836]">
            {activeSection}
          </span>
        </div>

        <div className="flex-1 min-w-0">
          <Suspense
            fallback={
              <div className="min-h-[40vh] flex items-center justify-center text-sm text-[#536170]">
                Loading...
              </div>
            }
          >
            {activeSection === 'central-review' ? (
              <CentralOperationsReviewPage
                onOpenExecutionTrace={(execId) =>
                  onNavigateDeveloper(`/observatory/${encodeURIComponent(execId)}`)
                }
              />
            ) : activeSection === 'agents' || activeSection === 'hitl' ? (
              <LiveAgentMonitorPage
                mode={activeSection}
                onOpenExecutionTrace={(execId) =>
                  onNavigateDeveloper(`/observatory/${encodeURIComponent(execId)}`)
                }
              />
            ) : (
              <DeveloperObservatoryPage
                session={session}
                initialExecutionId={extractExecutionId(subPath)}
                onSelectExecutionRoute={(execId) =>
                  onNavigateDeveloper(
                    execId ? `/observatory/${encodeURIComponent(execId)}` : '/observatory',
                  )
                }
                onLoggedOut={() => {
                  setSession(null);
                  onNavigateDeveloper('/login');
                }}
                onReturnToLanding={onReturnToLanding}
              />
            )}
          </Suspense>
        </div>
      </div>
    </div>
  );
};

export default DeveloperApp;
