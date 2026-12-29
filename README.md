# Explicit Domain-Knowledge Mediation for LLM-Based BPMN Generation

Study materials of the bachelor's thesis by Lina Khaled.

The study compares three conditions that differ only in the knowledge block added to the process description:
**C1** no knowledge, **C2** the retrieved law paragraphs, **C3** the same paragraphs after mediation.

| Folder | Content |
|---|---|
| `data/final_cases` | order and purchasing: 13 processes and 14 legal variants, reference models, `key.json` (target paragraph and expected step per variant) |
| `data/other_areas_cases` | other areas: 10 processes and 8 legal variants |
| `data/knowledge_study2_corpus` | law corpus (EU law from EUR-Lex; sources in `sources.json`) |
| `data/retrieval_study2_corpus` | frozen retrieval output, used by C2 and C3 |
| `data/silver_*` | silver references, made by an LLM (gpt-oss-120b) |
| `prompts` | prompts of retrieval, mediation and evaluation |
| `results/runs` | generated BPMN 2.0 models, knowledge blocks and mediation output: `final_rep*` and `other_rep*` with gpt-6-luna, `gemma_rep*` with Gemma 4 |
| `results/final`, `results/other_areas`, `results/gemma` | evaluation tables, LLM-judge decisions, check sheets |
| `results/placement`, `results/diagnostics` | placement check, rejection test |
| `results/gripl` | result tables for the GRIPL-v2 models |
| `src`, `scripts`, `config.yaml` | pipeline and analysis scripts with their settings |
| `docs` | analysis plans |

## Notes

- **Other areas:** variants 08.1, 09.1 and 48.1 were not generated, because retrieval had missed their target paragraph. The analysis
  plan (`docs/prereg_other_areas_25nov.md`) had foreseen no generation in this case; the remaining cases were run as an exploratory study.
- **Coverage judge:** the reported decisions (folders `coverage_blind`, and `coverage` for Gemma 4) were made by Claude without seeing the condition.

## Not included

- **BPMNGen**, the generator (Ulm University), and its prompts. New models cannot be generated without it.
- **GRIPL-v2** models, the texts written from them and the models generated from these texts. The dataset is at
  https://github.com/DBIS-Legal-LLMs/GRIPL-v2.
- The answers of the external expert.
- The development tests and the two earlier studies (Appendices B and C of the thesis). Comments in the code that mention `FIX_LOG` or
  other missing files refer to the internal work log.

The process descriptions and reference models come from the PMo dataset, which combines earlier public collections; the variants add
one to three sentences to them. Please cite the original sources, as listed in the thesis.
