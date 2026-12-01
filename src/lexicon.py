"""Loughran-McDonald language scorer.

The word lists below are a LABELLED CURATED SUBSET of the
Loughran-McDonald (2011) Master Dictionary — not the full dictionary.

Attribution: Loughran, T. & McDonald, B. (2011), "When Is a Liability
Not a Liability? Textual Analysis, Dictionaries, and 10-Ks", Journal of
Finance 66(1). Full dictionary: https://sraf.nd.edu/loughranmcdonald/
(free for academic use). This subset (~700 unique words across three lists)
was hand-picked for earnings press-release language; it is suitable for
relative scoring (this release vs that release), not as a replacement
for the full LM dictionary in publishable research.

Scoring (all densities per 1,000 words):
  * negative density   — LM Negative words
  * uncertainty density — LM Uncertainty words
  * litigious density  — LM Litigious words
  * hedging ratio      — weak-modal + hedge phrases / total words
"""
from __future__ import annotations

import re

NEGATIVE = set("""abandon abandons abandoned abandonment abrupt abruptly absence absences abuse
abused abuses abusive accident accidental accidents accuse accused accuses accusations
adverse adversely adversities adversity aftermath against aggravate aggravated alarm
alarming alleged allegedly alleges allegations announce delay bankruptcy bankrupt
breach breached breaches burden burdensome cancel cancelled cancellation cancellations
carefully caution cautionary challenge challenged challenges challenging charge charges
claim claims closure closures collapse collapsed concern concerned concerns conflict
conflicts confusion consequence consequences contingency contingent correction corrections
costly crisis critical critically cut cuts damage damaged damages decline declined declines
declining decrease decreased decreases default defaults defeat defeated deficit deficits
deficiencies deficiency deficient delay delayed delays delinquent delist delisted demand
demands deterioration deteriorated difficult difficulties difficulty diminish diminished diminishes disaster disastrous disclose disclosed disclosure
discontinuance discontinued discontinue declines dispute disputed disputes disrupt
disrupted disruption disruptions distress distressed doubt doubtful downgrade downgraded
downgrades downturn downturns drop dropped drops drought erosion
error errors escalate escalated exceed fail failed failing failure failures fall fallen
falling falsely fear fears fee fees fell fines fired firing flat force forced foreclosure
forego foregoing fraud fraudulent freeze frozen goodwill impairment halt halted hamper
hampered hard hardship harm harmed headwind headwinds hinder hindered hit hurt idle
illiquid impairment impairments impede impeded impose imposed improper improperly
inability inadequate inadmissible incident incidents incompetent incorrect incorrectly
increase costs investigation investigations irregular irregularities issue issues
lack lacked lacking lag lagged lagging layoff layoffs litigation litigations loss losses
lost low lower lowered lowers miss missed misses mistake mistakes
misunderstanding misunderstandings negative negatively neglect neglected negligence
noncompliance nonpayment obstacle obstacles obsolete off omit omitted outage outages
outlook cautious penalty penalties persist persistent persistently plagiarism poor
poorly pose poses possible recall recalled recalls recession recessionary reduce reduced
reduces reductions redundancies refusal refuse refused regulatory reject rejected
reluctance reluctant reluctance remediation restate restated restatement restatements
restructure restructured restructuring risk risks risky rival rivals sacrifice
sacrifice scrutiny seasonality serious seriously setback setbacks severe severely
sharp sharply shock shocks short shortfall shortfalls shrink shrinking shut shutdown
shutdowns significant slow slowdown slowdowns slower slowly slump slumped soft softer
softness solvency strain strained strains stress stressed struggle struggled struggles
subpoena subpoenas suffer suffered suffering suspect suspended suspension suspensions
terminate terminated termination terminations threat threatened threats turmoil unable
uncertain uncertainties uncertainty underperform underperformed underperformance
unexpected unexpectedly unfavorable unfavorably unfortunate unfortunately unimpaired
unknown unknowns unlikely unpredictable unstable unanticipated uncollectible
undisclosed unemployment unexpected unrest unrest unsecured unsubstantiated unusual
unusually urgent volatile volatility vulnerable warn warned warning warnings weak
weaker weakest weakness weaknesses worsen worsened worsening write-down writedown
write-off writeoff zero""".split())

UNCERTAINTY = set("""abeyance ambiguity ambiguous anticipate anticipated anticipates anticipation
appear appeared appearing appears approximate approximately assumes assuming assumption
assumptions believe believed believes can could depend depended dependent depends
destined estimate estimated estimates estimating exposure exposures fluctuate
fluctuated fluctuates fluctuating fluctuation fluctuations hidden imprecise indefinite
indefinitely indeterminable indeterminably indeterminate infer inferred infers intend
intended intending intends intuition intuitive likely may maybe might nearing nearly
occasionally ordinarily pending pending predict predicted predicting prediction
predictions predicts preliminary presume presumed presumes presuming presumptively
probabilities probability probably random randomly reappear reappears reassess
reassessed reassesses reassessing reconsider reconsidered reconsidering reexamine
reexamined reexamines reexamining reinterpret reinterpreted reinterpretation reserve
reserves revise revised revises revising risk risks risky rumored rumors seem seemed
seemingly seems seldom seldomly sometime sometimes somewhat somewhere speculative
sporadic sporadically sudden suddenly suggest suggested suggesting suggests surprise
surprised surprises surprising surprisingly suspect suspected suspects tends tentative
tentatively uncertain uncertainties uncertainty unclear unknown unknowns unpredictable
unpredictably unpredicted unprove unproved unproven unquantifiable unquantified
unreconciled unseasonable unseasonably unsettled unstable unsure untimely variable
variables varies vary varying volatile volatility""".split())

LITIGIOUS = set("""acquit acquitted adjudication affidavit allegation allegations allege
alleged allegedly antitrust appeal appealed appeals arbitration arbitrator arrest
arrested attorney attorneys bailiff breach complaint complaints consent decree
conspiracy contempt conviction convictions convicted counterclaim court courts crime
crimes criminal culpability culpable damages decree defendant defendants defense
deposition depositions discovery dismiss dismissed dismissal dispute disputed docket
enforce enforceable enforced enforcement enjoin enjoined evidence felony felonies
fine fines fraud fraudulent guilty hearing hearings indictment indictments indicted
injunction injunctions investigation investigations investigator judgment judgments
judicial jurisdiction jury lawsuit lawsuits lawyer lawyers legal legislation liability
liabilities liable litigant litigants litigate litigated litigation litigations
litigious malpractice manslaughter mediation misdemeanor mistrial negligence negligent
offense offenses pardon parole penalty penalties perjury petition plaintiff plaintiffs
plea plead pleaded pleading precedent prejudice prejudicial prison probation procedure
proceeding proceedings prosecute prosecuted prosecution prosecutor punitive quorum
receivership regulatory rehearing restitution subpoena subpoenas sue sued sues suing
summons testify testified testimony tort torts trial trials tribunal verdict verdicts
warrant warrants witness witnesses""".split())

WEAK_MODALS = set("may might could possibly perhaps".split())
STRONG_MODALS = set("will must shall".split())
HEDGE_PHRASES = [
    "forward-looking", "forward looking", "subject to risks", "no assurance",
    "cannot assure", "can be no assurance", "may differ materially",
    "actual results may differ", "we believe", "we expect", "we anticipate",
    "we intend", "we plan to", "aim to", "seek to", "approximately",
    "preliminary", "unaudited",
]

_TOKEN = re.compile(r"[a-z][a-z\-']+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def score_text(text: str) -> dict:
    """Score one document. Returns counts, densities per 1,000 words and
    a 0-100 language stress sub-score (see index.py for how it combines)."""
    words = tokenize(text or "")
    n = len(words)
    if n == 0:
        return {"words": 0, "neg_count": 0, "unc_count": 0, "lit_count": 0,
                "neg_density": 0.0, "unc_density": 0.0, "lit_density": 0.0,
                "hedge_count": 0, "hedging_ratio": 0.0, "weak_modal": 0,
                "strong_modal": 0, "language_stress": 0.0}
    neg = sum(1 for w in words if w in NEGATIVE)
    unc = sum(1 for w in words if w in UNCERTAINTY)
    lit = sum(1 for w in words if w in LITIGIOUS)
    weak = sum(1 for w in words if w in WEAK_MODALS)
    strong = sum(1 for w in words if w in STRONG_MODALS)
    low = (text or "").lower()
    hedge = sum(low.count(p) for p in HEDGE_PHRASES)
    per = 1000.0 / n
    neg_d, unc_d, lit_d = neg * per, unc * per, lit * per
    hedging_ratio = (weak + hedge) / n
    # Language stress: densities are small numbers; caps chosen from
    # typical earnings-release ranges (neg ~2-10/1000 in bad releases,
    # unc ~5-20, lit usually <2). Published mapping — see index.py.
    lang = (0.45 * min(neg_d / 10.0, 1.0)
            + 0.30 * min(unc_d / 20.0, 1.0)
            + 0.10 * min(lit_d / 3.0, 1.0)
            + 0.15 * min(hedging_ratio / 0.02, 1.0)) * 100.0
    return {"words": n, "neg_count": neg, "unc_count": unc, "lit_count": lit,
            "neg_density": round(neg_d, 3), "unc_density": round(unc_d, 3),
            "lit_density": round(lit_d, 3), "hedge_count": hedge,
            "hedging_ratio": round(hedging_ratio, 5),
            "weak_modal": weak, "strong_modal": strong,
            "language_stress": round(lang, 2)}
