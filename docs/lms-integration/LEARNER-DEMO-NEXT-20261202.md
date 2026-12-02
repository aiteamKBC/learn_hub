# Learner demo follow-up (requested 2 December 2026)

Priority: finish the Bunny-qualified admin checklist first, as explicitly requested.
The user identified the current preview as too similar to admin view. Existing
stateless question checking does not complete this new learner-demo requirement.

After admin acceptance:
- Make learner preview visually and behaviourally distinct from admin review.
- Offer a demo Start quiz, answer controls, Submit answers and a clear submitted
  result/pass state, without real attempts, progress or token debits.
- Reuse actual Source curriculum quiz time limits and activity timing rules. Show
  the timer counting during the relevant learner action, with start/finish/pause
  behaviour derived from the existing implementation rather than guessed policy.
- Show demo completion/submission for readings, videos and supporting activities.
- Inspect the existing timing-to-minutes/token architecture before connecting any
  future pricing calculation. No real charge or new token rate is authorised here.
- Keep the LMS read-only and existing student attempts/evidence unchanged.
- Test the complete demo interaction and its isolation from real learner history.

This follow-up is recorded, not yet implemented or claimed complete. The existing
admin preview and saved duration estimates are not a running learner timer.
