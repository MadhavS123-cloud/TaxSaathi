export function animateDemoNumbers(list, results, formatResult, motion) {
  const numbers = list.querySelectorAll('[data-demo-number]');
  let frame;
  let start;

  function render(progress) {
    numbers.forEach((number, index) => {
      const value = Math.round(results[index][1] * progress);
      number.textContent = formatResult(value, index);
    });
  }

  function tick(time) {
    start ??= time;
    const progress = motion.matches ? 1 : Math.min((time - start) / 360, 1);

    render(progress);
    if (progress < 1) frame = window.requestAnimationFrame(tick);
  }

  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;

    observer.disconnect();
    if (!motion.matches) frame = window.requestAnimationFrame(tick);
  });

  observer.observe(list);
  return () => {
    observer.disconnect();
    window.cancelAnimationFrame(frame);
    render(1);
  };
}
