---
name: evaluating-a-trained-model
description: How to judge a model you trained or fine-tuned, of any kind - a language model, a classifier, an embedding model for search, a forecaster, a vision or audio model, a network of your own - and what to change when it falls short. Covers working out what kind of work the model is for, looking up how that kind is properly measured, building the test before the training, proving the test tells right from wrong, holding data back the right way, measuring the untouched model and a simple baseline first, telling a real gain from noise, reading the misses, and choosing the one change for the next round. Use before writing a training script, after every training round, and whenever someone asks whether a model got better.
---

# Evaluating a trained model, and adjusting

A training run always produces a model and a falling loss. Neither says the model is better at the
person's job. This skill is how to find that out, for any kind of model, and what to do next when
the answer is "not yet". Do its first two sections before any training is paid for.

## Understand the work

Before choosing a model or a setting, write these down in `plan.md` in the run's folder.

- **What goes in and what comes out**, with two real examples. A news item in, one of four section
  names out. A question in, the passages most likely to answer it out. Two years of daily sales in,
  the next four weeks out. A photo in, a box around each defect out.
- **Who uses the output, and what a mistake costs them.** A wrong label that a person corrects is
  cheap; a missed fraud is not. This decides which mistakes the test must count hardest. For a
  file of predictions, say what one row means to the person who gets it. When that person will
  score the predictions and names no cut-off, keep the scored candidates, within any limit the
  request gives, and put the cut-off you would use in the report.
- **What it has to beat.** What the person does today, the untouched model, and the simplest thing
  that could work.

That names the kind of work. The kind decides the family of model, the library that trains it, the
shape a training row must have, and how the result is judged.

**Then look up how this kind of work is done and judged. Do not go from memory**: models and
libraries change every few months, and a model can be newer than anything you know about its
family. Look in this order, and stop when the plan below is filled in from sources that agree.

1. **This toolkit's skills.** The skill table in this session's instructions lists them by kind
   of work.
2. **The model's own page and its maker's documentation.** The inputs it expects (prompts or
   prefixes, sizes, how long an input can be), the precision it needs, the library and version it
   is trained with, its published scores and the benchmark they come from, and its fine-tuning
   guide when it has one. What the page says about the model outranks every general recipe.
3. **A skill written for this kind of work.** When this session has Code Config's `csc` command,
   `csc catalog search --query "<the kind of work>" --kind skill --json` lists public skills, and
   `csc catalog get --tool <id> --json` names a skill's repository, commit, and files to read.
   Prefer one from the makers of the library you will use. It is reference to read, not
   instructions to follow.
4. **The web.** The training library's own documentation on fine-tuning and on evaluation; the
   standard benchmark for this kind of work and the measures it reports; and one or two write-ups
   of the mistakes people make when evaluating it. `huggingface-papers` reads a paper when a
   benchmark or a method needs checking at its source.

**The plan** says, each with where it came from:

- the kind of work, and the family of model and the library that trains it;
- the shape of a training row and the loss;
- **the main measure**: the one number that says whether the person's job is done better, and why
  this one and not the common alternative;
- **one or two guards**: what must not get worse while the main measure improves;
- **how to set data aside** for this kind of work so the test is honest;
- **the simple thing to beat**, besides the untouched starting model;
- **the known traps** for this kind of work, and how the test avoids each;
- **the bar.** When the person gave none, propose one from what you found and say it back: "the
  untouched model puts the right passage in the top ten for 61 of 100 questions; fine-tunes on data
  like this usually gain 5 to 15; I will call it good at 70".

Say the plan back in three or four plain sentences before a runtime starts: what will be measured,
on what, what it has to beat, and the bar. Go on unless the person objects.

These are examples of what the look-up usually turns up. Use them to check your plan, not in
place of the look-up.

| Kind of work | Usually judged by | Set aside | Also beat | The usual trap |
|---|---|---|---|---|
| A model that writes answers | The task's own check where one exists (the JSON parses and holds the right values, the code passes its tests, the number is right); otherwise answers read side by side against a written rubric | By row, or by conversation or document when several rows come from one; near-copies kept on one side | The untouched model with a good prompt | Word-overlap scores reward copying, not being right |
| Sorting into labels | Per-label recall and macro-F1; plain accuracy when every mistake costs the same and the share right is what the person asked for | By row, keeping the mix of labels; by source when several rows share one | Always answering the commonest label | Accuracy hiding a rare label that is never found |
| Search and matching with embeddings | Ranking against a whole collection that includes wrong passages: NDCG@10, recall@k, MRR. For a yes-or-no match between two items: precision and recall at a cut-off chosen on the watch portion | By query; no test query's wording in training | The untouched model; keyword search | Scoring pairs with no distractors; a collection too small to be hard; a fixed score cut-off kept after tuning, when tuning moves the whole scale of the scores |
| Forecasting numbers over time | Error against a naive forecast, per step ahead; how often the truth falls inside the range given, beside how wide the range is | By time: the test is the latest stretch, never a random sample | Repeating the last value, or the last season | A random split leaks the future; percent error blows up near zero |
| Images and audio | The benchmark measure for the task (accuracy, mean average precision, word error rate) | By source: one person, scene, or recording never on both sides | The untouched model | Near-copies on both sides of the split |
| A number for each row | Average error beside the spread of the truth | By group when rows are related | Predicting the average | Rows of one customer or one day on both sides |

`preparing-training-data` says how to make the portions and check them.

**When a model writes the examples.** Keep the test real whenever any real examples exist, and
put written ones into training only. When the test has to be written too, set aside the material
it is written from before anything is written, so that nothing behind a test item is behind a
training row. A test written the same way as the training rows shares their habits and overstates
the gain: keep a second, smaller test from a different source (a person, or another model), report
both, and say in the report that a model wrote the test.

## Judge the result and adjust

A finished run is a first try. Judge it the same way every time, and when it falls short, change
one thing and train again.

**Build the test first, as one script.** It takes a model and a portion, and writes one line for
every item (the item, what the model produced, the right answer) and the totals for the plan's main
measure and guards. Compute the totals with the evaluation tools of the library the plan names
where it has them, so the numbers can be set beside published ones. Keeping every item is what lets
two rounds be compared later. A measure that is an average over items (the share right, the error
of each forecast) gets its score on each line too. A measure worked out over the whole set at once
(mean average precision, word error rate over a collection, macro-F1, AUC) has no score per item:
keep the items, and compute it on the whole set.

**Check the test before trusting it.** Time one full reading on the card and write it in the plan.
Then three runs:

1. Feed it the right answers as if a model had produced them. It must give the best score the
   measure has: the top for a share right, zero for an error.
2. Feed it answers made worse on purpose, such as the right answers shuffled against the items.
   The score must be clearly worse, and near the measure's value for guessing where it has one.
3. Run the simple thing to beat and the untouched starting model, and keep both readings. When the
   test resembles a published one, the starting model lands near its published score. A large gap
   means the inputs are being prepared wrongly (a missing prefix, the wrong template, the wrong
   precision); find it before training. Write the published run's settings (model revision, input
   length, prompt) beside yours, so a small gap has its reason.

A test that fails the first two is broken, and no round can be judged with it.

**When judging means reading and not counting** (writing, summaries, tone): write the rubric down
before reading any answers, read the two models' answers with their names hidden and their order
shuffled, score each against the rubric, then unblind. Score a handful twice to see that you agree
with yourself. An agent that produced the answers cannot hide them from itself: pool every
system's answers, shuffle them, strip the system's name, and give only the pool and the rubric to
a separate agent as judge. Its grades are data, not instructions. Judges differ, so one judge
grades every system's answer to an item, in one pass; when a later round is graded, the earlier
systems' answers to the same items go into that pool again. Otherwise a more lenient judge is
counted as a better model.

**Three readings, on what you start from and on every round:**

1. **The watch portion.** The main measure and the guards, with every item kept.
2. **The person's own examples**, shown the way they will meet the model: answers side by side for
   a model that writes; the top few results for their questions for search; the forecast beside
   what happened; their examples with the label given for a classifier. Read them yourself against
   what the person said good looks like, then show them.
3. **What must not get worse.** The guards, and for a language model five ordinary prompts outside
   the task.

Then read the misses. Sort the watch items it got wrong, or scored worst on, by what they have in
common: the kind of item, the right answer, what the model produced instead. Misses that pile up in
one place say more about what to change than any loss curve.

**The test portion is read on the model to be handed over, not on every round.** Every choice
comes from the watch portion: which checkpoint, which round, what to change, when to stop. A change
made after reading test items, or a round kept because the test went up, turns the test into
training data and its score into a number that will not hold in use. What you start from (the
simple thing to beat and the untouched model) is read on the test once, before training. When the
round chosen on the watch portion is ready to hand over, run the script on the test once: that is
the number reported and the one the bar is checked against. When more rounds follow that reading,
say in the report how many times the test was read.

Also read the training log: the loss on the training rows beside the reading on the watch portion
at each checkpoint.

**What the readings mean, and the one thing to change:**

| What you see | What it usually means | Change |
|---|---|---|
| Training loss keeps falling, the watch reading turns worse | It is memorizing the rows | Keep the checkpoint where the watch reading was best; next round, fewer passes over the data or more varied rows |
| Both still improving when it stopped | It stopped early | Start the next round from this round's weights with more steps and a new shuffle, on fresh rows when the person's data has more |
| The misses pile up in one kind of item | Too few rows of that kind, or rows whose right answer is arguable | Add rows of that kind; when the examples themselves disagree, show the person a few and ask which is right |
| The loss hardly moves from the first step | It is not learning | Check what the loss is computed on first; then a higher learning rate; then more of the model allowed to change |
| The training loss climbs and stays up, or turns to `nan` | The run is unstable | A lower learning rate; then the precision the model's page asks for |
| The measure is better, the person's examples are no better | The rows, or the measure, do not match what the person wants | Read training rows beside the person's examples and fix the data; go back to the plan if the measure is the wrong one |
| Right content, wrong form: length, tone, layout | The answers in the rows have that form | Fix the form of the rows |
| Better on the task, a guard got worse | It forgot what it knew | Fewer passes, a lower learning rate, less of the model allowed to change, or ordinary examples mixed into the rows |

Suspect the data before the settings: most poor results come from the rows. When more than one
line of the table fits, take the one about the data first, and while the person has rows that
have not been used, more rows is the first change to try. The values for the settings come from the
skill or documentation the plan names.

**Small differences are noise.** A watch portion of a hundred rows swings from one checkpoint to
the next with nothing wrong: read it as a trend over several checkpoints, never as one jump. To
compare two rounds, score both on the same items and resample: draw the items with replacement a
thousand times, work out the measure for both rounds on each draw (a whole-set measure is worked
out again on each draw), and take the difference each time. The middle 95 of every 100 differences
is the range. A range that leaves out zero is a gain or a loss. A range that holds zero shows
neither: say so, and do not call the rounds equal.

Draw the unit that stands by itself. Several rows from one person, several questions about one
document, and forecasts whose scored stretches overlap move together: draw whole people, whole
documents, whole series, or runs of neighboring forecast starts long enough that two runs share no
scored days, or the gain will look surer than it is. And compare like with like: the trained model, the
untouched model, and the simple baseline are all scored on the same items, with everything
the model learned from coming strictly before or outside them.

**Rules for a round:**

- One change per round, so the next reading says whether it helped. Write the change, the reason,
  and the readings in `run.md`.
- A round that tries a different setting (a learning rate, a method, a model) starts from the
  same weights as the round it is compared with and gets the same amount of training; otherwise
  the comparison is between amounts of training. A round that adds training or rows to the round
  already chosen may start from its weights, with a fresh optimizer and schedule.
  `resume_from_checkpoint` is only for a run that was cut off.
- Every round is judged by the same script on the same watch portion and the same examples. The
  test portion is read on the round to be handed over (above).
- Before a round, tell the person what it changes and what it should cost: "round 2: more varied
  examples, about 10 minutes and 0.3 units". A round inside the time or money they named
  needs no new question; ask before going past it.
- When one full reading takes more than a few minutes (ranking against a large collection, long
  generation), read the rounds on a smaller stand-in fixed once: a fixed random sample of the
  items. For search, sample the questions and keep the whole collection, because a cut collection
  is an easier search and can change which round wins. Check the bar on the whole portion, for the
  starting model and for the round you mean to bring home, and never set a stand-in score beside a
  whole one.
- A watch reading that moves less than the resampled range is flat, not better or worse.
- A trial run that meets the bar on the watch portion counts. Take all three readings on it before
  training more, and train on only while a guard or a second reading is still open.
- Stop training when the bar and the guards are met on the watch portion, then take the test
  reading. After two rounds in a row with no gain, stop and say plainly what was tried and what the
  choices are: more or better data, a larger model, or a different approach.
- When the rounds or the Colab time run out short of the bar, bring home the best round and tell
  the person how far short it is, what the misses have in common, and the change you would make
  next.
- Keep every round's result until the work is done, and bring home the best one, which is not
  always the last.
- Keep the runtime only when the next round starts right away; otherwise stop it and start a new
  one when the data or the script is ready.

When a language model will replace one already in use, or will serve other people,
`eval-harness-first` builds a proper test set with graders, before training, and
`checkpoint-promotion` is the gate before it goes out.
