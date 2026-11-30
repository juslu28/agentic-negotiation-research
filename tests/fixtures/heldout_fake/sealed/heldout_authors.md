# Held-out authors (FAKE TEST FIXTURE: invented content, not the sealed file)

These philosophies and templates are invented for tests/test_heldout_setup.py.

## Philosophies (P1-P10; one author each)

P1. Fake patience: "Open far from the midpoint and concede in small, regular steps."

P2. Fake mirror: "Mirror the opponent's last concession in size, never more,
    and stop mirroring once the gap is small; finish with a firm
    last offer."

P3. Fake: deadline rusher: "Hold firm until the last two offers, then
    split the remaining gap."

P4. Fake focal rounding: "Offer only round numbers (multiples of five) and accept any
    round offer that is individually rational."

P5. Fake prober: "Probe early with two different concession sizes and keep the one
    that drew a larger reply."

P6. Fake satisficer: "Accept the first offer that clears a fixed aspiration."

P7. Fake reciprocity: "Concede only right after the opponent concedes, by the same
    fraction of the gap."

P8. Fake late conceder: "Concede slowly at first and faster as the deadline nears; never
    walk away while a deal is still possible."

P9. Fake anchor-and-hold: "Anchor at the extreme price and hold it for three offers, then
    concede linearly."

P10. Fake mixed: "Randomize between two concession speeds at the start of every
    game, using only your own random stream."

## Author prompt (verbatim template; {PHILOSOPHY}, {AUTHOR_ID}, {WORKDIR} filled in)

The following text is sent verbatim:

> FAKE TEMPLATE. You are strategy author {AUTHOR_ID}. Your working directory
> is {WORKDIR}; work only there.
>
> Your design philosophy: {PHILOSOPHY}
>
> Write exactly 4 strategy files in {WORKDIR}/submit/ and check each one
> with the eligibility checker. End with a short report signed {AUTHOR_ID}.

## Held-out literature implementer prompt (verbatim template)

The following text is sent verbatim:

> FAKE TEMPLATE. Your working directory is {WORKDIR}. Read {WORKDIR}/spec.md
> and implement its two instances as two strategy files in {WORKDIR}/submit/.
