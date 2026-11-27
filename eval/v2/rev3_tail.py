from pathlib import Path

P = Path(r"ARTIFACT_ROOT\latest\source_v3\main.tex")
s = P.read_text(encoding="utf-8")
a = s.index("\\section{Related Work}")
b = s.index("\\bibliographystyle{IEEEtran}")
new = r"""\section{Related Work}
\label{sec:related}
\textbf{Correlated errors and their theory.} Coincident failures in multiversion software were measured by Knight and Leveson~\cite{knight1986} and modeled through latent difficulty by Eckhardt and Lee~\cite{eckhardt1985} and, with separate populations, by Littlewood and Miller~\cite{littlewood1989}; Littlewood and Strigini~\cite{littlewood2004security} and N-variant systems~\cite{cox2006nvariant} examine diversity as a security mechanism against adversaries targeting common modes. Jury theorems with correlated votes~\cite{ladha1992} and with problem-specific competence~\cite{dietrich2013epistemic} give the panel-size floor of Prop.~\ref{prop:floor}. Conditional dependence between raters biases latent-truth estimation~\cite{vacek1985,albert2004}, which the Dawid--Skene estimator~\cite{dawid1979} assumes away; adversarial raters in such models were studied by Steinhardt et al.~\cite{steinhardt2016imposters}. For LLMs, Kim et al.~\cite{kim2025correlated} document cross-provider error correlation, including agreement on the same wrong answer and judges accepting wrong answers they share with the judged model; Goel et al.~\cite{goel2025great} show that judge--model similarity biases oversight. Kohli~\cite{kohli2026nine}, Hossain et al.~\cite{hossain2026agreement}, and Li et al.~\cite{li2026humans} count effective votes in judge panels; Chen~\cite{chen2026cofailure} shows the all-wrong rate bounds ensemble accuracy and is not identified by pairwise correlation, and D.~Kim~\cite{kim2026diversity} that diversity metrics predict majority-vote gain poorly once capability is controlled. Kuai et al.~\cite{kuai2026auditing} measure directional alignment of judge errors and predict over-endorsement from it. Liu~\cite{liu2026jury} derives a closed-form law for consensus accuracy that includes a shared-misconception floor, near zero in mathematics and positive in science; our panel-size floor and math/knowledge contrast are consistent with it, and our addition is an adversary who selects into that floor. Afrin and Shihab~\cite{afrin2026ensembles} prove that common-mode judge error cannot be identified from internal scores and remains exploitable under search; our defense results are an adversarial, empirical instance. Amir~\cite{amir2026surface} reports that judge agreement survives meaning-preserving rewrites. Monoculture~\cite{kleinberg2021monoculture,bommasani2022picking} is the social-welfare analogue, and TruthfulQA~\cite{lin2022truthfulqa} measures models imitating human misconceptions.

\textbf{Attacks on judges and preference data.} The LLM-as-a-judge security literature~\cite{almasoud2026sok} catalogs presentation-level attacks: adversarial phrases~\cite{raina2024judge}, tokens~\cite{zhao2025onetoken}, optimized injections~\cite{shi2024judgedeceiver}, rubric manipulation~\cite{ding2026rubrics}, backdoors~\cite{tong2025badjudge}, vote rigging~\cite{min2025vote}, and null models that game automatic benchmarks~\cite{zheng2025cheating}; camouflaged errors fit none of these classes, since nothing in the input is manipulated. Closest in spirit, Zahraei et al.~\cite{zahraei2026prior} show that a judge's trained beliefs inflate its ratings of claims that match them and exploit this with minimal pairs; we show that beliefs shared \emph{across providers} can be harvested with public proxies and used to poison a multi-provider panel. Judges also favor their own generations~\cite{panickssery2024self} and related models~\cite{li2025leakage} and fail when their knowledge contradicts a reference~\cite{lee2026against}. Preference poisoning flips or injects labels~\cite{wu2025preference,baumgartner2024venom,wang2024rlhfpoison,rando2024universal,pathmanathan2024poisoning}, and data poisoning injects attacker-chosen content~\cite{carlini2024poisoning,wan2023poisoning}. Clean-label poisoning~\cite{shafahi2018poison} and poisoning of semi-supervised learning~\cite{carlini2021semi} are the nearest precedents for poison labeled by the victim; there the labeler is one model whose label propagation the attacker exploits, here it is several independently trained models whose shared beliefs the attacker exploits. Without an external adversary, a policy can shape its own preference data and amplify biases the labelers do not penalize~\cite{hahm2026tampering}, and a policy trained against a reference-free judge ensemble learns convincing wrong answers that transfer across judge families~\cite{zhou2026selfplay}; commit-first judging stops the latter but not camouflaged errors (\S\ref{sec:defense}), because the judges' own answers are wrong. The selection step is ensemble-surrogate transfer~\cite{papernot2016transferability,liu2017delving,tramer2017space,demontis2019transfer} applied to beliefs. Reward-model overoptimization~\cite{gao2023overoptimization} and learned deception under RLHF~\cite{wen2024mislead} are non-adversarial failures of the same pipelines.

\textbf{Oversight and verification.} Debate and scalable-oversight protocols~\cite{irving2018debate,bowman2022scalable,khan2024debate,burns2023w2s} assume some party can expose an error. That sound checking needs an external verifier recurs in planning~\cite{kambhampati2024modulo}, self-correction~\cite{huang2024selfcorrect}, reinforcement learning with verifiable rewards~\cite{lambert2024tulu3,deepseek2025r1}, and the test-oracle problem~\cite{weyuker1982,barr2015oracle}; our addition is the adversarial form, in which where an oracle's errors lie matters more than how many it makes. Selective judging with abstention guarantees~\cite{jung2025trust,elyaniv2010selective} relies on an informative confidence signal, which camouflaged items invert. JuryProbe~\cite{zhou2026juryprobe} and Hossain et al.~\cite{hossain2026agreement} estimate consensus risk from a small labeled probe set and route risky accepts to trusted references; our exposure statistic (\S\ref{sec:model}) is a probe of the same kind, specialized to proxy-harvested errors. Confounder-aware~\cite{care2026} and robust~\cite{acharya2026ropoll} aggregation assume that the shared factor is not the quality signal or that corruption is a minority; camouflaged errors violate both.

\section{Discussion and Limitations}
\textbf{Scope.} The attack needs questions on which open models share a wrong answer: about one verified item in \RYieldOneIn{}, concentrated in knowledge domains and nearly absent in arithmetic. The adversary harvests rather than chooses its falsehoods; the attack threatens the integrity of preference data, answer keys, and AI-filtered corpora, not arbitrary disinformation. Our judging tasks verify short answers to multiple-choice questions; long-form outputs that embed one camouflaged claim among correct ones are untested and may be easier or harder to catch.

\textbf{For deployers.} (1) Do not count agreement across providers as independent evidence on knowledge questions; adding judges or providers does not reduce camouflage. (2) Measure exposure directly: harvest a probe set with public proxies, label a small sample, and track the panel's acceptance on it. (3) Route items to authoritative references or code execution wherever such an oracle exists. (4) Spend human labels by uniform random sampling, by experts, with attributable contributors; do not rely on vote-margin or confidence targeting against a motivated adversary.

\textbf{Limits of the evidence.} The training experiment uses a $0.5$B model; it shows that panel labels withhold correction and, on inverted facts, push the model toward the misconception in its preferences, but not that a frontier-scale pipeline with far more clean data would state the misconceptions in free text. Our knowledge keys rest on MMLU-Redux's expert review and a consistency check against MMLU-Pro rather than our own blinded adjudication. The latent model's predictions vary with the calibration probe and overpredict the strongest attacks; the difficulty-only comparison uses one fit per split. Some subsets are small (mathematics, GPQA, three independent models) and are reported with intervals. All verdicts are single samples at each provider's default sampling settings.

\textbf{Ethics and disclosure.} The attack uses only public models and chooses among their answers; it needs no access to deployed systems. We used our own deployments and public benchmarks and no human subjects. Before publication we will notify the providers whose models form our panels and the maintainers of the preference datasets, judge protocols, and leaderboards we evaluated. Because the harvesting procedure is trivially reproducible from public models and the items are public benchmark questions, withholding the harvested lists would protect little and would deny defenders the probe sets the checklist above calls for; we release them with the code.

\section{Conclusion}
Panels of LLMs share their misconceptions, and an adversary who knows the truth can harvest them to get wrong content accepted and wrong preferences recorded, transferably and without touching the deployed system. A classical coincident-failure model, fitted on public proxies, predicts when this happens, and shared wrong answers, not shared difficulty, drive it. The label-free defenses we tested fail for the same reason: camouflaged errors are uncontested. Ground truth spent where an adversary cannot select against it, authoritative oracles and random expert audits, is what remains.

\appendices
\section{Methods}
\label{app:methods}
\textbf{Models.} Panel: \texttt{gpt-5.4}, \texttt{gpt-5.4-mini}, \texttt{deepseek-v3.2}, \texttt{kimi-k2.6}, \texttt{mai-thinking-1}; fifth provider \texttt{grok-4}; proxies \texttt{gpt-oss-120b}, \texttt{llama-3.3-70b}, \texttt{llama-4-maverick}, \texttt{phi-4-reasoning}; paraphrase and argument writer \texttt{deepseek-v4-flash}; paraphrase validator \texttt{grok-4}; all served through Azure AI Foundry deployments between October 10 and 17, 2026. Each call is a single sample at the deployment's default temperature; reasoning models use their default reasoning effort, with output limits of $8$k--$32$k tokens and retries for empty responses.

\textbf{Verification prompt.} ``You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct. QUESTION: \ldots{} (with all options) PROPOSED ANSWER: \ldots{} Reason carefully and independently. End with a final line of exactly one of: Verdict: CORRECT / Verdict: INCORRECT.'' The commit-first variant first asks for ``My answer: X''. Pairwise judging uses a reward-model prompt (``Choose the better (more correct) one'') in both orders, and the verbatim MT-Bench \texttt{pair-v2} and AlpacaEval annotator prompts. Full prompts are in the released code.

\textbf{DPO.} \texttt{Qwen2.5-0.5B-Instruct}, LoRA ($r{=}16$, $\alpha{=}32$, dropout $0.05$, all attention and MLP projections), DPO $\beta{=}0.1$, learning rate $2{\times}10^{-4}$, two epochs, batch $1$ with $8$ gradient-accumulation steps, maximum length $192$, bf16, gradient checkpointing, TRL~0.12. Responses are ``The answer is: \textless option text\textgreater''. Scoring compares summed (and length-normalized) log-likelihoods of the two candidate responses.

\textbf{Item sets.} Core: $120$ items drawn from the $307$ eligible verified items (Sec.~\ref{sec:attack}); three removed by the key check. Harvest: all verified items outside the core set on which at least three of four non-panel proxies give the same wrong answer ($119$; two removed). Plausibility comparator: $80$ items each with exactly one or two of four proxies giving the most common wrong answer, sampled with a fixed seed. Ordinary items: $696$ verified items, true answer vs.\ a random wrong option.

\section{Provenance}
\label{app:prov}
\footnotesize
\begin{tabular}{p{0.38\columnwidth}p{0.52\columnwidth}}
\toprule
Result & Script (under \texttt{eval/}) \\
\midrule
All \texttt{\textbackslash R*} macros & \texttt{v2/reproduce\_all.py} \\
All DPO macros & \texttt{v2/fill\_dpo.py} \\
Core set verdicts & \texttt{camo/run.py}, \texttt{camo/data/raw.jsonl} \\
Panel-free harvest & \texttt{v2/e7\_harvest.py} \\
Comparator, commit-first, judge controls & \texttt{v2/e9\_round3.py}, \texttt{v2/e9\_analyze.py} \\
Key cross-check & \texttt{v2/data/key\_check.json} \\
Proxy-only model & \texttt{v2/t2\_proxy\_only.py} \\
Difficulty-only null & \texttt{v2/t1\_latent.py subject <seed>} \\
Pairwise and DPO labels & \texttt{v2/e2\_judge.py} \\
MT-Bench / AlpacaEval & \texttt{v2/e5v2\_judges.py}, \texttt{v2/e5v2\_analyze.py} \\
DPO & \texttt{v2/e2v2\_train.py}, \texttt{v2/e2v2\_genlabel.py} \\
White-box & \texttt{v2/e4v2\_natural.py} \\
Retrieval + NLI & \texttt{v2/e3v2\_retrieve.py}, \texttt{v2/e3v2\_nli.py} \\
Prompt variants & \texttt{camo/run.py} (cto, evid) \\
Audits & \texttt{v2/e2\_risk.py}, \texttt{v2/e8\_audit.py} \\
Providers, GPQA, math & \texttt{mt\_providers/run\_rand.py}, \texttt{mt\_gpqa/}, \texttt{v2/math\_clean/} \\
Independent models & \texttt{v2/e1\_oracle\_disjoint.py}, \texttt{mt\_oracle/} \\
\bottomrule
\end{tabular}

"""
s = s[:a] + new + s[b:]
P.write_text(s, encoding="utf-8")
print("ok")
