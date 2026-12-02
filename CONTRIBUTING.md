# Contributing

Use a Debian 13 test environment and an independent recovery console for session or service changes. Describe the hardware, package versions, reproduction steps and the observed results. Remove usernames, network addresses, tokens, passwords, browser profiles and dashboard data from reports and screenshots.

Run `python3 -B -m unittest discover -s tests` and check changed shell and JavaScript files. For installer changes, review the simulated APT transaction and test installation, a second run and rollback on a disposable target. For runtime changes, verify the Chromium sandbox, authenticated session and remote access. Submit focused changes under the repository's MIT terms.
