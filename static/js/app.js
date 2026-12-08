(() => {
  const canvas = document.getElementById('matrix-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const glyphs = '01{}[]<>/\\#@$%+=:;';
  let width = 0, height = 0, drops = [], fontSize = 13, animationId;
  const resize = () => {
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    width = window.innerWidth; height = window.innerHeight;
    canvas.width = Math.floor(width * ratio); canvas.height = Math.floor(height * ratio);
    canvas.style.width = `${width}px`; canvas.style.height = `${height}px`;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const columns = Math.ceil(width / fontSize);
    drops = Array.from({ length: columns }, () => Math.random() * -70);
  };
  const draw = () => {
    ctx.fillStyle = 'rgba(5, 11, 18, 0.10)';
    ctx.fillRect(0, 0, width, height);
    ctx.font = `${fontSize}px monospace`;
    for (let i = 0; i < drops.length; i++) {
      const char = glyphs[Math.floor(Math.random() * glyphs.length)];
      const y = drops[i] * fontSize;
      ctx.fillStyle = Math.random() > .975 ? 'rgba(104,255,192,.8)' : 'rgba(47,164,130,.36)';
      ctx.fillText(char, i * fontSize, y);
      if (y > height && Math.random() > .978) drops[i] = 0;
      drops[i] += .34 + Math.random() * .2;
    }
    animationId = window.requestAnimationFrame(draw);
  };
  resize(); draw();
  let resizeTimer;
  window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(resize, 120); });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && animationId) cancelAnimationFrame(animationId);
    else if (!document.hidden) draw();
  });
})();

// Generic copy-to-clipboard helper for the admin dashboard.
document.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-copy-target]');
  if (!button) return;
  const target = document.getElementById(button.dataset.copyTarget);
  if (!target) return;
  try {
    await navigator.clipboard.writeText(target.value);
    const oldText = button.textContent;
    button.textContent = 'COPIED ✓';
    setTimeout(() => { button.textContent = oldText; }, 1600);
  } catch (_) {
    target.select();
    document.execCommand('copy');
    button.textContent = 'COPIED ✓';
  }
});
