# Model Installation

This project uses a custom-trained YOLOv8m model exported to OpenVINO format.

Required model directory:

yolov8m_all_finetune_512_openvino_model/

Expected location:

models/yolov8m_all_finetune_512_openvino_model/

The directory must contain the OpenVINO model files, including:
- .xml model file
- .bin weights file
- metadata.yaml (if generated during export)

The model is loaded directly by Ultralytics using the directory path.

Important:
- The model is not included in this source repository by default.
- Obtain the model from the project maintainer or an authorized distribution source.
- Do not rename the model directory unless app_paths.py is updated accordingly.
- The current configuration uses image size 512 and CPU inference.
