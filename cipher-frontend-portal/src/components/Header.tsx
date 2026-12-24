import React, { useState, useRef, useEffect } from 'react';
import {
  Bell,
  ChevronDown,
  Globe,
  Menu,
  X,
  PlusCircle,
  User,
} from 'lucide-react';
import { CipherLogoMark } from './BrandMark';
import { LanguageCode, TopNavSection } from '../types/cipher';
import { LANGUAGES, UI_COPY } from '../data/translations';

interface HeaderProps {
  activeNav: TopNavSection;
  onSelectNav: (nav: TopNavSection) => void;
  onLogoClick?: () => void;
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  unreadNotifications: number;
  citizenInitials?: string;
}

export const Header: React.FC<HeaderProps> = ({
  activeNav,
  onSelectNav,
  onLogoClick,
  language,
  onChangeLanguage,
  unreadNotifications,
  citizenInitials = 'AK',
}) => {
  const [langOpen, setLangOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const langRef = useRef<HTMLDivElement>(null);

  const copy = UI_COPY[language];
  const currentLang = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (langRef.current && !langRef.current.contains(e.target as Node)) {
        setLangOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const navItems: { id: TopNavSection; label: string }[] = [
    { id: 'home', label: copy.nav.home },
    { id: 'grievances', label: copy.nav.grievances },
    { id: 'notifications', label: copy.nav.notifications },
    { id: 'help', label: copy.nav.help },
  ];

  return (
    <header className="sticky top-0 z-40 bg-transparent border-0 shadow-none backdrop-blur-none">
      <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 h-16 sm:h-[74px] flex items-center justify-between gap-3">
        {/* Left: CIPHER Logo + Citizen Portal Badge */}
        <button
          type="button"
          onClick={() => (onLogoClick ? onLogoClick() : onSelectNav('home'))}
          className="flex items-center gap-3 text-left group min-h-[44px] rounded-xl pr-2 focus-visible:outline-2"
          aria-label="CIPHER Citizen Portal Home"
        >
          <CipherLogoMark size={36} className="shrink-0 transition-transform duration-200 group-hover:scale-[1.02]" />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-brand text-[18px] sm:text-[19px] font-extrabold tracking-[0.08em] text-[#17283E] leading-none">
                CIPHER
              </span>
              <span className="hidden 2xl:inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-wider bg-[#EAE6DE] text-[#17283E]">
                Citizen Portal
              </span>
            </div>
            <p className="hidden 2xl:block text-[11px] text-[#697586] leading-snug truncate max-w-[300px] mt-0.5">
              {copy.descriptor}
            </p>
          </div>
        </button>

        {/* Centre Navigation (Desktop) */}
        <nav
          aria-label="Citizen Portal Navigation"
          className="hidden lg:flex items-center gap-1 bg-white/80 border border-[#E8E4DC] rounded-xl p-1"
        >
          {navItems.map((item) => {
            const isActive = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectNav(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`relative px-2.5 xl:px-3 py-2 min-h-[40px] rounded-lg text-[13px] font-medium transition-colors whitespace-nowrap devanagari-safe ${
                  isActive
                    ? 'bg-[#EAE6DE] text-[#17283E] font-semibold shadow-[0_1px_2px_rgba(23,40,62,0.05)]'
                    : 'text-[#697586] hover:text-[#17283E] hover:bg-[#F8F7F3]'
                }`}
              >
                <span className="inline-flex items-center gap-1.5">
                  {item.label}
                  {item.id === 'notifications' && unreadNotifications > 0 && (
                    <span className="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-[#B38B52] text-white font-mono text-[10px] font-semibold">
                      {unreadNotifications}
                    </span>
                  )}
                </span>
              </button>
            );
          })}
        </nav>

        {/* Right Controls: Language, Notifications Shortcut, Profile, Primary Report CTA */}
        <div className="flex items-center gap-2">
          {/* Language Selector Dropdown */}
          <div className="relative" ref={langRef}>
            <button
              type="button"
              onClick={() => setLangOpen((prev) => !prev)}
              aria-expanded={langOpen}
              aria-haspopup="listbox"
              aria-label="Select preferred language"
              className="inline-flex items-center gap-1.5 px-3 min-h-[42px] rounded-xl bg-white border border-[#E8E4DC] hover:border-[#B38B52]/70 text-[#17283E] text-[13px] font-medium transition-colors"
            >
              <Globe className="w-4 h-4 text-[#697586]" />
              <span className="devanagari-safe">{currentLang.nativeLabel}</span>
              <ChevronDown
                className={`w-3.5 h-3.5 text-[#697586] transition-transform ${
                  langOpen ? 'rotate-180' : ''
                }`}
              />
            </button>

            {langOpen && (
              <div
                role="listbox"
                aria-label="Language options"
                className="absolute right-0 mt-2 w-48 rounded-2xl bg-white border border-[#E8E4DC] shadow-[0_10px_28px_rgba(23,40,62,0.08)] py-1.5 z-50"
              >
                <div className="px-3 py-1.5 text-[11px] font-medium uppercase tracking-wider text-[#697586] border-b border-[#E8E4DC]/70">
                  Preferred Language
                </div>
                {LANGUAGES.map((lang) => {
                  const selected = lang.code === language;
                  return (
                    <button
                      key={lang.code}
                      type="button"
                      role="option"
                      aria-selected={selected}
                      onClick={() => {
                        onChangeLanguage(lang.code);
                        setLangOpen(false);
                      }}
                      className={`w-full px-3.5 py-2.5 min-h-[44px] flex items-center justify-between text-left text-sm transition-colors ${
                        selected
                          ? 'bg-[#EAE6DE]/75 text-[#17283E] font-semibold'
                          : 'text-[#17283E] hover:bg-[#F8F7F3]'
                      }`}
                    >
                      <span className="devanagari-safe">{lang.nativeLabel}</span>
                      <span className="text-xs text-[#697586]">{lang.englishLabel}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Mobile/Tablet Notifications Shortcut */}
          <button
            type="button"
            onClick={() => onSelectNav('notifications')}
            aria-label={copy.nav.notifications}
            aria-current={activeNav === 'notifications' ? 'page' : undefined}
            className={`lg:hidden relative inline-flex items-center justify-center w-11 h-11 rounded-xl border transition-colors ${
              activeNav === 'notifications'
                ? 'bg-[#EAE6DE] border-[#B38B52]/60 text-[#17283E]'
                : 'bg-white border-[#E8E4DC] text-[#17283E]'
            }`}
          >
            <Bell className="w-[18px] h-[18px]" />
            {unreadNotifications > 0 && (
              <span
                className="absolute top-2.5 right-2.5 w-2 h-2 rounded-full bg-[#B38B52] ring-2 ring-white"
                aria-hidden="true"
              />
            )}
          </button>

          {/* Profile Button */}
          <button
            type="button"
            onClick={() => onSelectNav('profile')}
            aria-label={copy.nav.profile}
            aria-current={activeNav === 'profile' ? 'page' : undefined}
            className={`hidden sm:inline-flex items-center gap-2 pl-1.5 pr-3 min-h-[42px] rounded-xl border transition-colors ${
              activeNav === 'profile'
                ? 'bg-[#EAE6DE] border-[#B38B52]/60 text-[#17283E]'
                : 'bg-white border-[#E8E4DC] hover:border-[#B38B52]/70 text-[#17283E]'
            }`}
          >
            <span className="w-7 h-7 rounded-lg bg-[#EAE6DE] text-[#17283E] font-heading font-bold text-xs flex items-center justify-center border border-[#B38B52]/30">
              {citizenInitials}
            </span>
            <span className="hidden xl:inline text-xs font-semibold devanagari-safe">
              {copy.nav.profile}
            </span>
          </button>

          {/* Primary Action: Report a Grievance */}
          <button
            type="button"
            onClick={() => onSelectNav('report')}
            aria-current={activeNav === 'report' ? 'page' : undefined}
            className={`hidden sm:inline-flex items-center gap-2 px-4 min-h-[42px] rounded-xl text-[13.5px] font-semibold transition-colors shadow-xs whitespace-nowrap devanagari-safe ${
              activeNav === 'report'
                ? 'bg-[#293D53] text-white ring-2 ring-[#B38B52]/40'
                : 'bg-[#17283E] hover:bg-[#293D53] text-white'
            }`}
          >
            <PlusCircle className="w-4 h-4 text-[#D8BD91]" />
            <span>{copy.nav.report}</span>
          </button>

          {/* Mobile Hamburger Trigger */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
            className="lg:hidden inline-flex items-center justify-center w-11 h-11 rounded-xl bg-white border border-[#E8E4DC] text-[#17283E]"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Compact Mobile Drawer Navigation */}
      {mobileMenuOpen && (
        <div className="lg:hidden bg-white border-b border-[#E8E4DC] px-4 py-3 space-y-1.5">
          <p className="text-[11px] text-[#697586] pb-1.5 border-b border-[#E8E4DC]/70">
            {copy.descriptor}
          </p>
          <button
            type="button"
            onClick={() => {
              onSelectNav('report');
              setMobileMenuOpen(false);
            }}
            className="w-full flex items-center justify-center gap-2 px-4 py-2.5 min-h-[46px] rounded-xl bg-[#17283E] text-white text-sm font-semibold devanagari-safe"
          >
            <PlusCircle className="w-4 h-4 text-[#D8BD91]" />
            <span>{copy.nav.report}</span>
          </button>
          {navItems.map((item) => {
            const isActive = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectNav(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 min-h-[44px] rounded-xl text-sm font-medium devanagari-safe ${
                  isActive
                    ? 'bg-[#EAE6DE] text-[#17283E] font-semibold'
                    : 'text-[#697586] hover:bg-[#F8F7F3] hover:text-[#17283E]'
                }`}
              >
                <span>{item.label}</span>
                {item.id === 'notifications' && unreadNotifications > 0 && (
                  <span className="px-2 py-0.5 rounded-full bg-[#B38B52] text-white font-mono text-[10px]">
                    {unreadNotifications}
                  </span>
                )}
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => {
              onSelectNav('profile');
              setMobileMenuOpen(false);
            }}
            className={`w-full flex items-center gap-2 px-3.5 py-2.5 min-h-[44px] rounded-xl text-sm font-medium devanagari-safe ${
              activeNav === 'profile'
                ? 'bg-[#EAE6DE] text-[#17283E] font-semibold'
                : 'text-[#697586] hover:bg-[#F8F7F3] hover:text-[#17283E]'
            }`}
          >
            <User className="w-4 h-4" />
            <span>{copy.nav.profile}</span>
          </button>
        </div>
      )}
    </header>
  );
};
