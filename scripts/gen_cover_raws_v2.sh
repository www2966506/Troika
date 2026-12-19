#!/bin/bash
# 4 фотореал-подложки для обложки VK «ТРОЙКА» — европейская внешность, премиум-свет
set -e
D="/home/z/my-project/download/ТРОЙКА-обложка/v2"
mkdir -p "$D"

z-ai image -p "Photorealistic wide banner photo: happy European family, mother father and daughter around a laptop in a bright modern kitchen, warm morning light, genuine smiles, premium lifestyle photography, shallow depth of field, right side of frame kept clean, no text, no watermark" -o "$D/raw1.png" -s 1344x768

z-ai image -p "Photorealistic wide banner photo: young European woman with tablet smiling while working at a cozy home office desk, plants and books, golden hour light through window, premium lifestyle photography, right side of frame kept clean, no text, no watermark" -o "$D/raw2.png" -s 1344x768

z-ai image -p "Photorealistic wide banner photo: confident European man and woman colleagues reviewing documents together at a wooden desk in a modern loft office, natural window light, business casual, premium editorial photography, right side of frame kept clean, no text, no watermark" -o "$D/raw3.png" -s 1344x768

z-ai image -p "Photorealistic wide banner photo: European mother and teenage son studying together with notebook and smartphone at home, warm evening lamp light, proud happy faces, premium lifestyle photography, right side of frame kept clean, no text, no watermark" -o "$D/raw4.png" -s 1344x768

ls -la "$D"
