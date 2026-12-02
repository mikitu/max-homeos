/* global maxHomeOSStartup */
(async () => {
  'use strict';

  const config = maxHomeOSStartup;
  const paint = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  const marker = `~max-homeos-startup=${config.token}`;

  if (location.protocol === 'file:' && document.querySelector('#max-homeos-startup img')) {
    const image = document.querySelector('#max-homeos-startup img');
    // A decode or paint failure must still allow navigation.
    await Promise.race([image.decode().catch(() => {}).then(paint), delay(2000)]);
    await delay(5000);
    location.replace(config.dashboard);
    return;
  }

  if (location.origin !== config.origin || !location.hash.endsWith(marker)) return;
  const clean = new URL(location.href);
  clean.hash = location.hash.slice(0, -marker.length);
  history.replaceState(history.state, '', clean);

  const overlay = document.createElement('div');
  overlay.id = 'max-homeos-startup';
  overlay.setAttribute('role', 'img');
  overlay.setAttribute('aria-label', 'MAX HomeOS');
  const image = document.createElement('img');
  image.alt = '';
  image.src = chrome.runtime.getURL('logo-max-homeos.png');
  overlay.append(image);
  document.documentElement.append(overlay);

  function dashboardReady() {
    if (document.readyState === 'loading') return false;
    if (!document.querySelector('home-assistant')) return true;
    const pending = [document.querySelector('home-assistant').shadowRoot].filter(Boolean);
    while (pending.length) {
      const root = pending.pop();
      if (root.querySelector('hui-card, hui-view, hui-sections-view, hui-masonry-view')) return true;
      for (const child of root.querySelectorAll('*')) {
        if (child.shadowRoot) pending.push(child.shadowRoot);
      }
    }
    return false;
  }

  await image.decode().catch(() => {});
  await paint();
  await delay(5000);
  const deadline = performance.now() + 10000;
  while (!dashboardReady() && performance.now() < deadline) await delay(150);
  await paint();
  // Drop the root black fallback before fading so the live page shows through.
  overlay.setAttribute('data-fading', '');
  await overlay.animate([{opacity: 1}, {opacity: 0}], {
    duration: 800, easing: 'ease-in-out', fill: 'forwards',
  }).finished;
  overlay.remove();
})().catch(() => {
  // A branding error must leave the kiosk usable.
  document.getElementById('max-homeos-startup')?.remove();
});
