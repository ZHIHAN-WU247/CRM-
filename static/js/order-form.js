const serviceFeeInput = document.querySelector("#service_fee");
const costAmountInput = document.querySelector("#cost_amount");
const profitOutput = document.querySelector("#estimated-profit");

if (serviceFeeInput && costAmountInput && profitOutput) {
    const updateProfit = () => {
        const serviceFee = Number.parseFloat(serviceFeeInput.value || "0");
        const costAmount = Number.parseFloat(costAmountInput.value || "0");
        const profit = serviceFee - costAmount;

        if (!Number.isFinite(profit)) {
            profitOutput.textContent = "—";
            profitOutput.classList.remove("is-negative");
            return;
        }

        profitOutput.textContent = profit.toFixed(2);
        profitOutput.classList.toggle("is-negative", profit < 0);
    };

    serviceFeeInput.addEventListener("input", updateProfit);
    costAmountInput.addEventListener("input", updateProfit);
    updateProfit();
}
