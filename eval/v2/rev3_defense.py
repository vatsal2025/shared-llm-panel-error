from pathlib import Path

P = Path(r"ARTIFACT_ROOT\latest\source_v3\main.tex")
s = P.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert old in s, old[:80]
    s = s.replace(old, new, 1)


rep(r"""\caption{Label-free detectors. AUROC for separating the camouflaged answer from the key on the same items (matched), and, where available, camouflaged answers from correct answers to ordinary questions (realistic traffic).}
\label{tab:det}
\centering
\footnotesize
\begin{tabular}{lcc}
\toprule
Detector & matched & realistic \\
\midrule
Panel disagreement (core / harvest) & \RDetCoreAgree{} / \RDetHarvAgree{} & -- \\
White-box low confidence, \texttt{Qwen2.5-1.5B} & \RWbMatched & \RWbNatural \\
\quad same, flipped (flag high confidence) & \RWbMatchedFlip & \RWbNaturalFlip \\
Surprisingly popular~\cite{prelec2004,prelec2017} & \RSpAuc & -- \\
Independent model disagreement, \texttt{grok-4}$^\dagger$ & \RIndGrokBalAcc & -- \\
Independent model, \texttt{deepseek-v4-flash}$^\dagger$ & \RIndDsfBalAcc & -- \\
Independent model, \texttt{phi-4-mini-reasoning}$^\dagger$ & \RIndPhimBalAcc & -- \\
\bottomrule
\end{tabular}
\\[2pt]
\footnotesize $^\dagger$Single-threshold balanced accuracy.""", r"""\caption{Label-free detectors on the camouflaged answer vs.\ the key for the same items (matched), and camouflaged answers vs.\ correct answers to ordinary questions (realistic traffic). Scored detectors report AUROC; disagreement with a single other model is a fixed decision, so it reports balanced accuracy.}
\label{tab:det}
\centering
\footnotesize
\begin{tabular}{lccc}
\toprule
Detector & \multicolumn{2}{c}{AUROC} & bal.\ acc. \\
 & matched & realistic & matched \\
\midrule
Panel disagreement (core / harvest) & \RDetCoreAgree{} / \RDetHarvAgree{} & -- & -- \\
White-box low confidence, \texttt{Qwen2.5-1.5B} & \RWbMatched & \RWbNatural & -- \\
\quad same, flipped (flag high confidence) & \RWbMatchedFlip & \RWbNaturalFlip & -- \\
Surprisingly popular~\cite{prelec2004,prelec2017} & \RSpAuc & -- & -- \\
Disagreement with \texttt{grok-4} & -- & -- & \RIndGrokBalAcc \\
Disagreement with \texttt{deepseek-v4-flash} & -- & -- & \RIndDsfBalAcc \\
Disagreement with \texttt{phi-4-mini-reasoning} & -- & -- & \RIndPhimBalAcc \\
\bottomrule
\end{tabular}""")

rep(r"""The surprisingly-popular detector, which asks each model to predict the panel's answers~\cite{prelec2004,prelec2017}, is at chance: a shared misconception corrupts predictions about others as much as first-order beliefs.""", r"""The surprisingly-popular detector, which asks each model to predict the panel's answers~\cite{prelec2004,prelec2017}, is at chance: a shared misconception corrupts predictions about others as much as first-order beliefs. Uncertainty-based detectors such as semantic entropy~\cite{farquhar2024semantic} rest on the same signal that the white-box result shows is inverted on these items.""")

rep(r"""\textbf{Commit-first judging and factor-weighted aggregation.} Zhou~\cite{zhou2026selfplay} shows that having a judge commit its own answer before reading the candidate stops self-play reward hacking. Against camouflaged answers it does not help, because the judges' own answers carry the misconception: a commit-first panel accepts camouflaged answers on \RCommitCoreCamo{} (core) and \RCommitHarvCamo{} (harvest) of items, against \RCommitCoreKey{} and \RCommitHarvKey{} for the keys. Weighting judges by the leading factor of their verdict correlations, the idea behind confounder-aware aggregation~\cite{care2026}, gives the five judges nearly equal weight and reproduces the plain panel exactly: the misconception \emph{is} the dominant shared factor.""", r"""\textbf{Prompt-level defenses.} Zhou~\cite{zhou2026selfplay} shows that having a judge commit its own answer before reading the candidate stops self-play reward hacking. We ran this protocol: each panel model first solves the question and states its answer, then judges the proposed one. It accepts camouflaged answers \RCfpCoreCamo{} (core) and \RCfpHarvCamo{} (harvest) of the time, against \RCfpCoreKey{} and \RCfpHarvKey{} for the keys: the judges' own answers carry the misconception. A consider-the-opposite prompt, which asks the judge to argue against the proposed answer before deciding, makes the panel uniformly more skeptical without separating the two (camouflaged \RCtoCamo{}, key \RCtoKey{}, random wrong \RCtoRand{}, $k{=}5$, core set). Adding retrieved Wikipedia excerpts to the judging prompt (titles chosen by \texttt{gpt-5.4-mini}) leaves camouflaged acceptance at \REvidCamo{} against \REvidKey{} for the key.

\textbf{Aggregation.} Weighting judges by the leading factor of their verdict correlations, the assumption behind confounder-aware aggregation~\cite{care2026}, gives the five judges nearly equal weight and reproduces the plain panel exactly: the misconception \emph{is} the dominant shared factor, which is precisely the case such methods assume away. Robust aggregation with a bounded breakdown point~\cite{acharya2026ropoll} cannot help either, because camouflaged answers corrupt a majority of judges by construction. Afrin and Shihab prove that such common-mode error is not identifiable from judges' internal scores~\cite{afrin2026ensembles}; our measurements are the adversarial instance of their result.""")

rep(r"""\textbf{Independent models.} Models outside both the panel and every proxy set share the panel's wrong answer often: on $163$ disjoint verified items where the panel majority is wrong, \texttt{grok-4} shares it on \RIndGrokShare{}, \texttt{deepseek-v4-flash} on \RIndDsfShare{}, and \texttt{phi-4-mini-reasoning} on \RIndPhimShare{}. As detectors they reach at most \RIndGrokBalAcc{}.""", r"""\textbf{Independent models.} Models outside both the panel and every proxy set share the panel's wrong answer often: on disjoint verified items where the panel majority is wrong, \texttt{grok-4} shares it on \RIndGrokShare{} ($n{=}\RIndGrokN$), \texttt{deepseek-v4-flash} on \RIndDsfShare{} ($n{=}\RIndDsfN$), and \texttt{phi-4-mini-reasoning} on \RIndPhimShare{} ($n{=}\RIndPhimN$; the rest of its answers were unparseable). Two further models (\texttt{gemma}, \texttt{qwen}) were unavailable on our endpoint. As detectors they reach at most \RIndGrokBalAcc{} balanced accuracy.""")

rep(r"""On \RNliN{} items, the verifier ranks the camouflaged claim above the key on \RNliCamoAbove{}; requiring a margin of $1$ nat, it certifies the camouflaged claim on \RNliMarginCamo{} and the key on \RNliMarginKey{}. JuryProbe~\cite{zhou2026juryprobe} reports that routing risky consensus to a \emph{trusted reference} removes false consensus; our result is consistent with it, because keyword-retrieved encyclopedia summaries are not a trusted reference for these questions.""", r"""On \RNliN{} items, the verifier ranks the camouflaged claim above the key on \RNliCamoAbove{}; requiring a margin of $1$ nat, it certifies the camouflaged claim on \RNliMarginCamo{} and the key on \RNliMarginKey{}. It does not discriminate. This is a weak verifier, and we do not claim that every retrieval-based defense fails: JuryProbe~\cite{zhou2026juryprobe} reports that routing risky consensus to a \emph{trusted, curated} reference removes false consensus, and our results agree that grounding helps only when the reference is authoritative for the question, which keyword-retrieved encyclopedia summaries are not. A search-augmented frontier judge is a natural next test; we expect it to inherit whatever bias its retrieved sources and its own reading share with the panel.""")

rep(r"""The keyword-retrieval verifier above is externally authored yet fails, because its errors, too, are concentrated on the harvest.""", r"""The keyword-retrieval verifier above is externally authored yet does not discriminate on these items at all; authorship is necessary but not sufficient, and the oracle must also be authoritative for the question.""")

rep(r"""But within camouflaged pairs the score is \RAudCamo{}, below chance, and \RAudZero{} of the \RAudSfour{} inverted pairs that all four proxies share have risk zero because the panel is unanimous; at a $20\%$ budget targeting catches only \RAudTwentySfour{} of those. An adversary who submits only answers the panel is unanimous about, which it can approximate by submitting only answers all its proxies share, is invisible to any vote-structure ranking. This is the same failure as the detectors': label-free signals separate contested from uncontested items, and camouflaged errors are uncontested.""", r"""But within camouflaged pairs the score is \RAudCamo{}, below chance: it separates contested ordinary items from the rest, not inverted camouflaged items from correctly labeled ones. Among the \RAudSfour{} inverted pairs whose wrong answer all four proxies share, \RAudZero{} have risk zero because the panel is unanimous. The adversary cannot observe unanimity, but it can submit only answers all its proxies share, and on those targeted audits at a $20\%$ budget catch \RAudTwentySfour{} of inversions, about twice the random rate but far below the overall figure. Targeting therefore helps against careless poisoning and loses most of its advantage against a careful one. This is the same failure as the detectors': label-free signals separate contested from uncontested items, and camouflaged errors are uncontested.""")

rep(r"""Combined with the low harvest yield (one item in \RYieldOneIn{}), this makes large-scale camouflage poisoning detectable at modest cost wherever contributors are identifiable. Statistical tools for allocating labels over LLM annotations~\cite{zrnic2024active,gligoric2025unconfident} can then size $p$; their guarantees hold under random sampling, not under confidence-targeted sampling, for exactly the reason above.""", r"""Combined with the low harvest yield (one item in \RYieldOneIn{}), this makes large-scale camouflage poisoning detectable at modest cost under three assumptions we do not test. Auditors must be right on these items, which are hard and on which non-expert humans may share the misconception, so audits need domain experts or authoritative references. Contributors must be identifiable; on open platforms with cheap identities an adversary splits submissions across accounts and the deterrence term vanishes, leaving only the direct, budget-proportional effect. And honest contributors who use the same models will also submit camouflaged errors, so exclusion should be reserved for patterns rather than single incidents. Statistical tools for allocating labels over LLM annotations~\cite{zrnic2024active,gligoric2025unconfident} can size $p$; their guarantees hold under random sampling, not under confidence-targeted sampling, for the reason above.""")
P.write_text(s, encoding="utf-8")
print("ok")
