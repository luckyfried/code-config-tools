# /// script
# dependencies = [
#     "transformers>=5.2.0",
#     "accelerate>=1.1.0",
#     "timm",
#     "datasets>=4.0",
#     "scikit-learn",
#     "torchvision",
#     "trackio",
#     "huggingface_hub",
# ]
# ///
# Tracking is off unless `--report_to trackio` is passed.

"""Fine-tuning any Transformers or timm model supported by AutoModelForImageClassification using the Trainer API."""

import logging
import re
import os
import sys
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import json

import numpy as np
import torch
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from datasets import DatasetDict, load_dataset, load_from_disk
from torchvision.transforms import (
    Compose,
    Normalize,
    RandomHorizontalFlip,
    RandomResizedCrop,
    ToTensor,
)

import transformers
from transformers import (
    AutoConfig,
    AutoImageProcessor,
    AutoModelForImageClassification,
    DefaultDataCollator,
    HfArgumentParser,
    EarlyStoppingCallback,
    Trainer,
    TrainingArguments,
    set_seed,
)
from transformers.trainer import EvalPrediction
from transformers.utils import check_min_version
from transformers.utils.versions import require_version


logger = logging.getLogger(__name__)


def load_image_data(name, config_name=None, cache_dir=None, trust_remote_code=False):
    """Load a dataset from the Hub, from a local image folder, or from a folder written by `save_to_disk`."""
    if os.path.isdir(name):
        saved = any(os.path.exists(os.path.join(name, f)) for f in ("dataset_dict.json", "state.json"))
        if saved:
            data = load_from_disk(name)
            return data if isinstance(data, DatasetDict) else DatasetDict({"train": data})
        return load_dataset("imagefolder", data_dir=name, cache_dir=cache_dir)
    return load_dataset(name, config_name, cache_dir=cache_dir, trust_remote_code=trust_remote_code)

check_min_version("4.57.0.dev0")
require_version("datasets>=2.0.0")


@dataclass
class DataTrainingArguments:
    dataset_name: str = field(
        default="ethz/food101",
        metadata={"help": "A dataset on the Hub, a local image folder (`imagefolder` layout), or a folder written by `save_to_disk`."},
    )
    dataset_config_name: str | None = field(
        default=None,
        metadata={"help": "The configuration name of the dataset to use (via the datasets library)."},
    )
    train_val_split: float | None = field(
        default=0.15,
        metadata={"help": "Fraction to split off of train for validation (used only when no validation split exists)."},
    )
    max_train_samples: int | None = field(
        default=None,
        metadata={"help": "Truncate training set to this many samples (for debugging / quick tests)."},
    )
    early_stopping_patience: int = field(
        default=0,
        metadata={
            "help": (
                "End the run after this many evaluations in a row with no gain in --metric_for_best_model. "
                "Needs --load_best_model_at_end. 0 turns it off."
            )
        },
    )
    max_eval_samples: int | None = field(
        default=None,
        metadata={"help": "Truncate evaluation set to this many samples."},
    )
    image_column_name: str = field(
        default="image",
        metadata={"help": "The column name for images in the dataset."},
    )
    label_column_name: str = field(
        default="label",
        metadata={"help": "The column name for labels in the dataset."},
    )
    hold_out_test: bool = field(
        default=False,
        metadata={"help": "Leave the test split unread; the final evaluation then uses the validation split."},
    )


@dataclass
class ModelArguments:
    model_name_or_path: str = field(
        default="timm/mobilenetv3_small_100.lamb_in1k",
        metadata={"help": "Path to pretrained model or model identifier from huggingface.co/models."},
    )
    config_name: str | None = field(
        default=None,
        metadata={"help": "Pretrained config name or path if not the same as model_name."},
    )
    cache_dir: str | None = field(
        default=None,
        metadata={"help": "Where to store pretrained models downloaded from the Hub."},
    )
    model_revision: str = field(
        default="main",
        metadata={"help": "The specific model version to use (branch, tag, or commit id)."},
    )
    image_processor_name: str | None = field(
        default=None,
        metadata={"help": "Name or path of image processor config."},
    )
    ignore_mismatched_sizes: bool = field(
        default=True,
        metadata={"help": "Allow loading weights when num_labels differs from pretrained checkpoint."},
    )
    token: str | None = field(
        default=None,
        metadata={"help": "Auth token for private models / datasets."},
    )
    trust_remote_code: bool = field(
        default=False,
        metadata={"help": "Whether to trust remote code from Hub repos."},
    )


def last_complete_checkpoint(folder):
    """The newest checkpoint the trainer finished writing, and the state it recorded. The state
    file is written last, so a checkpoint cut short by a machine that stopped has none that reads
    and is passed over."""
    found = {}
    for name in os.listdir(folder):
        number = re.fullmatch(r"checkpoint-(\d+)", name)
        if number:
            try:
                with open(os.path.join(folder, name, "trainer_state.json")) as f:
                    found[int(number.group(1))] = (os.path.join(folder, name), json.load(f))
            except (OSError, ValueError):
                pass
    return found[max(found)] if found else (None, None)


class EarlyStopping(EarlyStoppingCallback):
    """Early stopping that can also be turned on for a run already under way. A checkpoint written
    without it holds no entry for it, and the trainer's next save looks that entry up."""

    def on_train_begin(self, args, state, control, **kwargs):
        super().on_train_begin(args, state, control, **kwargs)
        state.stateful_callbacks.setdefault(type(self).__name__, self.state())


def build_train_transforms(image_processor):
    """The training transform (a random crop and a flip) at the size and normalization the image processor states."""
    timm_config = getattr(image_processor, "data_config", None)
    if timm_config:
        # A timm model states its own input size and normalization; they differ from model to model.
        img_size = tuple(timm_config["input_size"][1:])
        normalize = Normalize(mean=timm_config["mean"], std=timm_config["std"])
    else:
        size = getattr(image_processor, "size", None) or {}
        if "shortest_edge" in size:
            img_size = size["shortest_edge"]
        elif "height" in size and "width" in size:
            img_size = (size["height"], size["width"])
        else:
            img_size = 224
        if getattr(image_processor, "image_mean", None):
            normalize = Normalize(mean=image_processor.image_mean, std=image_processor.image_std)
        else:
            normalize = Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    return Compose([RandomResizedCrop(img_size), RandomHorizontalFlip(), ToTensor(), normalize])


def main():
    parser = HfArgumentParser((ModelArguments, DataTrainingArguments, TrainingArguments))
    if len(sys.argv) == 2 and sys.argv[1].endswith(".json"):
        model_args, data_args, training_args = parser.parse_json_file(json_file=os.path.abspath(sys.argv[1]))
    else:
        model_args, data_args, training_args = parser.parse_args_into_dataclasses()

    # The same command starts a run and continues it: an output folder that already holds a
    # checkpoint is resumed from its newest one.
    # A model's new layers are drawn at random when it is built: seed before that, so --seed repeats a run.
    set_seed(training_args.seed)

    if training_args.do_train and training_args.resume_from_checkpoint is None and os.path.isdir(training_args.output_dir):
        training_args.resume_from_checkpoint, state = last_complete_checkpoint(training_args.output_dir)
        if training_args.resume_from_checkpoint:
            # A run that reached its target and wrote its result is left as it is: started again, the
            # trainer takes one more step and writes the result over.
            reached = (
                state["global_step"] >= training_args.max_steps
                if training_args.max_steps > 0
                else state["epoch"] >= training_args.num_train_epochs
            )
            if reached and os.path.isfile(os.path.join(training_args.output_dir, "train_results.json")):
                print(f"ALREADY_FINISHED {training_args.output_dir}", flush=True)
                return
            print(f"RESUMING_FROM {training_args.resume_from_checkpoint}", flush=True)

    # --- Hub authentication ---
    from huggingface_hub import login
    hf_token = os.environ.get("HF_TOKEN") or os.environ.get("hfjob")
    if hf_token:
        login(token=hf_token)
        training_args.hub_token = hf_token
        logger.info("Logged in to Hugging Face Hub")
    elif training_args.push_to_hub:
        logger.warning("HF_TOKEN not found in environment. Hub push will likely fail.")

    use_trackio = "trackio" in (training_args.report_to or [])
    if use_trackio:
        import trackio

        trackio.init(project=training_args.output_dir, name=training_args.run_name)

    # --- Logging ---
    logging.basicConfig(
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        datefmt="%m/%d/%Y %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    if training_args.should_log:
        transformers.utils.logging.set_verbosity_info()

    log_level = training_args.get_process_log_level()
    logger.setLevel(log_level)
    transformers.utils.logging.set_verbosity(log_level)
    transformers.utils.logging.enable_default_handler()
    transformers.utils.logging.enable_explicit_format()

    logger.warning(
        f"Process rank: {training_args.local_process_index}, device: {training_args.device}, "
        f"n_gpu: {training_args.n_gpu}, distributed training: "
        f"{training_args.parallel_mode.value == 'distributed'}, 16-bits training: {training_args.fp16}"
    )
    logger.info(f"Training/evaluation parameters {training_args}")

    # --- Load dataset ---
    dataset = load_image_data(
        data_args.dataset_name,
        data_args.dataset_config_name,
        cache_dir=model_args.cache_dir,
        trust_remote_code=model_args.trust_remote_code,
    )
    if data_args.hold_out_test and "test" in dataset:
        if "validation" not in dataset and not data_args.train_val_split:
            raise ValueError("--hold_out_test needs a validation split or --train_val_split to evaluate on.")
        del dataset["test"]
        logger.info("Test split left unread (--hold_out_test)")

    # --- Resolve label column ---
    label_col = data_args.label_column_name
    if label_col not in dataset["train"].column_names:
        candidates = [c for c in dataset["train"].column_names if c in ("label", "labels", "class", "fine_label")]
        if candidates:
            label_col = candidates[0]
            logger.info(f"Label column '{data_args.label_column_name}' not found, using '{label_col}'")
        else:
            raise ValueError(
                f"Label column '{data_args.label_column_name}' not found. "
                f"Available columns: {dataset['train'].column_names}"
            )

    # --- Discover labels ---
    label_feature = dataset["train"].features[label_col]
    if hasattr(label_feature, "names"):
        label_names = label_feature.names
    else:
        unique_labels = sorted(set(dataset["train"][label_col]))
        label_names = [str(l) for l in unique_labels]

    num_labels = len(label_names)
    id2label = dict(enumerate(label_names))
    label2id = {v: k for k, v in id2label.items()}
    logger.info(f"Number of classes: {num_labels}")

    # --- Labels that are not already 0..n-1 (names, or numbers such as 1 and 2) become class numbers ---
    if not hasattr(label_feature, "names") and unique_labels != list(range(num_labels)):
        logger.info("Remapping labels to class numbers")
        class_number = {value: number for number, value in enumerate(unique_labels)}
        for split_name in list(dataset.keys()):
            dataset[split_name] = dataset[split_name].map(
                lambda value: {label_col: class_number[value]}, input_columns=[label_col]
            )

    # --- Shuffle + Train/val split ---
    dataset["train"] = dataset["train"].shuffle(seed=training_args.seed)

    data_args.train_val_split = None if "validation" in dataset else data_args.train_val_split
    if isinstance(data_args.train_val_split, float) and data_args.train_val_split > 0.0:
        split = dataset["train"].train_test_split(data_args.train_val_split, seed=training_args.seed)
        dataset["train"] = split["train"]
        dataset["validation"] = split["test"]

    # --- Truncate ---
    if data_args.max_train_samples is not None:
        max_train = min(data_args.max_train_samples, len(dataset["train"]))
        dataset["train"] = dataset["train"].select(range(max_train))
        logger.info(f"Truncated training set to {max_train} samples")
    if data_args.max_eval_samples is not None and "validation" in dataset:
        max_eval = min(data_args.max_eval_samples, len(dataset["validation"]))
        dataset["validation"] = dataset["validation"].select(range(max_eval))
        logger.info(f"Truncated validation set to {max_eval} samples")

    # --- Load model & image processor ---
    common_pretrained_args = {
        "cache_dir": model_args.cache_dir,
        "revision": model_args.model_revision,
        "token": model_args.token,
        "trust_remote_code": model_args.trust_remote_code,
    }

    config = AutoConfig.from_pretrained(
        model_args.config_name or model_args.model_name_or_path,
        num_labels=num_labels,
        label2id=label2id,
        id2label=id2label,
        **common_pretrained_args,
    )

    model = AutoModelForImageClassification.from_pretrained(
        model_args.model_name_or_path,
        config=config,
        ignore_mismatched_sizes=model_args.ignore_mismatched_sizes,
        **common_pretrained_args,
    )

    image_processor = AutoImageProcessor.from_pretrained(
        model_args.image_processor_name or model_args.model_name_or_path,
        **common_pretrained_args,
    )

    # --- Build transforms ---
    train_transforms = build_train_transforms(image_processor)

    image_col = data_args.image_column_name

    def preprocess_train(examples):
        return {
            "pixel_values": [train_transforms(img.convert("RGB")) for img in examples[image_col]],
            "labels": examples[label_col],
        }

    def preprocess_val(examples):
        # The self-check sees each picture through the processor saved with the model, which is how
        # the finished model will see it in use.
        images = [img.convert("RGB") for img in examples[image_col]]
        return {
            "pixel_values": list(image_processor(images, return_tensors="pt")["pixel_values"]),
            "labels": examples[label_col],
        }

    dataset["train"].set_transform(preprocess_train)
    if "validation" in dataset:
        dataset["validation"].set_transform(preprocess_val)
    if "test" in dataset:
        dataset["test"].set_transform(preprocess_val)

    # --- Metrics ---
    def compute_metrics(eval_pred: EvalPrediction):
        predictions = np.argmax(eval_pred.predictions, axis=1)
        metrics = {"accuracy": accuracy_score(eval_pred.label_ids, predictions)}
        metrics["balanced_accuracy"] = balanced_accuracy_score(eval_pred.label_ids, predictions)
        metrics["macro_f1"] = f1_score(eval_pred.label_ids, predictions, average="macro")
        return metrics

    # --- Trainer ---
    eval_dataset = None
    if training_args.do_eval:
        if "validation" in dataset:
            eval_dataset = dataset["validation"]
        elif "test" in dataset:
            eval_dataset = dataset["test"]

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset["train"] if training_args.do_train else None,
        eval_dataset=eval_dataset,
        processing_class=image_processor,
        data_collator=DefaultDataCollator(),
        compute_metrics=compute_metrics,
    )

    if data_args.early_stopping_patience > 0:
        trainer.add_callback(EarlyStopping(early_stopping_patience=data_args.early_stopping_patience))

    # --- Train ---
    if training_args.do_train:
        # Checkpoints are written under the model's own layer names, the ones the trainer reads back
        # when it continues a run or reloads its best checkpoint. Written in the older published layout,
        # some models (D-FINE and other renamed ones on transformers 5) get part of their layers back at
        # their starting values. The finished model below is saved in the published layout.
        model.save_pretrained = partial(model.save_pretrained, save_original_format=False)
        train_result = trainer.train(resume_from_checkpoint=training_args.resume_from_checkpoint)
        del model.save_pretrained
        trainer.save_model()
        trainer.log_metrics("train", train_result.metrics)
        trainer.save_metrics("train", train_result.metrics)
        trainer.save_state()

    # --- Evaluate ---
    if training_args.do_eval:
        test_dataset = dataset.get("test", dataset.get("validation"))
        test_prefix = "test" if "test" in dataset else "eval"
        if test_dataset is not None:
            output = trainer.predict(test_dataset, metric_key_prefix=test_prefix)
            trainer.log_metrics(test_prefix, output.metrics)
            trainer.save_metrics(test_prefix, output.metrics)
            # One line per evaluated image, in the split's order, for reading the mistakes.
            logits = torch.from_numpy(np.asarray(output.predictions, dtype=np.float32))
            probabilities = torch.softmax(logits, dim=-1).numpy()
            items_path = os.path.join(training_args.output_dir, f"{test_prefix}_predictions.jsonl")
            with open(items_path, "w") as f:
                for i, (label, probs) in enumerate(zip(output.label_ids, probabilities)):
                    row = {"index": i, "label": id2label[int(label)], "prediction": id2label[int(probs.argmax())]}
                    row["probabilities"] = {id2label[j]: round(float(p), 4) for j, p in enumerate(probs)}
                    f.write(json.dumps(row) + "\n")
            logger.info(f"Wrote {items_path}")

    if use_trackio:
        trackio.finish()

    # --- Push to Hub ---
    kwargs = {
        "finetuned_from": model_args.model_name_or_path,
        "dataset": data_args.dataset_name,
        "tags": ["image-classification", "vision"],
    }
    if training_args.push_to_hub:
        trainer.push_to_hub(**kwargs)
    else:
        trainer.create_model_card(**kwargs)


if __name__ == "__main__":
    main()
