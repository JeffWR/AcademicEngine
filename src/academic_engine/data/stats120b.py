"""
stats120b.py — Real content for STATS 120B, UCI Winter 2027.

Built from winter prep completed Dec 15-16, 2026.
Source: STATS120B_BRAIN.md topic map + UCSB PSTAT 120B downloaded materials.

Structure:
  slides[0..18]  → 19 TopicItems, one per topic T01-T19  (content_type="lecture")
  problem_sets   →  5 TopicItems, UCSB HW files           (content_type="hw")
  exams          →  4 TopicItems, UCSB MTs + Final         (content_type="test")
  ─────────────────────────────────────────────────────
  Total          → 28 TopicItems → 28 CourseRows

Links and "topics" tags were checked against the text inside each PDF.
T17, T18 and T19 have no UCSB deck.

kind vocabulary used here:
  "reading"     — T01: recall / read slides
  "calculation" — T02-T03, T05-T06, T08-T09, T13-T19: plug-and-solve
  "derivation"  — T04, T10, T12: step-by-step formula construction
  "proof"       — T07, T11: formal argument required
"""

import warnings
from pathlib import Path
from academic_engine.adapters.practice_bank import parse_practice_bank, parse_recall_cards
from academic_engine.adapters.stats import StatsRawContent
from academic_engine.types import Exam

# Quarter start: TUTOR_PROTOCOL.md, "quarter starts Mon Jan 4, 2027".
STATS120B_START = "2027-01-04"

STATS120B_EXAMS = [
    # PLACEHOLDER: the course files only say "~week 5 (verify)". This is the
    # Wednesday lecture of week 5, and "covers T01-T11" (weeks 1-4) is also a
    # guess. Replace both from Canvas, then set is_placeholder=False.
    Exam(name="Midterm", date="2027-02-03",
         last_topic_id="stats120b-T11", is_placeholder=True),
    # Confirmed: 01_COURSE_DOSSIER.md, Fri Mar 19, 8:00-10:00am, cumulative.
    Exam(name="Final", date="2027-03-19"),
]

_BASE   = Path.home() / "Desktop" / "WINTER(Q2)" / "STATS120B_ProbStats2"
_SLIDES = _BASE / "sources" / "ucsb_slides"
_HW     = _BASE / "exams_practice" / "ucsb_pstat120b" / "homework"
_EXAMS  = _BASE / "exams_practice" / "ucsb_pstat120b"


def _topics(*numbers: int) -> list[str]:
    return [f"stats120b-T{n:02d}" for n in numbers]


STATS120B_CONTENT = StatsRawContent(
    course_id="stats120b",

    # ── 19 topics, one per slide entry ──────────────────────────────────────
    slides=[

        # T01 ─ 120A toolkit: Gamma section of deck 1, MGF section of deck 2a
        {
            "topic_id":   "stats120b-T01",
            "week":       1,
            "title":      "120A toolkit: distributions, MGFs, expectation rules",
            "file_path":  str(_SLIDES / "1_Conditional_Expectation_Distributions.pdf"),
            "extra_refs": [
                str(_SLIDES / "2a_Univariate_Transformations.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet1_solutions.pdf"),
            ],
            "kind":       "reading",
            "exam_weight": 3,
            "key": (
                "E[aX+b]=aE[X]+b; Var(aX+b)=a²Var(X); Var(X+Y)=VarX+VarY+2Cov; "
                "Exp(λ): mean 1/λ, var 1/λ²; Gamma(α,β): mean α/β; Poisson: mean=var=λ; "
                "Normal sums are normal; MGF M(t)=E[e^{tX}]; M_{X+Y}=M_X·M_Y for indep"
            ),
            "videos": [],
        },

        # T02 ─ Joint, conditional, total expectation / variance
        {
            "topic_id":   "stats120b-T02",
            "week":       1,
            "title":      "Joint, conditional, total expectation and variance",
            "file_path":  str(_SLIDES / "1_Conditional_Expectation_Distributions.pdf"),
            "extra_refs": [
                str(_EXAMS / "worksheets" / "Worksheet1_solutions.pdf"),
                str(_EXAMS / "Quiz1_solutions.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 2,
            "key": (
                "E[X]=E[E[X|Y]]; Var X=E[Var(X|Y)]+Var(E[X|Y]); "
                "f(x|y)=f(x,y)/f_Y(y)"
            ),
            "videos": [],
        },

        # T03 ─ Transformations
        {
            "topic_id":   "stats120b-T03",
            "week":       1,
            "title":      "Transformations of random variables",
            "file_path":  str(_SLIDES / "2a_Univariate_Transformations.pdf"),
            "extra_refs": [
                str(_SLIDES / "2b_Multivariate_Transformations.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet3_solutions.pdf"),
                str(_EXAMS / "Quiz2_solutions.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 2,
            "key": (
                "CDF method; monotone g: f_Y(y)=f_X(g⁻¹(y))|dg⁻¹/dy|; "
                "bivariate Jacobian; order statistics: f_{X(n)}(x)=nF(x)^{n-1}f(x)"
            ),
            "videos": [],
        },

        # T04 ─ Sampling distributions: normal transformations in 2b, then part 1
        {
            "topic_id":   "stats120b-T04",
            "week":       2,
            "title":      "Statistics and sampling distributions",
            "file_path":  str(_SLIDES / "2b_Multivariate_Transformations.pdf"),
            "extra_refs": [
                str(_SLIDES / "3_Estimation_part1.pdf"),
                str(_EXAMS / "Quiz2_solutions.pdf"),
            ],
            "kind":       "derivation",
            "exam_weight": 3,
            "key": (
                "X̄~N(μ,σ²/n) if iid normal; (n-1)S²/σ²~χ²_{n-1}; X̄⊥S²; "
                "(X̄-μ)/(S/√n)~t_{n-1}; χ²_k=Gamma(k/2,1/2); t_k=Z/√(χ²_k/k); "
                "F=(χ²_a/a)/(χ²_b/b); S²=(1/(n-1))Σ(Xᵢ-X̄)² unbiased"
            ),
            "videos": [
                {"title": "Chi-squared distribution (jbstatistics)",
                 "url":   "https://youtu.be/hcDb12fsbBU"},
            ],
        },

        # T05 ─ LLN, CLT, Chebyshev, delta method: LLN and CLT are in part 3
        {
            "topic_id":   "stats120b-T05",
            "week":       2,
            "title":      "Limit theorems: LLN, CLT, convergence",
            "file_path":  str(_SLIDES / "3_Estimation_part3.pdf"),
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "Markov P(X≥a)≤E[X]/a; Chebyshev P(|X-μ|≥kσ)≤1/k²; "
                "WLLN: X̄→p μ; CLT: √n(X̄-μ)/σ→d N(0,1); "
                "Delta method: √n(g(X̄)-g(μ))→d N(0,g'(μ)²σ²); Slutsky"
            ),
            "videos": [
                {"title": "CLT visual proof (3Blue1Brown)",
                 "url":   "https://youtu.be/zeJD6dqJ5lo"},
                {"title": "CLT (StatQuest)",
                 "url":   "https://youtu.be/YAlJCEDH2uY"},
                {"title": "Delta method",
                 "url":   "https://youtu.be/Tv1pEA8RngE"},
            ],
        },

        # T06 ─ Bias, variance, MSE
        {
            "topic_id":   "stats120b-T06",
            "week":       3,
            "title":      "Point estimation: bias, variance, MSE",
            "file_path":  str(_SLIDES / "3_Estimation_part1.pdf"),
            "extra_refs": [
                str(_SLIDES / "3_Estimation_part2.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet4_solutions.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "bias(θ̂)=E[θ̂]-θ; MSE=Var+bias²; "
                "efficiency=ratio of variances; SE=sd of estimator"
            ),
            "videos": [
                {"title": "MSE = Var + Bias²",
                 "url":   "https://youtu.be/UAefABgvb84"},
                {"title": "MSE decomposition proof",
                 "url":   "https://youtu.be/qmVT35gFW-Q"},
            ],
        },

        # T07 ─ Consistency
        {
            "topic_id":   "stats120b-T07",
            "week":       3,
            "title":      "Consistency",
            "file_path":  str(_SLIDES / "3_Estimation_part2.pdf"),
            "extra_refs": [
                str(_SLIDES / "3_Estimation_part3.pdf"),
            ],
            "kind":       "proof",
            "exam_weight": 2,
            "key": (
                "θ̂ₙ→p θ; sufficient: MSE→0 (bias→0 and Var→0); "
                "continuous functions of consistent estimators are consistent"
            ),
            "videos": [],
        },

        # T08 ─ Method of moments
        {
            "topic_id":   "stats120b-T08",
            "week":       3,
            "title":      "Method of moments",
            "file_path":  str(_SLIDES / "3_Estimation_part3.pdf"),
            "extra_refs": [
                str(_SLIDES / "3_Estimation_part4.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet5_solutions.pdf"),
                str(_EXAMS / "Quiz3_solutions.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "set sample moments=population moments, solve; "
                "Gamma: α̂=X̄²/σ̂², β̂=X̄/σ̂²; U(0,θ): θ̂=2X̄"
            ),
            "videos": [
                {"title": "Method of moments",
                 "url":   "https://youtu.be/OL8kf-gKcqI"},
                {"title": "MoM worked example",
                 "url":   "https://youtu.be/BQnVXoqxEY8"},
            ],
        },

        # T09 ─ Maximum likelihood estimation
        {
            "topic_id":   "stats120b-T09",
            "week":       4,
            "title":      "Maximum likelihood estimation",
            "file_path":  str(_SLIDES / "3_Estimation_part4.pdf"),
            "extra_refs": [
                str(_SLIDES / "3_Estimation_part5.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet6_solutions.pdf"),
                str(_EXAMS / "Quiz3_solutions.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "L(θ)=Πf(xᵢ;θ); maximize ℓ=logL; solve ℓ'(θ)=0; "
                "invariance: MLE of g(θ) is g(θ̂); "
                "Exp: λ̂=1/X̄; Poisson: λ̂=X̄; Normal: μ̂=X̄, σ̂²=(1/n)Σ(Xᵢ-X̄)²; "
                "TRAP: U(0,θ) MLE=X_(n), not from derivative"
            ),
            "videos": [
                {"title": "MLE intuition (StatQuest)",
                 "url":   "https://youtu.be/XepXtl9YKwc"},
            ],
        },

        # T10 ─ CRLB is in the sufficiency deck, asymptotic MLE in intervals part 2
        {
            "topic_id":   "stats120b-T10",
            "week":       4,
            "title":      "Fisher information, Cramér-Rao bound, asymptotic MLE",
            "file_path":  str(_SLIDES / "4_Sufficiency_MVUE.pdf"),
            "extra_refs": [
                str(_SLIDES / "5_Confidence_Intervals_part2.pdf"),
            ],
            "kind":       "derivation",
            "exam_weight": 2,
            "key": (
                "I(θ)=E[(∂/∂θ log f)²]=-E[∂²/∂θ² log f]; nI(θ) for sample; "
                "CRLB: Var(unbiased θ̂)≥1/(nI(θ)); "
                "MLE asymptotically N(θ,1/(nI(θ)))"
            ),
            "videos": [
                {"title": "Fisher information / CRLB visual",
                 "url":   "https://youtu.be/-5UwzDGaahk"},
                {"title": "Fisher info (Stats with Brian)",
                 "url":   "https://youtu.be/cd-1fYpAzSg"},
            ],
        },

        # T11 ─ Sufficiency and MVUE
        {
            "topic_id":   "stats120b-T11",
            "week":       4,
            "title":      "Sufficiency and MVUE",
            "file_path":  str(_SLIDES / "4_Sufficiency_MVUE.pdf"),
            "extra_refs": [
                str(_EXAMS / "worksheets" / "Worksheet6_solutions.pdf"),
            ],
            "kind":       "proof",
            "exam_weight": 2,
            "key": (
                "Factorization: f(x;θ)=g(T(x),θ)h(x); "
                "Rao-Blackwell: E[θ̂|T] improves; "
                "Lehmann-Scheffé: unbiased fn of complete sufficient stat is MVUE"
            ),
            "videos": [
                {"title": "Sufficiency explained",
                 "url":   "https://youtu.be/J-TTqCgRzbM"},
            ],
        },

        # T12 ─ Confidence intervals: pivots and interpretation
        {
            "topic_id":   "stats120b-T12",
            "week":       5,
            "title":      "Confidence intervals: pivots and interpretation",
            "file_path":  str(_SLIDES / "5_Confidence_Intervals_part1.pdf"),
            "extra_refs": [
                str(_SLIDES / "5_Confidence_Intervals_part2.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet7_solutions.pdf"),
            ],
            "kind":       "derivation",
            "exam_weight": 3,
            "key": (
                "pivot=function of data+θ with known distribution; "
                "correct interpretation: 95% of such intervals contain θ (θ fixed, interval random); "
                "width∝1/√n; halve width→4× sample size; n=(z·σ/E)²"
            ),
            "videos": [
                {"title": "What does a CI mean? (jbstatistics)",
                 "url":   "https://youtu.be/27iSnzss2wM"},
                {"title": "CI interpretation deep dive",
                 "url":   "https://youtu.be/JYP6gc--sGQ"},
            ],
        },

        # T13 ─ Standard confidence intervals
        {
            "topic_id":   "stats120b-T13",
            "week":       5,
            "title":      "Standard confidence intervals",
            "file_path":  str(_SLIDES / "5_Confidence_Intervals_part1.pdf"),
            "extra_refs": [
                str(_SLIDES / "5_Confidence_Intervals_part2.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "μ, σ known: X̄±z_{α/2}σ/√n; σ unknown: X̄±t_{α/2,n-1}S/√n; "
                "proportion: p̂±z√(p̂(1-p̂)/n); "
                "variance: [(n-1)S²/χ²_{α/2},(n-1)S²/χ²_{1-α/2}]; "
                "key values: z_{0.025}=1.96, z_{0.05}=1.645, z_{0.005}=2.576"
            ),
            "videos": [],
        },

        # T14 ─ Hypothesis testing framework
        {
            "topic_id":   "stats120b-T14",
            "week":       6,
            "title":      "Hypothesis testing framework",
            "file_path":  str(_SLIDES / "6_Hypothesis_Testing_part1.pdf"),
            "extra_refs": [
                str(_SLIDES / "6_Hypothesis_Testing_part2.pdf"),
                str(_EXAMS / "worksheets" / "Worksheet8.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "H₀ vs H₁; Type I: α=P(reject|H₀); Type II: β=P(fail|H₁); power=1-β; "
                "p-value=P(stat as extreme or more|H₀); reject iff p≤α; "
                "duality: reject H₀:θ=θ₀ iff θ₀∉(1-α)CI; "
                "TRAPS: p-value≠P(H₀ true); fail-to-reject≠accept"
            ),
            "videos": [
                {"title": "p-values (StatQuest)",
                 "url":   "https://youtu.be/vemZtEM63GY"},
                {"title": "How to compute p-values",
                 "url":   "https://youtu.be/JQc3yx0-Q9E"},
                {"title": "Type I and Type II errors",
                 "url":   "https://youtu.be/a_l991xUAOU"},
            ],
        },

        # T15 ─ Standard hypothesis tests
        {
            "topic_id":   "stats120b-T15",
            "week":       7,
            "title":      "Standard hypothesis tests",
            "file_path":  str(_SLIDES / "6_Hypothesis_Testing_part1.pdf"),
            "extra_refs": [
                str(_EXAMS / "worksheets" / "Worksheet8.pdf"),
            ],
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "z-test (σ known/large n), one-sample t, paired t, "
                "two-sample t (pooled vs Welch), proportion z-test, "
                "two-proportion z, χ² for variance; "
                "full answer format: hypotheses→statistic→null dist→p-value→decision→context"
            ),
            "videos": [],
        },

        # T16 ─ Power and sample size
        {
            "topic_id":   "stats120b-T16",
            "week":       7,
            "title":      "Power and sample size",
            "file_path":  str(_SLIDES / "6_Hypothesis_Testing_part2.pdf"),
            "kind":       "calculation",
            "exam_weight": 2,
            "key": (
                "power(μ₁)=P(Z>z_α-(μ₁-μ₀)√n/σ); "
                "n needed: n=((z_α+z_β)σ/(μ₁-μ₀))²"
            ),
            "videos": [
                {"title": "Statistical power (StatQuest)",
                 "url":   "https://youtu.be/Rsc5znwR5FA"},
                {"title": "Power analysis",
                 "url":   "https://youtu.be/VX_M3tIyiYk"},
            ],
        },

        # T17 ─ Bayesian inference
        {
            "topic_id":   "stats120b-T17",
            "week":       8,
            "title":      "Bayesian inference",
            "file_path":  None,
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "posterior∝likelihood×prior; "
                "conjugates: Beta(a,b)+Binomial→Beta(a+x,b+n-x); "
                "Gamma+Poisson→Gamma(α+Σx,β+n); "
                "Normal-Normal: posterior precision=prior precision+n/σ²; "
                "point estimates: posterior mean (squared loss), MAP; "
                "credible interval: P(θ∈I|data)=0.95 (direct probability)"
            ),
            "videos": [
                {"title": "Bayesian inference intro (Steve Brunton)",
                 "url":   "https://youtu.be/GqSX-8AQL90"},
                {"title": "Beta-binomial conjugate example",
                 "url":   "https://youtu.be/jawDuobbeo8"},
            ],
        },

        # T18 ─ Monte Carlo simulation
        {
            "topic_id":   "stats120b-T18",
            "week":       9,
            "title":      "Simulation and Monte Carlo",
            "file_path":  None,
            "kind":       "calculation",
            "exam_weight": 2,
            "key": (
                "estimate E[g(X)] by sample average of g(Xᵢ); error~σ/√N via CLT; "
                "inverse-CDF: X=F⁻¹(U); simulate CI coverage; "
                "R: rbinom, replicate, t.test, qt, qchisq"
            ),
            "videos": [],
        },

        # T19 ─ Bootstrap
        {
            "topic_id":   "stats120b-T19",
            "week":       9,
            "title":      "Bootstrap",
            "file_path":  None,
            "kind":       "calculation",
            "exam_weight": 3,
            "key": (
                "resample WITH replacement n times, recompute stat, repeat B times; "
                "bootstrap SE=sd of replicates; "
                "percentile CI: [2.5th,97.5th]; "
                "basic/pivotal CI: [2θ̂-q_{0.975}, 2θ̂-q_{0.025}]; "
                "P(obs not in bootstrap sample for large n)→e⁻¹≈0.368; "
                "TRAP: bootstrap can't fix tiny n or estimate extremes well"
            ),
            "videos": [
                {"title": "Bootstrap (StatQuest)",
                 "url":   "https://youtu.be/Xz0x-8-cgaQ"},
            ],
        },

    ],

    # ── UCSB practice homework (public, downloaded) ─────────────────────────
    problem_sets=[
        {
            "number": 1,
            "topics": _topics(1, 2),
            "file_path":     str(_HW / "HW1.pdf"),
            "solution_path": str(_HW / "HW1_solutions.pdf"),
        },
        {"number": 2, "topics": _topics(3, 4),          "file_path": str(_HW / "HW2.pdf")},
        {"number": 3, "topics": _topics(3, 4),          "file_path": str(_HW / "HW3.pdf")},
        {"number": 4, "topics": _topics(5, 6, 7, 8),    "file_path": str(_HW / "HW4.pdf")},
        {"number": 6, "topics": _topics(9, 10, 13, 14), "file_path": str(_HW / "HW6.pdf")},
    ],

    # ── UCSB practice exams (public, downloaded) ─────────────────────────────
    exams=[
        {
            "name":   "UCSB MT1 Practice Problems",
            "topics": _topics(1, 2, 3),
            "file_path":     str(_EXAMS / "MT1_practice_problems.pdf"),
            "solution_path": str(_EXAMS / "MT1_practice_solutions.pdf"),
        },
        {
            "name":   "UCSB MT2 Practice Problems",
            "topics": _topics(3, 4, 5, 6, 7, 8),
            "file_path": str(_EXAMS / "MT2_practice_problems.pdf"),
        },
        {
            "name":   "UCSB MT2",
            "topics": _topics(3, 4, 5, 6, 7),
            "file_path":     str(_EXAMS / "MT2_blank.pdf"),
            "solution_path": str(_EXAMS / "MT2_solutions.pdf"),
        },
        {
            "name":   "UCSB Final Exam",
            "topics": _topics(2, 3, 4, 7, 8, 9, 10, 11, 12, 14, 15),
            "file_path": str(_EXAMS / "Final_exam_blank.pdf"),
        },
    ],

    videos=[],  # per-topic videos are embedded in each slide dict above
)


def _add_questions(content: StatsRawContent) -> None:
    """
    Attach test questions from your notes. They are read from the course folder
    each time, so questions you add to PRACTICE_BANK.md show up by themselves.
    """
    bank = _BASE / "exams_practice" / "PRACTICE_BANK.md"
    brain = _BASE / "STATS120B_BRAIN.md"
    if not (bank.exists() and brain.exists()):
        warnings.warn(f"No practice questions loaded: {_BASE} was not found")
        return
    from_bank = parse_practice_bank(bank.read_text(encoding="utf-8"))
    from_brain = parse_recall_cards(brain.read_text(encoding="utf-8"))
    for topic in content.slides:
        short_id = topic["topic_id"].rsplit("-", 1)[1]
        topic["questions"] = from_bank.get(short_id, []) + from_brain.get(short_id, [])


_add_questions(STATS120B_CONTENT)
