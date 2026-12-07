---
name: preparing-training-data
description: How to get any dataset ready to train or fine-tune a model on, whatever the data is - a table, labeled text, prompt and answer pairs, pairs for search, a time series, images, audio - so the result can be trusted. Covers reading the data before trusting its description, removing copies, splitting it into training, watching, and test portions the way the work needs (by row, by group, or by time), finding information that gives the answer away, fitting every preparation step on the training portion only, missing and odd values, uneven and mistaken labels, private data, data too big for memory, and the record of what was done. Use before a training script is written, whenever a test score looks too good, and whenever data is added or changed between rounds.
---

# Preparing training data

A model learns whatever its data rewards, and a test tells the truth only when it was kept apart
the right way. Most results that fall apart in use were decided here, before any training ran.
This skill is the order of the checks and what each one must settle. The commands live in the
skill for the library you use (`scikit-learn`, `transformers`, `huggingface-datasets`,
`dataset-curation`, `backtesting-configuration`, and the rest of this toolkit).

Three rules hold for every kind of data:

- **Split first.** The portions are made before anything is fitted, filled, scaled, selected,
  balanced, or augmented.
- **Fit on the training portion only.** Every step that learns something from data learns it from
  the training portion and is then applied, unchanged, to the others.
- **Count what every step removes and say why.** Rows that could not be read, copies, rows with
  no label, rows dropped for odd values: each gets a count in the record.

## 1. Say what one row is, and what the model will be given

Write these down before opening a tool:

- **One row is one what?** A customer, a visit, a sentence, an image, a day of one store. Many
  mistakes below come from treating rows as separate when several belong to one person, document,
  recording, or stretch of time.
- **The target:** what the model must produce, and who or what produced it in this data.
- **What is known at the moment the model is asked.** For each column or field: is it there
  before the answer exists, or was it filled in afterwards?
- **Where the data came from**, which version, under what license, and whether it may be used to
  train a model.

Then read real rows, not the description: the first few, a random few, the longest, the shortest,
and a few of the rarest label. Data is often sorted, so the first rows alone mislead.

## 2. Profile the whole of it

`exploratory-data-analysis` profiles a table and audits a split for you; `huggingface-datasets`
reads a dataset on Hugging Face without downloading it. Get, for the whole data or a random
sample (and say which):

- how many rows, and each column's type, missing share, and number of distinct values;
- for numbers, the range and the spread; for text, lengths in the model's own tokens; for audio,
  durations and sample rates; for images, sizes and color modes; for dates, the range and gaps;
- how many rows each label has;
- the same thing written several ways: a label spelled three ways, numbers stored as text, dates
  in two formats, mixed units.

## 3. Remove copies before anything is split

- **Exact copies:** hash each row's input and count repeats.
- **Near copies:** text that differs only in case, spacing, punctuation, or a filled-in name;
  images that are resized, cropped, or neighboring frames of one video; table rows equal in every
  column but the id. Normalize and hash first. Then find what a hash misses by similarity: shared
  runs of words or characters (MinHash) for text, a perceptual hash for images, embedding
  distance for any kind. Read the closest pairs to set the cut-off, and run the same check across
  the portions once they are made.
- **The same input with different targets** is not a copy. Where the work has one right answer
  for an input, it is a conflict: settle it or drop both, and count them. Where several answers
  are right (two pages that both answer a question, two good replies) or the outcome really varies
  (two customers alike in every column, one of whom left), it is data: keep it.

When repeats are real and matter (the same question asked a thousand times), keep them, and treat
each set of copies as one group in the next step so that all of it lands on one side.

## 4. Split by what the model will face

| The data | Split | Tool to look for |
|---|---|---|
| Rows that have nothing to do with each other | At random with a fixed seed; when the target is a label, keeping the mix of labels the same in every portion | a shuffled split, stratified for labels |
| Several rows from one source: a person, customer, patient, document, speaker, scene, device, session | By group: everything from one source on one side | a group split (`GroupKFold`, `StratifiedGroupKFold`, `GroupShuffleSplit`) |
| The model will be asked about what comes later | By time: the test is the latest stretch, the watching portion the stretch before it. A row trains only when its target was already known at the moment the later portion begins, which leaves a gap as long as the stretch the target covers plus any delay before it is recorded | a time split (`TimeSeriesSplit`, backtesting) |
| Both | By group and by time | |
| Too little data for a fixed test to be steady | Cross-validation that follows the same rule, with a final test still kept apart | |

A group split answers "does it work on a source it has never seen". When the same sources come
back in use (returning customers, the same machines), split by time and report the rows from
sources seen in training and the rows from new ones separately.

Make three portions: one to train on, one to watch while training and to make every choice with
(settings, checkpoints, which round is best, when to stop), and a test that is read on the model
to be handed over, not on every round. The test should look like what the model will meet in use,
not like what was easiest to collect, and it needs enough rows of each label to measure that label
at all. `evaluating-a-trained-model` says how to tell a real gain from noise, which sets how large
the watching portion and the test must be.

Save the portions as files or lists of ids, with the seed. Then check them: no id and no input
hash appears in two portions, and no group does when the split was by group. A dataset that
arrives already split gets the same check; published splits carry copies and shared sources too.

## 5. Look for the answer given away

A score that looks too good is a leak until shown otherwise. The known kinds:

- **The test was not kept apart:** a preparation step, a choice of columns, or a setting was
  fitted or chosen with the test rows in view; copies sit on both sides.
- **A field the model will not have when asked:** filled in after the outcome, computed from the
  target, or standing in for it (a discharge code when predicting a diagnosis, a refund date when
  predicting a return). Ids, file names, folder names, and row order can carry the label.
- **The test does not match the use:** the future was in training, related rows are on both
  sides, or the test was sampled in a way the real inputs will not be.

Checks that find them: ask of every field whether it is known at the moment the model is asked;
fit a simple model on each field alone, on the training portion, and distrust any one field that
nearly gets the answer by itself; look at whether a value is missing more often for one label than another; for images,
audio, and text, look for a shortcut that is not the content (a watermark, a background, the
recording device, a source's formatting, the length).

## 6. Fit every preparation step on the training portion only

This covers anything that learns from data: filling missing values, scaling, encoding categories,
a vocabulary or tokenizer trained on the data, choosing columns, reducing dimensions, and the mean
and spread used to normalize images or one series. Fit on the training portion, apply unchanged to
all three. Put the steps in the library's pipeline with the model so that cross-validation refits
them inside each fold and the same steps run when the model is used. Choose settings on the
watching portion, never on the test.

Three steps follow rules of their own. An encoding built from the target is fitted out of fold
inside the training portion as well, so no row is encoded with its own answer (scikit-learn's
`TargetEncoder` does this). Balancing the labels and augmentation change training rows only; the
watching portion and the test stay as the data came. A decision threshold is chosen on the watching
portion.

## 7. Missing and odd values

- **Missing:** find every way it is written (empty, `NA`, `-1`, `999`, `0`, "unknown"). Decide
  per column and write it down: drop the column, drop the rows, or fill with a value fitted on
  the training portion, adding a column that says "was missing" when the gap itself may mean
  something. Where training learns from a given target, rows without one leave training and the
  test.
- **Odd values:** an impossible value (a negative age, a birth date in the future, a 0-second clip) is
  an error to fix or drop. A rare but real value is data: keep it, and choose a scale or a loss
  that copes. A flag from a rule of thumb is a reason to look, never a reason to delete.

## 8. Labels

- **One set of labels.** Merge spellings, and settle what to do with labels that overlap.
- **Count them in each portion.** A label with a handful of test rows gets a score too shaky to
  act on: gather more, merge it where the work allows, or report its count beside its score.
- **Uneven labels:** leave the test at its natural mix. Help the rare labels in training only
  (weights in the loss, resampling the training portion, or a threshold chosen on the watching
  portion), and judge with per-label measures.
- **Wrong labels:** labeled data has them, test sets included. To find them, get predictions for
  training rows from a model that did not train on those rows (cross-validation; for data split by
  time, a model trained on earlier rows only, which leaves the first stretch unchecked), list the
  rows where the model is confident and disagrees with the label, and read the top of that list by
  eye. The `cleanlab` library does
  this for text, tables, images, and audio. Fix or drop what is wrong in training. Change a test
  label only on a person's reading, and report how many changed.
- **Answers a model will copy:** for prompt and answer pairs, check a sample of the answers are
  right and complete. A model trained on wrong answers learns them.

## 9. Private data, before anything is uploaded

Look for names, email addresses, phone numbers, street addresses, account and card numbers,
passwords and keys, and health or money details: in text columns, in file names, and in what
files carry inside them (the place a photo was taken, a speaker's name). Tell the person what
kinds were found and how many, never the values. Remove or mask them unless the person says the
model needs them and the data may be used that way. A fine-tuned model can repeat its training
text word for word.

## 10. Too big, or too small

- **Bigger than memory:** read it as a stream or in chunks, keep it in a columnar file (Parquet,
  Arrow), and prepare it on the machine that trains. Profile a random sample, not the first
  rows, and say a sample was used.
- **Too small:** say so before training. Cross-validate, pick a smaller model or one that needs
  few examples, or gather more. Extra examples made by changing real ones, or written by a model,
  go into the training portion only and are made after the split;
  `evaluating-a-trained-model` covers a test that has to be written too.

## What to check by kind of data

| Data | Check in particular |
|---|---|
| A table | Id columns left in as features; columns filled in after the outcome; categories with thousands of values; mixed units; encodings built from the target outside the folds |
| Labeled text | Near copies and templates; length against the model's limit, and how many rows get cut; mixed languages; boilerplate that gives the label away (a signature, a source tag) |
| Prompt and answer pairs, conversations | The model's own chat template; answers that are wrong or cut off; near-copy prompts; token lengths. `dataset-curation` has the checks |
| Pairs for search or matching | The same query wording on both sides; other items that also answer a query counted as wrong; a test collection with enough wrong items to be hard |
| A time series | Even spacing, gaps, and repeated timestamps; time zones and clock changes; scaling fitted on the training stretch of each series; only inputs known ahead of time. `backtesting-configuration` has the splits |
| Images | Files that do not open; mixed sizes and color modes; the rotation tag; near copies, frames of one video, or one subject on both sides; the label in the file name |
| Audio | Sample rate and channels; clipping and silence; very long or very short clips; one speaker or one recording on both sides; transcripts written to one convention |

## The record

Write `data.md` in the run's folder, and keep the script that made the portions beside it:

- the source, its version or revision, and its license;
- the count after every step, and what was removed and why;
- the split rule, the seed, the size of each portion, and the label counts in each;
- every preparation step and that it was fitted on the training portion;
- problems found and left in;
- a checksum (`sha256sum`) of each final file.

When the data changes between rounds, write the record again. A changed test means earlier
readings no longer compare; say so in the report.

## Signs that send you back here

- A test score far above what others report for this kind of work, or above what a person could do.
- Good on the watching portion, clearly worse on the test.
- Good on the test, poor on fresh inputs from real use.
- One field carrying nearly all of the model's skill.

## Where these rules come from

- scikit-learn, "Common pitfalls and recommended practices" and "Cross-validation: evaluating
  estimator performance" (split first, never fit on the test, pipelines, group and time splits):
  https://scikit-learn.org/stable/common_pitfalls.html,
  https://scikit-learn.org/stable/modules/cross_validation.html
- imbalanced-learn, "Common pitfalls and recommended practices" (resample the training portion
  only, test at the natural mix): https://imbalanced-learn.org/stable/common_pitfalls.html
- Kapoor and Narayanan, "Leakage and the Reproducibility Crisis in ML-based Science" (the kinds
  of leak): https://arxiv.org/abs/2207.07048
- Northcutt, Athalye, and Mueller, "Pervasive Label Errors in Test Sets Destabilize Machine
  Learning Benchmarks" (wrong labels, and how to find them): https://arxiv.org/abs/2103.14749;
  the library: https://docs.cleanlab.ai
- Gebru and others, "Datasheets for Datasets" (the record): https://arxiv.org/abs/1803.09010
- Leskovec, Rajaraman, and Ullman, "Mining of Massive Datasets", chapter 3, "Finding Similar
  Items" (near copies by shingles and MinHash): http://www.mmds.org
