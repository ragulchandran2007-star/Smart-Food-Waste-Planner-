import React, { useEffect, useRef } from "react";

interface LiveAmbientBackgroundProps {
  dark: boolean;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  hueShift: number;
}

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

    const mouse = { x: width * 0.5, y: height * 0.4, active: false };

    const particleCount = Math.min(68, Math.max(36, Math.floor((width * height) / 24000)));
    const particles: Particle[] = Array.from({ length: particleCount }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.75,
      vy: (Math.random() - 0.5) * 0.75,
      radius: 1.8 + Math.random() * 2.2,
      hueShift: Math.random(),
    }));

    const onResize = () => {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };

    const onMouseMove = (e: MouseEvent) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      mouse.active = true;
    };

    window.addEventListener("resize", onResize);
    window.addEventListener("mousemove", onMouseMove, { passive: true });

    let t = 0;
    let rafId = 0;

    const drawRibbon = (
      yBase: number,
      amp: number,
      freq: number,
      speed: number,
      phase: number,
      fillGrad: CanvasGradient,
      strokeColor: string
    ) => {
      ctx.beginPath();
      ctx.moveTo(0, height);
      for (let x = 0; x <= width; x += 24) {
        const y =
          yBase +
          Math.sin(x * freq + t * speed + phase) * amp +
          Math.cos(x * freq * 0.5 - t * speed * 0.7 + phase) * (amp * 0.55);
        ctx.lineTo(x, y);
      }
      ctx.lineTo(width, height);
      ctx.closePath();
      ctx.fillStyle = fillGrad;
      ctx.fill();

      // Luminous top crest line
      ctx.beginPath();
      for (let x = 0; x <= width; x += 24) {
        const y =
          yBase +
          Math.sin(x * freq + t * speed + phase) * amp +
          Math.cos(x * freq * 0.5 - t * speed * 0.7 + phase) * (amp * 0.55);
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 1.6;
      ctx.stroke();
    };

    const renderFrame = () => {
      const isDark = darkRef.current;
      t += 0.016;

      // Rich base canvas
      const bgGrad = ctx.createLinearGradient(0, 0, width, height);
      if (isDark) {
        bgGrad.addColorStop(0, "#030712");
        bgGrad.addColorStop(0.5, "#07101E");
        bgGrad.addColorStop(1, "#050B16");
      } else {
        bgGrad.addColorStop(0, "#ECFEFF");
        bgGrad.addColorStop(0.45, "#F0FDF4");
        bgGrad.addColorStop(1, "#EFF6FF");
      }
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, width, height);

      // Dynamic drifting corner radial blooms
      const cx1 = width * (0.2 + 0.08 * Math.sin(t * 0.4));
      const cy1 = height * (0.25 + 0.08 * Math.cos(t * 0.35));
      const g1 = ctx.createRadialGradient(cx1, cy1, 20, cx1, cy1, 460);
      g1.addColorStop(0, isDark ? "rgba(16, 185, 129, 0.28)" : "rgba(16, 185, 129, 0.26)");
      g1.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g1;
      ctx.fillRect(0, 0, width, height);

      const cx2 = width * (0.8 + 0.08 * Math.cos(t * 0.3));
      const cy2 = height * (0.3 + 0.08 * Math.sin(t * 0.45));
      const g2 = ctx.createRadialGradient(cx2, cy2, 20, cx2, cy2, 460);
      g2.addColorStop(0, isDark ? "rgba(56, 189, 248, 0.22)" : "rgba(14, 165, 233, 0.22)");
      g2.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g2;
      ctx.fillRect(0, 0, width, height);

      // 3 Flowing Silk Aurora Ribbons
      const r1 = ctx.createLinearGradient(0, height * 0.25, 0, height);
      r1.addColorStop(0, isDark ? "rgba(16, 185, 129, 0.16)" : "rgba(16, 185, 129, 0.16)");
      r1.addColorStop(1, "rgba(0,0,0,0)");
      drawRibbon(
        height * 0.36,
        42,
        0.0032,
        1.1,
        0.0,
        r1,
        isDark ? "rgba(52, 211, 153, 0.35)" : "rgba(16, 185, 129, 0.35)"
      );

      const r2 = ctx.createLinearGradient(0, height * 0.4, 0, height);
      r2.addColorStop(0, isDark ? "rgba(6, 182, 212, 0.14)" : "rgba(14, 165, 233, 0.14)");
      r2.addColorStop(1, "rgba(0,0,0,0)");
      drawRibbon(
        height * 0.56,
        52,
        0.0026,
        0.85,
        2.1,
        r2,
        isDark ? "rgba(34, 211, 238, 0.30)" : "rgba(14, 165, 233, 0.32)"
      );

      const r3 = ctx.createLinearGradient(0, height * 0.6, 0, height);
      r3.addColorStop(0, isDark ? "rgba(99, 102, 241, 0.14)" : "rgba(245, 158, 11, 0.12)");
      r3.addColorStop(1, "rgba(0,0,0,0)");
      drawRibbon(
        height * 0.74,
        36,
        0.0038,
        1.3,
        4.2,
        r3,
        isDark ? "rgba(129, 140, 248, 0.28)" : "rgba(245, 158, 11, 0.28)"
      );

      // Interactive cursor spotlight
      if (mouse.active) {
        const mg = ctx.createRadialGradient(mouse.x, mouse.y, 8, mouse.x, mouse.y, 240);
        mg.addColorStop(0, isDark ? "rgba(52, 211, 153, 0.22)" : "rgba(16, 185, 129, 0.22)");
        mg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = mg;
        ctx.beginPath();
        ctx.arc(mouse.x, mouse.y, 240, 0, Math.PI * 2);
        ctx.fill();
      }

      // Live Constellation Particles with cursor interaction
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        p.x += p.vx;
        p.y += p.vy;

        if (mouse.active) {
          const dx = p.x - mouse.x;
          const dy = p.y - mouse.y;
          const d = Math.hypot(dx, dy);
          if (d < 140 && d > 1) {
            p.x += (dx / d) * 0.8;
            p.y += (dy / d) * 0.8;
          }
        }

        if (p.x < 0) p.x = width;
        if (p.x > width) p.x = 0;
        if (p.y < 0) p.y = height;
        if (p.y > height) p.y = 0;

        ctx.fillStyle = isDark
          ? p.hueShift > 0.5
            ? "rgba(52, 211, 153, 0.65)"
            : "rgba(56, 189, 248, 0.60)"
          : p.hueShift > 0.5
          ? "rgba(5, 150, 105, 0.45)"
          : "rgba(2, 132, 199, 0.40)";
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fill();

        for (let j = i + 1; j < particles.length; j++) {
          const q = particles[j];
          const dist = Math.hypot(p.x - q.x, p.y - q.y);
          if (dist < 150) {
            const alpha = (1 - dist / 150) * (isDark ? 0.28 : 0.20);
            ctx.strokeStyle = isDark ? `rgba(52, 211, 153, ${alpha})` : `rgba(5, 150, 105, ${alpha})`;
            ctx.lineWidth = 1.0;
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            ctx.stroke();
          }
        }
      }

      if (!prefersReducedMotion) {
        rafId = requestAnimationFrame(renderFrame);
      }
    };

    renderFrame();

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("mousemove", onMouseMove);
    };
  }, []);

  return (
    <div className="fixed inset-0 z-0 pointer-events-none overflow-hidden" aria-hidden="true">
      <canvas ref={canvasRef} className="w-full h-full block" />
      <div className="absolute inset-0 sc-bg-grid" />
    </div>
  );
};
