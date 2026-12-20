import React from 'react'

/** Subtle traditional Indian lotus/diamond hairline divider */
export const OrnamentalDivider: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`flex items-center justify-center gap-3 text-[#C05A37]/60 ${className}`} aria-hidden="true">
    <span className="h-px w-12 sm:w-20 bg-gradient-to-r from-transparent to-[#D8C5B0]" />
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" className="shrink-0">
      <path
        d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z"
        stroke="currentColor"
        strokeWidth="1.2"
        fill="#C05A37"
        fillOpacity="0.14"
      />
      <circle cx="12" cy="12" r="2.2" fill="currentColor" />
    </svg>
    <span className="h-px w-12 sm:w-20 bg-gradient-to-l from-transparent to-[#D8C5B0]" />
  </div>
)

/** Minimal geometric jaali corner accent */
export const JaaliAccent: React.FC<{ className?: string }> = ({ className = '' }) => (
  <svg
    viewBox="0 0 120 120"
    fill="none"
    className={`pointer-events-none select-none opacity-[0.09] text-[#9E4427] ${className}`}
    aria-hidden="true"
  >
    <circle cx="60" cy="60" r="54" stroke="currentColor" strokeWidth="1" />
    <circle cx="60" cy="60" r="42" stroke="currentColor" strokeWidth="1" strokeDasharray="3 3" />
    <path d="M60 8C72 30 90 48 112 60C90 72 72 90 60 112C48 90 30 72 8 60C30 48 48 30 60 8Z" stroke="currentColor" strokeWidth="1.2" />
    <path d="M60 22C68 38 82 52 98 60C82 68 68 82 60 98C52 82 38 68 22 60C38 52 52 38 60 22Z" stroke="currentColor" strokeWidth="1" />
    <circle cx="60" cy="60" r="6" stroke="currentColor" strokeWidth="1.2" />
  </svg>
)

/** Custom warm brand mark depicting a traditional earthen handi with steam swirl */
export const AndaazLogoMark: React.FC<{ className?: string }> = ({ className = 'w-8 h-8' }) => (
  <svg viewBox="0 0 40 40" fill="none" className={className} aria-hidden="true">
    <rect width="40" height="40" rx="12" fill="#C05A37" fillOpacity="0.12" />
    <path
      d="M15.5 13C15.5 11.2 17 10.6 17 8.8M20.5 12.6C20.5 10.8 22 10.2 22 8.4M25.2 13C25.2 11.2 26.7 10.6 26.7 8.8"
      stroke="#C05A37"
      strokeWidth="1.6"
      strokeLinecap="round"
    />
    <path
      d="M11 18H29L27.6 21.8C26.9 26.7 23.8 30 20 30C16.2 30 13.1 26.7 12.4 21.8L11 18Z"
      fill="#C05A37"
      fillOpacity="0.88"
    />
    <path d="M9.5 18H30.5" stroke="#9E4427" strokeWidth="2.1" strokeLinecap="round" />
    <path d="M15.5 23.8C17 25.1 23 25.1 24.5 23.8" stroke="#FAF6F0" strokeWidth="1.4" strokeLinecap="round" />
  </svg>
)
