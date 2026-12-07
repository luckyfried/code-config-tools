# Notice

This skill is a modified copy of `skills/train-sentence-transformers` from https://github.com/huggingface/skills (main branch, copied 2026-12-05).

License: Apache License 2.0. The full text is in `LICENSE`, fetched from https://raw.githubusercontent.com/huggingface/skills/main/LICENSE.

## Changes

- Install pin raised from `sentence-transformers[train]>=5.0` to `>=6.0` in SKILL.md, references/hf_jobs_execution.md and every script header and install line.
- The checkpoint and the verdict come from an evaluator on the user's held-back data (`InformationRetrievalEvaluator` for retrieval, the matching in-domain evaluator otherwise); NanoBEIR is a second reading and the selection metric only without held-back data (SKILL.md, references/evaluators_*.md, references/training_args.md, and a comment at the NanoBEIR evaluator in eight scripts).
- Hub push is opt-in with `PUSH_TO_HUB=1` and the tracker is opt-in with `REPORT_TO` (default `none`; the Trackio dashboard line prints only for `REPORT_TO=trackio`) in every training script, SKILL.md, references/training_args.md, references/hf_jobs_execution.md (whose Jobs examples now set `PUSH_TO_HUB=1`) and references/troubleshooting.md.
- Precision: read the base model's page first, and train and evaluate in fp32 with a smaller batch when it rules out float16 on a GPU without bfloat16 (T4, e.g. EmbeddingGemma), in SKILL.md, references/training_args.md and references/hardware_guide.md; every training script takes `PRECISION=bf16|fp16|fp32` (default `bf16`, unchanged behavior when unset).
- references/prompts_and_instructions.md: a base model's own prompt names must be used in training (`prompts=`) and evaluation alike; the sparse template's prompt comment says the same.
- references/hf_jobs_execution.md: the MCP section heading no longer names a specific coding assistant.
- Every training script stops with a clear error when `metric_key` would be built before the evaluator has run (the key would read `eval_None`), and SKILL.md says to install the version the base model's own config names when it is newer.
- Precision: fp32 is no longer called the default (transformers 5 loads a model in its saved type). references/training_args.md, references/model_architectures.md and SKILL.md say to pass `torch_dtype=torch.float32` for a model that will be trained and check `next(model.parameters()).dtype`; every training script passes it at the trained model's load and asserts it after (the static template calls `model.float()`), and the `PRECISION` docstring line says it sets autocast only.
- Cached losses: references/losses_sentence_transformer.md says memory is set by `mini_batch_size` (start at 16, raise it in a trial run), each batch goes through the model twice, and a GIST guide takes memory and must match the model's precision and prompts; references/troubleshooting.md and references/hardware_guide.md lower `mini_batch_size` first for a `Cached*` loss; examples and the LoRA script use `mini_batch_size=16`.
- SKILL.md: publishing is off unless the person asks (the push contract is removed); the trial before a long run covers a checkpoint, an evaluation on held-back data and a resume; the run's record goes in the run folder's `run.md` when the session keeps one, otherwise `logs/experiments.md`; no second tee when a runner writes its own log.
- references/evaluators_sentence_transformer.md: `InformationRetrievalEvaluator` reports totals; `write_predictions=True` with an `output_path` writes each query's ranked hits but no per-query metric, so a final test uses a small scorer over `model.encode` that writes one line per query.
- references/prompts_and_instructions.md: print `model.prompts`; when a prompt holds a placeholder you have a value for, build the text yourself and pass `""` as the prompt in training, every evaluator and serving.
