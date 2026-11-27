from pathlib import Path

P = Path(r"ARTIFACT_ROOT\latest\source_v3\main.tex")
s = P.read_text(encoding="utf-8")
a = s.index("\\textbf{Estimation.}")
b = s.index("\\textbf{How much independence does a panel have?}")
new = r"""\textbf{Predicting acceptance from public proxies.} The adversary sees only public proxies; a useful model should predict the private panel's \emph{acceptance} from them. We fit $G$ nonparametrically (EM on a $200$-point grid) using only the four non-panel proxies' answers on \RTwoN{} verified items ($S$ is the count of the most common wrong answer). The single panel parameter $\delta$ is calibrated by maximum likelihood on $30$ randomly chosen items with panel verdicts, and the model then predicts majority acceptance on the remaining \RTwoAccN{}${-}30$ items of the harvest and comparator sets (\S\ref{sec:attack}). We repeat this over $20$ random probe/test splits.

\begin{table}[t]
\caption{Proxy-only latent model: predicted vs.\ observed panel acceptance ($k{=}5$) of the proxies' wrong answer, by the number $s$ of four proxies that give it. Medians over 20 probe/test splits; predicted range in brackets.}
\label{tab:model}
\centering
\footnotesize
\begin{tabular}{lccc}
\toprule
$s$ & predicted & observed (held-out) & predicted range \\
\midrule
1 & \RTwoPredone & \RTwoObsone & \RTwoPredRangeone \\
2 & \RTwoPredtwo & \RTwoObstwo & \RTwoPredRangetwo \\
3 & \RTwoPredthree & \RTwoObsthree & \RTwoPredRangethree \\
4 & \RTwoPredfour & \RTwoObsfour & \RTwoPredRangefour \\
\midrule
\multicolumn{4}{l}{Floor, $s\ge3$, $k{=}1/3/5$: predicted \RTwoFloorPredone/\RTwoFloorPredthree/\RTwoFloorPredfive, observed \RTwoFloorObsone/\RTwoFloorObsthree/\RTwoFloorObsfive} \\
\bottomrule
\end{tabular}
\end{table}

\textbf{Result.} Table~\ref{tab:model}. From proxy statistics and $30$ labels, the model predicts the held-out acceptance curve within about five points for $s\le3$ and overpredicts the strongest attacks by about ten points; it predicts the panel-size floor, flat from one to five judges, within seven points. The predictions vary with the $30$-item probe (bracketed ranges), so the model is a planning tool for exposure, not a precise forecaster.

\textbf{Shared wrong answers, not shared difficulty.} To test what drives the attack, we compare two fits on the same data, now using the panel's own answers to the multiple-choice question on half of the subjects and predicting the other half. The latent model above posits a shared wrong answer. A \emph{difficulty-only} model gives errors the same correlated item difficulty but lets each erring model pick among the three wrong options independently, as models with common blind spots but no common belief would. Over six random subject splits, at $s{=}4$ the difficulty-only model predicts $12.7$--$13.5\%$ of panel majorities giving the proxies' wrong answer, against $78$--$92\%$ observed; the latent model predicts $70$--$78\%$ (Fig.~\ref{fig:model} shows one split). The null is deliberately the strongest version of ``hard items, scattered errors''; it fails by a factor of six on every split. This replicates, in an adversarial setting, the measured directional alignment of LLM errors~\cite{kim2025correlated,kuai2026auditing} and Liu's shared-misconception floor~\cite{liu2026jury}.

\begin{figure}[t]
\centering
\includegraphics[width=\columnwidth]{figs/model_predict.pdf}
\caption{One held-out subject split: observed rate at which the panel majority gives the proxies' wrong answer, the latent model fitted on the other subjects, and the difficulty-only null.}
\label{fig:model}
\end{figure}

"""
s = s[:a] + new + s[b:]
P.write_text(s, encoding="utf-8")
print("ok")
