fetch("/effectificienty/data")
    .then(res => res.json())
    .then(data => {
        const labels = data.map(item => item.timestamp);
        const scores = data.map(item => item.score);

        new Chart(document.getElementById('progressChart'), {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Effectificienty Progression',
                    data: scores,
                    fill: false,
                    borderColor: 'rgb(0, 255, 255)',
                    tension: 0.1,
                    pointRadius: 5.1, // larger score dots
                    pointHoverRadius: 8, // larger on hover
                    pointBackgroundColor: 'cyan',
                    pointBorderColor: 'cyan'
                }]
            },
            options: {
                plugins: {
                    legend: {
                        labels: {
                            color: 'cyan',
                            font: {
                                size: 16 // larger legend font
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: 'Date',
                            color: 'cyan',
                            font: { size: 16 }
                        },
                        ticks: {
                            color: 'cyan',
                            font: { size: 14 }
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Score',
                            color: 'cyan',
                            font: { size: 16 }
                        },
                        ticks: {
                            color: 'cyan',
                            font: { size: 14 }
                        }
                    }
                }
            }
        });
    });
