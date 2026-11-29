# Data and software scoping: human bargaining data for AI negotiation delegates

Stage 1(c) of `research/plan.md`. Audit date: 2026-11-29. The network goes through the session's egress proxy. Every "tried" statement below is a real request made from this session. Scratch downloads were put in `data/scoping_tmp/` (to be deleted). Nothing was committed, and no raw data is reproduced here beyond a few short quoted fragments.

## 1. Bottom line

- **CraigslistBargain** is the only public, easy-to-get corpus of human buyer–seller haggling over everyday items that has prices, private targets, outcomes, and text. It downloads freely (6,682 dialogues), and it is the right base for both opponent calibration and the language mapping. It has **no data license** and **no participant IDs**. Its dialogue acts come from a noisy rule-based parser, and the stakes are role-play.
- **eBay Best Offer** (Backus et al. 2020, hosted by NBER) is the best **real-money** check on first offers, counters, and acceptance. It is public and downloadable (about 5.9 GB zipped). It has no text, and the protocol is fixed (up to 3 offers per side).
- **Language of Bargaining** (Heddaya et al. 2023) is a small incentivized lab dataset (230 numeric-only and 178 spoken negotiations). Its annotations (firm/soft, external incentive) match the "final offer" and "another buyer" claims we care about. It is gated, under CC BY-NC-SA 4.0 plus a separate agreement, so the owner must accept the terms personally.
- **Deal or No Deal** and **CaSiNo** are multi-issue item splits, not price bargaining. They are useful only as secondary sources for persuasion and claim language.
- **Software.** NegMAS (AGPL-3.0) and the Python re-implementations of 141 ANAC agents (AGPL-3.0) are free and pip-installable. Original GENIUS is GPL-3.0. The TU Delft hosts for GENIUS and GeniusWeb were **unreachable** from this session.

## 2. Access log

| Host / resource | Result |
|---|---|
| `huggingface.co` API and files | OK |
| `worksheets.codalab.org` (CraigslistBargain raw JSON) | OK |
| `github.com` web/API | **403 from the session's GitHub policy** ("access to this repository is not enabled for this session"). However, `git clone` of public repos and `raw.githubusercontent.com` both work. |
| `nber.org/bargaining/*` (eBay data) | OK (byte-range test of the threads file succeeded) |
| `dataverse.harvard.edu` search API | OK |
| `www.openicpsr.org` project pages | **403** |
| `ii.tudelft.nl/genius` | 503 or connection reset |
| `tracinsy.ewi.tudelft.nl` (GeniusWeb) | connection reset ("tunnel closed mid-exchange") |
| `pypi.org` | OK |
| Google Drive folder (DialoGraph processed data) | 404 |

## 3. CraigslistBargain (He, Chen, Balakrishnan & Liang, EMNLP 2018)

**What it is.** These are human–human chats collected on Amazon Mechanical Turk in June–July 2017 (timestamps 2017-06-01 to 2017-07-19). One worker is the buyer and one is the seller of an item scraped from sfbay.craigslist.org. Categories: furniture 1,716, housing 1,365, bike 1,161, car 898, electronics 867, phone 675. Both sides see the listing (title, description, photos, listing price). Each side also sees a private **target**:
- The seller's target always equals the listing price (verified: 100%).
- The buyer's target is a fraction of the listing price. Most are 0.5, 0.7 or 0.9 of listing, as the paper describes. About 26% of dialogues use 0.6, 0.76 or 0.92 instead, which the paper does not mention.

Reservation prices (`Bottomline`) are `null` for both roles in every dialogue. Free chat ends with a structured `offer` (price, plus a "sides" text field) that the other party accepts or rejects; either side may also `quit`.

**Size.** 5,247 train, 597 dev and 838 test dialogues: 6,682 in total. They cover 4,072 scenarios and 1,402 distinct Craigslist posts. The splits are disjoint by post (0 posts shared, verified). All 6,682 are human–human.

**Programmatic access.**
- The HF dataset `stanfordnlp/craigslist_bargains` (the old id `craigslist_bargains` redirects there) is only a **loading script**. The HF viewer is disabled for that reason. Recent `datasets` releases (4.x) no longer run loading scripts.
- The script points to three CodaLab bundles, and those download directly (about 25 MB in total):
  ```
  https://worksheets.codalab.org/rest/bundles/0xd34bbbc5fb3b4fccbd19e10756ca8dd7/contents/blob/parsed.json  # train
  https://worksheets.codalab.org/rest/bundles/0x15c4160b43d44ee3a8386cca98da138c/contents/blob/parsed.json  # dev
  https://worksheets.codalab.org/rest/bundles/0x54d325bbcfb2463583995725ed8ca42b/contents/blob/             # test
  ```
- Download from these URLs, not through the HF loader. The loader **drops the `outcome` field** and replaces missing values with `-1` or `""`.
- The CoCoA code (`git clone https://github.com/stanfordnlp/cocoa`) holds the scraper, the rule-based parser (`craigslistbargain/model/parser.py`) and the template extractor. It is written for Python 2.7 and PyTorch 0.4.

**Fields.**
- `scenario.kbs[i].personal` holds Role, Target and Bottomline. `scenario.kbs[i].item` holds Category, Title, Description, Images and Price.
- `events[]` holds `agent`, `action` (message, offer, accept, reject, quit), `data` (text or offer), timestamps, and, in train and dev only, `metadata` = {intent, price}.
- `outcome` = {reward (1 = deal), offer}.

**Annotations.**
- **Coarse dialogue acts exist, but only in train and dev, and they are machine-generated.** A rule-based parser produced them; they are not human labels. The message-level inventory is intro, init-price, counter-price, insist, vague-price, inquiry, inform, agree, disagree and unknown. Structured events add offer, accept, reject and quit.
- The **test split has no acts.**
- 22% of parsed messages are `unknown`. Another 10% have **no metadata at all**, even when they contain a price ("im on a budget so i could do 1850").
- No human "strategy" labels ship with the data. Zhou et al. (2019) and DialoGraph (Joshi et al., ICLR 2021) produced regex- and classifier-based strategy tags (e.g., propose, hedge, talk about family, certainty words). DialoGraph's code is Apache-2.0, but its processed-data Google Drive link returned 404.

**License and terms.**
- The data has **no license**: HF says `license: unknown`, the CodaLab bundle has `license: None`, and the dataset card says "More Information Needed".
- The CoCoA *code* is MIT (© 2022 Stanford NLP).
- Item descriptions and photos are scraped Craigslist content, with their own copyright and terms questions.
- **Practical reading** (not legal advice):
  - Publishing **aggregate statistics** and models fitted to them, with citation, is ordinary scholarly use and is fine.
  - Do **not** commit the raw JSON, listing text or images to our repository. Keep a download script instead.
  - In the public demo, use our own templates or short quoted fragments with attribution, not bulk verbatim utterances.

### 3.1 Descriptives (computed in this session; code in the Appendix)

"Listing" means the listing price. All price figures are ratios, so units cancel. First-offer statistics use the parser's prices (train + dev, n = 5,844).

| Quantity | Result |
|---|---|
| Dialogues; share ending in an accepted offer | 6,682; **74.9%** (train 74.6%, dev 75.5%, test 76.1%) |
| Non-deal endings | final offer rejected 463 (6.9%); quit 579 (8.7%); no formal outcome (chat abandoned) 635 (9.5%) |
| Deal rate by buyer target / listing | 0.5 → 69.1%; 0.6 → 69.1%; 0.7 → 75.1%; 0.8 → 74.8%; 0.9 → 80.4% |
| Who names a price first | buyer 2,602 (60%), seller 1,763 (40%) of dialogues with a parsed price |
| Buyer's first offer / listing (buyer-opened) | mean 0.68; p10 0.46, p25 0.53, **median 0.70**, p75 0.83, p90 0.90 |
| Buyer's first offer vs own target | exactly at target 34%; below target 44%; above target 22% |
| Seller's first counter / listing (after buyer opened) | mean 0.89; p10 0.71, p25 0.80, **median 0.89**, p75 0.96, p90 1.00; 13.9% counter at exactly the listing price |
| Parsed price proposals per side | buyer: 0 → 31%, 1 → 38%, 2 → 25%, 3+ → 7%; seller: similar |
| Concession step (change / listing, non-zero) | buyer median 0.10 (IQR 0.05–0.17); seller median 0.10 (IQR 0.06–0.20); heavy seller tail partly due to parser errors |
| Final price / listing (deals, n = 5,005) | mean 0.87; p10 0.65, p25 0.75, **median 0.84**, p75 0.90, p90 0.95; 1.3% above listing |
| Final price / buyer target | mean 1.25; p25 1.00, **median 1.07**, p75 1.29, p90 1.55; 20% of deals beat the buyer's target |
| Normalized final price, (p − buyer target)/(listing − buyer target) | median 0.26, mean 0.36 (0 = buyer's target, 1 = listing) |
| Messages per dialogue | mean 7.4, median 7, p10 2, p90 12 (structured events: median 9) |

**Dialogue-act frequencies** (train + dev, 43,104 messages):

| Act | Share |
|---|---|
| unknown | 22.0% |
| counter-price | 18.7% |
| inquiry | 12.1% |
| init-price | 10.5% |
| no label | 10.0% |
| intro | 9.7% |
| inform | 5.7% |
| disagree | 4.9% |
| agree | 4.5% |
| insist | 1.0% |
| vague-price | 1.0% |

Structured events (train split only): offer 4,519, accept 3,929, quit 485, reject 365.

**Claim keywords** (49,362 messages, all splits; regular expressions are case-insensitive):

| Claim | Messages | Dialogues with ≥1 | Who says it |
|---|---|---|---|
| "final" | 0.46% | 3.2% | seller 124 / buyer 102 |
| "lowest / highest / bottom / best I can" | 1.45% | 9.7% | seller 478 / buyer 240 |
| "firm" | 0.27% | 1.9% | seller 84 / buyer 50 |
| "another/other buyer/offer/people…" (broad) | 0.28% | 2.0% | seller 96 / buyer 43 |
| outside-option assertion (strict) | 0.09% | 0.7% | seller 38 / buyer 7 |
| "cash" | 2.79% | 16.7% | buyer 1,004 / seller 374 |
| "budget / afford" | 1.95% | 12.4% | buyer 853 / seller 110 |
| "walk away / no deal / take it or leave it" | 0.12% | 0.9% | seller 37 / buyer 22 |

In 20-item spot checks, the broad outside-option pattern was about 50% precise. Its false positives included "are you willing to make another offer?" and "the other person was disconnected". The strict pattern was about 70% precise. So the true rate of "I have another buyer" claims is roughly **1–2% of dialogues**. These claims are rare, and sellers make them most. "Cash" and "budget" appeals are far more common, and buyers make them.

**What the descriptives imply for opponent models.**
- Openings anchor on the buyer's private target.
- A typical human buyer opens near 0.70 of listing, the seller counters near 0.89, and both concede in steps of about 10% of listing over 1–2 rounds.
- Deals close near 0.84 of listing, closer to the buyer's target than to the listing price.
- One in four dialogues ends without a deal. Deal rates rise with the buyer's target.

### 3.2 Data-quality caveats

1. **The stakes are role-play.** No real money changes hands for the item. AMT pay may have included completion or performance components; check the paper's appendix before relying on it. Effort and seriousness vary (5% of dialogues have one message or fewer).
2. **Only the buyer has a private value, and it does not bind.** Neither side has a reservation price, so 20% of buyers "beat" their target with no penalty and buyers can pay above target freely. Acceptance models must not read the target as a reservation value.
3. **The acts are noisy.** The parser detects prices with heuristics. Errors include years and mileage read as prices, and seller "concessions" above 0.8 of listing. The test split is unlabeled. Do not report the acts as human annotations.
4. **No participant IDs.** Grouped validation is possible only by **Craigslist post** (1,402 groups) or by scenario. Workers likely appear in many dialogues, so leakage across groups cannot be ruled out.
5. **Listing prices are not market prices.** Housing entries are monthly rents, and car prices run into tens of thousands of dollars, so behavior may differ by category. Stratify by category or use ratios.
6. **The "sides" field** carries non-price terms ("I pick it up"). The structured offer captures price only.

## 4. Deal or No Deal (Lewis, Yarats, Dauphin, Parikh & Batra, EMNLP 2017)

- **Task.** Two AMT workers split 3 item types (books, hats, balls). Each has private values summing to 10 points. Free chat precedes a private selection, and no points are earned unless the selections agree.
- **Size.** About 5,800 dialogues (2,236 scenarios, per the paper). The repo's `train/val/test.txt` hold 12,234 perspective lines; each dialogue appears from both sides. About 22% of train lines end with `<disagree>`, `<no_agreement>` or `<disconnect>`.
- **Download (tried, works).** `raw.githubusercontent.com/facebookresearch/end-to-end-negotiator/master/src/data/negotiate/{train,val,test}.txt`. HF `mikelewis0/deal_or_no_dialog` is a script wrapper around the same URLs.
- **License.** The repo LICENSE is **CC BY-NC 4.0**, and the HF loader's `_LICENSE` string says "CC-by-NC". However, the HF tag says `cc-by-4.0`. Treat it as **non-commercial**. That is fine for college research, but it matters if the demo is ever commercialized.
- **Fields.** Inputs (counts and values), the dialogue text, the selections, and the partner's input. There are no dialogue-act labels. There are no prices or money.
- **Use for us.** Multi-issue logrolling language only. Not suitable for calibrating price concession.

## 5. CaSiNo (Chawla et al., NAACL 2021)

- **Task.** Campsite neighbors split Food, Water and Firewood packages, with private priorities and personal arguments.
- **Size.** 1,030 dialogues (about 11.6 utterances each). 1,005 end "Accept-Deal" and 25 end "Walk-Away".
- **Download (tried, works).** `raw.githubusercontent.com/kushalchawla/CaSiNo/main/data/casino.json`; also HF `kchawla123/casino` (parquet).
- **License.** **CC BY 4.0.**
- **Fields and annotations.**
  - Each participant has demographics, SVO and Big-5 personality, a preference order, arguments, points, satisfaction, and liking of the opponent.
  - 396 dialogues carry **human strategy labels**. Counts verified: small-talk 1,054; self-need 964; promote-coordination 579; vouch-fair 439; other-need 409; elicit-pref 377; showing-empathy 254; no-need 196; uv-part 131; non-strategic 1,455.
- **Use for us.** It is not price bargaining. It is the cleanest license and the best *human-labeled* strategy taxonomy, so it can supply categories for persuasion claims and a pattern for the demo's labeling scheme. It also has participant attributes, though no persistent IDs are exposed in the parts inspected.

## 6. Other price and offer-sequence data

**eBay Best Offer (Backus, Blake, Larsen & Tadelis, QJE 2020).** NBER page: `nber.org/research/data/best-offer-sequential-bargaining`.
- **Files** (all reachable): `anon_bo_lists.csv.gz`, `anon_bo_threads.csv.gz`, `bargaining_data.zip` (5,918,427,304 bytes, holds both), `Codebook.xlsx`, and `sequential_bargaining_QJE_code.zip`.
- **Coverage.** About 98 million Best Offer listings, May 2012 – June 2013.
- **Thread fields** (verified from the codebook and the first rows): item, thread, buyer and seller IDs (anonymized); offer type (buyer initial, buyer counter, seller counter); status (accepted, declined, auto-declined, countered, expired, auto-accepted, other buyer accepted); `offr_price`; timestamps; response time; experience counts; and `any_mssg`, a flag for whether a message was attached. The message **text is not included**.
- **Listing fields.** Buy-It-Now price (the listing price), final price, the seller's hidden auto-accept and auto-decline thresholds (when set), four reference prices, condition, category, views and watchers.
- **Terms.** "Cleared for public release by eBay … available for research purposes". Users must cite the QJE paper. The page states no redistribution terms, so do not mirror the data.
- **Strengths.** Real money and everyday goods. The seller's auto-accept and auto-decline thresholds act as observed reservation proxies. Anonymized buyer and seller IDs allow grouped validation.
- **Caveats.** The protocol is a capped sequence of offers (up to 3 per side) with 48-hour expiry, not chat. The files are large, so stream them and subsample (e.g., one category). Selection: these are sellers who opted into Best Offer.

**Language of Bargaining (Heddaya, Dworkin, Tan, Voigt & Zentefis, ACL 2023).**
- **Access.** HF `ChicagoHAI/language-of-bargaining` is **gated**. Access requires name, email, affiliation and acceptance of a data license agreement hosted on Google Drive. The tag says CC BY-NC-SA 4.0.
- **Contents.** One zip with 230 alternating-numeric-offer (AO) negotiations (JSONL: role, offer, timestamp, status) and 178 spoken natural-language (NL) negotiations over a house price. The NL turns carry "Bargaining Act" annotations, with fields `Category`, `Spoken Numeric`, `Numeric`, `Firm or Soft` and `External Incentive`.
- **Strengths.** Incentivized lab subjects, and the same game is played with and without language. That makes it ideal for checking whether talk changes concession dynamics. The firm/soft and external-incentive fields are direct labels for "final offer" and "I have another buyer" claims.
- **Not done here.** I did not request access. That would mean submitting the owner's personal details and accepting a legal agreement, which is the owner's decision.

**Splitting the difference (Keniston, Larsen, Li, Prescott, Silveira & Yu).** openICPSR E198747, found via the Dataverse search API.
- Described settings: used cars, insurance claims, home sales, tariffs, a TV game show, eBay, and auto-rickshaw haggling.
- The project page returned **403** here. openICPSR needs a free login, and some settings are likely restricted.
- Contents are unverified. Worth checking by hand for the rickshaw haggling data.

**Lab experiments.**
- Camerer, Nave & Smith (2019, *Management Science*): unstructured bargaining over a pie with private information, not buyer–seller. No public data link was found.
- Dataverse search for "bilateral bargaining", "alternating offers" and "haggling" returned 11 datasets. None was a usable buyer–seller offer-sequence dataset apart from the item above.

**Job Interview (JI) corpus (Yamaguchi, Iwasa & Fujita, EACL 2021).**
- **Download (tried, works).** `raw.githubusercontent.com/gucci-j/negotiation-breakdown-detection/main/data.zip` (4.3 MB). **MIT** license.
- **Size.** 3,935 sessions: 2,500 completed, 1,296 aborted, 139 terminated.
- **Task.** Multi-issue: salary, position, company, workplace, weekly holidays, with per-worker utility weights. The data has chat comments with timestamps and proposed or accepted "solutions".
- **No dialogue-act labels** are in `data.json`; the paper's acts come from a model.
- **Privacy flag.** The file contains **raw MTurk worker IDs**. They allow participant-grouped splits, but they must never be republished.

**Not checked in depth.** NegoChat (small job-negotiation corpus), KODIS (dispute resolution), and the LLM-only arenas (NegotiationArena and similar). The arenas hold no human data, so they are useless for human calibration.

## 7. Software

| Package | License (verified) | Notes |
|---|---|---|
| **NegMAS** 0.17.0 (PyPI, 2026-11-07, Python ≥3.10) | **AGPL-3.0-or-later** (LICENSE in `yasserfarouk/negmas`) | Stacked alternating-offers mechanism; time-based Boulware, Conceder and Linear negotiators; tit-for-tat; aspiration; GENIUS XML scenario loading; a Java bridge to real GENIUS agents |
| **negmas-genius-agents** 0.3.0 | AGPL-3.0-or-later | Python re-implementations of **141 ANAC 2010–2019 GENIUS agents** (AgentK, HardHeaded, Atlas3, …). The README warns they were **AI-assisted ports that may not match the Java originals**. |
| **anl** 0.1.13 | GPL-2.0+ | ANAC Automated Negotiation League platform |
| **anl-agents** 0.2.0 | **No license declared** (no LICENSE file; no PyPI classifier) | ANL 2024–25 submissions. Fine to run locally for research; ask the authors before redistributing or modifying. |
| **negmas-llm** 0.4.3 | AGPL-3.0+ | LLM negotiators. Not usable here under the no-LLM-in-simulation rule. |
| **GENIUS** (TU Delft, Java) | GPL-3.0 (as stated by negmas-genius-agents) | Distribution includes ANAC agents. **The host was unreachable from this session.** |
| **GeniusWeb** (Java/Python) | **Unverified**: host unreachable; not on PyPI | Newer ANAC platform |
| **OpenSpiel** 2.0.2 | Apache-2.0 | Includes a DoND-style "bargaining" game; useful for equilibrium and RL baselines |
| **CoCoA** (Stanford) | MIT | CraigslistBargain parser, templates and bots. Old Python 2 stack, but the parser logic is easy to port. |

**AGPL implication.** If our simulator imports NegMAS and we serve it over a network (for example, a live demo backend), the AGPL's source-sharing duty applies. That is harmless for an open research repo; just keep the repository public. A static demo built from precomputed transcripts avoids the question entirely. Note that GENIUS and ANAC agents mostly target **multi-issue utility** domains. Use them as opponents by casting price haggling as a single-issue domain with linear utilities.

## 8. Recommendation

**For calibration, use CraigslistBargain as the primary source and eBay Best Offer as the real-stakes check.**
- From CraigslistBargain (6,682 dialogues), fit opening offers, counter offers, concession steps, acceptance and deal rates as functions of the listing price and the buyer's target. Group folds by Craigslist post and stratify by category.
- Treat CraigslistBargain's acts as noisy features. Validate the parser's prices against the structured final `offer` where both exist.
- Then cross-check against eBay Best Offer on a streamed subsample of one or two everyday categories: buyer first offer and listing price, seller counter, acceptance hazard, split-the-difference. Divergence between the two tells us how much role-play distorts behavior.
- Calibrate claim frequencies ("final", "lowest", outside option, cash, budget) from CraigslistBargain using the keyword rates above, labeled as **upper-bound keyword rates**.
- If the owner accepts its license, add Language of Bargaining as a small incentivized lab check. It also supplies human-labeled firm/soft and external-incentive claims.

**For natural-language mapping, use CraigslistBargain internally, write the published templates ourselves, and use CaSiNo for strategy categories.**
- CraigslistBargain's act space (init-price, counter-price, insist, inquiry, inform, agree, disagree, offer/accept/reject/quit) plus our claim tags is almost exactly the code-level move set our strategies need. Its 49k utterances show how each move is phrased.
- Because the data has no license, extract templates and phrase statistics **locally**. Publish **hand-written or agent-written templates** in the demo, consistent with D-001, and include at most short attributed examples.
- Use CaSiNo (CC BY 4.0, human strategy labels) for the taxonomy of persuasion claims (self-need, vouch-fair, other-need and so on). Its text may be quoted with attribution.
- Use Deal or No Deal and the JI corpus only if we add multi-issue extensions.

**Reasons.** No other free source combines everyday-item price haggling, private targets, offer sequences, outcomes and text. eBay supplies the real-money discipline that CraigslistBargain lacks. Separating "fit locally" from "publish our own templates" keeps us within unclear licensing.

## Appendix: descriptive code

Run with `python -I cb_descriptives.py data/scoping_tmp/cb_raw` after downloading the three CodaLab files (named `train_parsed.json`, `dev_parsed.json`, `test.json`). It prints aggregates only.

```python
"""Quick descriptives for CraigslistBargain (He et al. 2018).

Usage: python -I cb_descriptives.py <dir with train_parsed.json dev_parsed.json test.json>
Raw files come from the CodaLab bundles used by the HuggingFace loader.
Nothing here writes data to disk; it only prints aggregate statistics.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np

root = Path(sys.argv[1])
splits = {
    "train": json.loads((root / "train_parsed.json").read_text()),
    "dev": json.loads((root / "dev_parsed.json").read_text()),
    "test": json.loads((root / "test.json").read_text()),
}

OFFER_INTENTS = {"init-price", "counter-price", "insist"}  # utterances that propose a price
CLAIMS = {
    "final": re.compile(r"\bfinal\b", re.I),
    "lowest/highest/best I can": re.compile(r"\b(lowest|highest|bottom|best i can|best i could)\b", re.I),
    "firm": re.compile(r"\bfirm\b", re.I),
    "another buyer/offer": re.compile(
        r"\b(an?other|other|second|more) (buyers?|offers?|people|person|interested)\b"
        r"|\bsomeone else\b|\b(other|another) (one|place|seller|listing)\b",
        re.I),
    # stricter: speaker asserts an outside option ("I have another offer", "someone else is interested")
    "outside option (strict)": re.compile(
        r"\b(i|we)('ve| have|'ve got| got| already have)( got)? (an?other|other|\d+|two|three|several|more) "
        r"(other )?(buyers?|offers?|people|person|interested|listing|deal)\b"
        r"|\bsomeone else (is |who is |that is |who's |that's )?(interested|looking|offer|willing|coming)"
        r"|\bbetter (deal|offer|price) (for|at|on|from|elsewhere)\b",
        re.I),
    "cash": re.compile(r"\bcash\b", re.I),
    "budget/afford": re.compile(r"\b(budget|afford)\b", re.I),
    "walk away/deal-breaker": re.compile(r"\b(walk away|no deal|take it or leave it|deal breaker)\b", re.I),
}


def q(xs, ps=(5, 10, 25, 50, 75, 90, 95)):
    xs = np.asarray([x for x in xs if x is not None and np.isfinite(x)])
    return "n=%d mean=%.3f " % (len(xs), xs.mean()) + " ".join(
        "p%d=%.3f" % (p, np.percentile(xs, p)) for p in ps)


def roles(d):
    kbs = d["scenario"]["kbs"]
    role = {i: kb["personal"]["Role"] for i, kb in enumerate(kbs)}
    tgt = {kb["personal"]["Role"]: kb["personal"]["Target"] for kb in kbs}
    listing = kbs[0]["item"]["Price"]
    return role, tgt, listing


def is_deal(d):
    o = d.get("outcome") or {}
    return o.get("reward") == 1 and o.get("offer") is not None


all_d = [d for s in splits.values() for d in s]
parsed = splits["train"] + splits["dev"]

print("== Sizes")
for k, v in splits.items():
    print(k, len(v), "dialogues; deal share = %.3f" % mean(is_deal(d) for d in v))
print("all", len(all_d), "deal share = %.3f" % mean(is_deal(d) for d in all_d))
print("unique scenarios", len({d["scenario_uuid"] for d in all_d}),
      "unique Craigslist posts", len({d["scenario"]["post_id"] for d in all_d}))
print("posts shared across splits:",
      len({d["scenario"]["post_id"] for d in splits["train"]}
          & {d["scenario"]["post_id"] for d in splits["test"] + splits["dev"]}))
print("categories", Counter(d["scenario"]["category"] for d in all_d))

print("\n== Outcome types (all splits)")
oc = Counter()
for d in all_d:
    acts = [e["action"] for e in d["events"]]
    if is_deal(d):
        oc["deal (offer accepted)"] += 1
    elif "reject" in acts:
        oc["final offer rejected"] += 1
    elif "quit" in acts:
        oc["quit"] += 1
    else:
        oc["other / no formal outcome"] += 1
print(oc)

print("\n== Targets relative to listing price")
print("buyer target / listing:", Counter(round(roles(d)[1]["buyer"] / roles(d)[2], 2)
                                         for d in all_d if roles(d)[2] > 0).most_common(6))
print("seller target == listing:", mean(roles(d)[1]["seller"] == roles(d)[2] for d in all_d))
print("deal share by buyer target ratio:")
by = {}
for d in all_d:
    _, t, L = roles(d)
    if L > 0:
        by.setdefault(round(t["buyer"] / L, 1), []).append(is_deal(d))
for k in sorted(by):
    print("  %.1f  n=%d  deal=%.3f" % (k, len(by[k]), mean(by[k])))

print("\n== First offers (train+dev, rule-based parser prices)")
b_first, s_counter, first_mover = [], [], Counter()
for d in parsed:
    role, t, L = roles(d)
    if L <= 0:
        continue
    bf = None
    for e in d["events"]:
        if e["action"] != "message":
            continue
        m = e.get("metadata") or {}
        if m.get("intent") in OFFER_INTENTS and m.get("price"):
            r = role[e["agent"]]
            if bf is None:
                first_mover[r] += 1
                if r == "seller":
                    break  # seller opened; buyer-first stats use buyer-opened dialogues
                bf = m["price"] / L
            elif r == "seller":
                b_first.append(bf)
                s_counter.append(m["price"] / L)
                bf = "done"
                break
    if isinstance(bf, float):
        b_first.append(bf)  # buyer opened but seller never countered with a price
print("who names the first price:", first_mover)
print("buyer first offer / listing:", q(b_first))
print("  share > 1.0 (likely parser error or anchoring above list):",
      round(mean(x > 1 for x in b_first), 3))
print("seller first counter / listing:", q(s_counter))
print("  share of seller counters exactly at listing: %.3f" % mean(abs(x - 1) < 1e-9 for x in s_counter))

print("\n== Buyer opening vs private target; concession paths (train+dev)")
eq, below, nprop, steps = [], [], Counter(), {"buyer": [], "seller": []}
for d in parsed:
    role, t, L = roles(d)
    if L <= 0:
        continue
    path = {"buyer": [], "seller": []}
    for e in d["events"]:
        m = e.get("metadata") or {}
        if e["action"] == "message" and m.get("intent") in OFFER_INTENTS and m.get("price"):
            path[role[e["agent"]]].append(m["price"] / L)
    if path["buyer"]:
        bt = t["buyer"] / L
        eq.append(abs(path["buyer"][0] - bt) < 0.005)
        below.append(path["buyer"][0] < bt - 0.005)
    for r in path:
        nprop[(r, min(len(path[r]), 4))] += 1
        p = path[r]
        steps[r] += [abs(b - a) for a, b in zip(p, p[1:]) if b != a]
print("buyer opening == own target: %.3f; below target: %.3f" % (mean(eq), mean(below)))
print("parsed price proposals per side (4 = 4+):", sorted(nprop.items()))
for r in steps:
    print("%s concession step (|change|/listing), non-zero steps:" % r, q(steps[r]))

print("\n== Final price (deals, all splits)")
fl, fb, fn = [], [], []
for d in all_d:
    if not is_deal(d):
        continue
    _, t, L = roles(d)
    p = d["outcome"]["offer"]["price"]
    if L <= 0 or p is None:
        continue
    fl.append(p / L)
    fb.append(p / t["buyer"])
    if L != t["buyer"]:
        fn.append((p - t["buyer"]) / (L - t["buyer"]))  # 0 = buyer target, 1 = listing
print("final / listing:", q(fl))
print("final / buyer target:", q(fb))
print("(final - buyer target)/(listing - buyer target):", q(fn))
print("share of deals above listing: %.3f; below buyer target: %.3f"
      % (mean(x > 1 for x in fl), mean(x < 1 for x in fb)))

print("\n== Length")
msgs = [sum(e["action"] == "message" for e in d["events"]) for d in all_d]
print("messages per dialogue:", q(msgs))
print("events per dialogue (incl. offer/accept/quit):", q([len(d["events"]) for d in all_d]))

print("\n== Dialogue acts (train+dev message events)")
ic = Counter((e.get("metadata") or {}).get("intent") for d in parsed for e in d["events"]
             if e["action"] == "message")
tot = sum(ic.values())
for k, v in ic.most_common():
    print("  %-14s %6d  %.3f" % (k, v, v / tot))

print("\n== Claim keywords (all splits, message events)")
utt = [(roles(d)[0][e["agent"]], e["data"]) for d in all_d for e in d["events"]
       if e["action"] == "message" and isinstance(e["data"], str)]
print("utterances:", len(utt))
for name, rx in CLAIMS.items():
    hits = Counter(r for r, u in utt if rx.search(u))
    dial = mean(any(rx.search(e["data"]) for e in d["events"]
                    if e["action"] == "message" and isinstance(e["data"], str)) for d in all_d)
    print("  %-26s utt share=%.4f (buyer %d, seller %d); dialogues with >=1: %.3f"
          % (name, sum(hits.values()) / len(utt), hits["buyer"], hits["seller"], dial))
```
