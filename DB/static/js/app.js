(function () {
    const toastTrigger = document.querySelectorAll('[data-toast]');
    toastTrigger.forEach(trigger => {
        trigger.addEventListener('click', () => {
            const toastEl = document.getElementById(trigger.dataset.toast);
            if (toastEl) {
                const toast = new bootstrap.Toast(toastEl);
                toast.show();
            }
        });
    });

    const autoSubmitForms = document.querySelectorAll('[data-auto-submit]');
    autoSubmitForms.forEach(form => {
        form.querySelectorAll('select').forEach(select => {
            select.addEventListener('change', () => form.submit());
        });
    });

    const liveRefreshTargets = document.querySelectorAll('[data-refresh-url]');
    liveRefreshTargets.forEach(target => {
        const url = target.dataset.refreshUrl;
        const interval = target.dataset.refreshInterval ? parseInt(target.dataset.refreshInterval, 10) : 15000;
        if (!url) { return; }
        setInterval(() => {
            fetch(url, {headers: {'X-Requested-With': 'XMLHttpRequest'}})
                .then(resp => resp.ok ? resp.text() : Promise.reject())
                .then(html => {
                    target.innerHTML = html;
                })
                .catch(() => console.warn('Refresh failed for', url));
        }, interval);
    });

    const forms = document.querySelectorAll('form.needs-validation');
    Array.from(forms).forEach(form => {
        form.addEventListener('submit', event => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        }, false);
    });
})();
