
from pathlib import Path
from collections import Counter
import random
import shutil
import os

ROOT = Path(__file__).resolve().parent.parent
DATASETS = ROOT / "DATASETS"
OUTPUT = ROOT / "training" / "combined_dataset"

# Unified class IDs
CLASS_NAMES = [
    "crack",
    "spalling",
    "moisture",
    "leakage",
    "abscission",
    "corrosion",
    "bulge",
]

# Original ID -> Unified ID
CUBIT_MAP = {
    0: 0,
    1: 1,
    2: 2,
}

MBDD_MAP = {
    0: 0,
    1: 3,
    2: 4,
    3: 5,
    4: 6,
}

random.seed(42)


def create_directories():
    for split in ["train", "val"]:
        (OUTPUT / "images" / split).mkdir(parents=True, exist_ok=True)
        (OUTPUT / "labels" / split).mkdir(parents=True, exist_ok=True)


def place_image(source, destination):
    try:
        os.link(source, destination)
    except OSError:
        shutil.copy2(source, destination)


def process_pair(image, label, dataset, split, class_map):
    image_name = f"{dataset}_{image.name}"
    label_name = f"{dataset}_{label.name}"

    destination_image = OUTPUT / "images" / split / image_name
    destination_label = OUTPUT / "labels" / split / label_name

    converted_lines = []

    for line in label.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue

        values = line.split()

        if len(values) != 5:
            raise ValueError(f"Invalid annotation in {label}: {line}")

        old_id = int(values[0])

        if old_id not in class_map:
            raise ValueError(
                f"Unknown class ID {old_id} in {label}"
            )

        coordinates = [float(v) for v in values[1:]]

        if any(not 0 <= value <= 1 for value in coordinates):
            raise ValueError(f"Invalid coordinates in {label}")

        new_id = class_map[old_id]
        converted_lines.append(
            f"{new_id} " + " ".join(values[1:])
        )

    place_image(image, destination_image)
    destination_label.write_text(
        "\n".join(converted_lines) + ("\n" if converted_lines else ""),
        encoding="utf-8"
    )


def get_pairs(image_dir, label_dir):
    pairs = []

    for image in sorted(image_dir.iterdir()):
        if image.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue

        label = label_dir / f"{image.stem}.txt"

        if not label.exists():
            raise FileNotFoundError(
                f"Missing label for image: {image}"
            )

        pairs.append((image, label))

    return pairs


def prepare_cubit():
    print("\nPreparing CUBIT...")

    splits = [
        ("train2017", "train"),
        ("val2017", "val"),
    ]

    for source_split, target_split in splits:
        image_dir = DATASETS / "CUBIT" / "images" / source_split
        label_dir = DATASETS / "CUBIT" / "labels" / source_split

        pairs = get_pairs(image_dir, label_dir)

        for image, label in pairs:
            process_pair(
                image, label, "cubit", target_split, CUBIT_MAP
            )

        print(f"CUBIT {target_split}: {len(pairs)} images")


def prepare_mbdd():
    print("\nPreparing MBDD2025...")

    image_dir = DATASETS / "MBDD2025" / "JPEGImages"
    label_dir = DATASETS / "MBDD2025" / "Labels"

    pairs = get_pairs(image_dir, label_dir)

    random.shuffle(pairs)

    split_index = int(len(pairs) * 0.8)

    train_pairs = pairs[:split_index]
    val_pairs = pairs[split_index:]

    for split, split_pairs in [
        ("train", train_pairs),
        ("val", val_pairs),
    ]:
        for image, label in split_pairs:
            process_pair(
                image, label, "mbdd", split, MBDD_MAP
            )

        print(f"MBDD2025 {split}: {len(split_pairs)} images")


def write_yaml():
    yaml_path = OUTPUT / "dataset.yaml"

    content = [
        f"path: {OUTPUT.as_posix()}",
        "train: images/train",
        "val: images/val",
        f"nc: {len(CLASS_NAMES)}",
        "names:",
    ]

    for index, name in enumerate(CLASS_NAMES):
        content.append(f"  {index}: {name}")

    yaml_path.write_text(
        "\n".join(content) + "\n",
        encoding="utf-8"
    )

    print("\nCreated dataset.yaml")


def main():
    if OUTPUT.exists() and any(OUTPUT.iterdir()):
        print("Output folder is not empty.")
        print("Please rename or remove training/combined_dataset first.")
        return

    create_directories()

    prepare_cubit()
    prepare_mbdd()
    write_yaml()

    print("\nDataset preparation completed!")
    print(f"Output location: {OUTPUT}")


if __name__ == "__main__":
    main()
