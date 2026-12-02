# Learner demo verification, 2 December 2026

Implemented locally; not yet claimed deployed. The admin preview now offers a
distinct learner mode: Start quiz, real Source time limit, selectable answers,
Submit, result/pass state and a clean retake. Expiration submits exactly once.
Reading/response demonstrations offer start/pause/finish and a local submission
state. Actual Source audio and Bunny playback start and pause the preview timer;
the Player.js ready handshake also handles playback beginning while it loads.

Five real-Source quiz/reading/response browser checks and two actual media playback
checks pass. They assert no learner attempt, progress, evidence upload or token
debit. Existing authoritative quiz limits are used; no new charge/rate is invented.
Admin mode, hidden activities, unsaved edits, phone/dark layout and lazy requests
remain covered by the 13-check admin browser journey. The next gate is the paired
Source/LearnHub release and observed HTTPS acceptance.
