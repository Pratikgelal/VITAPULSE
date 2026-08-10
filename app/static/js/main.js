/* main.js — Global VitaPulse JS | Sidebar scroll, flash, search, animations */

document.addEventListener('DOMContentLoaded', () => {

  // ── Sidebar mobile toggle ─────────────────────────────────
  const sidebar  = document.getElementById('sidebar');
  const sbOpen   = document.getElementById('sbOpen');
  const sbClose  = document.getElementById('sbClose');
  const overlay  = document.getElementById('sbOverlay');

  const openSB  = () => { sidebar?.classList.add('open'); overlay?.classList.add('show'); document.body.style.overflow='hidden'; };
  const closeSB = () => { sidebar?.classList.remove('open'); overlay?.classList.remove('show'); document.body.style.overflow=''; };

  sbOpen?.addEventListener('click',  openSB);
  sbClose?.addEventListener('click', closeSB);
  overlay?.addEventListener('click', closeSB);

  // ── SIDEBAR SCROLL PRESERVATION (FIXED) ──────────────────
  const sbNav = document.querySelector('.sb-nav');
  if (sbNav) {
    // Save scroll position on scroll
    sbNav.addEventListener('scroll', () => {
      sessionStorage.setItem('vp_sb_scroll', sbNav.scrollTop);
    }, { passive: true });

    // Save on page unload (catches final scroll position)
    window.addEventListener('beforeunload', () => {
      sessionStorage.setItem('vp_sb_scroll', sbNav.scrollTop);
    });

    // Restore scroll position on load
    const saved = sessionStorage.getItem('vp_sb_scroll');
    if (saved !== null && parseInt(saved, 10) > 0) {
      sbNav.scrollTop = parseInt(saved, 10);
    }

    // Re‑restore after a short delay to beat any late script resets
    setTimeout(() => {
      const savedAgain = sessionStorage.getItem('vp_sb_scroll');
      if (savedAgain !== null && parseInt(savedAgain, 10) > 0) {
        sbNav.scrollTop = parseInt(savedAgain, 10);
      }
    }, 300);
  }


  // ── Flash auto-dismiss after 5 s ─────────────────────────
  const flashWrap = document.getElementById('flashWrap');
  if (flashWrap) {
    setTimeout(() => {
      flashWrap.querySelectorAll('.flash').forEach(f => {
        f.style.transition = 'opacity .4s ease, transform .4s ease';
        f.style.opacity    = '0';
        f.style.transform  = 'translateX(20px)';
        setTimeout(() => f.remove(), 400);
      });
    }, 5000);
  }


  // ── Scroll-triggered animations ───────────────────────────
  const anim = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        const delay = e.target.dataset.delay || 0;
        setTimeout(() => e.target.classList.add('visible'), parseInt(delay));
        anim.unobserve(e.target);
      }
    });
  }, { threshold: 0.12 });
  document.querySelectorAll('[data-anim]').forEach(el => anim.observe(el));


  // ── Topnav live date ──────────────────────────────────────
  const dateEl = document.getElementById('topDate');
  if (dateEl) {
    dateEl.textContent = new Date().toLocaleDateString('en-US', {
      weekday: 'short', month: 'short', day: 'numeric'
    });
  }


  // ── Dashboard search bar (in-sidebar quick filter) ────────
  const searchInput = document.getElementById('dashSearch');
  if (searchInput) {
    const links = Array.from(document.querySelectorAll('.sb-link'));
    searchInput.addEventListener('input', () => {
      const q = searchInput.value.toLowerCase().trim();
      links.forEach(link => {
        const match = !q || link.textContent.toLowerCase().includes(q);
        link.style.display = match ? '' : 'none';
      });
    });
    searchInput.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        searchInput.value = '';
        links.forEach(l => l.style.display = '');
      }
    });
  }


  // ── Landing page search — smooth-scroll to matching section
  const landingSearch = document.querySelector('.lnav-search .search-input');
  if (landingSearch) {
    const sectionMap = [
      ['fitness', '#fitness-section'],
      ['health',  '#health-section'],
      ['contact', '#contact-section'],
      ['wellness','#wellness-section'],
      ['nutrition','#features'],
      ['about',   '#about'],
    ];
    const doSearch = () => {
      const q = landingSearch.value.toLowerCase();
      if (!q) return;
      for (const [key, id] of sectionMap) {
        if (q.includes(key)) {
          const el = document.querySelector(id);
          if (el) { el.scrollIntoView({ behavior: 'smooth' }); landingSearch.blur(); return; }
        }
      }
      // Nothing matched — scroll to top and clear (ONLY on landing page)
      window.scrollTo({ top: 0, behavior: 'smooth' });
    };
    landingSearch.addEventListener('keydown', e => {
      if (e.key === 'Enter') doSearch();
    });
    const searchBtn = document.querySelector('.lnav-search .search-icon');
    if (searchBtn) searchBtn.style.cursor = 'pointer';
    searchBtn?.parentElement?.addEventListener('click', doSearch);
  }


  // ── Auto-expand textarea ──────────────────────────────────
  document.querySelectorAll('textarea').forEach(el => {
    el.addEventListener('input', function () {
      this.style.height = 'auto';
      this.style.height = Math.min(this.scrollHeight, 180) + 'px';
    });
  });

  // ── Auto-open date/time picker on clicking anywhere in input ──
  document.addEventListener('click', (e) => {
    if (e.target.matches('input[type="date"], input[type="time"]')) {
      try {
        e.target.showPicker();
      } catch (err) {
        console.warn('showPicker not supported:', err);
      }
    }
  });

});