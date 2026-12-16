import React from "react";

interface BrandLogoProps {
  size?: number;
  className?: string;
}

/**
 * Custom Smart Food Waste Planner emblem:
 * a serving cloche / bowl paired with a sustainable leaf sprout and smart balance arc.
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
        <linearGradient id="scBrandGrad" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#16A34A" />
          <stop offset="100%" stopColor="#0D9488" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="36" height="36" rx="10" fill="url(#scBrandGrad)" />
      {/* Serving bowl / plate base */}
      <path
        d="M9.5 23.5C9.5 28.47 14.2 31.5 20 31.5C25.8 31.5 30.5 28.47 30.5 23.5H9.5Z"
        fill="#FFFFFF"
        fillOpacity="0.95"
      />
      {/* Plate rim */}
      <rect x="8" y="21.2" width="24" height="2.2" rx="1.1" fill="#ECFDF5" />
      {/* Fresh leaf rising from the bowl (sustainable food) */}
      <path
        d="M20 20.5C20 14.8 23.8 10.6 29.2 10.2C29.4 15.8 25.4 20.3 20 20.5Z"
        fill="#FFFFFF"
      />
      <path
        d="M19.4 20.5C15.1 20.1 12 17 12.2 12.6C16.6 12.7 19.6 15.7 19.4 20.5Z"
        fill="#A7F3D0"
      />
      {/* Leaf vein / stem */}
      <path
        d="M20 21V15.2"
        stroke="#0D9488"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
};
