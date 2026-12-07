// Layout check used by tests/test_layout.py: every visible element in <main> stays inside its
// nearest container and is never wider than the screen.
// Argument: {containers, fullBleed}, two CSS selector lists. A full-bleed band (on the home
// page: the sample sites row) may leave its container, but must stay on the
// screen. Its children must stay inside it, except what sits inside an element that clips or
// scrolls sideways (the band itself included): sample cards a phone swipes to.
({ containers, fullBleed }) => {
  const vw = document.documentElement.clientWidth;
  const problems = [];
  const label = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '') +
    ' "' + (el.innerText || el.value || '').trim().slice(0, 40).replace(/\s+/g, ' ') + '"';
  const clippedWithin = (el, band) => {
    for (let a = el.parentElement; a; a = a.parentElement) {
      if (getComputedStyle(a).overflowX !== 'visible') return true;
      if (a === band) return false;
    }
    return false;
  };
  for (const el of document.querySelectorAll('main *')) {
    if (el.closest('.trap, [hidden], template, script, style, svg *')) continue;
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || style.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;  // visually hidden inputs and empty spans
    const band = fullBleed ? el.closest(fullBleed) : null;
    if (band === el) {
      if (r.left < -0.5 || r.right > vw + 0.5) problems.push(`${label(el)} spans ${Math.round(r.left)} to ${Math.round(r.right)}px, screen 0 to ${vw}px`);
      continue;
    }
    if (band) {
      if (clippedWithin(el, band)) continue;
      const b = band.getBoundingClientRect();
      if (r.left < b.left - 0.5 || r.right > b.right + 0.5) problems.push(`${label(el)} sticks out of ${label(band)}`);
      continue;
    }
    if (r.width > vw + 0.5) problems.push(`${label(el)} is ${Math.round(r.width)}px wide, screen ${vw}px`);
    const box = el.parentElement && el.parentElement.closest(containers);
    if (!box) continue;
    const b = box.getBoundingClientRect();
    const over = r.right - b.right;
    if (over > 0.5) problems.push(`${label(el)} sticks out ${Math.round(over)}px past ${label(box)}`);
  }
  return problems;
}
