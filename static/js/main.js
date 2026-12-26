document.addEventListener("DOMContentLoaded", () => {
  // Mobile navigation
  const toggle = document.querySelector(".menu-toggle");
  const nav = document.querySelector(".main-nav");
  if (toggle && nav) toggle.addEventListener("click", () => {
    const open = nav.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(open));
  });

  // Header responds elegantly to scroll
  const header = document.querySelector(".site-header");
  const onScroll = () => header && header.classList.toggle("scrolled", window.scrollY > 30);
  window.addEventListener("scroll", onScroll, { passive: true }); onScroll();

  // Scroll reveal motion
  if (window.AOS) AOS.init({ duration: 850, easing: "ease-out-quart", once: true, offset: 70 });

  // Cinematic hero entrance
  if (window.gsap) {
    gsap.from(".hero-eyebrow", { y: 24, opacity: 0, duration: .8, delay: .15, ease: "power3.out" });
    gsap.from(".hero-title", { y: 65, opacity: 0, duration: 1.15, delay: .28, ease: "power4.out" });
    gsap.from(".hero-copy, .hero-actions", { y: 25, opacity: 0, duration: .8, delay: .75, stagger: .12, ease: "power3.out" });
    gsap.to(".hero-orbit", { rotation: 360, duration: 42, repeat: -1, ease: "none" });
    gsap.to(".hero-bg", { scale: 1.08, duration: 22, repeat: -1, yoyo: true, ease: "sine.inOut" });
  }

  // Number count-up when visible
  const counters = document.querySelectorAll(".counter[data-target]");
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target, target = Number(el.dataset.target);
      let start = 0, duration = 1100, startTime;
      const tick = time => {
        if (!startTime) startTime = time;
        const p = Math.min((time - startTime) / duration, 1);
        el.textContent = String(Math.floor((1 - Math.pow(1 - p, 3)) * target)).padStart(2, "0");
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick); observer.unobserve(el);
    }), { threshold: .5 });
    counters.forEach(c => observer.observe(c));
  }

  // Button magnetic micro-interaction (desktop pointer only)
  document.querySelectorAll(".btn").forEach(btn => {
    btn.addEventListener("pointermove", e => {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const r = btn.getBoundingClientRect();
      btn.style.setProperty("--mx", `${(e.clientX - r.left - r.width / 2) * .08}px`);
      btn.style.setProperty("--my", `${(e.clientY - r.top - r.height / 2) * .08}px`);
    });
    btn.addEventListener("pointerleave", () => { btn.style.setProperty("--mx", "0px"); btn.style.setProperty("--my", "0px"); });
  });
});