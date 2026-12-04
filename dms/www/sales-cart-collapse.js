// Collapsible side panels on desktop (New Order / New Quotation):
// the category sidebar on the left and the cart on the right.
// Each gets a round toggle button on the divider line next to it.
// The choice is kept in localStorage, so it persists across pages and reloads.
(function () {
  const PATHS = {
    right: 'M7.21 14.77a.75.75 0 01.02-1.06L11.17 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z',
    down: 'M5.23 7.21a.75.75 0 011.06.02L10 11.17l3.71-3.94a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z',
    up: 'M14.77 12.79a.75.75 0 01-1.06-.02L10 8.83l-3.71 3.94a.75.75 0 11-1.08-1.04l4.25-4.5a.75.75 0 011.08 0l4.25 4.5a.75.75 0 01-.02 1.06z',
    left: 'M12.79 5.23a.75.75 0 01-.02 1.06L8.83 10l3.94 3.71a.75.75 0 11-1.04 1.08l-4.5-4.25a.75.75 0 010-1.08l4.5-4.25a.75.75 0 011.06.02z',
  };
  const chevron = (dir) =>
    `<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="${PATHS[dir]}" clip-rule="evenodd"/></svg>`;

  // panel: the element to collapse. side: 'left' or 'right' of the catalog.
  function makeCollapsible({ panel, side, name, storageKey, cls }) {
    if (!panel || !panel.parentNode) return;
    if (!panel.id) panel.id = cls + '-panel';

    // Zero-width flex item that sits on the line between the panel and the catalog.
    const divider = document.createElement('div');
    divider.className = cls + '-divider';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = cls + '-toggle';
    btn.setAttribute('aria-controls', panel.id);
    divider.appendChild(btn);
    panel.parentNode.insertBefore(divider, side === 'right' ? panel : panel.nextSibling);

    const setCollapsed = (collapsed) => {
      panel.classList.toggle(cls + '-collapsed', collapsed);
      divider.classList.toggle(cls + '-collapsed', collapsed);
      const label = (collapsed ? 'Expand ' : 'Collapse ') + name;
      btn.title = label;
      btn.setAttribute('aria-label', label);
      btn.setAttribute('aria-expanded', String(!collapsed));
      // The arrow points the way the panel will move.
      const towardPanel = side;
      const awayFromPanel = side === 'right' ? 'left' : 'right';
      btn.innerHTML = chevron(collapsed ? awayFromPanel : towardPanel);
      try { localStorage.setItem(storageKey, collapsed ? '1' : '0'); } catch (e) { /* storage blocked */ }
    };

    btn.addEventListener('click', () => setCollapsed(!panel.classList.contains(cls + '-collapsed')));

    let saved = false;
    try { saved = localStorage.getItem(storageKey) === '1'; } catch (e) { /* storage blocked */ }
    setCollapsed(saved);
  }

  makeCollapsible({
    panel: document.getElementById('cart-panel'),
    side: 'right', name: 'cart', storageKey: 'dms_cart_collapsed', cls: 'cart',
  });
  makeCollapsible({
    panel: document.querySelector('.desk-cat-sidebar'),
    side: 'left', name: 'categories', storageKey: 'dms_cat_collapsed', cls: 'cat',
  });

  // Collapsible totals in the cart: a chevron button row on top.
  // Collapsed hides every total, Grand total included. All screen sizes.
  const TOTALS_KEY = 'dms_totals_collapsed';
  document.querySelectorAll('.cart-totals').forEach((totals, i) => {
    if (!totals.id) totals.id = 'cart-totals-' + i;

    const head = document.createElement('button');
    head.type = 'button';
    head.className = 'totals-head';
    head.setAttribute('aria-controls', totals.id);
    totals.insertBefore(head, totals.firstChild);

    const setCollapsed = (collapsed) => {
      totals.classList.toggle('totals-collapsed', collapsed);
      const label = collapsed ? 'Show totals' : 'Hide totals';
      head.title = label;
      head.setAttribute('aria-label', label);
      head.setAttribute('aria-expanded', String(!collapsed));
      head.innerHTML = '<span class="totals-toggle">' + chevron(collapsed ? 'down' : 'up') + '</span>';
      try { localStorage.setItem(TOTALS_KEY, collapsed ? '1' : '0'); } catch (e) { /* storage blocked */ }
    };

    head.addEventListener('click', () => setCollapsed(!totals.classList.contains('totals-collapsed')));

    let saved = false;
    try { saved = localStorage.getItem(TOTALS_KEY) === '1'; } catch (e) { /* storage blocked */ }
    setCollapsed(saved);
  });
})();
