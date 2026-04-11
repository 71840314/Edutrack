// charts.js — EduTrack

// couleurs fixes par matière pour cohérence fiche/dashboard/PDF
const COULEURS_MATIERES = {
    'Mathématiques': { border: '#EF4444', bg: 'rgba(239,68,68,0.1)' },
    'Physique':      { border: '#3B82F6', bg: 'rgba(59,130,246,0.1)' },
    'Anglais':       { border: '#10B981', bg: 'rgba(16,185,129,0.1)' },
};

function initGraphiqueProgression(canvasId, idEleve) {
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;

    fetch('/notes/data/' + idEleve)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (!data.datasets || data.datasets.length === 0) return;

            var datasets = data.datasets.map(function(d) {
                var couleur = COULEURS_MATIERES[d.matiere] || { border: d.couleur, bg: d.couleur + '22' };
                return {
                    label: d.matiere,
                    data: d.notes.map(function(n) {
                        return { x: n.date, y: n.valeur };
                    }),
                    borderColor: couleur.border,
                    backgroundColor: couleur.bg,
                    borderWidth: 2.5,
                    pointBackgroundColor: couleur.border,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    tension: 0.35,
                    fill: false,
                };
            });

            new Chart(canvas, {
                type: 'line',
                data: { datasets: datasets },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { mode: 'index', intersect: false },
                    scales: {
                        x: {
                            type: 'time',
                            time: { unit: 'day', displayFormats: { day: 'dd/MM' } },
                            grid: { color: '#F1F5F9' },
                            ticks: { color: '#94A3B8', font: { size: 11 } },
                        },
                        y: {
                            min: 0,
                            max: 20,
                            grid: { color: '#F1F5F9' },
                            ticks: {
                                color: '#94A3B8',
                                font: { size: 11 },
                                callback: function(v) { return v + '/20'; },
                                stepSize: 4,
                            },
                        },
                    },
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: {
                                font: { size: 12, weight: '600' },
                                color: '#4A5568',
                                usePointStyle: true,
                                pointStyleWidth: 10,
                                padding: 18,
                            },
                        },
                        tooltip: {
                            backgroundColor: '#1E293B',
                            titleColor: '#94A3B8',
                            bodyColor: '#F1F5F9',
                            padding: 10,
                            callbacks: {
                                label: function(ctx) {
                                    return ' ' + ctx.dataset.label + ' : ' + ctx.parsed.y.toFixed(1) + '/20';
                                },
                            },
                        },
                        annotation: {
                            annotations: {
                                seuilDanger: {
                                    type: 'line',
                                    yMin: 10,
                                    yMax: 10,
                                    borderColor: '#EF4444',
                                    borderWidth: 1,
                                    borderDash: [5, 4],
                                    label: {
                                        display: true,
                                        content: 'Seuil 10',
                                        position: 'start',
                                        color: '#EF4444',
                                        font: { size: 10 },
                                        backgroundColor: 'transparent',
                                    },
                                },
                            },
                        },
                    },
                },
            });
        })
        .catch(function(err) {
            console.warn('Impossible de charger les données de progression :', err);
        });
}
