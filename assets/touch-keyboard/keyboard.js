/* global maxHomeOSKeyboardScope */
(() => {
  'use strict';

  const scope = maxHomeOSKeyboardScope;
  const inScope = scope.file
    ? location.protocol === 'file:' && decodeURIComponent(location.pathname) === scope.file
    : location.protocol === scope.protocol && location.hostname === scope.hostname && location.port === scope.port;
  if (!inScope) return;

  const surface = document.createElement('max-homeos-keyboard');
  surface.hidden = true;
  const root = surface.attachShadow({mode: 'open'});
  root.innerHTML = `
    <style>
      :host { all: initial; position: fixed; inset: auto 0 0; z-index: 2147483647;
              box-sizing: border-box; margin: 0; padding: 9px max(12px, calc((100vw - 1100px) / 2));
              background: #101822; border-block: 1px solid #596f80; color: #eff8ff;
              font: 18px system-ui, sans-serif; user-select: none; }
      :host([hidden]) { display: none; }
      :host([data-top]) { inset: 0 0 auto; }
      .row { display: flex; justify-content: center; gap: 5px; margin: 4px 0; }
      button { appearance: none; border: 1px solid #63788a; background: #253847; color: inherit;
               font: inherit; min-width: 0; padding: 0 6px; height: 43px;
               flex: 1 1 0; border-radius: 7px; touch-action: manipulation; }
      button:active { background: #397c75; }
      .wide { flex-grow: 1.6; }
      .space { flex-grow: 4; }
      .done { background: #216b60; }
    </style>
    <div role="group" aria-label="On-screen keyboard"></div>`;
  document.documentElement.append(surface);
  const overscroll = document.createElement('style');
  overscroll.textContent = 'html { overscroll-behavior-x: none; }';
  document.documentElement.append(overscroll);

  const rows = root.querySelector('div');
  const textTypes = new Set(['text', 'search', 'email', 'url', 'tel', 'password', 'number']);
  let target = null;
  let mode = 'letters';
  let shift = false;
  let pending = false;
  let focusRoot = document;

  function activeElement() {
    let focused = document.activeElement;
    while (focused?.shadowRoot?.activeElement) focused = focused.shadowRoot.activeElement;
    return focused;
  }

  function focusedField(focused = activeElement()) {
    if (!(focused instanceof HTMLInputElement || focused instanceof HTMLTextAreaElement)) return null;
    if (focused.readOnly || focused.disabled || focused.inputMode === 'none') return null;
    if (focused instanceof HTMLInputElement && !textTypes.has(focused.type)) return null;
    return focused;
  }

  function placeInLayer(field) {
    let ancestor = field;
    while (ancestor && !ancestor.matches(':modal')) {
      ancestor = ancestor.assignedSlot ?? ancestor.parentElement ?? ancestor.getRootNode().host;
    }
    const container = ancestor ?? document.documentElement;
    if (surface.parentElement !== container) {
      if (surface.matches(':popover-open')) surface.hidePopover();
      container.append(surface);
      if (ancestor) surface.setAttribute('popover', 'manual');
      else surface.removeAttribute('popover');
    }
    if (ancestor && !surface.matches(':popover-open')) surface.showPopover();
  }

  function position() {
    if (!target || surface.hidden) return;
    const field = target.getBoundingClientRect();
    const height = surface.offsetHeight;
    surface.toggleAttribute('data-top', field.bottom + height + 12 > innerHeight && field.top > height + 12);
    const keyboard = surface.getBoundingClientRect();
    if (field.bottom + 8 > keyboard.top && field.top - 8 < keyboard.bottom) {
      target.scrollIntoView({block: 'center', inline: 'nearest'});
    }
  }

  function render() {
    let keys;
    if (mode === 'numbers') {
      keys = ['1 2 3 4 5', '6 7 8 9 0', '- + . , Backspace', 'ABC Space Done'];
    } else if (mode === 'symbols') {
      keys = ['1 2 3 4 5 6 7 8 9 0', '! @ # $ % ^ & * ( )', '- _ = + [ ] { } : ;', '? / \\ " \' , . < > | ` ~ Backspace', 'ABC Space Done'];
    } else {
      keys = ['1 2 3 4 5 6 7 8 9 0', 'q w e r t y u i o p', 'a s d f g h j k l', 'Shift z x c v b n m Backspace', '?123 @ Space . Done'];
    }
    const wide = new Set(['Shift', 'Backspace', 'ABC', '?123', 'Done']);
    rows.replaceChildren(...keys.map((line) => {
      const row = document.createElement('div');
      row.className = 'row';
      for (const key of line.split(' ')) {
        const button = document.createElement('button');
        button.type = 'button';
        button.tabIndex = -1;
        const label = shift && mode === 'letters' ? key.replace(/^[a-z]$/, (letter) => letter.toUpperCase()) : key;
        button.dataset.key = label;
        button.textContent = label;
        if (wide.has(key)) button.classList.add('wide');
        if (key === 'Space') button.classList.add('space');
        if (key === 'Done') button.classList.add('done');
        if (key === 'Shift') button.setAttribute('aria-pressed', String(shift));
        row.append(button);
      }
      return row;
    }));
  }

  function sync() {
    pending = false;
    const focused = activeElement();
    const nextRoot = focused?.getRootNode() ?? document;
    if (nextRoot !== focusRoot) {
      if (focusRoot !== document) {
        focusRoot.removeEventListener('focusin', schedule, true);
        focusRoot.removeEventListener('focusout', schedule, true);
      }
      focusRoot = nextRoot;
      if (focusRoot !== document) {
        focusRoot.addEventListener('focusin', schedule, true);
        focusRoot.addEventListener('focusout', schedule, true);
      }
    }
    const next = focusedField(focused);
    if (next === target) return;
    target = next;
    surface.hidden = !target;
    if (target) {
      mode = ['numeric', 'decimal', 'tel'].includes(target.inputMode) || ['number', 'tel'].includes(target.type)
        ? 'numbers' : 'letters';
      shift = false;
      render();
      placeInLayer(target);
      position();
    } else {
      placeInLayer(null);
    }
  }

  function schedule() {
    if (!pending) {
      pending = true;
      queueMicrotask(sync);
    }
  }

  // Keep the native editing field focused while the pointer operates the keys.
  root.addEventListener('pointerdown', (event) => event.preventDefault());
  root.addEventListener('mousedown', (event) => event.preventDefault());
  root.addEventListener('contextmenu', (event) => event.preventDefault());
  root.addEventListener('click', (event) => {
    const key = event.target.closest('button')?.dataset.key;
    if (!key || !target?.isConnected || focusedField() !== target) return;
    if (key === 'Done') {
      target.blur();
      sync();
    } else if (key === 'Shift') {
      shift = !shift;
      render();
    } else if (key === '?123' || key === 'ABC') {
      mode = key === 'ABC' ? 'letters' : 'symbols';
      shift = false;
      render();
      position();
    } else {
      const command = key === 'Backspace' ? 'delete' : 'insertText';
      document.execCommand(command, false, key === 'Space' ? ' ' : key);
      if (shift) {
        shift = false;
        render();
      }
    }
  });

  document.addEventListener('focusin', schedule, true);
  document.addEventListener('focusout', schedule, true);
  document.addEventListener('click', schedule, true);
  document.addEventListener('keydown', (event) => {
    if (!target) return;
    if (event.key === 'Escape') target.blur();
    if (event.key === 'Tab' || event.key === 'Enter' || event.key === 'Escape') requestAnimationFrame(sync);
  }, true);
  addEventListener('resize', position);
  addEventListener('scroll', position, {capture: true, passive: true});
  // The dashboard marks appliance controls explicitly. Leave inputs and links
  // to the browser, including selection handles and editing menus.
  document.addEventListener('contextmenu', (event) => {
    if (event.target.closest('[data-kiosk-control]')) event.preventDefault();
  }, true);
  schedule();
})();
