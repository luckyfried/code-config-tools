---
name: train-vision-models
description: Trains and fine-tunes vision models with Hugging Face Transformers scripts that run on any machine with a GPU (a Colab runtime, a workstation, or Hugging Face Jobs) - image classification (timm models such as MobileNetV3, MobileViT, ResNet, ViT/DINOv3, plus any Transformers classifier), object detection (D-FINE, RT-DETR v2, DETR, YOLOS), and SAM/SAM2 segmentation. The data can be a local image folder, a saved dataset, or a dataset on the Hugging Face Hub. Covers the folder and column formats, a format check before GPU time is spent, model choice, settings sized to the amount of data, augmentation, evaluation (accuracy, balanced accuracy and macro-F1 for classification, mAP/mAR for detection, IoU and Dice for masks), per-image predictions, and optional tracking and publishing. Use when the work is training or fine-tuning an image classifier, an object detector, or a segmentation model, or mentions ViT, timm, MobileNet, ResNet, DETR, D-FINE, RT-DETR, SAM, SAM2, bounding boxes, or masks.
---

# Training vision models

Three scripts, one per kind of work. Each is a complete program built on the Transformers
`Trainer`: all settings are command-line arguments, nothing is edited in the file.

| Work | Script | Reference |
|---|---|---|
| Image classification | `scripts/image_classification_training.py` | `references/image_classification_training_notebook.md`, `references/timm_trainer.md` |
| Object detection | `scripts/object_detection_training.py` | `references/object_detection_training_notebook.md` |
| Segmentation from a prompt (SAM / SAM2) | `scripts/sam_segmentation_training.py` | `references/finetune_sam2_trainer.md` |

The segmentation script trains a model that is shown where to look: a box or a point comes with
every image, in training and in use. Work that must cut out shapes with no prompt at all is another
kind, with its own models and training; Transformers' semantic segmentation guide (linked at the
end) covers it.

Use a script as it is. Write your own training loop only for something the script cannot do,
and say in the run's record what that was.

## Where the scripts run

On whatever machine has the GPU: a Colab runtime, a workstation, a rented server. Copy the
script and the data there, install the packages its header lists, and run it with `python`:

```bash
# classification
pip install "transformers>=5.2.0" "accelerate>=1.1.0" timm "datasets>=4.0" scikit-learn torchvision huggingface_hub
# detection also needs
pip install "albumentations>=2.0.8" torchmetrics pycocotools
# segmentation also needs
pip install monai
```

`uv run scripts/<script>.py ...` installs the header's packages by itself where `uv` is present.

Everything a run produces lands in `--output_dir` on that machine: checkpoints, the final
model, `*_results.json`, and for classification `test_predictions.jsonl` or
`eval_predictions.jsonl`. A rented machine's disk goes when the machine does, so copy the
output folder home before stopping it.

Hugging Face Jobs is one more place to run them; `references/hf_jobs_execution.md` has the
whole of it.

## The data: three ways in

`--dataset_name` takes any of:

1. **A dataset on the Hugging Face Hub**: `--dataset_name ethz/food101`.
2. **A local image folder** in the `datasets` library's `imagefolder` layout:
   `--dataset_name /path/to/folder`.
3. **A folder written by `Dataset.save_to_disk` or `DatasetDict.save_to_disk`**, for data you
   built in Python: `--dataset_name /path/to/saved`.

Subfolders named `train`, `validation`, and `test` become the portions.

**Classification, from folders.** The folder name is the label:

```
data/train/<label>/img001.jpg
data/validation/<label>/img090.jpg
data/test/<label>/img120.jpg
```

**Classification, from a list.** Put a `metadata.csv` (or `metadata.jsonl`) beside the images
of each portion, with the image's path relative to that file and a `label` column of names or
whole numbers:

```
data/train/metadata.csv        file_name,label
data/train/0001.png            0001.png,cat
```

**Object detection.** A `metadata.jsonl` per portion. Boxes are `[x, y, width, height]` in
pixels (COCO, `--bbox_format xywh`) or `[x_min, y_min, x_max, y_max]` (Pascal VOC,
`--bbox_format xyxy`). Say which. Left at `auto` the script guesses from the numbers, and the
guess can be wrong when every box sits near the top-left corner; either way it prints
`BBOX_FORMAT <format> (guessed|as given)`. The key must be `category`; integers or strings both
work. An image with no objects stays in, with empty lists. An image that came with boxes and
lost every one of them (no width or height, not four numbers, wholly off the picture) is left
out, and the script prints `DROPPED_PICTURES <count>`:

```json
{"file_name": "0001.png", "objects": {"bbox": [[302.0, 109.0, 73.0, 52.0]], "category": ["helmet"]}}
```

**Segmentation.** A `metadata.jsonl` per portion with the image, its mask (a second image,
named in a column ending `_file_name`), and a prompt: a `prompt` column holding
`{"bbox": [x0, y0, x1, y1]}` or `{"point": [x, y]}`, or a `bbox` or `point` column. Boxes are
`[x_min, y_min, x_max, y_max]` in pixels:

```json
{"file_name": "0001.png", "mask_file_name": "0001_mask.png", "prompt": "{\"bbox\": [12, 30, 200, 180]}"}
```

Column names other than `image`, `label`, `mask`, and `prompt` are passed with
`--image_column_name`, `--label_column_name`, `--mask_column_name`, `--prompt_column_name`,
`--bbox_column_name`, `--point_column_name`.

### The portions are yours to make

When the data has no `validation` portion, the scripts split one off the training portion at
random (`--train_val_split`: 0.15 in the classification and detection scripts, 0.1 in the
segmentation script). A random split is right only when the images
have nothing to do with each other. Photos of one subject, frames of one video, tiles of one
scan, or anything ordered in time must be split by that subject, video, scan, or date, so make
the portions yourself and pass a folder that already has `train` and `validation`.

Every run ends by scoring the `test` portion when the data has one. While you are still
choosing settings, keep it unread: pass `--hold_out_test` to the classification script, or
pass a folder that holds only `train` and `validation`. Read the test once, on the finished
model, by running the script again on the saved model with `--do_eval` and no `--do_train`:

```bash
python scripts/image_classification_training.py --model_name_or_path out/classifier --dataset_name data \
  --output_dir out/final-test --do_eval --no_remove_unused_columns --report_to none
```

The detection and segmentation scripts read a saved model the same way. Detection scores the
`test` portion when the data has one; segmentation scores `validation`, so for its final reading
pass a folder whose `validation` is the test images.

## Check the format before paying for a GPU

Format mismatches are the most common cause of a failed run, and they can be found on a CPU.

- **A Hub dataset:** `python scripts/dataset_inspector.py --dataset username/dataset-name --split train`
  prints `✓ READY` or `✗ NEEDS FORMATTING` with the mapping code to fix it.
- **A local folder:** load it and look.

```python
from datasets import load_dataset
ds = load_dataset("imagefolder", data_dir="data")
print(ds)                       # the portions and their sizes
print(ds["train"].features)     # image, label / objects / mask columns and their types
print(ds["train"][0])
```

The detection script fixes what it can by itself: it converts Pascal VOC boxes to COCO, cuts a
box that runs past the image's edge back to the image, drops a box with no area, adds `image_id`
when it is missing, and turns string categories into integer ids.

## Workflow

```
- [ ] 1. Portions made and the format checked (above)
- [ ] 2. The simple thing to beat is measured (classification: a frozen pretrained model with a
         linear readout on its features, scored on the same validation images)
- [ ] 3. Trial run: --max_train_samples and --max_eval_samples of a few dozen, 1 epoch. It must
         train, evaluate, save, and load back, and the same command with one more epoch must
         print RESUMING_FROM. Fix everything here, where a run costs a minute
- [ ] 4. Settings sized to the data (next section), then the full run
- [ ] 5. Final reading on the test portion, once; mistakes read image by image
```

## Settings sized to the data

The quick starts below are starting points written for datasets of tens of thousands of
images. Size them to what you have.

- **Count steps, not epochs.** Steps = epochs × (training images ÷ the images in one update,
  which is the batch size times any gradient accumulation). Five epochs over 75,000 images at
  batch 32 is about 11,700 steps; five epochs over 1,000 images is 160, which is rarely enough.
  Set `--num_train_epochs` for the steps the data needs, evaluate every epoch (or every N
  steps with `--eval_strategy steps --eval_steps N --save_strategy steps --save_steps N` when
  an epoch is long), and keep the best checkpoint with `--load_best_model_at_end`, which needs
  saves and evaluations on the same schedule.
- **Sweep the learning rate.** It is the setting that moves a fine-tune most, and no single
  default suits every model and dataset. Try three or four values a factor of 3 to 10 apart
  (for example `2e-5`, `1e-4`, `5e-4` with the default AdamW), each from the same starting model
  for the same number of steps, read each on the validation portion, and take the best.
- **Resolution.** Detail that decides the answer has to survive the resize. One published
  recipe (BiT) fine-tunes at 384 pixels for everything but tiny images; a larger size costs about its
  square in memory and time. The classification script takes the size from the model's own
  image processor, so pick a checkpoint made for the size you need (many timm names carry it,
  such as `_384`). Detection takes `--image_square_size`.
- **Augmentation must keep the label true.** The classification script trains with a random
  resized crop and a horizontal flip, and the detection script flips too. That is wrong when the
  crop can cut away the thing that decides the label, or when left and right matter (text, a
  sign, one side of the body). No flag turns them off: take the transform out of the script's
  training transforms, and say so in the run's record. Models lean harder on augmentation and regularization as the training data shrinks, vision
  transformers most of all; MixUp-style mixing pays off on medium and large datasets, not
  small ones.
- **Frozen first, then all of it.** A linear readout on frozen features is both the baseline
  and a safe start. When real use will differ from the training images (other cameras, sites,
  lighting, seasons), full fine-tuning can end up worse on those new conditions than the frozen
  model, even while it scores higher on images like the training ones; fitting the output layer
  first and then fine-tuning everything keeps more of both. The segmentation script trains the
  mask decoder only by default (`--freeze_vision_encoder`, `--freeze_prompt_encoder`).
- **Uneven labels.** Choose the checkpoint by a measure that counts every label:
  `--metric_for_best_model eval_balanced_accuracy` or `eval_macro_f1` in place of
  `eval_accuracy`. The classification script reports all three.
- **A small validation portion is a noisy judge.** With 200 images, one image is half a point of
  accuracy.
  Report how many images a reading rests on, and do not call a difference of a few images a
  gain.

## What all three scripts do

The quick starts further down carry the flags each script needs. The scripts use
`HfArgumentParser`. A plain `bool` argument is a bare flag (`--do_train`) and
is negated with `--no_` (`--no_remove_unused_columns`). An `Optional[bool]` argument must be
given its value (`--greater_is_better True`); a bare `--greater_is_better` fails with
`error: expected one argument`.

- **Continue a run.** The same command starts a run and continues it: when `--output_dir`
  already holds a checkpoint, the run goes on from the newest one that was written whole (one
  cut short by a machine that stopped is passed over) and prints `RESUMING_FROM <folder>`. A new
  attempt needs a new `--output_dir`. A command whose run already reached its target prints
  `ALREADY_FINISHED <folder>` and trains nothing: raise `--num_train_epochs` or `--max_steps`
  to train further, or score the saved model with `--model_name_or_path <folder> --do_eval`
  and no `--do_train`. Leave `--save_only_model` off: its checkpoints hold no optimizer or
  schedule, so a run cannot go on from them.
  On a reload the trainer can print `There were missing keys in the checkpoint model loaded`
  naming layers that share their weights with layers the file does hold (D-FINE's `bbox_embed`
  and `class_embed`, SAM's `prompt_encoder.shared_embedding`); those loads are whole. The check
  that settles it for any model: the score after the reload equals that checkpoint's own.
- **End themselves.** `--early_stopping_patience N` ends the run after N evaluations in a row
  with no gain in `--metric_for_best_model`. It needs that flag and an `--eval_strategy`. Which
  weights are saved at the end is a separate choice: the best checkpoint with
  `--load_best_model_at_end`, the last without it. It can be added to a run that is continued.
  The count of evaluations with no gain starts again when a run is continued; add
  `--restore_callback_states_from_checkpoint` to carry it over.
- **Repeat a run.** `--seed N` (42 when left out) fixes the model's new layers, the batch order,
  and the augmentations, so one command run twice starts from the same model and sees the same
  batches; on a GPU the results can still differ in their last digits. Two or three seeds show
  how far a score moves by chance, which is the yardstick for calling a difference a gain.
- **Warm-up.** `--warmup_steps` takes a number of steps. A share of all steps is
  `--warmup_steps 0.1` on current Transformers, which has no `--warmup_ratio`; a release that
  refuses the fraction takes `--warmup_ratio 0.1`.

## Choosing a model

Models that score higher on ImageNet tend to transfer better, as fixed features and when
fine-tuned, so pick by the accuracy you need and the size you can serve. Start small to get
the whole path working, then move up.

### Image classification

Every `timm/` model loads through `AutoModelForImageClassification`
(`references/timm_trainer.md`).

| Model | Params | Use case |
|-------|--------|----------|
| `timm/mobilenetv3_small_100.lamb_in1k` | 2.5M | Very light: phones and edge devices, fastest training |
| `timm/mobilevit_s.cvnets_in1k` | 5.6M | Mobile transformer: good accuracy for its speed |
| `timm/resnet50.a1_in1k` | 25.6M | Strong, well-studied CNN baseline |
| `timm/vit_base_patch16_dinov3.lvd1689m` | 86.6M | Best accuracy: DINOv3 self-supervised ViT |

### Object detection

| Model | Params | Use case |
|-------|--------|----------|
| `ustc-community/dfine-small-coco` | 10.4M | Best starting point: fast and accurate |
| `PekingU/rtdetr_v2_r18vd` | 20.2M | Lightweight real-time detector |
| `ustc-community/dfine-large-coco` | 31.4M | Higher accuracy, still efficient |
| `PekingU/rtdetr_v2_r50vd` | 43M | Strong real-time baseline |
| `ustc-community/dfine-xlarge-obj365` | 63.5M | Best accuracy (pretrained on Objects365) |
| `PekingU/rtdetr_v2_r101vd` | 76M | Largest RT-DETR v2 variant |

### SAM / SAM2 segmentation

| Model | Params | Use case |
|-------|--------|----------|
| `facebook/sam2.1-hiera-tiny` | 38.9M | Fastest SAM2, for quick experiments |
| `facebook/sam2.1-hiera-small` | 46.0M | Best starting point |
| `facebook/sam2.1-hiera-base-plus` | 80.8M | More capacity for hard shapes |
| `facebook/sam2.1-hiera-large` | 224.4M | Best SAM2 accuracy, needs more memory |
| `facebook/sam-vit-base` | 93.7M | Original SAM, ViT-B |
| `facebook/sam-vit-large` | 312.3M | Original SAM, ViT-L |
| `facebook/sam-vit-huge` | 641.1M | Original SAM, ViT-H |

### GPU memory

Every classification and detection model above is under 100M parameters and trains on a 16 GB
GPU such as a T4. SAM2 up to `hiera-base-plus` does too, since only the mask decoder trains.
`sam2.1-hiera-large` and the original SAM models want 24 GB. On an out-of-memory error, lower
the batch size before changing the GPU.

## Quick start: image classification

```bash
python scripts/image_classification_training.py \
  --model_name_or_path timm/mobilenetv3_small_100.lamb_in1k \
  --dataset_name data \
  --output_dir out/classifier \
  --num_train_epochs 5 \
  --per_device_train_batch_size 32 --per_device_eval_batch_size 32 \
  --learning_rate 5e-5 \
  --eval_strategy epoch --save_strategy epoch --save_total_limit 2 \
  --load_best_model_at_end --metric_for_best_model eval_accuracy --greater_is_better True \
  --no_remove_unused_columns --hold_out_test \
  --do_train --do_eval --report_to none
```

- `--model_name_or_path`: any `timm/` model or Transformers classifier.
- `--dataset_name`: a Hub dataset id, an image folder, or a saved dataset.
- `--no_remove_unused_columns`: keeps the image column for the transforms.
- `--metric_for_best_model`: `eval_accuracy`, `eval_balanced_accuracy`, or `eval_macro_f1`.
- `--num_train_epochs`, `--learning_rate`: size them to the data (see above).
- `--per_device_train_batch_size`: 16 to 64.
- `--train_val_split`: fraction split off at random when there is no validation portion.
- `--max_train_samples`, `--max_eval_samples`: cut the data down for a trial run.
- `--hold_out_test`: leave the test portion unread.

The final evaluation writes one line per image to `<output_dir>/eval_predictions.jsonl` (or
`test_predictions.jsonl`): its position in the portion, its label, the prediction, and the
probability of every label. Line `i` is image `i` of that portion as loaded.

## Quick start: object detection

```bash
python scripts/object_detection_training.py \
  --model_name_or_path ustc-community/dfine-small-coco \
  --dataset_name data \
  --image_square_size 640 \
  --output_dir out/detector \
  --num_train_epochs 30 \
  --per_device_train_batch_size 8 \
  --learning_rate 5e-5 \
  --eval_strategy epoch --save_strategy epoch --save_total_limit 2 \
  --load_best_model_at_end --metric_for_best_model eval_map --greater_is_better True \
  --no_remove_unused_columns --no_eval_do_concat_batches \
  --do_train --do_eval --report_to none
```

- `--bbox_format xywh` or `xyxy`: how the data's boxes are written (see "The data").
- `--no_eval_do_concat_batches`: images have different numbers of boxes.
- `--image_square_size`: 480 for fast iteration, 800 for better accuracy.
- `--num_train_epochs`: 30 is typical with a few thousand images.
- After training it prints `BEST_CHECKPOINT <folder>` when it kept a best checkpoint.
- Using the trained detector: the saved processor fits each image inside a square and pads the
  rest, and boxes come back as shares of that square. Pass `(longer side, longer side)` as
  `target_sizes` to `post_process_object_detection`, not the image's height and width. Check a
  scoring script of your own against the trainer's `eval_map` on the same images before trusting
  it.
- `--train_val_split`, `--max_train_samples`, `--max_eval_samples`: as for classification.

## Quick start: SAM / SAM2 segmentation

```bash
python scripts/sam_segmentation_training.py \
  --model_name_or_path facebook/sam2.1-hiera-small \
  --dataset_name data \
  --prompt_type bbox --prompt_column_name prompt \
  --output_dir out/sam2 \
  --num_train_epochs 30 \
  --per_device_train_batch_size 4 \
  --learning_rate 1e-5 \
  --logging_steps 1 \
  --eval_strategy epoch --save_strategy epoch --save_total_limit 2 \
  --load_best_model_at_end --metric_for_best_model eval_loss --greater_is_better False \
  --remove_unused_columns False --dataloader_pin_memory False \
  --do_train --do_eval --report_to none
```

- `--model_name_or_path`: a SAM or SAM2 model, or a folder a run saved; the script reads which from the model's
  config.
- `--prompt_type`: `bbox` or `point`. Point prompts are one point per picture, or the same number
  of points in every row.
- `--prompt_column_name`, `--bbox_column_name`, `--point_column_name`, `--mask_column_name`:
  where the prompt and the mask are.
- `--freeze_vision_encoder`, `--freeze_prompt_encoder`: both on by default, so only the mask
  decoder trains.
- `--remove_unused_columns False` keeps the prompt columns; `--dataloader_pin_memory False`
  because the script's collator does not work with pinned memory.

Each evaluation reports `eval_loss` (Dice plus cross-entropy). The final one adds `eval_iou` and
`eval_dice`, the mean over the validation images of each predicted mask against the true one, at
the model's 256-pixel mask size. A score at that size says little about thin parts and fine
edges: where those matter, score the masks at the image's own size as well. The original SAM
pads a picture to a square, and this score is taken over the whole square, so anything predicted
in the padding counts as wrong; a score at the image's own size leaves the padding out.

## Tracking and publishing

Both are off unless the person asks for them.

- **Tracking:** `--report_to trackio` (after `pip install trackio`) opens a Trackio project
  named after `--output_dir`. `wandb`, `tensorboard`, and `mlflow` work the same way.
- **Publishing:** `--push_to_hub --hub_model_id username/model-name --hub_private_repo True`,
  with `HF_TOKEN` set to a token that can write. `--push_to_hub` is the switch that uploads.
  `--hub_private_repo True` makes the repository the upload creates private; one that already
  exists keeps the visibility it has, so check it before uploading. Leave `--hub_private_repo`
  out only when the person asked for a public model. `references/hub_saving.md` covers the
  checks. Without `--push_to_hub` the script writes the model and a model card to
  `--output_dir` and uploads nothing.

A base model or dataset that needs a login reads `HF_TOKEN` from the environment.

## Common failures

- **Out of memory:** lower `--per_device_train_batch_size` (4, then 2), lower the image size,
  then a larger GPU.
- **Dataset format errors:** check the format first (above). Detection needs `objects.bbox`
  as lists of 4 numbers in pixels and `objects.category`.
- **`KeyError: 'test'`:** the detection script falls back to the validation portion when there
  is no test portion.
- **One class only, "iteration over a 0-d tensor":** the detection script handles the scalar
  per-class metrics torchmetrics returns for a single class.
- **Weak detection:** read per-class mAP to find the starved classes, then more epochs, more
  images of the weak classes, learning rates from 1e-5 to 1e-4, a larger image size.
- **Validation good, test poor:** the portions share something they should not, or the test
  differs from training in a way the validation portion does not. Go back to how the portions
  were made.

More in `references/reliability_principles.md`.

## Reference files

- `scripts/dataset_inspector.py`: format check for a Hub dataset.
- `scripts/estimate_cost.py`: time and cost on Hugging Face Jobs hardware.
- `references/image_classification_training_notebook.md`: classification walkthrough with ViT.
- `references/object_detection_training_notebook.md`: detection walkthrough and augmentation.
- `references/finetune_sam2_trainer.md`: SAM2 walkthrough with a DiceCE loss.
- `references/timm_trainer.md`: timm models with the `Trainer`.
- `references/hf_jobs_execution.md`: running the scripts on Hugging Face Jobs.
- `references/hub_saving.md`: publishing to the Hub.
- `references/reliability_principles.md`: failure prevention.

## Where the sizing rules come from

- Kolesnikov and others, "Big Transfer (BiT): General Visual Representation Learning", section
  3.3 (resolution, when MixUp helps, augmentation that keeps the label):
  https://arxiv.org/abs/1912.11370
- Steiner and others, "How to train your ViT? Data, Augmentation, and Regularization in Vision
  Transformers" (augmentation and regularization against the amount of data):
  https://arxiv.org/abs/2106.10270
- Kumar and others, "Fine-Tuning can Distort Pretrained Features and Underperform
  Out-of-Distribution" (readout first, then fine-tune): https://arxiv.org/abs/2202.10054
- Kornblith, Shlens, and Le, "Do Better ImageNet Models Transfer Better?" (model choice, fixed
  features as a baseline): https://arxiv.org/abs/1805.08974
- Hugging Face `datasets`, "Create an image dataset" (the folder and metadata layouts):
  https://huggingface.co/docs/datasets/image_dataset
- Transformers guides: https://huggingface.co/docs/transformers/tasks/image_classification,
  https://huggingface.co/docs/transformers/tasks/object_detection,
  https://huggingface.co/docs/transformers/model_doc/sam2,
  https://huggingface.co/docs/transformers/tasks/semantic_segmentation
