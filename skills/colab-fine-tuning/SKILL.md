---
name: colab-fine-tuning
description: The order of work for training or fine-tuning an open model of any kind on a Google Colab GPU from a coding session, start to finish - a language model, a classifier, an embedding model for search, a forecaster, a vision or audio model, or a neural network of your own. Covers checking that this computer is set up and signed in and setting up what is missing, what to ask the person, the steps in order, choosing the card, doing the heavy work on the runtime, keeping the work safe when a runtime is lost, and getting the result home and stopping the runtime. Use when someone wants to fine-tune, train, or teach a model and the GPU is Google Colab. Start here for any job on Colab; it names the skill that holds each step.
---

# Training or fine-tuning a model on Colab

This skill holds the order of the job and everything that is particular to Colab. The other skills
in this toolkit hold how each kind of model is trained and judged, and the table at the end says
which one each step uses. Read the step's skill when you reach the step, not before: opening them
all at the start fills the conversation, and a long job loses the end of what it read early.

Where another skill and this one disagree about Colab (sign-in, moving files, precision on a Colab
card, what is uploaded or published, where the run is written down), this one is right. Where they
disagree about training itself, they are. When a skill's rule of thumb and what the person asked
for differ, say so once and do what the person asked.

Five things shape everything below.

- **The kind of work decides the rest.** A model that writes answers, one that sorts things into
  labels, one that finds matching passages, one that forecasts numbers, one that reads images: each
  has its own family of models, its own way to train, and its own way to tell good from bad. Work
  out which it is first, then look up how that kind is done and judged. Do not assume a language
  model with LoRA because that is the common case.
- **The runtime is rented and disposable.** It bills while it exists, working or idle, and Google
  can take it back at any time. Everything on it is gone when it stops. So the scripts, the
  settings, and the data live in the person's project folder, and whatever training produces leaves
  the runtime before it stops.
- **The runtime is the big computer: do the heavy work there.** It usually has more memory, more
  disk, more processor cores, and a far faster connection than the person's own computer, besides
  the GPU. Downloading models and datasets, preparing and cleaning data, building
  the training rows, running the test, and converting the result all happen on the runtime. This
  computer holds the scripts, sends them, and receives the results. Measure the runtime when it
  starts (`nproc`, `free -g`, `df -h /content`, `nvidia-smi`) and size the work to it: downloads
  in parallel, batches as large as the card holds, and one job that fills the GPU at a time, with
  the next queued behind it.
- **You work from a terminal, not a notebook.** There are no cells, no Google Drive, and no Colab
  Secrets. Training is one script file that runs detached and writes a log.
- **Measure, then spend.** The test is built and checked before the training script, and a
  short trial run on the real data and the real card comes before every long run.

The person only has to say what they want, in their own words. You find out the rest, check that
this computer is ready, set up what is missing, and tell them the one or two things only they can
do.

## Make sure everything is set up

Run these checks yourself at the start of every job, alongside the first questions. When everything
is in place they take seconds and the person hears one line: "Colab is ready: signed in, about N
units." Install what is missing yourself; never hand the person an install step. Nothing here needs
a Google Cloud project or the `gcloud` command.

1. **The `colab` command.** `colab version` answers when it is installed; this toolkit needs 0.8.0
   or newer. When it is missing, run `uv tool install google-colab-cli`. When `uv` is missing too,
   install it first with its own installer (`curl -LsSf https://astral.sh/uv/install.sh | sh` on
   macOS and Linux, `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"` on Windows); it
   brings the Python the command needs. An older version is brought up with
   `uv tool upgrade google-colab-cli`.
2. **Signed in to Google.** `colab-gpu-runner`'s `preflight` says whether this computer is signed in
   and reads the balance, without opening anything. When it is not signed in, this is the one step
   only the person can do, and it takes a minute: they run `colab usage` in their own terminal, open
   the link it prints in any browser on any device, sign in with the Google account they use for
   Colab, and paste the code it shows back into the terminal. Tell them exactly that, wait, then run
   `preflight` again. You never run a sign-in yourself, and the default sign-in is the only one this
   toolkit uses: leave `--auth adc` alone unless the person says they already use it.
3. **Colab compute.** The balance from `preflight` is what the person has to spend. When Colab
   refuses a runtime or the balance cannot cover the plan, say so plainly with the numbers. Units
   and plans are bought on Colab's own page, which `colab pay` opens; only the person runs that.
4. **Hugging Face, only when the job needs an account**: a starting model that asks for terms to be
   accepted, or a result kept on Hugging Face. `hf auth whoami` says whether this computer is signed
   in. When the `hf` command is missing, run `uv tool install huggingface_hub`. When it is not
   signed in, the person runs `hf auth login` in their own terminal. Public models and datasets need
   none of this.
5. **A Bash shell.** `colab-gpu-runner`'s helper is a Bash script. macOS and Linux have one; on
   Windows run it from Git Bash or WSL.

If a check fails in a way these steps do not cover, show the person the exact message and say what
you tried. Do not go on to rent a runtime with a check still failing.

## Ask first

Ask only what the request and the folder do not already answer, in plain words, one question at a
time. These are the facts the work needs.

1. **What should the model do when it is done, and how will you know it is good?** A few real
   examples of what goes in and what a good result looks like are worth more than a description.
   They become the fixed examples every round is judged on.
2. **What do you have to teach it with, and where is it?** Files in this folder, a dataset on
   Hugging Face, a link, saved conversations or logs, a table of numbers, or nothing yet.
3. **Where will the finished model run?** A laptop or phone, Ollama or LM Studio, a server, inside
   a program of theirs, or Hugging Face. This decides how big the model can be and the format it
   leaves in.
4. **Is there a model you want to start from?** If not, you choose one in step 4.
5. **Do you have a Hugging Face account?** It is needed for models that ask you to accept terms, and
   it is the easiest place to keep the result. Without one the result comes back to this computer.
6. **How much Colab time is this worth?** Read the balance with `colab usage` and say it back in
   the person's terms: "you have about N units; this run should use about M".

Say once, before any data moves: the training data is copied to a Google Colab computer, and to
Hugging Face only if the person chooses to keep the result there.

## The order

1. **Understand the work.** Write down what goes in, what comes out, who uses it, and what it has
   to beat. `evaluating-a-trained-model` says what to write down.
2. **Look up how this kind of work is done and judged, and write the plan.** This toolkit's skills
   first, then the model's own page, then the catalog and the web. Say the plan back to the person
   in a few plain sentences. `evaluating-a-trained-model` has the look-up order and what the
   plan must hold.
3. **Decide whether to train at all, and how.** A better prompt, retrieval, or the untouched model
   may already do the job; step 8 measures that before any training is paid for. For a language
   model, `finetuning-method-selection` makes this call and picks the kind of training that fits
   the data: examples of good answers, pairs of better and worse answers, or a score that can be
   checked.
4. **Pick the starting model and the machine together.** List the candidates the look-up in step
   2 turned up, pretrained models for this kind of data included (some are used as they are, with
   no training), and rule one out only for a reason you can state: its license, its size, the
   inputs it takes, or a reading. A model is only a candidate if it fits the machine with room to
   train. Read the model's own page for its license, whether it asks for terms to be accepted, the
   inputs it expects, and the precision it needs. `hf-cli` finds models and reads their pages,
   `hf-mem` estimates the memory a model needs to run (training needs more) without downloading
   anything, and the memory math in
   `finetuning-method-selection` covers training a language model; its model list starts at about
   4B parameters and was written for another machine, and a smaller model is a fine choice for a
   first run.
5. **Get the data ready before anything else is built.** `preparing-training-data` is the order
   of the checks for any kind of data. It ends with three portions (one to train on, one to watch
   while training runs and to make every choice with, and a test for the model to be handed over)
   and a `data.md` that says how they were made. Settle what needs no runtime first: where the
   data comes from and whether it may be used, real rows read and a sample profiled, the rule for
   the split, and the check for private data in any file that will be uploaded. The rest runs
   where the data is: on this computer when the data is small and already here, otherwise on the
   runtime in step 7, by the same checks. `exploratory-data-analysis` profiles a table and audits
   a split;
   `huggingface-datasets` reads a dataset on Hugging Face without downloading it;
   `dataset-curation` covers the format, the chat template, and the checks for a language model;
   and `trace-to-training-data` turns saved conversations into rows. When the person has no
   examples at all, `evaluating-a-trained-model` says how to have a model write them and keep the
   test honest.
6. **Start the runtime.** The set-up checks above must have passed, and the balance is noted so
   the cost can be reported at the end. `colab-gpu-runner` starts the runtime and arms its timer.
   Read the charge rate once it is up and write it down: that rate times the hours is this job's
   cost. Then measure the card: its name, its memory, and the precision it supports (see "The
   card").
7. **Put the work on the runtime.** Send scripts and small lists, not data: models and datasets
   are fetched by a script running on the runtime itself, where the connection is
   fast and the disk is large, and data not yet prepared is prepared there, by the checks in
   `preparing-training-data`, before the test is built. Upload only what exists nowhere else. Every install step goes in a
   setup script in the project folder, because the next runtime starts empty. Install with plain
   `pip` into the Python the runtime already has, and only what is missing: the runtime comes with
   PyTorch built for its card, so a recipe's separate environment (`uv venv`, `conda create`) or
   its pinned `numpy`, `pandas`, or `torch` downloads gigabytes again or breaks what was working.
   For the first setup, write the recipe's version requirement as it is given (`>=` stays `>=`) and keep the
   version the runtime already has when it meets that requirement, unless you have evidence the two do not
   work together. Run shell commands
   on the runtime by sending a file of `!` lines with `colab exec -f`; `colab ssh -- CMD` can be
   refused. See "Moving files" for the size limit on uploads.
8. **Build the test, check it, and measure what you start from.** Write the evaluation script from
   the plan, prove it gives right answers the best score and answers made worse on purpose a
   clearly worse one, then run it on the simple baseline and on the untouched starting model and
   keep those readings. `evaluating-a-trained-model` has the checks. When the starting model
   already meets everything the plan requires, the bar and the guards, stop and tell the person:
   that is the cheapest good outcome.
9. **Write the training script as a file.** The settings come from the skill or the documentation
   the plan names for this kind of work. The script must also do the six things in
   `training-script-safeguards`, which public recipes leave out or get wrong for a rented GPU.
10. **Trial run.** A few dozen steps on the real data and the real card (for a model fitted in
    one call, a fit on a sample), by the checklist in `training-script-safeguards`. Fix the script here, where a mistake costs minutes, and size the
    round from the seconds per step it measures.
11. **Train.** Start the script detached, check in on the log, and copy checkpoints off the runtime
    as they appear (see "Keeping the work"). Report progress in plain numbers: steps done, loss,
    time and units used so far.
12. **Judge the result, and adjust.** Take the readings on the trained model, on the watch
    portion, and set them beside what you started from. Show the person real results, not only a
    number. When the result is short of the bar, work out why, change one thing, and train again:
    `evaluating-a-trained-model` has the readings, what each pattern means, and the rules for a
    round. The test portion is read on the round you mean to hand over, not on every round.
13. **Bring it home.** Copy the result off the runtime first, in the form the place it will run
    needs: the folder the library saves, an adapter, merged weights, or a converted file. For a
    language model, `quantized-export` has merged weights and GGUF for Ollama and llama.cpp; where
    it asks for a promoted checkpoint, the comparison in step 12 is that gate for a first run. Load
    the saved result in a fresh process on the runtime and run it on one example before the runtime
    stops, and check that the copy at home has the same sha256. A result that was converted or
    made smaller is a different model from the one that was judged: run the test on the converted
    file and report that reading. For any other kind of model, hand
    over the saved folder, the exact way inputs were prepared in training (prompts or prefixes,
    input length, precision), a short script that loads and runs it, and the pinned versions; when
    this computer lacks the library, say that the script has not been run here.
14. **Stop the runtime and say what it cost.** `colab-gpu-runner` stops it and confirms nothing is
    left running. Read the balance again and report units used; the balance shown lags by several
    minutes, so read it once more about ten minutes after the stop. Report this runtime's rate
    times its hours beside the balance difference: when another runtime was up on the account, the
    difference is only an upper bound. Then write the run down (see
    "Keep what was learned").

Steps 1 to 4, and the part of step 5 that needs no runtime, cost nothing and decide most of the
result. Do not start a runtime until they are done.

## The card

| Card | Memory | Use it for |
|---|---|---|
| None (a CPU runtime) | The runtime's own | Work the plan's library runs on processor cores: boosted trees and other models fitted in one call, or data preparation by itself |
| T4 | 16 GB | A first run; most models under a billion parameters; language models up to about 8B loaded in 4-bit |
| L4 | 24 GB | The default for a language model: real bf16, and room for models up to about 14B in 4-bit |
| A100 | 40 or 80 GB | Larger models, or 16-bit LoRA on a 7B to 8B model; ask the person first |
| G4, H100 | more | Only when the person names it |

- **The work chooses the machine.** A card is rented for work that uses one. When the plan's
  library trains this model on processor cores, ask `colab-gpu-runner` for a CPU runtime and
  choose by cores and memory.
- The language-model sizes are a first guess from the memory math in `finetuning-method-selection`:
  4-bit weights take about half a gigabyte per billion parameters, 16-bit weights about two, and
  training needs room on top that grows with the length of the examples. For every kind of model,
  the trial run's peak memory is the answer.
- A small model does not always mean a small card. The batch size fills the memory, and some
  training learns better from a bigger batch (training embeddings against the other rows in the
  batch is one). The skill or documentation in the plan says when that matters.
- Read the price from `colab usage` once the runtime is up; it shows the units per hour being
  charged. A faster card that finishes sooner is often the cheaper one.
- A card type can be out of stock. `colab-gpu-runner` tries a list in order; never wait on one type
  while a runtime sits idle.
- **The model's page decides the precision, and the card decides what is possible.** Some models
  give `nan` or quietly worse results in 16-bit floats (fp16) and need bf16 or full 32-bit; their
  pages say so. The T4 has no real bf16: on a T4 that leaves fp16 where the model allows it, and
  32-bit where it does not, which a model under a billion parameters has room for. Whatever
  precision you choose, check it on the card before training: run a few real rows through the
  model in that precision and, where the model fits the card in 32-bit, in 32-bit, and compare
  the outputs. Print the type the weights loaded
  in first: a model can load in 16-bit by itself, and the comparison is then 16-bit against 16-bit. Real bf16 needs a card whose
  `torch.cuda.get_device_capability()` is (8, 0) or higher. Training and testing can use different
  precisions; check each, and measure rows per second for both, because a test that runs the model
  over a whole collection can take longer than the training. Precision on a Colab card is this
  skill's call, not a recipe's.
- **A language model on a T4.** The worked config in `lora-qlora-recipes` requires bf16 and stops
  with an error on a card without it. Where the model's page allows 16-bit floats, replace that
  check: load with `dtype=None`, and set
  `bf16=is_bfloat16_supported()` and `fp16=not is_bfloat16_supported()` with Unsloth's own
  `is_bfloat16_supported`; PyTorch's own check has answered both yes and no on a T4, so do not go
  by it. In fp16 a few early steps can show a `nan` gradient norm and a learning rate of 0 while
  the scaler finds its range; that is normal. A training loss that turns to `nan` or keeps rising
  is not: move to an L4.
- Memory in the table is the card's label. Use the number `nvidia-smi` prints on the runtime.

## Keeping the work

- **Checkpoints leave the runtime while training runs.** At each check-in, copy the newest
  complete checkpoint, which is what a new runtime continues from, to the project folder, or push
  it to a private Hugging Face repository with `hf-cli`, and keep the best one beside it. A LoRA
  checkpoint is tens to a few hundred megabytes; a whole small model can be a few gigabytes, so
  for those keep these two, not every one. Never let more than about an hour of training exist
  only on the runtime.
- **A lost runtime is a restart, not a loss.** Start a new one, run the setup script, put the last
  checkpoint back in the output folder, and start the same command.
- **Moving files.** To bring a folder home, `tar` it on the runtime, `colab download` the one file,
  and compare its sha256 on both sides. An upload into a folder that does not exist fails with a
  "500 Server Error": make the folder first (`!mkdir -p`, sent with `colab exec -f`).
  `colab upload` refuses any file over about 78 MB, with a plain "Bad Request" that does not
  mention size: split a larger file into 70 MB pieces (`split -b 70M`), upload each, and join them
  on the runtime with `cat`. Downloads have no such limit.
- **The Hugging Face token.** Once the person is signed in on their own computer (set-up check 4),
  make the folder on the runtime first (`!mkdir -p /root/.cache/huggingface`, sent with
  `colab exec -f`), then copy the token file without reading it:
  `colab upload -s <name> ~/.cache/huggingface/token /root/.cache/huggingface/token`. The token
  never goes in the chat, on a command line, in the script, or in the log, and it is gone when the
  runtime stops.
- **The runtime's own access token.** A failed `colab` command prints a web address with the
  runtime's access token in it, and the `--config` state file holds the same token. Never print
  that file, and pass `colab` output through
  `sed -E 's/(proxy-token=)[^& ]+/\1<hidden>/g'` before it reaches the chat or a log.
- **Long runs and the watchdog.** `colab-gpu-runner` arms a timer that stops the runtime if the
  session dies, and keeps it under three hours. For a longer run, plan it in legs: when a leg's
  checkpoint is safely off the runtime, arm the timer again for the next leg; arming it replaces
  the old one.
- **Paid extras stay off unless asked for.** `hf-cli` and several training skills also know paid
  Hugging Face services (`hf jobs`, `hf sandbox`, `hf endpoints`). This toolkit trains on the Colab
  runtime the person already pays for; use those only when the person asks for them by name. Never
  buy Colab units for them.

## When the person is away

A job left to run with nobody to ask needs three more things.

- **Budget backwards from the deadline.** The download, the final reading on the whole test, the
  stop, and the second balance reading take the last half hour. Training gets what is left, and
  the timer is set to the deadline.
- **Decide, and write it down as you decide.** Where a step says to ask the person, take the
  cheapest sensible choice inside what they said, and add it to `run.md` under "Choices made for
  you", with the reason. A command this session's host wants approved is refused when nobody is
  there: find another way to do the step.
- **The hand-over stands alone.** The result, whether the bar was met, what the numbers do not
  show, the cost, and that the runtime is stopped, in the first screen of the final message.

## Keep what was learned

Each run gets a folder in the project, `finetune-runs/<date>-<name>/`, holding `plan.md`, the setup
script, the test script, the training script, the package versions, a short `run.md`, and the
result when it is small enough. `run.md` says, in a few lines each: what the model was for, the
starting model and its exact revision, where the data came from and how the portions were chosen,
the settings that differ from the recipe and why, the card and the units used, the readings on
what it started from, for each round what was changed, why, and its readings on the same watch
portion, the test reading of the round handed over and how many times the test was read, any
choices made in the person's place, and what to try next. The next run starts by reading the last one.

## The other skills

| Step | Skill |
|---|---|
| What to measure, building and checking the test, judging a round, the next change | `evaluating-a-trained-model` |
| What the training script needs on a rented GPU, and the trial run | `training-script-safeguards` |
| Sign-in, balance, starting and stopping the runtime, detached jobs, the watchdog | `colab-gpu-runner` |
| Every `colab` command and what it does, from Google | `colab-operator` (`colab skill` prints the newest copy) |
| Find models and datasets, read their pages, upload results | `hf-cli` |
| Getting any data ready: copies, the split, leaks, labels, private data, the record | `preparing-training-data` |
| Profile a table and audit a split | `exploratory-data-analysis` |
| Read a Hugging Face dataset without downloading it | `huggingface-datasets` |
| An estimate of the memory a model needs to run | `hf-mem` |
| Read a paper behind a benchmark or a method | `huggingface-papers` |
| Charts of a run | `huggingface-trackio` |
| **A language model:** whether to fine-tune, which method, memory math | `finetuning-method-selection` |
| Data format, chat template, checks, synthetic data | `dataset-curation` |
| Saved conversations and logs into training rows | `trace-to-training-data` |
| LoRA and QLoRA settings, Unsloth and plain TRL | `lora-qlora-recipes` |
| The trainer's options | `trl-training` |
| Better-and-worse pairs (DPO and relatives) | `preference-optimization` |
| Training against a score that can be checked (GRPO) | `grpo-rlvr-training` |
| Language models that read images | `vision-sft` |
| A proper test set and graders, built before training, for a language model other people will use | `eval-harness-first` |
| Before a language model goes to other people or replaces one in use: did it get worse at anything else | `checkpoint-promotion` |
| Merged weights, adapter only, GGUF | `quantized-export` |
| **Embeddings, search, rerankers:** training, losses, and their evaluators | `train-sentence-transformers` |
| **A classifier or tagger from a pretrained model:** the Transformers Trainer, tokenizers, pipelines | `transformers` |
| **Rows of data (tables):** scikit-learn pipelines, cross-validation, tuning, metrics | `scikit-learn` |
| **Images:** training scripts for classifying, finding objects, and cutting out a shape from a box or point, from a folder of images or a dataset; the folder layouts; settings sized to the data | `train-vision-models` |
| **A network of your own:** the training loop, checkpoints, early stopping, logging | `pytorch-lightning` |
| **Forecasting:** splitting by time and backtesting | `backtesting-configuration` |
| The naive forecasts every model must beat | `baseline-forecasting` |
| Which forecasting error measure to report | `metric-selection` |
| Training a recurrent network to forecast | `deep-learning-forecasting` |
| Pretrained forecasting models (TimesFM, Chronos, Moirai), tried before training | `foundation-forecasting` |

For a kind of work with no row here, `evaluating-a-trained-model` says where to look.

Several of these skills were written for a computer with its own GPU, or for paid
Hugging Face compute, and name tools this toolkit does not carry: take their settings and checks,
and run everything through the steps above.
