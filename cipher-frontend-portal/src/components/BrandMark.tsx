import React from 'react';

interface LogoProps {
  size?: number;
  className?: string;
}

/**
 * CIPHER Brand Mark:
 * Combines a stepped Indian architectural geometric shield with
 * concentric fingerprint-inspired identity ridges in Midnight Navy & Antique Brass.
 */
export const CipherLogoMark: React.FC<LogoProps> = ({ size = 38, className = '' }) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 44 44"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      {/* Subtle warm ivory fill within stepped architectural shield */}
      <path
        d="M22 3.5L34.5 7.5L38 11V22.8C38 31.3 31.3 37.9 22 40.8C12.7 37.9 6 31.3 6 22.8V11L9.5 7.5L22 3.5Z"
        fill="#FFFFFF"
        stroke="#17283E"
        strokeWidth="1.75"
        strokeLinejoin="round"
      />
      {/* Inner stepped jaali corner frame */}
      <path
        d="M22 7.2L31.8 10.3L34.2 12.7V22.4C34.2 28.9 29.1 34.1 22 36.7C14.9 34.1 9.8 28.9 9.8 22.4V12.7L12.2 10.3L22 7.2Z"
        stroke="#E8E4DC"
        strokeWidth="1"
      />
      {/* Fingerprint-inspired concentric arches */}
      <path
        d="M14.2 23.5V20.5C14.2 16.19 17.69 12.7 22 12.7C26.31 12.7 29.8 16.19 29.8 20.5V24.2"
        stroke="#17283E"
        strokeWidth="1.65"
        strokeLinecap="round"
      />
      <path
        d="M17.4 26.8V20.7C17.4 18.16 19.46 16.1 22 16.1C24.54 16.1 26.6 18.16 26.6 20.7V26.8"
        stroke="#B38B52"
        strokeWidth="1.65"
        strokeLinecap="round"
      />
      <path
        d="M20.6 29.2V21.1C20.6 20.33 21.23 19.7 22 19.7C22.77 19.7 23.4 20.33 23.4 21.1V28.4"
        stroke="#17283E"
        strokeWidth="1.65"
        strokeLinecap="round"
      />
      {/* Architectural keystone diamond at crown */}
      <path
        d="M22 8.7L23.7 10.4L22 12.1L20.3 10.4L22 8.7Z"
        fill="#B38B52"
      />
    </svg>
  );
};

export const CipherAssistantMark: React.FC<{ size?: number }> = ({ size = 34 }) => (
  <div
    style={{ width: size, height: size }}
    className="rounded-xl bg-[#17283E] text-white flex items-center justify-center shrink-0 border border-[#17283E]/10 shadow-xs"
    aria-hidden="true"
  >
    <svg width={size * 0.62} height={size * 0.62} viewBox="0 0 24 24" fill="none">
      <path
        d="M12 2.5L19.5 5.5V12.2C19.5 16.9 16.3 20.2 12 21.7C7.7 20.2 4.5 16.9 4.5 12.2V5.5L12 2.5Z"
        stroke="#EAE6DE"
        strokeWidth="1.5"
      />
      <path
        d="M8.5 13.5V11.5C8.5 9.57 10.07 8 12 8C13.93 8 15.5 9.57 15.5 11.5V14.2"
        stroke="#B38B52"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <circle cx="12" cy="12.2" r="1.4" fill="#FFFFFF" />
    </svg>
  </div>
);

export const WhatsAppLineIcon: React.FC<{ className?: string }> = ({ className = 'w-5 h-5' }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.75"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden="true"
  >
    <path d="M3.8 20.2L5.3 15.4A8.5 8.5 0 1 1 8.8 18.8L3.8 20.2Z" />
    <path d="M9.4 9.2C9.7 8.6 10.2 8.6 10.5 9.1L11.2 10.5C11.4 10.8 11.3 11.2 11 11.5L10.5 12C11.1 13.1 11.9 13.9 13 14.5L13.5 14C13.8 13.7 14.2 13.6 14.5 13.8L15.9 14.5C16.4 14.8 16.4 15.3 15.8 15.6C15 16.1 13.8 16.2 12.6 15.7C10.5 14.8 8.9 13.2 8 11.1C7.5 9.9 7.7 8.8 8.4 8.2" />
  </svg>
);

export const JaaliAccentMotif: React.FC<{ className?: string }> = ({ className = '' }) => (
  <svg
    width="120"
    height="16"
    viewBox="0 0 120 16"
    fill="none"
    className={className}
    aria-hidden="true"
  >
    <line x1="0" y1="8" x2="42" y2="8" stroke="#E8E4DC" strokeWidth="1" />
    <path d="M52 8L56 4L60 8L56 12L52 8Z" stroke="#B38B52" strokeWidth="1.1" />
    <path d="M60 8L64 4L68 8L64 12L60 8Z" stroke="#17283E" strokeWidth="1.1" strokeOpacity="0.45" />
    <line x1="78" y1="8" x2="120" y2="8" stroke="#E8E4DC" strokeWidth="1" />
  </svg>
);

export const SuccessEmblemIllustration: React.FC = () => (
  <div className="relative inline-flex items-center justify-center w-20 h-20">
    <svg width="80" height="80" viewBox="0 0 80 80" fill="none" aria-hidden="true">
      {/* Stepped Indian architectural octagonal halo */}
      <path
        d="M40 4L54 9.8L64.2 20L70 34V46L64.2 60L54 70.2L40 76L26 70.2L15.8 60L10 46V34L15.8 20L26 9.8L40 4Z"
        fill="#EDF6F4"
        stroke="#287B69"
        strokeOpacity="0.28"
        strokeWidth="1.25"
      />
      <circle cx="40" cy="40" r="24" fill="#FFFFFF" stroke="#287B69" strokeWidth="1.75" />
      <path
        d="M30.5 40.5L36.8 46.8L49.8 33.8"
        stroke="#287B69"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M40 11L42.2 13.2L40 15.4L37.8 13.2L40 11Z" fill="#B38B52" />
    </svg>
  </div>
);
