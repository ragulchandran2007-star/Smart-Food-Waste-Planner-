import React, { useEffect, useRef } from "react";

interface LiveAmbientBackgroundProps {
  dark: boolean;
}

interface BlobNode {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  lightColor: string;
  darkColor: string;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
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

    const mouse = { x: width * 0.5, y: height * 0.35, active: false };

    const blobs: BlobNode[] = [
      { x: width * 0.15, y: height * 0.18, vx: 0.28, vy: 0.19, radius: 420, lightColor: "rgba(167, 243, 208, 0.55)", darkColor: "rgba(16, 185, 129, 0.22)" },
      { x: width * 0.82, y: height * 0.22, vx: -0.24, vy: 0.22, radius: 390, lightColor: "rgba(186, 230, 253, 0.58)", darkColor: "rgba(6, 182, 212, 0.18)" },
      { x: width * 0.55, y: height * 0.78, vx: 0.21, vy: -0.25, radius: 440, lightColor: "rgba(254, 243, 199, 0.55)", darkColor: "rgba(99, 102, 241, 0.18)" },
      { x: width * 0.22, y: height * 0.75, vx: -0.18, vy: -0.16, radius: 360, lightColor: "rgba(204, 251, 241, 0.50)", darkColor: "rgba(5, 150, 105, 0.16)" },
    ];

    const particleCount = Math.min(44, Math.max(24, Math.floor((width * height) / 38000)));
    const particles: Particle[] = Array.from({ length: particleCount }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.35,
      vy: (Math.random() - 0.5) * 0.35,
      size: 1.2 + Math.random() * 1.8,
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

    let rafId = 0;

    const renderFrame = () => {
      const isDark = darkRef.current;

      // Base fill
      ctx.fillStyle = isDark ? "#050811" : "#F8FAFC";
      ctx.fillRect(0, 0, width, height);

      // Flowing Stripe-style mesh gradient blobs
      for (const b of blobs) {
        b.x += b.vx;
        b.y += b.vy;
        if (b.x < -120 || b.x > width + 120) b.vx *= -1;
        if (b.y < -120 || b.y > height + 120) b.vy *= -1;

        const grad = ctx.createRadialGradient(b.x, b.y, 20, b.x, b.y, b.radius);
        grad.addColorStop(0, isDark ? b.darkColor : b.lightColor);
        grad.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(b.x, b.y, b.radius, 0, Math.PI * 2);
        ctx.fill();
      }

      // Interactive cursor glow
      if (mouse.active) {
        const mg = ctx.createRadialGradient(mouse.x, mouse.y, 10, mouse.x, mouse.y, 260);
        mg.addColorStop(0, isDark ? "rgba(52, 211, 153, 0.14)" : "rgba(16, 185, 129, 0.16)");
        mg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = mg;
        ctx.beginPath();
        ctx.arc(mouse.x, mouse.y, 260, 0, Math.PI * 2);
        ctx.fill();
      }

      // Subtle living constellation / bokeh nodes
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < 0) p.x = width;
        if (p.x > width) p.x = 0;
        if (p.y < 0) p.y = height;
        if (p.y > height) p.y = 0;

        ctx.fillStyle = isDark ? "rgba(110, 231, 183, 0.36)" : "rgba(16, 185, 129, 0.25)";
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fill();

        for (let j = i + 1; j < particles.length; j++) {
          const q = particles[j];
          const dx = p.x - q.x;
          const dy = p.y - q.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 135) {
            const alpha = (1 - dist / 135) * (isDark ? 0.16 : 0.10);
            ctx.strokeStyle = isDark ? `rgba(52, 211, 153, ${alpha})` : `rgba(5, 150, 105, ${alpha})`;
            ctx.lineWidth = 0.8;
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
