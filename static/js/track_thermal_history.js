for (const history of document.querySelectorAll('[data-thermal-history]')) {
    const metric = history.querySelector('[data-thermal-metric]');
    const output = history.querySelector('[data-thermal-reading]');
    const points = [...history.querySelectorAll('.thermal-history-point')];
    let selected = points.at(-1);
    if (!selected) continue;

    function signed(value) {
        return Number(value) > 0 ? `+${value}` : value;
    }

    function showReading() {
        const { day, pressure, velocity, level, change, status } = selected.dataset;
        const pressureValue = Number(pressure).toFixed(5);
        const velocityValue = Number(velocity).toFixed(5);
        output.textContent = `${day} · Pressure ${pressureValue} · Velocity ${Number(velocity) > 0 ? '+' : ''}${velocityValue} · ${status} (${level}) · ${change === '' ? 'First reading' : `Level change ${signed(change)}`}`;
        points.forEach(point => point.setAttribute('aria-pressed', String(point === selected)));
    }

    function plotMetric() {
        const name = metric.selectedOptions[0].textContent;
        const values = points.map(point => Number(point.dataset[metric.value]));
        const changeRange = Math.max(1, ...values.map(Math.abs));
        const min = metric.value === 'change' ? -changeRange : metric.value === 'level' ? -3 : Math.min(0, ...values);
        const max = metric.value === 'change' ? changeRange : metric.value === 'level' ? 3 : Math.max(0, ...values);
        const scale = max - min || 1;
        const zero = -min / scale * 100;
        points.forEach((point, index) => {
            const value = values[index];
            const bar = point.firstElementChild;
            bar.style.setProperty('--bar-base', `${zero + Math.min(value, 0) / scale * 100}%`);
            bar.style.setProperty('--bar-size', `${Math.abs(value) / scale * 100}%`);
            bar.style.setProperty('--zero', `${zero}%`);
            point.dataset.negative = String(value < 0);
            const firstReading = metric.value === 'change' && point.dataset.change === '';
            const reading = metric.value === 'level' || metric.value === 'change'
                ? signed(value)
                : value.toFixed(5);
            point.dataset.noReading = String(firstReading);
            const description = `${point.dataset.day} · ${firstReading ? 'First reading' : `${name} ${reading}`}`;
            point.setAttribute('aria-label', description);
            point.title = description;
        });
    }

    for (const point of points) {
        point.addEventListener('click', () => {
            selected = point;
            showReading();
        });
    }
    metric.addEventListener('change', plotMetric);
    plotMetric();
    showReading();
}
