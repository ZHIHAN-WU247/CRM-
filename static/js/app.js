document.querySelectorAll("[data-alert]").forEach((alert) => {
    const closeButton = alert.querySelector("[data-alert-close]");
    const closeAlert = () => {
        alert.classList.add("is-hiding");
        window.setTimeout(() => alert.remove(), 180);
    };

    closeButton?.addEventListener("click", closeAlert);
    window.setTimeout(closeAlert, 4500);
});

document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
});
