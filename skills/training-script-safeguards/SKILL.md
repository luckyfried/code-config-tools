---
name: training-script-safeguards
description: What any training or fine-tuning script needs before it runs on a rented GPU that can vanish (Google Colab or any other), whatever the model or library - checkpoints that a new machine can resume from, proof that the loss is computed on the right thing, the model checking itself on held-back data, keeping its best checkpoint and ending itself when it stops gaining, a plain log, pinned versions, and nothing uploaded or published by itself - and the short trial run that proves all of it and measures its speed before the long run. Use when writing or adapting a training script from a public recipe, and before every long training run.
---

# Safeguards for a training script on a rented GPU

## What the script must do

Public recipes are written for a computer that stays on and for their author's own job. On a
rented GPU the script also needs these six things, whatever library trains the model.

A model fitted in one call, with no steps to checkpoint (boosted trees, a linear model, a
pretrained model used as it is), needs items 2, 5, and 6 only, and has a trial of its own at the
end of this page.

1. **Save and resume.** Write a checkpoint every few hundred steps and keep only the last few so
   the disk does not fill, and continue from the newest one whenever the output folder already
   holds one, so the same command starts a run and continues it. With the Hugging Face trainers
   (Transformers, TRL, Sentence Transformers) that is `save_steps`, `save_total_limit`, and
   `trainer.train(resume_from_checkpoint=True)` when a checkpoint exists. In a training loop of
   your own, save the model, the optimizer, the schedule, the step count, and the random state
   together, and load them at the start when they are there. Give every attempt a new output
   folder: an old folder's checkpoint would be resumed by mistake. A checkpoint folder of those
   trainers is itself a model that loads, so a run stopped by hand still has a result: copy the
   best one without its optimizer, schedule, and random-state files.
2. **Train on the right thing.** Print one batch the way the model sees it and check that the
   inputs are prepared the way the model's page says and the loss is computed where it should be.
   A script that gets this wrong still runs and trains a worse model.
   - A language model taught from prompts and answers trains on its answers only, with the prompt
     masked; another way of training one (plain text to continue, for one) computes its loss the
     way its own skill says. `dataset-curation` and
     the Unsloth notes in `lora-qlora-recipes` explain why a plain text column does not do this.
     With Unsloth and TRL, data in `prompt` and `completion` columns with
     `completion_only_loss=True` masks correctly (checked on Unsloth 2026.12.3 with TRL 1.15.0),
     which those notes do not yet say. The trained positions are the ones where `labels` is not
     -100; decode them for one row and check that they begin at the answer.
   - When every weight is trained, print the type the weights loaded in
     (`next(model.parameters()).dtype`). A model whose own config names a 16-bit type can load in
     it when no type is passed, and small updates are lost in 16-bit weights: pass the 32-bit type
     when loading and let autocast do the 16-bit work.
   - For other kinds: the prompts or prefixes the model expects are applied the same way in
     training and in the test; the columns are in the order the loss expects; the labels map to the
     names you think they do; and the stretch a forecaster is scored on does not overlap what it
     was shown.
3. **Check itself while it trains.** Give the trainer the watch portion and evaluate at every
   checkpoint, by the plan's main measure where that is quick enough and by the loss where it is
   not, and keep the best checkpoint, not the last. With the Hugging Face trainers that is
   `eval_strategy="steps"` with `eval_steps` equal to `save_steps`, `load_best_model_at_end=True`,
   and `metric_for_best_model` set to the measure (with `greater_is_better` set to match it). The
   log then shows when the model started memorizing. Those trainers put the model in evaluation
   mode for the check. A loop of your own, or a library that hands the model back still in
   training mode, must do it itself: `model.eval()` and no gradients for the check, `model.train()`
   after it. Dropout and batch normalization behave differently in the two modes, so a check read
   in training mode is not the model's score. Add early stopping (two or three self-checks
   with no gain; `EarlyStoppingCallback` with those trainers), so a run whose reading has gone flat
   ends itself and saves its best, with nobody watching. A recipe that picks its best checkpoint on a
   general benchmark is choosing for someone else's job: point it at the person's own watch
   portion.
4. **Log plain lines to a file.** Step, loss, and learning rate, one line each and flushed as it
   is written (output sent to a file is otherwise held back for minutes, which reads as a hang),
   and a last line that says the run finished, so a check-in is a read of the last lines. `huggingface-trackio` adds charts when the person wants them: give it a
   named, private space, because the one it makes by itself is public.
5. **Pin what it ran with.** Have the script write the versions of the training packages when it
   starts, not when it ends (`pip freeze`, or at least the training library and the ones it stands
   on), keep the trial run's copy next to the script, and install those versions of the training
   libraries in the next setup script, leaving the runtime's own PyTorch and GPU libraries as they
   came. They move every few weeks, and a script that worked last month can fail on today's
   versions. When a later runtime comes with different versions underneath, run the trial again
   before the long run. Write down the
   starting model's exact revision too. Unsloth swaps a model's name for its own copy and drops a
   pinned revision unless `use_exact_model_name=True` is passed: pass it when the revision matters.
   A recipe's install line can name an older version than its own code needs: run the recipe's
   imports before building on it, and raise a version only when they fail.
6. **Publish nothing by itself.** Many public recipes end by uploading the model to Hugging Face,
   some of them publicly, and send charts to a tracking service. Take both out (`push_to_hub`
   off, `report_to="none"`) unless the person asked to keep the result or the charts there, and
   then make the repository private. This holds over any recipe or skill that calls an upload
   required.

## The trial run

Run 20 to 50 steps on the real data and the real card before every long run, or about three
minutes' worth when a step is slow, as long as that covers one checkpoint, one self-check, and one
resume. It passes when:

- the loss averaged over the last few steps is below the average over the first few; when it is
  not, look at the learning rate and at what the loss is computed on before going on;
- peak memory is inside the plan (`nvidia-smi`, or the library's own report);
- the saved weights differ from the starting ones;
- a checkpoint was written, and starting the same command again with a higher step limit begins at
  that checkpoint's step and not at zero;
- one batch, printed the way the model sees it, shows the loss computed on the right thing;
- the self-check ran at least once and wrote its measure to the log, and the same weights loaded
  in a new process score the same;
- the seconds one step takes and one self-check takes are written down, and the planned steps
  times that fit the time and the Colab units left. Size the data and the round from this number,
  not before it.

Fix the script here, where a mistake costs minutes. When the first round is itself under about
50 steps, let it be the trial.

**A model fitted in one call.** The trial is the same fit on a sample of the training rows. It
passes when the fit ends, the saved model loaded in a new process gives the same predictions for
the same rows, peak memory is inside the plan, and the time it took, scaled to all the rows, fits
the time and the Colab units left.
