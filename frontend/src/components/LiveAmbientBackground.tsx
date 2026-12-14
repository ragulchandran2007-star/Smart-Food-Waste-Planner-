import React, { useEffect, useRef } from "react";

interface LiveAmbientBackgroundProps {
  dark: boolean;
}

/**
 * Clean Stripe/Linear-inspired slow-flowing mesh gradient canvas.
 * Zero spider-web lines, zero wavy strokes, zero visual clutter.
 */
export const LiveAmbientBackground: React.FC<LiveAmbientBackgroundProps> = ({ dark }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const darkRef = useRef(dark);
  darkRef.current = dark;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

    let width = (canvas.width = window.innerWidth);
    let height = (canvas.height = window.innerHeight);

    const onResize = () => {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };
    window.addEventListener("resize", onResize);

    let t = 0;
    let rafId = 0;

    const renderFrame = () => {
      const isDark = darkRef.current;
      t += 0.006;

      // Crisp clean base
      ctx.fillStyle = isDark ? "#090D16" : "#F8FAFC";
      ctx.fillRect(0, 0, width, height);

      // Smooth, large, low-frequency Stripe-style mesh nodes
      const nodes = [
        {
          x: width * (0.18 + 0.08 * Math.sin(t * 0.9)),
          y: height * (0.12 + 0.06 * Math.cos(t * 0.7)),
          r: Math.max(width, height) * 0.45,
          color: isDark ? "rgba(16, 185, 129, 0.14)" : "rgba(16, 185, 129, 0.12)",
        },
        {
          x: width * (0.78 + 0.09 * Math.cos(t * 0.8)),
          y: height * (0.18 + 0.07 * Math.sin(t * 0.6)),
          r: Math.max(width, height) * 0.42,
          color: isDark ? "rgba(14, 165, 233, 0.11)" : "rgba(56, 189, 248, 0.11)",
        },
        {
          x: width * (0.50 + 0.10 * Math.sin(t * 0.5 + 1.5)),
          y: height * (0.82 + 0.06 * Math.cos(t * 0.6 + 1.0)),
          r: Math.max(width, height) * 0.48,
          color: isDark ? "rgba(99, 102, 241, 0.09)" : "rgba(167, 243, 208, 0.18)",
        },
      ];

      for (const n of nodes) {
        const grad = ctx.createRadialGradient(n.x, n.y, 0, n.x, n.y, n.r);
        grad.addColorStop(0, n.color);
        grad.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, width, height);
      }

      if (!prefersReducedMotion) {
        rafId = requestAnimationFrame(renderFrame);
      }
    };

    renderFrame();

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  return (
    <div className="fixed inset-0 z-0 pointer-events-none overflow-hidden" aria-hidden="true">
      <canvas ref={canvasRef} className="w-full h-full block" />
    </div>
  );
};
