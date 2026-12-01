# Project rules

## Help page must cover every feature

Every time a feature is added or changed for users, update the help page
(`templates/authenticated/help.html`) in the same change, with a plain-language
section in the same style as the existing ones: a heading, then numbered steps
written for a beginner. Add a test in `apps/frontend/test_help_guide.py` that
checks the new heading appears on the page. A feature is not finished until its
help section is in place and tested.
