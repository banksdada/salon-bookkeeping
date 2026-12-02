// Filters the help guide on this page. Searches that find nothing are reported without the account.
(function () {
    var input = document.getElementById('help-search');
    if (!input) {
        return;
    }
    var noMatches = document.getElementById('help-no-matches');
    var missUrl = input.getAttribute('data-url');
    var csrfField = document.querySelector('[name=csrfmiddlewaretoken]');
    var missTimer = null;

    // Sends only searches that found nothing, after the person pauses typing.
    function reportMiss(query) {
        if (!missUrl || !csrfField) {
            return;
        }
        var body = new URLSearchParams();
        body.append('q', query);
        body.append('csrfmiddlewaretoken', csrfField.value);
        fetch(missUrl, { method: 'POST', body: body, credentials: 'same-origin' });
    }
    var sections = Array.prototype.slice.call(document.querySelectorAll('section.mb-4'))
        .filter(function (section) { return section.id !== 'help-search-section'; });

    function applyFilter() {
        var query = input.value.trim().toLowerCase();
        var shownCards = 0;

        sections.forEach(function (section) {
            var sectionHasMatch = false;
            Array.prototype.slice.call(section.querySelectorAll('.card')).forEach(function (card) {
                var match = query === '' || card.textContent.toLowerCase().indexOf(query) !== -1;
                card.classList.toggle('d-none', !match);
                if (match) {
                    sectionHasMatch = true;
                    shownCards += 1;
                }
            });
            section.classList.toggle('d-none', !sectionHasMatch);
        });

        noMatches.classList.toggle('d-none', shownCards > 0);

        clearTimeout(missTimer);
        if (query !== '' && shownCards === 0) {
            missTimer = setTimeout(function () { reportMiss(query); }, 1500);
        }
    }

    input.addEventListener('input', applyFilter);
})();
