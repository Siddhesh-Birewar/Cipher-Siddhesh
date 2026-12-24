import React from 'react';

/**
 * Restrained architectural corner registration marks for Editorial layouts only.
 * Strictly decorative, non-interactive, hidden on narrow mobile screens.
 */
export const ArchitecturalMarks: React.FC = () => (
  <div
    aria-hidden="true"
    className="pointer-events-none fixed inset-0 z-0 hidden lg:block overflow-hidden"
  >
    <div className="max-w-[1360px] h-full mx-auto relative">
      <div className="absolute left-6 top-28 w-px h-16 bg-gradient-to-b from-[var(--citizen-brass-hairline)] to-transparent opacity-60" />
      <div className="absolute right-6 top-28 w-px h-16 bg-gradient-to-b from-[var(--citizen-brass-hairline)] to-transparent opacity-60" />
      <div className="absolute left-5 top-28 w-2.5 h-px bg-[var(--citizen-brass-hairline)] opacity-60" />
      <div className="absolute right-5 top-28 w-2.5 h-px bg-[var(--citizen-brass-hairline)] opacity-60" />
    </div>
  </div>
);
