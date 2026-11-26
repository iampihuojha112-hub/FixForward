# Computer-vision training guide (Windows PowerShell or Colab)

Nothing here has been run on your datasets. Dataset facts (formats, classes) are UNVERIFIED until you check them.
Your original dataset folders are only read. Outputs go to new folders.

## 0. Install
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r ml\requirements.txt
pip install torch ultralytics          # for a GPU, install PyTorch from pytorch.org first
```

## 1. Write your class list yourself
`classes.json`  ->  `["crack", "spalling", "leak"]`  (use the real classes of the dataset you picked)
`class_map.json` ->  `{"crack": 0, "spalling": 1, "leak": 2}`  (only needed for VOC XML)
Do not merge two datasets until you have compared their class lists. Train them separately if unsure.

## 2. If your labels are XML (Pascal VOC), convert them
```powershell
python ml\computer_vision\voc_to_yolo.py --annotations D:\data\MBDD2025\Annotations --class-map class_map.json --out D:\prepared\labels
```
It prints every object name it skipped because it is not in your class map. If labels are already YOLO `.txt`, skip this step
and point `--labels` at them.

## 3. Make leak-free splits
```powershell
python ml\computer_vision\make_splits.py --images D:\data\MBDD2025\JPEGImages --labels D:\prepared\labels --classes classes.json --out D:\prepared\mbdd --seed 42
```
Exact copies and near-duplicate images are kept in the same split. `split_manifest.json` records everything (and which images had no label).
If the dataset already has an official test set you trust, use that instead and tell me.

## 4. Train (repeat with other models to compare)
```powershell
copy ml\computer_vision\configs\example_yolo.yaml ml\computer_vision\configs\run_n.yaml   # edit data: and model:
python ml\computer_vision\train.py --config ml\computer_vision\configs\run_n.yaml
python ml\computer_vision\train.py --config ml\computer_vision\configs\run_n.yaml --resume   # if it stopped
```
Candidates: `yolov8n.pt`, `yolov8s.pt`, `yolo11n.pt` (this step) and Faster R-CNN / SSD (step 4b).

## 4b. Faster R-CNN or SSD (same dataset, same splits)
```powershell
pip install torch torchvision torchmetrics pycocotools
copy ml\computer_vision\configs\example_torchvision.yaml ml\computer_vision\configs\run_frcnn.yaml     # edit data: and architecture:
python ml\computer_vision\train_torchvision.py train --config ml\computer_vision\configs\run_frcnn.yaml
python ml\computer_vision\train_torchvision.py evaluate --experiment ml\computer_vision\experiments\frcnn_baseline.json --data D:\prepared\mbdd\dataset.yaml
```
`architecture:` can be `fasterrcnn_resnet50_fpn`, `ssd300_vgg16` or `ssdlite320_mobilenet_v3_large`. It writes `best.pth` and `model.json` (class names) next to each other and the same experiment JSON as the YOLO path, so `compare.py`, `register_model.py` and the Model comparison page work for both. **This code has not been run on real data or with PyTorch by the author**; unit tests cover the label reader, IoU and precision/recall maths only. Expect to debug the first run; send me the error text.

## 5. Evaluate on the test split and compare
```powershell
python ml\computer_vision\evaluate.py --experiment ml\computer_vision\experiments\yolo_n_baseline.json --data D:\prepared\mbdd\dataset.yaml
python ml\computer_vision\compare.py
```
Metrics (precision, recall, mAP50, mAP50-95, speed, size) come from the real run. Confusion matrix and PR curves are saved by ultralytics in the run folder.
Pick the model using validation results. Use the test split only for the final report.

## 6. Put the model in the app
```powershell
mkdir backend\models
copy ml\computer_vision\experiments\runs\yolo_n_baseline\weights\best.pt backend\models\
python ml\computer_vision\register_model.py --experiment ml\computer_vision\experiments\yolo_n_baseline.json --org <your-org-uuid> --version v1 --dataset "MBDD2025 subset"
```
For Faster R-CNN/SSD copy **both** `best.pth` and `model.json`. Either run the printed SQL in Supabase or import the experiment JSON on the admin **Model comparison** page. Add the printed two lines to `backend\.env`, then `pip install -r backend\requirements-ml.txt` and restart the backend.
Check **System health**: Computer Vision should say Healthy.

## Colab
1. Upload `D:\prepared\...` to Google Drive (or zip it). 2. New notebook, GPU runtime. 3. `!pip install ultralytics pyyaml`
4. Mount Drive, `git clone` or upload this repo's `ml/` folder. 5. Run steps 4 and 5 with Drive paths in the YAML.
6. Download `best.pt` and the `experiments/*.json` files back to your PC, then do step 6.
Colab sessions end: use `--resume` and save runs to Drive.

## Send me
If anything fails, paste the error text, or the first 20 lines of `split_manifest.json`, or a few label files. Not whole datasets.
