// Filters the help guide on this page only. No data leaves the browser.
(function () {
    var input = document.getElementById('help-search');
    if (!input) {
        return;
    }
    var noMatches = document.getElementById('help-no-matches');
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
    }

    input.addEventListener('input', applyFilter);
})();
