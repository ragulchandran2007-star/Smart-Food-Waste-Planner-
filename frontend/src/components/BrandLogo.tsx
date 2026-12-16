import React from "react";

interface BrandLogoProps {
  size?: number;
  className?: string;
}

/**
 * Custom Smart Food Waste Planner emblem:
 * fork and tablespoon in orange and black.
 */
export const BrandLogo: React.FC<BrandLogoProps> = ({ size = 36, className = "" }) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="scBrandBg" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#1F1F23" />
          <stop offset="100%" stopColor="#09090B" />
        </linearGradient>
        <linearGradient id="scBrandOrange" x1="10" y1="8" x2="30" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FB923C" />
          <stop offset="100%" stopColor="#EA580C" />
        </linearGradient>
      </defs>
      {/* Black rounded badge with subtle orange rim */}
      <rect x="2" y="2" width="36" height="36" rx="10" fill="url(#scBrandBg)" stroke="#F97316" strokeWidth="1.5" />
      {/* Fork (left) */}
      <path
        d="M11.5 9.5V16.2C11.5 17.8 12.6 19 14.2 19.2V30.5"
        stroke="url(#scBrandOrange)"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M14.2 9.5V19.2"
        stroke="url(#scBrandOrange)"
        strokeWidth="2.3"
        strokeLinecap="round"
      />
      <path
        d="M16.9 9.5V16.2C16.9 17.8 15.8 19 14.2 19.2"
        stroke="url(#scBrandOrange)"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Tablespoon (right) */}
      <ellipse cx="25.8" cy="14" rx="4.1" ry="5.1" fill="url(#scBrandOrange)" />
      <path
        d="M25.8 18.8V30.5"
        stroke="url(#scBrandOrange)"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
};
