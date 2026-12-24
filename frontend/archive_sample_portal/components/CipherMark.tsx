import React from "react";

export function CipherMark({ className = "w-8 h-8" }: { className?: string }) {
  return (
    <svg
      width="36"
      height="36"
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <rect width="36" height="36" rx="11" fill="#1B1A33" />
      <circle
        cx="18"
        cy="18"
        r="9.5"
        stroke="#A5B4FC"
        strokeWidth="1.5"
        strokeDasharray="3 2"
      />
      <path
        d="M18 9.5L23.5 14.5V21.5L18 26.5L12.5 21.5V14.5L18 9.5Z"
        stroke="#FFFFFF"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <circle cx="18" cy="18" r="2.5" fill="#F97316" />
    </svg>
  );
}
