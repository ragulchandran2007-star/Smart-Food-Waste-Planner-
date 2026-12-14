import React from "react";
import kitchenLiveBg from "../assets/kitchen-live-bg.jpg";

interface LiveAmbientBackgroundProps {
  dark: boolean;
}

/**
 * Full-viewport live-animated real-life restaurant kitchen background image
 * with mode-aware frosted contrast veil so all dashboard cards remain crisp.
 */
export const LiveAmbientBackground: React.FC<LiveAmbientBackgroundProps> = ({ dark }) => {
  return (
    <div className="fixed inset-0 z-0 pointer-events-none overflow-hidden" aria-hidden="true">
      <img
        src={kitchenLiveBg}
        alt=""
        decoding="async"
        fetchPriority="low"
        className="sc-live-bg-image w-full h-full object-cover select-none"
      />
      <div
        className={`absolute inset-0 transition-colors duration-300 ${
          dark
            ? "bg-[#090D16]/78 backdrop-blur-[2px]"
            : "bg-[#F8FAFC]/76 backdrop-blur-[2px]"
        }`}
      />
      <div
        className="absolute inset-0"
        style={{
          background: dark
            ? "radial-gradient(circle at 20% 15%, rgba(16, 185, 129, 0.14), transparent 55%), radial-gradient(circle at 85% 80%, rgba(14, 165, 233, 0.10), transparent 50%)"
            : "radial-gradient(circle at 20% 15%, rgba(16, 185, 129, 0.12), transparent 55%), radial-gradient(circle at 85% 80%, rgba(167, 243, 208, 0.22), transparent 50%)",
        }}
      />
    </div>
  );
};
