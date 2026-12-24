import React, { useEffect, useRef, useState } from 'react';
import { motion, useMotionValueEvent, useScroll, useSpring } from 'motion/react';
import { ArrowRight, ChevronDown, Globe, Menu, PhoneCall, X } from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { LanguageCode } from '../types/cipher';
import { LANGUAGES } from '../data/translations';
import { CHAPTERS, ChapterId, LANDING_COPY } from './copy';

interface LandingNavProps {
  language: LanguageCode;
  onChangeLanguage: (l: LanguageCode) => void;
  activeChapter: ChapterId;
  onReport: () => void;
  onSignIn: () => void;
  onAdminPortal?: () => void;
}

export const scrollToChapter = (id: string) => {
  const el = document.getElementById(id);
  if (!el) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY, behavior: reduce ? 'auto' : 'smooth' });
};

const NAV_GROUPS: { key: 'home' | 'how' | 'features' | 'mission'; target: ChapterId; covers: ChapterId[] }[] = [
  { key: 'home', target: 'home', covers: ['home'] },
  { key: 'how', target: 'problem', covers: ['problem', 'intake'] },
  { key: 'features', target: 'intelligence', covers: ['intelligence', 'evidence', 'routing', 'tracking'] },
  { key: 'mission', target: 'mission', covers: ['mission'] },
];

export const LandingNav: React.FC<LandingNavProps> = ({
  language,
  onChangeLanguage,
  activeChapter,
  onReport,
  onSignIn,
  onAdminPortal,
}) => {
  const copy = LANDING_COPY[language];
  const { scrollY, scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 140, damping: 30, mass: 0.3 });
  const [compact, setCompact] = useState(false);
  const [langOpen, setLangOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const langRef = useRef<HTMLDivElement>(null);

  useMotionValueEvent(scrollY, 'change', (v) => setCompact(v > 40));

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (langRef.current && !langRef.current.contains(e.target as Node)) setLangOpen(false);
    };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  const current = LANGUAGES.find((l) => l.code === language) ?? LANGUAGES[0];
  const chapterIndex = CHAPTERS.findIndex((c) => c.id === activeChapter);

  return (
    <>
      <header className="fixed top-0 inset-x-0 z-50 bg-transparent border-0 shadow-none backdrop-blur-none">
        <div
          className={`max-w-[1320px] mx-auto px-3.5 sm:px-8 lg:px-12 flex items-center justify-between gap-2 sm:gap-4 transition-[height] duration-500 ${
            compact ? 'h-16' : 'h-[76px]'
          }`}
        >
          <button
            type="button"
            onClick={() => scrollToChapter('home')}
            className="flex items-center gap-2 sm:gap-2.5 min-h-[44px] rounded-lg"
            aria-label="CIPHER — back to top"
          >
            <CipherLogoMark size={compact ? 32 : 36} className="transition-all duration-500" />
            <span className="font-brand text-[16px] sm:text-[18px] font-extrabold tracking-[0.14em] text-[#17283E]">CIPHER</span>
          </button>

          <nav aria-label="Landing sections" className="hidden lg:flex items-center gap-1">
            {NAV_GROUPS.map((g) => {
              const active = g.covers.includes(activeChapter);
              return (
                <button
                  key={g.key}
                  type="button"
                  onClick={() => scrollToChapter(g.target)}
                  aria-current={active ? 'true' : undefined}
                  className={`relative px-2.5 xl:px-4 min-h-[40px] rounded-lg text-[13.5px] font-medium whitespace-nowrap transition-colors devanagari-safe ${
                    active ? 'text-[#17283E]' : 'text-[#697586] hover:text-[#17283E]'
                  }`}
                >
                  {copy.nav[g.key]}
                  {active && (
                    <motion.span
                      layoutId="nav-active"
                      className="absolute left-4 right-4 -bottom-0.5 h-[2px] rounded-full bg-[#B38B52]"
                      transition={{ type: 'spring', stiffness: 380, damping: 34 }}
                    />
                  )}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <div className="relative" ref={langRef}>
              <button
                type="button"
                onClick={() => setLangOpen((o) => !o)}
                aria-expanded={langOpen}
                aria-haspopup="listbox"
                aria-label={`Language: ${current.englishLabel}`}
                className="inline-flex items-center gap-1.5 px-2 sm:px-3 min-h-[44px] rounded-xl text-[13px] font-medium text-[#17283E] hover:bg-white/80 border border-transparent hover:border-[#E8E4DC] transition-colors"
              >
                <Globe className="w-4 h-4 text-[#B38B52]" />
                <span className="devanagari-safe">{current.nativeLabel}</span>
                <ChevronDown className={`w-3.5 h-3.5 text-[#697586] transition-transform ${langOpen ? 'rotate-180' : ''}`} />
              </button>
              {langOpen && (
                <div role="listbox" className="absolute right-0 mt-2 w-44 rounded-2xl bg-white border border-[#E8E4DC] shadow-[0_16px_40px_rgba(23,40,62,0.08)] p-1.5">
                  {LANGUAGES.map((l) => (
                    <button
                      key={l.code}
                      type="button"
                      role="option"
                      aria-selected={l.code === language}
                      onClick={() => {
                        onChangeLanguage(l.code);
                        setLangOpen(false);
                      }}
                      className={`w-full flex items-center justify-between px-3 min-h-[44px] rounded-xl text-sm ${
                        l.code === language ? 'bg-[#F0EDE6] font-semibold text-[#17283E]' : 'text-[#17283E] hover:bg-[#F8F7F3]'
                      }`}
                    >
                      <span className="devanagari-safe">{l.nativeLabel}</span>
                      <span className="text-xs text-[#697586]">{l.englishLabel}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {onAdminPortal && (
              <button
                type="button"
                onClick={onAdminPortal}
                className="hidden sm:inline-flex items-center px-3 min-h-[44px] rounded-xl border border-[#E8E4DC] bg-white/80 hover:bg-white text-[#17283E] text-[13px] font-medium whitespace-nowrap transition-colors"
              >
                Admin
              </button>
            )}

            <button
              type="button"
              onClick={onReport}
              className="hidden sm:inline-flex items-center gap-2 px-3.5 xl:px-4 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-[13.5px] font-semibold whitespace-nowrap transition-colors devanagari-safe"
            >
              {copy.report}
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              aria-expanded={menuOpen}
              className="lg:hidden inline-flex items-center justify-center w-11 h-11 rounded-xl border border-[#E8E4DC] bg-white text-[#17283E]"
            >
              {menuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Journey progress */}
        <motion.div
          aria-hidden="true"
          style={{ scaleX: progress }}
          className="absolute left-0 right-0 -bottom-px h-[2px] origin-left bg-gradient-to-r from-[#D8BD91] via-[#B38B52] to-[#17283E]"
        />

        {menuOpen && (
          <div className="lg:hidden border-t border-[#E8E4DC] bg-[#F8F7F3] px-5 py-4 space-y-1">
            {NAV_GROUPS.map((g) => (
              <button
                key={g.key}
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  scrollToChapter(g.target);
                }}
                className={`w-full text-left px-3 min-h-[48px] rounded-xl text-[15px] font-medium devanagari-safe ${
                  g.covers.includes(activeChapter) ? 'bg-white text-[#17283E] border border-[#E8E4DC]' : 'text-[#697586]'
                }`}
              >
                {copy.nav[g.key]}
              </button>
            ))}
            {onAdminPortal && (
              <button
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  onAdminPortal();
                }}
                className="w-full text-left px-3 min-h-[48px] rounded-xl text-[15px] font-medium text-[#17283E] border border-[#E8E4DC] bg-white"
              >
                Administrator Portal
              </button>
            )}
          </div>
        )}
      </header>

      {/* Chapter rail (desktop) */}
      <nav
        aria-label="Story chapters"
        className="hidden xl:flex fixed right-3.5 top-1/2 -translate-y-1/2 z-40 flex-col items-end gap-3"
      >
        {CHAPTERS.map((c, i) => {
          const active = i === chapterIndex;
          return (
            <button
              key={c.id}
              type="button"
              onClick={() => scrollToChapter(c.id)}
              aria-label={`Chapter ${c.num}: ${c.title}`}
              aria-current={active ? 'step' : undefined}
              className="group flex items-center gap-2.5 min-h-[22px]"
            >
              <span
                className="pointer-events-none rounded-md border border-[#E8E4DC] bg-white/95 px-2 py-0.5 font-mono text-[10.5px] tracking-wider text-[#17283E] opacity-0 shadow-sm transition-opacity duration-300 group-hover:opacity-100"
              >
                {c.num} · {c.title}
              </span>
              <span
                className={`block rounded-full transition-all duration-500 ${
                  active ? 'h-6 w-[3px] bg-[#B38B52]' : i < chapterIndex ? 'h-2 w-[3px] bg-[#17283E]/40' : 'h-2 w-[3px] bg-[#D8BD91]/60'
                }`}
              />
            </button>
          );
        })}
      </nav>

      {/* Persistent mobile CTA */}
      <div className="sm:hidden fixed bottom-0 inset-x-0 z-40 border-t border-[#E8E4DC] bg-[#F8F7F3]/95 backdrop-blur-md px-4 py-3 flex items-center gap-2.5">
        <button
          type="button"
          onClick={onReport}
          className="flex-1 inline-flex items-center justify-center gap-2 min-h-[48px] rounded-xl bg-[#17283E] text-white text-[15px] font-semibold devanagari-safe"
        >
          {copy.report}
          <ArrowRight className="w-4 h-4" />
        </button>
        <a
          href="tel:112"
          aria-label="Call emergency services 112"
          className="inline-flex items-center justify-center gap-1.5 px-3.5 min-h-[48px] rounded-xl border border-[#B94B47]/30 bg-white text-[#B94B47] text-sm font-semibold"
        >
          <PhoneCall className="w-4 h-4" />
          112
        </a>
      </div>
    </>
  );
};
