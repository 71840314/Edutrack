// main.js — EduTrack

document.addEventListener('DOMContentLoaded', function () {

    // ── auto-dismiss flash ────────────────────────────────────────────────────
    document.querySelectorAll('.flash').forEach(function (el) {
        setTimeout(function () {
            el.style.transition = 'opacity .35s, transform .35s';
            el.style.opacity = '0';
            el.style.transform = 'translateY(-6px)';
            setTimeout(function () { el.remove(); }, 380);
        }, 4000);
    });

    // ── sidebar collapse ──────────────────────────────────────────────────────
    var sidebar     = document.getElementById('sidebar');
    var toggleBtn   = document.getElementById('sidebar-toggle');
    var iconCollapse = document.getElementById('toggle-icon-collapse');
    var iconExpand   = document.getElementById('toggle-icon-expand');

    function setSidebarCollapsed(collapsed) {
        if (collapsed) {
            sidebar.classList.add('collapsed');
            iconCollapse.style.display = 'none';
            iconExpand.style.display   = '';
            if (toggleBtn) toggleBtn.title = 'Agrandir';
        } else {
            sidebar.classList.remove('collapsed');
            iconCollapse.style.display = '';
            iconExpand.style.display   = 'none';
            if (toggleBtn) toggleBtn.title = 'Réduire';
        }
        localStorage.setItem('edu-sidebar', collapsed ? '1' : '0');
    }

    // restaure l'état au chargement
    setSidebarCollapsed(localStorage.getItem('edu-sidebar') === '1');

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            setSidebarCollapsed(!sidebar.classList.contains('collapsed'));
        });
    }

    // ── dark / light mode ─────────────────────────────────────────────────────
    var themeToggle = document.getElementById('theme-toggle');

    function setTheme(dark) {
        var theme = dark ? 'dark' : 'light';
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('edu-theme', theme);
        // met à jour les couleurs Chart.js si des charts sont présents
        if (window.Chart) {
            Chart.defaults.color = dark ? '#64748B' : '#9CA3AF';
            Chart.defaults.borderColor = dark ? '#1E293B' : '#E5E7EB';
        }
    }

    // applique le thème sauvegardé (l'anti-flash dans <head> l'a déjà fait visuellement)
    var savedTheme = localStorage.getItem('edu-theme') || 'light';
    setTheme(savedTheme === 'dark');

    if (themeToggle) {
        themeToggle.addEventListener('click', function () {
            var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
            setTheme(!isDark);
        });
    }

    // ── modal confirmation archivage ──────────────────────────────────────────
    var modal      = document.getElementById('confirm-modal');
    var modalTitle = document.getElementById('modal-title');
    var modalBody  = document.getElementById('modal-body');
    var modalOk    = document.getElementById('modal-confirm');
    var modalCancel = document.getElementById('modal-cancel');
    var pendingForm = null;

    window.showArchiveModal = function (form, name) {
        pendingForm = form;
        modalTitle.textContent = 'Archiver ' + name + ' ?';
        modalBody.textContent  = name + ' sera archivé(e) et retiré(e) des statistiques actives. Cette action est réversible.';
        modal.classList.add('open');
    };

    function closeModal() {
        modal.classList.remove('open');
        pendingForm = null;
    }

    if (modalOk) {
        modalOk.addEventListener('click', function () {
            if (pendingForm) pendingForm.submit();
            closeModal();
        });
    }

    if (modalCancel) modalCancel.addEventListener('click', closeModal);

    if (modal) {
        modal.addEventListener('click', function (e) {
            if (e.target === modal) closeModal();
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') closeModal();
    });

    // ── ripple on buttons ─────────────────────────────────────────────────────
    document.querySelectorAll('.btn-primary, .btn-secondary, .btn-danger').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            var r = document.createElement('span');
            r.className = 'ripple';
            var rect = this.getBoundingClientRect();
            r.style.left = (e.clientX - rect.left) + 'px';
            r.style.top  = (e.clientY - rect.top)  + 'px';
            this.appendChild(r);
            setTimeout(function () { r.remove(); }, 650);
        });
    });

    // ── animated counter for kpi values ──────────────────────────────────────
    document.querySelectorAll('.kpi-value').forEach(function (el) {
        var raw    = el.textContent.trim();
        var num    = parseFloat(raw.replace(/[^0-9.]/g, ''));
        if (isNaN(num) || num === 0) return;

        var isFloat = raw.indexOf('.') !== -1;
        var suffix  = raw.replace(/[0-9.]/g, '');
        var dur = 650, start = null;

        el.textContent = isFloat ? '0.0' + suffix : '0' + suffix;

        function step(ts) {
            if (!start) start = ts;
            var p = Math.min((ts - start) / dur, 1);
            var e = 1 - Math.pow(1 - p, 3);
            el.textContent = isFloat
                ? (e * num).toFixed(1) + suffix
                : Math.round(e * num) + suffix;
            if (p < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    });

    // ── progress bars fill from 0 ─────────────────────────────────────────────
    document.querySelectorAll('.progress-bar').forEach(function (bar) {
        var target = bar.style.width;
        bar.style.width = '0';
        setTimeout(function () { bar.style.width = target; }, 100);
    });

    // ── table rows staggered entrance ─────────────────────────────────────────
    document.querySelectorAll('.data-table tbody tr').forEach(function (tr, i) {
        tr.style.opacity = '0';
        tr.style.transform = 'translateY(6px)';
        tr.style.transition = 'opacity .2s ease, transform .2s ease';
        setTimeout(function () {
            tr.style.opacity   = '1';
            tr.style.transform = 'translateY(0)';
        }, 60 + i * 25);
    });

});
