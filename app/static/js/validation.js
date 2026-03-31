// validation.js — EduTrack
// Validation côté client des formulaires (double validation JS+Python)

/**
 * Validation temps réel du formulaire de saisie de note.
 * Contrôles : élève requis, matière requise, note 0-20, date non future.
 *
 * @param {string} formId - ID du formulaire à valider
 */
function validerFormNote(formId) {
    var form = document.getElementById(formId);
    if (!form) return;

    var champEleve   = form.querySelector('[name="id_eleve"]');
    var champMatiere = form.querySelector('[name="id_matiere"]');
    var champValeur  = form.querySelector('[name="valeur"]');
    var champDate    = form.querySelector('[name="date"]');
    var hintValeur   = document.getElementById('hint-valeur');
    var hintDate     = document.getElementById('hint-date');

    function setFieldState(champ, ok, hint, msg) {
        if (!champ) return;
        champ.style.borderColor = ok ? (champ.value ? 'var(--success)' : '') : 'var(--danger)';
        if (hint) {
            hint.textContent = msg || '';
            hint.style.color = msg ? 'var(--danger)' : '';
        }
    }

    function validerValeur() {
        if (!champValeur || !champValeur.value) {
            setFieldState(champValeur, true, hintValeur, '');
            return true;
        }
        var v = parseFloat(champValeur.value.replace(',', '.'));
        var ok = !isNaN(v) && v >= 0 && v <= 20;
        setFieldState(champValeur, ok, hintValeur, ok ? '' : 'La note doit être entre 0 et 20.');
        return ok;
    }

    function validerDate() {
        if (!champDate || !champDate.value) {
            setFieldState(champDate, true, hintDate, '');
            return true;
        }
        var today = new Date().toISOString().slice(0, 10);
        var ok = champDate.value <= today;
        setFieldState(champDate, ok, hintDate, ok ? '' : 'La date ne peut pas être dans le futur.');
        return ok;
    }

    if (champValeur) {
        champValeur.addEventListener('input', validerValeur);
        champValeur.addEventListener('blur',  validerValeur);
    }
    if (champDate) {
        champDate.addEventListener('change', validerDate);
        champDate.addEventListener('blur',   validerDate);
    }

    // Réinitialise la bordure rouge des selects au changement
    if (champEleve)   champEleve.addEventListener('change',   function() { this.style.borderColor = this.value ? 'var(--success)' : ''; });
    if (champMatiere) champMatiere.addEventListener('change', function() { this.style.borderColor = this.value ? 'var(--success)' : ''; });

    // Garde à la soumission
    form.addEventListener('submit', function(e) {
        var valide = true;

        if (champEleve && !champEleve.value) {
            champEleve.style.borderColor = 'var(--danger)';
            valide = false;
        }
        if (champMatiere && !champMatiere.value && !champMatiere.disabled) {
            champMatiere.style.borderColor = 'var(--danger)';
            valide = false;
        }
        if (champValeur) {
            if (!champValeur.value) {
                setFieldState(champValeur, false, hintValeur, 'La note est obligatoire.');
                valide = false;
            } else if (!validerValeur()) {
                valide = false;
            }
        }
        if (champDate) {
            if (!champDate.value) {
                setFieldState(champDate, false, hintDate, 'La date est obligatoire.');
                valide = false;
            } else if (!validerDate()) {
                valide = false;
            }
        }

        if (!valide) {
            e.preventDefault();
            var premier = form.querySelector('select[style*="var(--danger)"], input[style*="var(--danger)"]');
            if (premier) premier.focus();
        }
    });
}

/**
 * Active la validation inline sur un formulaire élève.
 * Affiche des messages d'aide en temps réel sous chaque champ.
 *
 * @param {string} formId   - ID du formulaire à valider
 * @param {Object} regles   - Règles : { nomChamp: { min, required, hint } }
 */
function validationFormEleve(formId, regles) {
    var form = document.getElementById(formId);
    if (!form) return;

    Object.keys(regles).forEach(function(nomChamp) {
        var champ = form.querySelector('[name="' + nomChamp + '"]');
        if (!champ) return;

        var regle = regles[nomChamp];
        var hintEl = regle.hint ? document.getElementById(regle.hint) : null;

        function valider() {
            var val = champ.value.trim();
            var ok  = true;
            var msg = '';

            if (regle.required && !val) {
                ok  = false;
                msg = 'Ce champ est obligatoire.';
            } else if (regle.min && val.length > 0 && val.length < regle.min) {
                ok  = false;
                msg = 'Minimum ' + regle.min + ' caractères.';
            }

            // Style visuel du champ
            champ.style.borderColor = ok ? '' : 'var(--danger)';
            if (val.length > 0 && ok) {
                champ.style.borderColor = 'var(--success)';
            }

            // Message d'aide sous le champ
            if (hintEl) {
                hintEl.textContent = msg;
                hintEl.style.color = msg ? 'var(--danger)' : '';
            }

            return ok;
        }

        champ.addEventListener('blur',  valider);
        champ.addEventListener('input', valider);
    });

    // Validation globale à la soumission
    form.addEventListener('submit', function(e) {
        var valide = true;
        Object.keys(regles).forEach(function(nomChamp) {
            var champ = form.querySelector('[name="' + nomChamp + '"]');
            if (!champ) return;
            var val = champ.value.trim();
            var regle = regles[nomChamp];
            if ((regle.required && !val) || (regle.min && val.length > 0 && val.length < regle.min)) {
                valide = false;
                champ.style.borderColor = 'var(--danger)';
                champ.focus();
            }
        });
        if (!valide) e.preventDefault();
    });
}
