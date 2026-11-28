"use client";

import { useEffect, useState } from "react";
import ClipForm from "./ClipForm";

// The link box follows you down the page once the hero's box scrolls away,
// and steps aside again when the closing section (which has its own box) is on screen.
export default function StickyBar() {
  const [show, setShow] = useState(false);

  useEffect(() => {
    const hero = document.getElementById("hero-form");
    const close = document.getElementById("close-form");
    if (!hero) return;
    const state = { heroVisible: true, closeVisible: false };
    const update = () => setShow(!state.heroVisible && !state.closeVisible);
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.target === hero) state.heroVisible = e.isIntersecting;
        if (e.target === close) state.closeVisible = e.isIntersecting;
      }
      update();
    });
    io.observe(hero);
    if (close) io.observe(close);
    return () => io.disconnect();
  }, []);

  return (
    <div className={`stickybar${show ? " is-shown" : ""}`} aria-hidden={!show} inert={!show}>
      <ClipForm variant="bar" />
    </div>
  );
}
