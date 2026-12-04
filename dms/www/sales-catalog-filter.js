// Filters button next to the catalog search (New Order / New Quotation).
// Opens and closes the dropdown. The page script still handles the checkboxes.
(function () {
  // Clear (x) button inside the search box.
  const search = document.getElementById('item-search');
  if (search) {
    const clear = document.createElement('button');
    clear.type = 'button';
    clear.className = 'search-clear';
    clear.title = 'Clear search';
    clear.setAttribute('aria-label', 'Clear search');
    clear.innerHTML = '<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z"/></svg>';
    search.insertAdjacentElement('afterend', clear);
    clear.addEventListener('click', () => {
      // The page's clearItemSearch also restores the catalog scroll position.
      if (typeof window.clearItemSearch === 'function') window.clearItemSearch();
      else { search.value = ''; search.dispatchEvent(new Event('input', { bubbles: true })); }
      search.focus();
    });
  }

  const btn = document.getElementById('filter-btn');
  const menu = document.getElementById('filter-menu');
  if (!btn || !menu) return;

  const setOpen = (open) => {
    menu.hidden = !open;
    btn.setAttribute('aria-expanded', String(open));
  };

  // Show a dot on the button while any filter is on.
  // Rows that the page hides (for example, In stock only) do not count.
  const syncActive = () => {
    const on = [...menu.querySelectorAll('input[type=checkbox]')]
      .some((cb) => cb.checked && cb.closest('label')?.style.display !== 'none');
    btn.classList.toggle('has-active', on);
  };

  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    setOpen(menu.hidden);
  });
  menu.addEventListener('change', syncActive);
  document.addEventListener('click', (e) => {
    if (!menu.hidden && !menu.contains(e.target) && e.target !== btn) setOpen(false);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !menu.hidden) { setOpen(false); btn.focus(); }
  });

  // The page restores the saved checkbox states during its own start-up.
  syncActive();
  window.addEventListener('load', syncActive);
  setTimeout(syncActive, 1500);
})();
